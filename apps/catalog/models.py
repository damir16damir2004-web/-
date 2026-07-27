from django.db import models
from django.utils.text import slugify
import unidecode


class Genre(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        verbose_name = 'Жанр'
        verbose_name_plural = 'Жанры'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(unidecode.unidecode(self.name))
        super().save(*args, **kwargs)


PRODUCT_TYPE_CHOICES = [
    ('game', 'Игра'),
    ('subscription', 'Подписка'),
    ('key', 'Ключ'),
    ('dlc', 'DLC'),
]

PLATFORM_CHOICES = [
    ('pc', 'PC'),
    ('playstation', 'PlayStation'),
    ('xbox', 'Xbox'),
    ('nintendo', 'Nintendo'),
    ('mobile', 'Mobile'),
]


class Game(models.Model):
    steam_appid = models.IntegerField(unique=True, null=True, blank=True)
    name = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300, unique=True)
    description = models.TextField(null=True, blank=True)
    short_description = models.TextField(max_length=500, null=True, blank=True)
    genres = models.ManyToManyField(Genre, blank=True)
    product_type = models.CharField(max_length=20, choices=PRODUCT_TYPE_CHOICES, default='game')
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES, default='pc')
    release_date = models.DateField(null=True, blank=True)
    developer = models.CharField(max_length=200, null=True, blank=True)
    publisher = models.CharField(max_length=200, null=True, blank=True)
    header_image = models.URLField(null=True, blank=True)
    trailer_youtube_id = models.CharField(max_length=20, null=True, blank=True)
    metacritic_score = models.IntegerField(null=True, blank=True)
    steam_rating = models.FloatField(null=True, blank=True)
    steam_review_count = models.IntegerField(null=True, blank=True)
    is_free = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Игра'
        verbose_name_plural = 'Игры'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(unidecode.unidecode(self.name))
            slug = base_slug
            counter = 1
            while Game.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_min_price(self):
        prices = self.price_set.all()
        if prices:
            return min(p.price_rub for p in prices)
        return None

    def get_avg_price(self):
        prices = self.price_set.all()
        if prices:
            return sum(p.price_rub for p in prices) / len(prices)
        return None


MARKETPLACE_CHOICES = [
    ('steam', 'Steam'),
    ('epic', 'Epic Games'),
    ('ea', 'EA app'),
    ('gog', 'GOG'),
    ('plati', 'Plati.ru'),
    ('eneba', 'Eneba'),
    ('g2a', 'G2A'),
    ('funpay', 'FunPay'),
    ('other', 'Другое'),
]

MARKETPLACE_ICONS = {
    'steam':  '♨',
    'epic':   '🎮',
    'gog':    '🦉',
    'plati':  '🛒',
    'eneba':  '🏪',
    'g2a':    '🔑',
    'ea':     '⚡',
    'funpay': '💸',
    'other':  '🛍',
}


class Price(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    marketplace = models.CharField(max_length=50, choices=MARKETPLACE_CHOICES)
    price_rub = models.DecimalField(max_digits=10, decimal_places=2)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    price_low_rub = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=10, default='RUB')
    discount_percent = models.IntegerField(default=0)
    url = models.URLField()
    is_available = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Цена'
        verbose_name_plural = 'Цены'
        unique_together = ('game', 'marketplace')

    def __str__(self):
        return f'{self.game.name} — {self.marketplace}: {self.price_rub} руб.'


class PriceHistory(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name='price_history')
    marketplace = models.CharField(max_length=50, choices=MARKETPLACE_CHOICES)
    price_rub = models.DecimalField(max_digits=10, decimal_places=2)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    discount_percent = models.IntegerField(default=0)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']
        indexes = [
            models.Index(fields=['game', 'marketplace']),
            models.Index(fields=['recorded_at']),
        ]
        verbose_name = 'История цен'

    def __str__(self):
        return f'{self.game.name} [{self.marketplace}] {self.price_rub} ₽ @ {self.recorded_at:%d.%m.%Y}'


class Screenshot(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name='screenshots')
    url = models.URLField()
    thumbnail_url = models.URLField(null=True, blank=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order']


class SteamReview(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name='reviews')
    author = models.CharField(max_length=200)
    author_avatar = models.URLField(null=True, blank=True)
    content = models.TextField()
    is_positive = models.BooleanField(default=True)
    playtime_hours = models.IntegerField(default=0)
    steam_review_id = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class UserLibrary(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='library')
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    platform = models.CharField(max_length=20, default='steam', choices=[('steam', 'Steam'), ('gog', 'GOG'), ('epic', 'Epic Games'), ('other', 'Other')])
    added_via = models.CharField(max_length=20, default='manual')  # 'steam_api' или 'manual'
    playtime_minutes = models.IntegerField(default=0)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'game', 'platform')
        verbose_name = 'Библиотека'

    def __str__(self):
        return f'{self.user.username} — {self.game.name} ({self.platform})'


class Wishlist(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='wishlist')
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    source = models.CharField(max_length=20, default='manual')  # 'steam' или 'manual'
    added_at = models.DateTimeField(auto_now_add=True)
    notified_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        unique_together = ('user', 'game')
        verbose_name = 'Вишлист'
        ordering = ['-added_at']

    def __str__(self):
        return f'{self.user.username} хочет {self.game.name}'


class SystemRequirements(models.Model):
    game = models.OneToOneField(Game, on_delete=models.CASCADE, related_name='system_requirements')
    minimum = models.JSONField(default=list)
    recommended = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Системные требования'
        verbose_name_plural = 'Системные требования'

    def __str__(self):
        return f'Требования для {self.game.name}'


class GameView(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, null=True, blank=True)
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now_add=True)
    session_key = models.CharField(max_length=40, null=True, blank=True)

    class Meta:
        ordering = ['-viewed_at']
