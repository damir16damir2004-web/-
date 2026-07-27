from django.core.management.base import BaseCommand


# Popular Steam appids for demo data
DEMO_APPIDS = [
    730,    # CS2
    570,    # Dota 2
    1172470,  # Apex Legends
    252490,   # Rust
    578080,   # PUBG
    1086940,  # Baldur's Gate 3
    1245620,  # Elden Ring
    1091500,  # Cyberpunk 2077
    1599340,  # Lost Ark
    892970,   # Valheim
]


class Command(BaseCommand):
    help = 'Import popular Steam games into catalog'

    def add_arguments(self, parser):
        parser.add_argument('--appids', nargs='+', type=int, default=DEMO_APPIDS)

    def add_arguments(self, parser):
        parser.add_argument('--appids', nargs='+', type=int, default=DEMO_APPIDS)
        parser.add_argument('--no-multistore', action='store_true',
                            help='Skip GOG/Epic/reseller price fetch after import')

    def handle(self, *args, **options):
        import sys
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')

        from parsers.steam_parser import import_steam_game
        from parsers.epicgames_parser import EpicGamesParser
        from parsers.gog_parser import GOGParser
        from parsers.keyshop_parser import update_reseller_prices

        appids = options['appids']
        self.stdout.write(f'Importing {len(appids)} games from Steam...')

        ok, skipped, errors = 0, 0, 0
        imported_games = []
        for appid in appids:
            try:
                game = import_steam_game(appid)
                if game:
                    name = game.name.encode('ascii', 'replace').decode()
                    self.stdout.write(f'  [{appid}] OK: {name}')
                    ok += 1
                    imported_games.append(game)
                else:
                    self.stdout.write(f'  [{appid}] skipped (no price data)')
                    skipped += 1
            except Exception as e:
                self.stdout.write(f'  [{appid}] ERROR: {e}')
                errors += 1

        self.stdout.write(
            self.style.SUCCESS(f'Steam import: {ok} imported, {skipped} skipped, {errors} errors')
        )

        if not options.get('no_multistore') and imported_games:
            self.stdout.write('\nFetching multi-store prices...')
            epic = EpicGamesParser()
            gog = GOGParser()

            for game in imported_games:
                name = game.name.encode('ascii', 'replace').decode()
                self.stdout.write(f'  {name}:')

                try:
                    r = epic.fetch_price(game)
                    if r:
                        epic.update_game_price(game)
                        self.stdout.write(f'    Epic: {r["price_rub"]} rub')
                    else:
                        self.stdout.write('    Epic: not listed')
                except Exception as e:
                    self.stdout.write(f'    Epic: ERROR {e}')

                try:
                    r = gog.fetch_price(game)
                    if r:
                        gog.update_game_price(game)
                        self.stdout.write(f'    GOG:  {r["price_rub"]} rub')
                    else:
                        self.stdout.write('    GOG:  not found')
                except Exception as e:
                    self.stdout.write(f'    GOG: ERROR {e}')

                try:
                    update_reseller_prices(game)
                    self.stdout.write('    Resellers: OK')
                except Exception as e:
                    self.stdout.write(f'    Resellers: ERROR {e}')

            self.stdout.write(self.style.SUCCESS('Multi-store prices done!'))
