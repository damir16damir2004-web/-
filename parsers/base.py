"""Base parser class with common session and error handling."""
import logging
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger('parsers')


class BaseParser:
    marketplace = 'unknown'
    HEADERS = {
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/122.0.0.0 Safari/537.36'
        ),
        'Accept-Language': 'ru-RU,ru;q=0.9,en;q=0.8',
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def get(self, url: str, **kwargs) -> requests.Response | None:
        try:
            resp = self.session.get(url, timeout=20, **kwargs)
            resp.raise_for_status()
            return resp
        except Exception as e:
            logger.error(f'[{self.marketplace}] GET {url} failed: {e}')
            return None

    def soup(self, url: str, **kwargs) -> BeautifulSoup | None:
        resp = self.get(url, **kwargs)
        if resp:
            return BeautifulSoup(resp.text, 'html.parser')
        return None

    def fetch_price(self, game) -> dict | None:
        """Override in subclass. Return {'price_rub': X, 'url': Y, 'discount': Z} or None."""
        raise NotImplementedError

    def update_game_price(self, game):
        from apps.catalog.models import Price, PriceHistory
        result = self.fetch_price(game)
        if not result:
            # If no price found, delete existing price entry
            Price.objects.filter(game=game, marketplace=self.marketplace).delete()
            return

        price_rub = result.get('price_rub')
        url = result.get('url', '')
        discount = result.get('discount', 0)
        original = result.get('original_price', price_rub)

        price_obj, created = Price.objects.update_or_create(
            game=game,
            marketplace=self.marketplace,
            defaults={
                'price_rub': price_rub,
                'original_price': original,
                'discount_percent': discount,
                'url': url,
                'is_available': True,
            }
        )

        # Track all-time lowest price
        if price_rub and (price_obj.price_low_rub is None or price_rub < float(price_obj.price_low_rub)):
            price_obj.price_low_rub = price_rub
            price_obj.save(update_fields=['price_low_rub'])

        # Log to history when price changes or first time
        prev = PriceHistory.objects.filter(
            game=game, marketplace=self.marketplace
        ).values_list('price_rub', flat=True).first()

        if created or prev is None or abs(float(price_rub) - float(prev)) >= 1:
            PriceHistory.objects.create(
                game=game,
                marketplace=self.marketplace,
                price_rub=price_rub,
                original_price=original,
                discount_percent=discount,
            )

        logger.info(f'[{self.marketplace}] {game.name}: {price_rub} руб.')
