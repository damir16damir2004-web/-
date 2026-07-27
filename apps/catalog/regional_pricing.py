import logging
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.core.cache import cache

logger = logging.getLogger('parsers')

# Shared region list used by GOG and Epic parsers
_REGIONS = [
    ('RU', 'RUB', 'Россия'),
    ('TR', 'TRY', 'Турция'),
    ('AR', 'ARS', 'Аргентина'),
    ('BR', 'BRL', 'Бразилия'),
    ('KZ', 'KZT', 'Казахстан'),
    ('UA', 'UAH', 'Украина'),
    ('US', 'USD', 'США'),
    ('DE', 'EUR', 'Германия (EUR)'),
    ('GB', 'GBP', 'Великобритания'),
    ('PL', 'PLN', 'Польша'),
    ('CN', 'CNY', 'Китай'),
    ('BY', 'BYN', 'Беларусь'),
]


STEAM_REGIONS = {
    'RU': 'Россия',
    'KZ': 'Казахстан',
    'BY': 'Беларусь',
    'UA': 'Украина',
    'TR': 'Турция',
    'AR': 'Аргентина',
    'BR': 'Бразилия',
    'CN': 'Китай',
    'US': 'США',
    'DE': 'Германия (EUR)',
    'GB': 'Великобритания',
    'PL': 'Польша',
}

_FALLBACK_RATES = {
    'RUB': 1.0,
    'USD': 91.0,
    'EUR': 100.0,
    'GBP': 116.0,
    'TRY': 2.8,
    'KZT': 0.19,
    'ARS': 0.09,
    'BRL': 17.0,
    'UAH': 2.2,
    'BYN': 27.0,
    'CNY': 12.5,
    'PLN': 22.0,
}


def _rate_to_rub(currency: str) -> float:
    if currency == 'RUB':
        return 1.0
    key = f'fx_rub_{currency}'
    rate = cache.get(key)
    if rate is not None:
        return rate
    try:
        r = requests.get(
            'https://api.frankfurter.app/latest',
            params={'from': currency, 'to': 'RUB'},
            timeout=5,
        )
        rate = float(r.json()['rates']['RUB'])
        cache.set(key, rate, 3600)
        return rate
    except Exception:
        return _FALLBACK_RATES.get(currency, 91.0)


def get_steam_regional_price(appid: int, cc: str) -> dict | None:
    key = f'steam_rgp_{appid}_{cc}'
    cached = cache.get(key)
    if cached is not None:
        return cached if cached else None

    try:
        r = requests.get(
            'https://store.steampowered.com/api/appdetails/',
            params={'appids': appid, 'cc': cc, 'filters': 'price_overview'},
            timeout=15,
        )
        root = r.json().get(str(appid), {})
        if not root.get('success'):
            cache.set(key, False, 1800)
            return None

        po = root.get('data', {}).get('price_overview')
        if not po:
            cache.set(key, False, 1800)
            return None

        currency = po['currency']
        price_local = po['final'] / 100
        orig_local = po['initial'] / 100
        discount = po.get('discount_percent', 0)
        rate = _rate_to_rub(currency)

        result = {
            'cc': cc,
            'region_name': STEAM_REGIONS.get(cc, cc),
            'currency': currency,
            'price_local': price_local,
            'price_rub': round(price_local * rate),
            'original_rub': round(orig_local * rate),
            'discount': discount,
        }
        cache.set(key, result, 3600)
        return result
    except Exception:
        return None


def get_all_regional_prices(appid: int) -> list:
    """Fetch Steam prices for every known region, return sorted cheapest-first."""
    print(f'[steam] starting for {appid}')
    results = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = {ex.submit(get_steam_regional_price, appid, cc): cc for cc in STEAM_REGIONS}
        for fut in as_completed(futures, timeout=30):
            try:
                r = fut.result()
                if r:
                    results.append(r)
            except Exception as e:
                print(f'[steam] error: {e}')
    print(f'[steam] results: {len(results)}')
    results.sort(key=lambda x: x['price_rub'])
    return results


def _gog_fetch_one(slug: str, game_name: str, cc: str, currency: str, region_name: str) -> dict | None:
    try:
        r = requests.get(
            'https://catalog.gog.com/v1/catalog',
            params={
                'limit': 30,
                'query': game_name,
                'order': 'desc:trending',
                'countryCode': cc,
                'locale': 'en-US',
                'currencyCode': currency,
                'productType': 'in:game',
            },
            timeout=15,
        )
        r.raise_for_status()
        products = r.json().get('products', [])
        product = next((p for p in products if slug in p.get('storeLink', '')), None)
        if not product:
            return None
        pb = product.get('price', {})
        final = pb.get('finalMoney', {})
        if not final:
            return None

        price_local = float(final.get('amount', 0))
        if price_local <= 0:
            return None

        # GOG returns USD for most regions regardless of currencyCode param;
        # use the actual currency from the response for correct conversion.
        actual_currency = final.get('currency', currency)

        # 'discount' in finalMoney is a discount AMOUNT (not percent) in the same currency
        disc_amount = float(final.get('discount', 0))
        orig_local = price_local + disc_amount
        discount_pct = round(disc_amount / orig_local * 100) if disc_amount > 0 else 0

        rate = _rate_to_rub(actual_currency)
        return {
            'cc': cc,
            'region_name': region_name,
            'price_rub': round(price_local * rate, 2),
            'price_local': price_local,
            'currency': actual_currency,
            'discount': discount_pct,
            'original_rub': round(orig_local * rate, 2),
            'url': product.get('storeLink', f'https://www.gog.com/game/{slug}'),
        }
    except Exception as e:
        logger.debug(f'[gog_regions] {cc}/{slug}: {e}')
        return None


def get_all_regional_prices_gog(slug: str, game_name: str) -> list:
    """Fetch GOG prices across all regions in parallel, return sorted cheapest-first."""
    cache_key = f'gog_rgp_{slug}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    results = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = {
            ex.submit(_gog_fetch_one, slug, game_name, cc, cur, name): cc
            for cc, cur, name in _REGIONS
        }
        for fut in as_completed(futures, timeout=20):
            try:
                r = fut.result()
                if r:
                    results.append(r)
            except Exception:
                pass
    results.sort(key=lambda x: x['price_rub'])
    cache.set(cache_key, results, 3600)
    return results


_EGDATA_BASE = 'https://api.egdata.app'
_EGDATA_HEADERS = {'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'}


def _get_epic_offer_id(slug: str) -> str | None:
    """Resolve an Epic slug to an egdata.app offer ID (cached 24h)."""
    cache_key = f'epic_offer_id_{slug}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached if cached != '__NONE__' else None
    try:
        r = requests.post(
            f'{_EGDATA_BASE}/offers/slugs',
            json={'slugs': [slug]},
            headers={**_EGDATA_HEADERS, 'Content-Type': 'application/json'},
            timeout=10,
        )
        r.raise_for_status()
        items = r.json()
        offer_id = next(
            (item['id'] for item in items if item.get('slug') == slug and item.get('id')),
            None,
        )
        cache.set(cache_key, offer_id if offer_id else '__NONE__', 86400)
        return offer_id
    except Exception as e:
        logger.debug(f'[epic_egdata] slug lookup failed for {slug}: {e}')
        return None


def _prefetch_rates(currencies: set) -> dict:
    """Return RUB exchange rates for a set of currencies.
    Uses cache when warm, otherwise falls back to _FALLBACK_RATES to keep response fast.
    Rates are refreshed lazily in _rate_to_rub() on future GOG/Steam requests."""
    rates = {'RUB': 1.0}
    for c in currencies:
        if c == 'RUB':
            continue
        cached = cache.get(f'fx_rub_{c}')
        if cached is not None:
            rates[c] = cached
        else:
            # Use fallback to avoid blocking this request; Frankfurter updates happen lazily
            rates[c] = _FALLBACK_RATES.get(c, 91.0)
    return rates


def get_all_regional_prices_epic(slug: str, game_name: str) -> list:
    """Fetch Epic prices for known regions via egdata.app, sorted cheapest-first."""
    cache_key = f'epic_rgp_{slug}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    offer_id = _get_epic_offer_id(slug)
    if not offer_id:
        cache.set(cache_key, [], 3600)
        return []

    results = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futures = {ex.submit(_epic_fetch_one, offer_id, cc, expected_currency, region_name): cc
                   for cc, expected_currency, region_name in _REGIONS}
        for fut in as_completed(futures, timeout=30):
            try:
                r = fut.result()
                if r:
                    results.append(r)
            except Exception:
                pass
    results.sort(key=lambda x: x['price_rub'])
    cache.set(cache_key, results, 3600)
    return results


def _epic_fetch_one(offer_id: str, cc: str, expected_currency: str, region_name: str) -> dict | None:
    try:
        r = requests.get(
            f'{_EGDATA_BASE}/offers/{offer_id}/regional-price',
            params={'country': cc},
            headers=_EGDATA_HEADERS,
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()

        region_data = data.get(cc)
        if not region_data:
            return None
        price_obj = region_data.get('currentPrice', {}).get('price', {})
        if not price_obj:
            return None
        currency = price_obj.get('currencyCode') or expected_currency
        discount_price = price_obj.get('discountPrice')
        original_price = price_obj.get('originalPrice', discount_price)
        if discount_price is None or discount_price <= 0:
            return None
        # egdata prices are in smallest unit (cents/kopecks) — divide by 100
        price_local = discount_price / 100
        orig_local = (original_price or discount_price) / 100
        disc_amount = orig_local - price_local
        discount_pct = round(disc_amount / orig_local * 100) if disc_amount > 0 else 0

        rate = _rate_to_rub(currency)
        return {
            'cc': cc,
            'region_name': region_name,
            'price_rub': round(price_local * rate, 2),
            'price_local': price_local,
            'currency': currency,
            'discount': discount_pct,
            'original_rub': round(orig_local * rate, 2),
        }
    except Exception as e:
        logger.debug(f'[epic_regions] {cc}: {e}')
        return None


def get_user_country_fast(request) -> str:
    """Return country code using only session and user profile — no external API calls."""
    cc = request.session.get('region_cc')
    if cc:
        return cc
    if request.user.is_authenticated:
        cc = getattr(request.user, 'steam_country', None)
        if cc:
            return cc
    return 'RU'


def get_user_country(request) -> str:
    # Manual override stored in session wins
    cc = request.session.get('region_cc')
    if cc:
        return cc
    # Authenticated user with saved Steam country
    if request.user.is_authenticated:
        cc = getattr(request.user, 'steam_country', None)
        if cc:
            return cc
    # IP-based fallback
    ip = (
        request.META.get('HTTP_X_FORWARDED_FOR') or
        request.META.get('REMOTE_ADDR', '127.0.0.1')
    ).split(',')[0].strip()
    if ip in ('127.0.0.1', '::1', 'localhost'):
        return 'RU'
    key = f'ip_cc_{ip}'
    cc = cache.get(key)
    if cc:
        return cc
    try:
        cc = requests.get(
            f'http://ip-api.com/json/{ip}',
            params={'fields': 'countryCode'},
            timeout=4,
        ).json().get('countryCode', 'RU')
    except Exception:
        cc = 'RU'
    cache.set(key, cc, 86400)
    return cc
