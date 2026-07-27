from django.db import models


class Achievement(models.Model):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=200)
    icon = models.CharField(max_length=10, default='🏆')
    order = models.IntegerField(default=0)

    class Meta:
        verbose_name = 'Достижение'
        verbose_name_plural = 'Достижения'
        ordering = ['order']

    def __str__(self):
        return f'{self.icon} {self.name}'


class UserAchievement(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='achievements')
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE)
    unlocked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'achievement')
        verbose_name = 'Достижение пользователя'
        ordering = ['-unlocked_at']

    def __str__(self):
        return f'{self.user.username}: {self.achievement.name}'


ACHIEVEMENTS_DATA = [
    {'code': 'first_step',       'name': 'Первый шаг',          'description': 'Зарегистрироваться',                         'icon': '👣', 'order': 1},
    {'code': 'first_friend',     'name': 'Знакомство',          'description': 'Добавить 1 друга',                           'icon': '🤝', 'order': 2},
    {'code': 'social_butterfly', 'name': 'Душа компании',       'description': 'Добавить 5 друзей',                          'icon': '🦋', 'order': 3},
    {'code': 'dreamer',          'name': 'Мечтатель',           'description': 'Добавить 5 игр в вишлист',                   'icon': '💭', 'order': 4},
    {'code': 'collector',        'name': 'Коллекционер',        'description': 'Добавить 20 игр в вишлист',                  'icon': '📚', 'order': 5},
    {'code': 'first_buy',        'name': 'Новичок',             'description': 'Отметить 1 игру купленной',                  'icon': '🛒', 'order': 6},
    {'code': 'librarian',        'name': 'Библиотекарь',        'description': 'Отметить 25 игр купленными',                 'icon': '📖', 'order': 7},
    {'code': 'steam_veteran',    'name': 'Стим-ветеран',        'description': 'Синхронизировать Steam-библиотеку',          'icon': '♨️', 'order': 8},
    {'code': 'bargain_hunter',   'name': 'Охотник за скидками', 'description': 'Найти игру с ценой на 50% ниже средней',     'icon': '🎯', 'order': 9},
    {'code': 'curious',          'name': 'Любопытный',          'description': 'Просмотреть 20 страниц игр',                 'icon': '🔍', 'order': 10},
    {'code': 'nerd',             'name': 'Зануда',              'description': 'Просмотреть 100 страниц игр',                'icon': '🤓', 'order': 11},
    {'code': 'critic',           'name': 'Критик',              'description': 'Оставить 5 отзывов на игры',                 'icon': '✍️', 'order': 12},
    {'code': 'researcher',       'name': 'Исследователь',       'description': 'Сравнить цены в 5+ магазинах',              'icon': '🔬', 'order': 13},
    {'code': 'leader',           'name': 'Лидер',               'description': 'Создать группу',                            'icon': '👑', 'order': 14},
    {'code': 'analyst',          'name': 'Аналитик',            'description': 'Добавить в вишлист игру из рекомендаций',   'icon': '📊', 'order': 15},
    {'code': 'early_bird',       'name': 'Ранний гость',        'description': 'Заходить на сайт 7 дней подряд',            'icon': '🌅', 'order': 16},
    {'code': 'pro',              'name': 'Профи',               'description': 'Получить 10 достижений',                    'icon': '⭐', 'order': 17},
    {'code': 'elite',            'name': 'Элита',               'description': 'Получить 15 достижений',                    'icon': '🌟', 'order': 18},
    {'code': 'master',           'name': 'Мастер',              'description': 'Получить 20 достижений',                    'icon': '💫', 'order': 19},
    {'code': 'legend',           'name': 'Легенда',             'description': 'Собрать все достижения',                    'icon': '🏆', 'order': 20},
]
