from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    steam_id = models.CharField(max_length=50, null=True, blank=True, unique=True)
    avatar = models.URLField(null=True, blank=True)
    avatar_local = models.ImageField(upload_to='avatars/', null=True, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    steam_synced_at = models.DateTimeField(null=True, blank=True)
    steam_country = models.CharField(max_length=5, null=True, blank=True)
    last_visit = models.DateField(null=True, blank=True)
    visit_streak = models.IntegerField(default=0)

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.username

    def get_avatar_url(self):
        if self.avatar_local:
            return self.avatar_local.url
        if self.avatar:
            return self.avatar
        return '/static/img/default_avatar.png'

    def record_visit(self):
        today = timezone.now().date()
        if self.last_visit == today:
            return
        if self.last_visit and (today - self.last_visit).days == 1:
            self.visit_streak += 1
        else:
            self.visit_streak = 1
        self.last_visit = today
        self.save(update_fields=['last_visit', 'visit_streak'])

    @property
    def is_online(self):
        from django.core.cache import cache
        # 1. Сначала проверяем онлайн на нашем сайте (был ли активен последние 5 минут)
        is_active_here = bool(cache.get(f'user_online_{self.pk}'))
        if is_active_here:
            return True

        # 2. Если на сайте не активен, но привязан Steam, проверяем статус в Steam
        detail = self.steam_status_detail
        if detail:
            return detail.get('is_online', False)

        return False

    @property
    def steam_status_detail(self):
        """Возвращает детальную информацию о статусе в Steam."""
        if not self.steam_id:
            return None
            
        from django.core.cache import cache
        cache_key = f'steam_detail_{self.steam_id}'
        detail = cache.get(cache_key)
        
        if detail is None:
            from .steam_auth import get_steam_user_info
            info = get_steam_user_info(self.steam_id)
            if not info:
                return None
            
            # state: 0 - Offline, 1 - Online, 2 - Busy, 3 - Away, 4 - Snooze, 5 - looking to trade, 6 - looking to play
            state = info.get('personastate', 0)
            game_name = info.get('gameextrainfo') # Название игры, если человек в ней
            
            state_map = {
                0: 'не в сети',
                1: 'в сети',
                2: 'занят',
                3: 'нет на месте',
                4: 'спит',
                5: 'хочет обменяться',
                6: 'хочет поиграть'
            }
            
            detail = {
                'is_online': state > 0,
                'state_text': state_map.get(state, 'не в сети'),
                'game': game_name,
                'last_updated': timezone.now().isoformat()
            }
            # Кэшируем на 2 минуты
            cache.set(cache_key, detail, 120)
            
        return detail
