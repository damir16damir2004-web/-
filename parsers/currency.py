"""Currency conversion via CBR API, cached 1 hour in Redis."""
import requests
import logging
from django.core.cache import cache

logger = logging.getLogger('parsers')
CBR_URL = 'https://www.cbr-xml-daily.ru/daily_json.js'
CACHE_KEY = 'cbr_rates'
CACHE_TTL = 3600


def get_rates() -> dict:
    """Return dict: {'USD': 90.5, 'EUR': 98.2, ...}"""
    rates = cache.get(CACHE_KEY)
    if rates:
        return rates

    try:
        resp = requests.get(CBR_URL, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        rates = {code: v['Value'] for code, v in data.get('Valute', {}).items()}
        cache.set(CACHE_KEY, rates, CACHE_TTL)
        logger.info(f'CBR rates updated: {list(rates.keys())[:5]}')
        return rates
    except Exception as e:
        logger.error(f'CBR fetch error: {e}')
        return {}


def to_rub(amount: float, currency: str) -> float:
    """Convert amount in given currency to RUB."""
    if currency == 'RUB':
        return amount
    rates = get_rates()
    rate = rates.get(currency.upper())
    if not rate:
        return amount
    return round(amount * rate, 2)
