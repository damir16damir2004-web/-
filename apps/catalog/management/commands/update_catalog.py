"""
Full catalog maintenance command — safe to run via Windows Task Scheduler or cron.

Modes:
  --prices        Update prices for all games (default if no flags given)
  --discover      Fetch Steam top sellers / new releases and import new games
  --steamspy      Full SteamSpy catalog scan (slow, for weekly use)
  --all           Run all of the above

Examples:
  python manage.py update_catalog --prices
  python manage.py update_catalog --discover
  python manage.py update_catalog --all
"""
import sys
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Update game catalog: prices, discovery, and/or full SteamSpy import'

    def add_arguments(self, parser):
        parser.add_argument('--prices', action='store_true', help='Update prices for all games')
        parser.add_argument('--discover', action='store_true', help='Import new games from Steam top charts')
        parser.add_argument('--steamspy', action='store_true', help='Full SteamSpy catalog scan')
        parser.add_argument('--all', dest='run_all', action='store_true', help='Run all update steps')
        parser.add_argument('--min-owners', type=int, default=50_000,
                            help='SteamSpy: minimum owner count filter (default: 50000)')
        parser.add_argument('--pages', type=int, default=5,
                            help='SteamSpy: number of pages to scan (default: 5)')

    def handle(self, *args, **options):
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')

        run_all = options['run_all']
        do_prices = run_all or options['prices']
        do_discover = run_all or options['discover']
        do_steamspy = run_all or options['steamspy']

        if not any([do_prices, do_discover, do_steamspy]):
            do_prices = True  # default

        from apps.catalog.models import Game
        total = Game.objects.count()
        self.stdout.write(f'Каталог: {total} игр')

        # ── Prices ──────────────────────────────────────────────────────────
        if do_prices:
            self.stdout.write('\n[1/3] Обновление цен...')
            from parsers.steam_parser import SteamParser
            from parsers.epicgames_parser import EpicGamesParser
            from parsers.gog_parser import GOGParser
            from parsers.keyshop_parser import update_reseller_prices

            steam = SteamParser()
            epic = EpicGamesParser()
            gog = GOGParser()

            games = list(Game.objects.all())
            ok = err = 0
            for game in games:
                try:
                    steam.update_game_price(game)
                    ok += 1
                except Exception as e:
                    err += 1

                for parser in (epic, gog):
                    try:
                        parser.update_game_price(game)
                    except Exception:
                        pass

                try:
                    update_reseller_prices(game)
                except Exception:
                    pass

            self.stdout.write(self.style.SUCCESS(
                f'  Цены: {ok} обновлено, {err} ошибок'
            ))

        # ── Discover from Steam charts ───────────────────────────────────────
        if do_discover:
            self.stdout.write('\n[2/3] Импорт новинок из Steam...')
            from parsers.tasks import discover_and_import_games
            for cat, lim in [('top_sellers', 50), ('new_releases', 30)]:
                result = discover_and_import_games(category=cat, limit=lim)
                self.stdout.write(
                    f'  {cat}: найдено {result["discovered"]}, '
                    f'новых {result["new"]}, импортировано {result["imported"]}'
                )

        # ── SteamSpy full scan ───────────────────────────────────────────────
        if do_steamspy:
            min_owners = options['min_owners']
            max_pages = options['pages']
            self.stdout.write(
                f'\n[3/3] SteamSpy скан (min_owners={min_owners}, pages={max_pages})...'
            )
            from parsers.tasks import import_steamspy_catalog
            result = import_steamspy_catalog(min_owners=min_owners, max_pages=max_pages)
            self.stdout.write(self.style.SUCCESS(
                f'  SteamSpy: всего {result["total"]}, новых {result["new"]}, '
                f'импортировано {result["imported"]}'
            ))

        after = Game.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f'\nГотово. Игр в каталоге: {after} (+{after - total})'
        ))
