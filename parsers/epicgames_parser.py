"""
Epic Games Store price parser.

Uses curl_cffi to bypass Cloudflare and search the Epic Games GraphQL API.
Searches in KZ region to find games blocked in RU, then converts to RUB.
"""
import logging
import difflib
from curl_cffi import requests
from apps.catalog.regional_pricing import _rate_to_rub
from .base import BaseParser

logger = logging.getLogger('parsers')

EPIC_PRODUCT_URL = 'https://store.epicgames.com/p/{slug}'
GRAPHQL_URL = 'https://store.epicgames.com/graphql'

GRAPHQL_QUERY = """query searchStoreQuery($category: String, $count: Int, $country: String!, $keywords: String, $locale: String, $withPrice: Boolean = false) {
  Catalog {
    searchStore(category: $category, count: $count, country: $country, keywords: $keywords, locale: $locale) {
      elements {
        title
        productSlug
        urlSlug
        price(country: $country) @include(if: $withPrice) {
          totalPrice {
            discountPrice
            originalPrice
            currencyCode
          }
        }
      }
    }
  }
}"""

class EpicGamesParser(BaseParser):
    marketplace = 'epic'

    def __init__(self):
        super().__init__()
        # Use curl_cffi Session for Cloudflare bypass
        self.session = requests.Session(impersonate="chrome110")
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Origin': 'https://store.epicgames.com',
            'Referer': 'https://store.epicgames.com/',
        })

    def fetch_price(self, game):
        # We search in KZ region because many games are blocked in RU
        country = "KZ"
        
        # Try both full name and base name if it looks like an edition
        search_keywords = [game.name]
        
        # If it's "Game Title: Edition" or "Game Title Ultimate Edition", try just "Game Title"
        base_name = game.name
        for separator in [":", " -", " Ultimate", " Deluxe", " Definitive", " GOTY"]:
            if separator in base_name:
                base_name = base_name.split(separator)[0].strip()
        
        if base_name != game.name and len(base_name) > 3:
            search_keywords.append(base_name)

        for keyword in search_keywords:
            payload = {
                "query": GRAPHQL_QUERY,
                "variables": {
                    "category": "games/edition/base|bundles/games|editors|software/edition/base",
                    "count": 20, # Increased for better search depth
                    "country": country,
                    "keywords": keyword,
                    "locale": "ru",
                    "withPrice": True
                }
            }

            try:
                r = self.session.post(GRAPHQL_URL, json=payload, timeout=15)
                r.raise_for_status()
                data = r.json()
                
                elements = data.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", [])
                
                if not elements:
                    continue

                # Find the best match
                best_match = None
                game_name_lower = game.name.lower().strip()
                
                # Strip common suffixes for a "clean" comparison
                def clean_name(n):
                    n = n.lower()
                    for s in [" - standard edition", " standard edition", " - ultimate edition", " ultimate edition", " edition", " base game"]:
                        if n.endswith(s):
                            n = n[:-len(s)].strip()
                    return n

                game_name_clean = clean_name(game_name_lower)
                
                for el in elements:
                    title = el.get("title", "").lower().strip()
                    title_clean = clean_name(title)
                    
                    # 1. Exact match (cleaned or raw)
                    if title == game_name_lower or title_clean == game_name_clean:
                        best_match = el
                        break
                    
                    # 2. If we are searching for "Control Ultimate Edition" 
                    # and find "Control", that's often the one.
                    if title_clean in game_name_clean or game_name_clean in title_clean:
                        best_match = el
                        break

                    # 3. Fuzzy match as a fallback
                    ratio = difflib.SequenceMatcher(None, title_clean, game_name_clean).ratio()
                    if ratio >= 0.85:
                        best_match = el
                        logger.info(f"[epic] matched '{game.name}' to '{el.get('title')}' via fuzzy match (ratio: {ratio:.2f})")
                        break
                    
                if best_match:
                    slug = best_match.get("productSlug") or best_match.get("urlSlug")
                    if not slug:
                        continue

                    price_info = best_match.get("price", {}).get("totalPrice", {})
                    discount_price = price_info.get("discountPrice", 0) / 100.0
                    original_price = price_info.get("originalPrice", 0) / 100.0
                    currency = price_info.get("currencyCode", "KZT")
                    
                    # Convert KZT (or other) to RUB
                    rate = _rate_to_rub(currency)
                    price_rub = round(discount_price * rate, 2)
                    orig_rub = round(original_price * rate, 2)
                    
                    discount = 0
                    if orig_rub > 0 and price_rub < orig_rub:
                        discount = round((orig_rub - price_rub) / orig_rub * 100)

                    return {
                        'price_rub': price_rub,
                        'original_price': orig_rub,
                        'discount': discount,
                        'url': EPIC_PRODUCT_URL.format(slug=slug),
                    }
            except Exception as e:
                logger.error(f"[epic] search failed for keyword '{keyword}': {e}")
                continue
                
        logger.info(f"[epic] no suitable match found for '{game.name}'")
        return None
