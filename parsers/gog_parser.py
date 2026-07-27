"""
GOG.com price parser.

Strategy:
  1. For games in GOG_SLUG_MAP — fetch price via storeLink match in catalog API.
  2. For unknown games — try fuzzy title match with threshold ≥ 0.90.
"""
import logging
from difflib import SequenceMatcher
from .base import BaseParser

logger = logging.getLogger('parsers')
GOG_CATALOG = 'https://catalog.gog.com/v1/catalog'

# Steam AppID → confirmed GOG product slug
GOG_SLUG_MAP: dict[int, str | None] = {
    1086940: 'baldurs_gate_iii',    # Baldur's Gate 3 ✓ (1499 RUB confirmed)
    49520:   'borderlands_2',       # Borderlands 2 - on GOG
    # Games NOT on GOG (or not in RU region):
    730:     None,   # CS2
    570:     None,   # Dota 2
    252490:  None,   # Rust
    578080:  None,   # PUBG
    1245620: None,   # Elden Ring
    892970:  None,   # Valheim (was removed from GOG RU)
    218620:  None,   # PAYDAY 2 (not in RU catalog)
    374320:  None,   # Dark Souls III
    753640:  None,   # Outer Wilds (not in RU catalog)
    1326470: None,   # Sons of the Forest
    271590:  None,   # GTA V
    550:     None,   # Left 4 Dead 2
    4000:    None,   # Garry's Mod
    304930:  None,   # Unturned
}


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


class GOGParser(BaseParser):
    marketplace = 'gog'

    def _fetch_by_slug(self, slug: str, game_name: str) -> dict | None:
        """Search GOG catalog and find product whose storeLink contains the slug."""
        try:
            r = self.session.get(
                GOG_CATALOG,
                params={
                    'limit': 30,
                    'query': game_name,
                    'order': 'desc:trending',
                    'countryCode': 'RU',
                    'locale': 'ru-RU',
                    'currencyCode': 'RUB',
                    'productType': 'in:game',
                },
                timeout=15,
            )
            r.raise_for_status()
            products = r.json().get('products', [])
        except Exception as e:
            logger.error(f'[gog] catalog request failed for "{game_name}": {e}')
            return None

        for p in products:
            if slug in p.get('storeLink', ''):
                return p

        # If not found by slug in first query, try broader query (just the slug itself)
        try:
            r2 = self.session.get(
                GOG_CATALOG,
                params={
                    'limit': 30,
                    'query': slug.replace('_', ' '),
                    'countryCode': 'RU', 'locale': 'ru-RU', 'currencyCode': 'RUB',
                    'productType': 'in:game',
                },
                timeout=15,
            )
            r2.raise_for_status()
            for p in r2.json().get('products', []):
                if slug in p.get('storeLink', ''):
                    return p
        except Exception:
            pass

        return None

    def _fetch_by_title(self, game_name: str) -> dict | None:
        """Fuzzy title search — only accepts ≥ 0.90 similarity to avoid false positives."""
        try:
            r = self.session.get(
                GOG_CATALOG,
                params={
                    'limit': 15, 'query': game_name,
                    'countryCode': 'RU', 'locale': 'ru-RU', 'currencyCode': 'RUB',
                    'productType': 'in:game',
                },
                timeout=15,
            )
            r.raise_for_status()
            products = r.json().get('products', [])
        except Exception as e:
            logger.error(f'[gog] title search failed for "{game_name}": {e}')
            return None

        best, best_score = None, 0.0
        for p in products:
            score = _similarity(game_name, p.get('title', ''))
            if score > best_score:
                best_score, best = score, p

        if best_score >= 0.90:
            logger.info(f'[gog] fuzzy match "{game_name}" → "{best.get("title")}" ({best_score:.2f})')
            return best

        if best_score >= 0.50:
            logger.info(f'[gog] no match for "{game_name}" (best={best_score:.2f} "{best.get("title")}")')
        return None

    def _product_to_result(self, product: dict, fallback_url: str) -> dict | None:
        price_block = product.get('price', {})
        final_money = price_block.get('finalMoney', {})
        base_money = price_block.get('baseMoney', final_money)

        try:
            price_rub = float(final_money.get('amount', 0))
            original_rub = float(base_money.get('amount', price_rub))
        except (ValueError, TypeError):
            return None

        if price_rub <= 0:
            return None

        discount = 0
        if original_rub > price_rub and original_rub > 0:
            discount = round((1 - price_rub / original_rub) * 100)

        url = product.get('storeLink') or fallback_url
        return {
            'price_rub': price_rub,
            'original_price': original_rub,
            'discount': discount,
            'url': url,
        }

    def fetch_price(self, game):
        appid = game.steam_appid

        # Check known map
        if appid in GOG_SLUG_MAP:
            slug = GOG_SLUG_MAP[appid]
            if slug is None:
                return None  # Explicitly not on GOG
            product = self._fetch_by_slug(slug, game.name)
            if product:
                return self._product_to_result(product, f'https://www.gog.com/ru/game/{slug}')
            logger.info(f'[gog] slug "{slug}" not found in RU catalog for "{game.name}"')
            return None

        # Unknown game — try fuzzy title match
        product = self._fetch_by_title(game.name)
        if product:
            return self._product_to_result(product, 'https://www.gog.com')
        return None
