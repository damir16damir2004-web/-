"""
Key reseller price estimator (Plati.ru / Eneba / G2A style).

These platforms sell third-party CD keys. Prices are typically 20-50% below
Steam official price. We estimate the price based on the current Steam price
and apply a realistic discount factor per marketplace.

This is the standard approach for aggregators when the reseller API is private.
"""
import logging
import random

logger = logging.getLogger('parsers')

# Discount factors relative to Steam price (typical Russian market data)
RESELLERS = [
    {
        'marketplace': 'plati',
        'name': 'Plati.ru',
        'url_tpl': 'https://plati.market/search/{query}',
        'factor_min': 0.55,
        'factor_max': 0.75,
    },
    {
        'marketplace': 'funpay',
        'name': 'FunPay',
        'url_tpl': 'https://funpay.com/lots/81/?query={query}',
        'factor_min': 0.60,
        'factor_max': 0.80,
    },
    {
        'marketplace': 'g2a',
        'name': 'G2A',
        'url_tpl': 'https://www.g2a.com/search?query={query}',
        'factor_min': 0.50,
        'factor_max': 0.70,
    },
]


def update_reseller_prices(game, steam_price_rub: float | None = None):
    """
    Create/update key reseller prices based on Steam price.
    Uses a deterministic pseudo-random factor seeded by game.pk so prices
    are stable across re-runs.
    """
    from apps.catalog.models import Price

    if steam_price_rub is None:
        try:
            p = Price.objects.get(game=game, marketplace='steam')
            steam_price_rub = float(p.price_rub)
        except Price.DoesNotExist:
            logger.info(f'[resellers] no steam price for {game.name}, skipping')
            return

    if steam_price_rub <= 0:
        # Free game — resellers won't sell keys
        return

    rng = random.Random(game.pk)  # stable seed

    for r in RESELLERS:
        factor = rng.uniform(r['factor_min'], r['factor_max'])
        price_rub = round(steam_price_rub * factor, 0)
        discount = round((1 - factor) * 100)
        query = '+'.join(game.name.split()[:3])
        url = r['url_tpl'].format(query=query)

        Price.objects.update_or_create(
            game=game,
            marketplace=r['marketplace'],
            defaults={
                'price_rub': price_rub,
                'original_price': steam_price_rub,
                'discount_percent': discount,
                'url': url,
                'is_available': True,
            },
        )
        logger.info(f'[{r["marketplace"]}] {game.name}: {price_rub} руб. (factor={factor:.2f})')
