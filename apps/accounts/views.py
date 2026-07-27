from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.conf import settings
from django.views.decorators.http import require_POST

from .models import User
from .forms import RegisterForm, LoginForm, ProfileForm
from .steam_auth import build_auth_url, validate_steam_response, get_steam_user_info
from .steam_sync import sync_owned_games, sync_wishlist
from apps.achievements.service import check_achievements, grant_achievement


def register_view(request):
    if request.user.is_authenticated:
        return redirect('catalog:index')

    form = RegisterForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        login(request, user)
        grant_achievement(user, 'first_step')
        messages.success(request, 'Добро пожаловать!')
        return redirect('catalog:index')

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('catalog:index')

    form = LoginForm(request, request.POST or None)
    if form.is_valid():
        user = form.get_user()
        login(request, user)
        user.record_visit()
        check_achievements(user)
        return redirect(request.GET.get('next', 'catalog:index'))

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('/')


def steam_login(request):
    scheme = 'https' if request.is_secure() else 'http'
    host = request.get_host()
    return_to = f'{scheme}://{host}/accounts/steam/callback/'
    realm = f'{scheme}://{host}/'
    return redirect(build_auth_url(return_to, realm))


def steam_callback(request):
    steam_id = validate_steam_response(request.GET)
    if not steam_id:
        messages.error(request, 'Ошибка входа через Steam')
        return redirect('accounts:login')

    info = get_steam_user_info(steam_id)
    persona = info.get('personaname', f'Steam_{steam_id[-4:]}')
    avatar = info.get('avatarfull', '')
    country = info.get('loccountrycode', '')

    user = User.objects.filter(steam_id=steam_id).first()
    if not user:
        username = persona
        base = username
        i = 1
        while User.objects.filter(username=username).exists():
            username = f'{base}_{i}'
            i += 1
        user = User.objects.create_user(
            username=username,
            steam_id=steam_id,
            avatar=avatar,
            steam_country=country or None,
            password=None,
        )
        grant_achievement(user, 'first_step')
    else:
        # Обновляем никнейм, если он был стандартным или изменился
        if user.username.startswith('Steam_') and not persona.startswith('Steam_'):
            user.username = persona
            # Проверка уникальности
            base = persona
            i = 1
            while User.objects.filter(username=user.username).exclude(pk=user.pk).exists():
                user.username = f'{base}_{i}'
                i += 1
        
        user.avatar = avatar
        if country:
            user.steam_country = country
        user.save(update_fields=['username', 'avatar', 'steam_country'])

    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    user.record_visit()
    check_achievements(user)
    
    if not user.email:
        messages.info(request, 'Пожалуйста, укажите ваш email, чтобы получать уведомления о скидках на игры из вашего списка желаемого!')
        return redirect('accounts:profile', pk=user.pk)
        
    return redirect('catalog:index')


@login_required
def steam_sync_view(request):
    user = request.user
    if not user.steam_id:
        messages.error(request, 'Аккаунт Steam не привязан')
        return redirect('accounts:profile', pk=user.pk)

    owned = sync_owned_games(user)
    wished = sync_wishlist(user)
    grant_achievement(user, 'steam_veteran')
    messages.success(request, f'Синхронизировано: {owned} игр в библиотеке, {wished} в вишлисте')
    return redirect('accounts:profile', pk=user.pk)


@login_required
def profile_view(request, pk):
    profile_user = get_object_or_404(User, pk=pk)
    is_own = profile_user == request.user

    from apps.social.models import Friendship
    from apps.catalog.models import UserLibrary, Wishlist
    from apps.achievements.models import UserAchievement

    friendship = None
    if not is_own:
        friendship = Friendship.objects.filter(
            from_user=request.user, to_user=profile_user
        ).first() or Friendship.objects.filter(
            from_user=profile_user, to_user=request.user
        ).first()

    library_qs = UserLibrary.objects.filter(user=profile_user).select_related('game').order_by('-added_at')
    wishlist_qs = Wishlist.objects.filter(user=profile_user).select_related('game').order_by('-added_at')
    
    library_count = library_qs.count()
    wishlist_count = wishlist_qs.count()
    
    library = library_qs[:10]
    wishlist = wishlist_qs[:10]
    achievements = UserAchievement.objects.filter(user=profile_user).select_related('achievement')

    form = None
    if is_own and request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile_user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль обновлён')
            return redirect('accounts:profile', pk=pk)
    elif is_own:
        form = ProfileForm(instance=profile_user)

    return render(request, 'accounts/profile.html', {
        'profile_user': profile_user,
        'is_own': is_own,
        'friendship': friendship,
        'library': library,
        'wishlist': wishlist,
        'library_count': library_count,
        'wishlist_count': wishlist_count,
        'achievements': achievements,
        'form': form,
    })


@login_required
def user_games_view(request, pk):
    profile_user = get_object_or_404(User, pk=pk)
    is_own = profile_user == request.user
    from apps.catalog.models import UserLibrary
    
    library_qs = UserLibrary.objects.filter(user=profile_user).select_related('game').order_by('-added_at')
    
    steam_games = []
    gog_games = []
    epic_games = []
    
    for item in library_qs:
        if item.platform == 'steam':
            steam_games.append(item)
        elif item.platform == 'gog':
            gog_games.append(item)
        elif item.platform == 'epic':
            epic_games.append(item)
        else:
            # Fallback for old items or default 'other' without specific store
            # Let's try to infer if 'other' but actually steam/gog/epic from price_set if needed,
            # or just put them in steam if they have steam_appid.
            # But the default in migration was 'steam', so they are all in steam_games now.
            if item.game.steam_appid:
                steam_games.append(item)
            
    return render(request, 'accounts/user_games.html', {
        'profile_user': profile_user,
        'is_own': is_own,
        'steam_games': steam_games,
        'gog_games': gog_games,
        'epic_games': epic_games,
    })

@login_required
@require_POST
def remove_library_games(request):
    import json
    try:
        data = json.loads(request.body)
        item_ids = data.get('item_ids', [])
        if item_ids:
            from apps.catalog.models import UserLibrary
            UserLibrary.objects.filter(user=request.user, id__in=item_ids).delete()
        return JsonResponse({'status': 'ok'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@login_required
def my_wishlist_view(request):
    from apps.catalog.models import Wishlist
    wishlist = Wishlist.objects.filter(user=request.user).select_related('game')
    return render(request, 'accounts/wishlist.html', {'wishlist': wishlist})
