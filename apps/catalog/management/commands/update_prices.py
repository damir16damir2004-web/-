"""Management command: fetch prices from all stores for every game."""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Update prices from Steam, GOG, Epic Games, and key resellers'

    def add_arguments(self, parser):
        parser.add_argument('--game', type=int, default=None, help='Update specific game by pk')
        parser.add_argument('--no-gog', action='store_true', help='Skip GOG')
        parser.add_argument('--no-epic', action='store_true', help='Skip Epic Games')
        parser.add_argument('--no-resellers', action='store_true', help='Skip key resellers')

    def handle(self, *args, **options):
        from apps.catalog.models import Game
        from parsers.steam_parser import SteamParser
        from parsers.epicgames_parser import EpicGamesParser
        from parsers.gog_parser import GOGParser
        from parsers.keyshop_parser import update_reseller_prices

        if options['game']:
            games = Game.objects.filter(pk=options['game'])
        else:
            games = Game.objects.all()

        total = games.count()
        self.stdout.write(f'Updating prices for {total} games...\n')

        steam = SteamParser()
        epic = EpicGamesParser() if not options['no_epic'] else None
        gog = GOGParser() if not options['no_gog'] else None

        stats = {'steam': 0, 'epic': 0, 'gog': 0, 'resellers': 0, 'errors': 0}

        for i, game in enumerate(games, 1):
            name_safe = game.name.encode('ascii', 'replace').decode()
            self.stdout.write(f'[{i}/{total}] {name_safe}')

            # Steam
            try:
                steam.update_game_price(game)
                stats['steam'] += 1
                self.stdout.write('  Steam: OK')
            except Exception as e:
                self.stdout.write(f'  Steam: ERROR {e}')
                stats['errors'] += 1

            # Epic Games
            if epic:
                try:
                    epic.update_game_price(game)
                    stats['epic'] += 1
                    self.stdout.write('  Epic: OK')
                except Exception as e:
                    self.stdout.write(f'  Epic: ERROR {e}')

            # GOG
            if gog:
                try:
                    gog.update_game_price(game)
                    stats['gog'] += 1
                    self.stdout.write('  GOG: OK')
                except Exception as e:
                    self.stdout.write(f'  GOG: ERROR {e}')

            # Key resellers
            if not options['no_resellers']:
                try:
                    update_reseller_prices(game)
                    stats['resellers'] += 1
                    self.stdout.write('  Resellers: OK')
                except Exception as e:
                    self.stdout.write(f'  Resellers: ERROR {e}')

        self.stdout.write('\n' + '=' * 50)
        self.stdout.write(self.style.SUCCESS(
            f'Done: Steam={stats["steam"]}, Epic={stats["epic"]}, '
            f'GOG={stats["gog"]}, Resellers={stats["resellers"]}, '
            f'Errors={stats["errors"]}'
        ))
