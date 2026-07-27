from .models import Achievement, UserAchievement
from apps.social.models import ActivityFeed


def grant_achievement(user, code):
    try:
        achievement = Achievement.objects.get(code=code)
    except Achievement.DoesNotExist:
        return None

    ua, created = UserAchievement.objects.get_or_create(user=user, achievement=achievement)
    if not created:
        return None

    ActivityFeed.log(user, 'achievement', achievement.name)
    _check_meta_achievements(user)
    return ua


def _check_meta_achievements(user):
    count = UserAchievement.objects.filter(user=user).count()
    if count >= 10:
        grant_achievement(user, 'pro')
    if count >= 15:
        grant_achievement(user, 'elite')
    if count >= 20:
        grant_achievement(user, 'master')
    total = Achievement.objects.count()
    if count >= total:
        grant_achievement(user, 'legend')


def check_achievements(user):
    from apps.catalog.models import UserLibrary, Wishlist, GameView
    from apps.social.models import Friendship, Group

    ua_codes = set(UserAchievement.objects.filter(user=user).values_list('achievement__code', flat=True))

    # Первый шаг — при регистрации
    if 'first_step' not in ua_codes:
        grant_achievement(user, 'first_step')

    # Друзья
    friend_count = Friendship.objects.filter(from_user=user, status='accepted').count()
    if friend_count >= 1 and 'first_friend' not in ua_codes:
        grant_achievement(user, 'first_friend')
    if friend_count >= 5 and 'social_butterfly' not in ua_codes:
        grant_achievement(user, 'social_butterfly')

    # Вишлист
    wish_count = Wishlist.objects.filter(user=user).count()
    if wish_count >= 5 and 'dreamer' not in ua_codes:
        grant_achievement(user, 'dreamer')
    if wish_count >= 20 and 'collector' not in ua_codes:
        grant_achievement(user, 'collector')

    # Библиотека
    lib_count = UserLibrary.objects.filter(user=user).count()
    if lib_count >= 1 and 'first_buy' not in ua_codes:
        grant_achievement(user, 'first_buy')
    if lib_count >= 25 and 'librarian' not in ua_codes:
        grant_achievement(user, 'librarian')

    # Steam sync
    if user.steam_synced_at and 'steam_veteran' not in ua_codes:
        grant_achievement(user, 'steam_veteran')

    # Просмотры
    view_count = GameView.objects.filter(user=user).count()
    if view_count >= 20 and 'curious' not in ua_codes:
        grant_achievement(user, 'curious')
    if view_count >= 100 and 'nerd' not in ua_codes:
        grant_achievement(user, 'nerd')

    # Группы
    if Group.objects.filter(creator=user).exists() and 'leader' not in ua_codes:
        grant_achievement(user, 'leader')

    # Streak 7 дней
    if user.visit_streak >= 7 and 'early_bird' not in ua_codes:
        grant_achievement(user, 'early_bird')
