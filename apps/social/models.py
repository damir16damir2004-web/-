from django.db import models


FRIENDSHIP_STATUS = [
    ('pending', 'Ожидает'),
    ('accepted', 'Принята'),
    ('rejected', 'Отклонена'),
]


class Friendship(models.Model):
    from_user = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='friend_requests_sent'
    )
    to_user = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='friend_requests_received'
    )
    status = models.CharField(max_length=20, choices=FRIENDSHIP_STATUS, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('from_user', 'to_user')
        verbose_name = 'Дружба'

    def __str__(self):
        return f'{self.from_user} → {self.to_user} ({self.status})'


class Group(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)
    avatar = models.ImageField(upload_to='groups/', null=True, blank=True)
    creator = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='created_groups'
    )
    members = models.ManyToManyField('accounts.User', related_name='game_groups', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Группа'
        verbose_name_plural = 'Группы'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            import unidecode
            base = slugify(unidecode.unidecode(self.name))
            slug = base
            i = 1
            while Group.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{i}'
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)


class GroupChatMessage(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='messages')
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f'[{self.group.name}] {self.user.username}: {self.content[:50]}'


ACTIVITY_TYPES = [
    ('wishlist_add', 'Добавил в вишлист'),
    ('mark_owned', 'Отметил как купленную'),
    ('friend_add', 'Добавил в друзья'),
    ('achievement', 'Получил достижение'),
    ('group_join', 'Вступил в группу'),
    ('group_create', 'Создал группу'),
    ('review_add', 'Оставил отзыв'),
]


class ActivityFeed(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='activities')
    action = models.CharField(max_length=50, choices=ACTIVITY_TYPES)
    target = models.CharField(max_length=200)
    target_url = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Активность'

    def __str__(self):
        return f'{self.user.username}: {self.action} — {self.target}'

    @classmethod
    def log(cls, user, action, target, target_url=''):
        return cls.objects.create(user=user, action=action, target=target, target_url=target_url)
