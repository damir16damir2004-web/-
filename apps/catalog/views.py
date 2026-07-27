from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db.models import Q, Min, Count, Case, When, IntegerField

from .models import Game, Genre, Price, UserLibrary, Wishlist, GameView, SteamReview, Screenshot
from .regional_pricing import get_steam_regional_price, get_all_regional_prices, get_user_country, get_user_country_fast, STEAM_REGIONS
from apps.social.models import ActivityFeed
from apps.achievements.service import check_achievements, grant_achievement


def catalog_view(request):
    games = Game.objects.prefetch_related('genres', 'price_set').filter(
        is_free=False, price__isnull=False
    )

    genre_slugs = request.GET.getlist('genre')
    genre_slugs = [g for g in genre_slugs if g]
    product_type = request.GET.get('type')
    platform = request.GET.get('platform')
    price_min = request.GET.get('price_min')
    price_max = request.GET.get('price_max')
    hide_owned = request.GET.get('hide_owned') == '1'
    search = request.GET.get('q', '').strip()

    if search:
        games = games.filter(name__icontains=search)
    if genre_slugs:
        for slug in genre_slugs:
            games = games.filter(genres__slug=slug)
    if product_type:
        games = games.filter(product_type=product_type)
    if platform:
        games = games.filter(platform=platform)
    if price_min:
        try:
            games = games.filter(price__price_rub__gte=float(price_min))
        except ValueError:
            pass
    if price_max:
        try:
            games = games.filter(price__price_rub__lte=float(price_max))
        except ValueError:
            pass
    if request.user.is_authenticated:
        owned_ids = UserLibrary.objects.filter(user=request.user).values_list('game_id', flat=True)
        games = games.exclude(id__in=owned_ids)

    games = games.annotate(num_marketplaces=Count('price__marketplace', distinct=True)).filter(num_marketplaces__gte=4).distinct().order_by('-num_marketplaces', '-steam_review_count', '-created_at')

    owned_ids = set()
    wished_ids = set()
    if request.user.is_authenticated:
        owned_ids = set(UserLibrary.objects.filter(user=request.user).values_list('game_id', flat=True))
        wished_ids = set(Wishlist.objects.filter(user=request.user).values_list('game_id', flat=True))

    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(games, 24)
    page = request.GET.get('page', 1)
    page_obj = paginator.get_page(page)

    genres = Genre.objects.all()

    return render(request, 'catalog/index.html', {
        'page_obj': page_obj,
        'genres': genres,
        'owned_ids': owned_ids,
        'wished_ids': wished_ids,
        'filters': {
            'genre': genre_slugs,
            'type': product_type,
            'platform': platform,
            'price_min': price_min,
            'price_max': price_max,
            'hide_owned': hide_owned,
            'q': search,
        },
    })


@login_required
def recommendations_view(request):
    user_games = UserLibrary.objects.filter(user=request.user).values_list('game_id', flat=True)
    wishlist_games = Wishlist.objects.filter(user=request.user).values_list('game_id', flat=True)
    viewed_games = GameView.objects.filter(user=request.user).values_list('game_id', flat=True)
    
    # Get all genres from these games
    relevant_game_ids = set(user_games) | set(wishlist_games) | set(viewed_games)
    
    if not relevant_game_ids:
        # If no history, just show popular games
        games = Game.objects.prefetch_related('genres', 'price_set').filter(
            is_free=False, price__isnull=False
        ).annotate(num_marketplaces=Count('price__marketplace', distinct=True)).filter(num_marketplaces__gte=4).order_by('-steam_review_count')
    else:
        # Get top 3 most common genres in user's history
        genres = Genre.objects.filter(game__id__in=relevant_game_ids).annotate(count=Count('id')).order_by('-count')[:3]
        
        games = Game.objects.prefetch_related('genres', 'price_set').filter(
            is_free=False, price__isnull=False, genres__in=genres
        ).exclude(id__in=user_games).distinct().annotate(
            num_marketplaces=Count('price__marketplace', distinct=True)
        ).filter(num_marketplaces__gte=4).order_by('-steam_review_count', '-created_at')

    # Apply filters
    genre_slugs = request.GET.getlist('genre')
    genre_slugs = [g for g in genre_slugs if g]
    product_type = request.GET.get('type')
    platform = request.GET.get('platform')
    price_min = request.GET.get('price_min')
    price_max = request.GET.get('price_max')
    search = request.GET.get('q', '').strip()

    if search:
        games = games.filter(name__icontains=search)
    if genre_slugs:
        for slug in genre_slugs:
            games = games.filter(genres__slug=slug)
    if product_type:
        games = games.filter(product_type=product_type)
    if platform:
        games = games.filter(platform=platform)
    if price_min:
        try:
            games = games.filter(price__price_rub__gte=float(price_min))
        except ValueError:
            pass
    if price_max:
        try:
            games = games.filter(price__price_rub__lte=float(price_max))
        except ValueError:
            pass

    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(games, 24)
    page = request.GET.get('page', 1)
    page_obj = paginator.get_page(page)

    genres_all = Genre.objects.all()
    
    owned_ids = set(user_games)
    wished_ids = set(wishlist_games)

    return render(request, 'catalog/index.html', {
        'page_obj': page_obj,
        'genres': genres_all,
        'owned_ids': owned_ids,
        'wished_ids': wished_ids,
        'filters': {
            'genre': genre_slugs,
            'type': product_type,
            'platform': platform,
            'price_min': price_min,
            'price_max': price_max,
            'hide_owned': True, # Hardcoded because we already excluded them if relevant_game_ids existed, but let's be safe.
            'q': search,
        },
        'is_recommendations': True,
    })


def product_view(request, slug):
    game = get_object_or_404(Game, slug=slug)

    # Single query for prices — evaluated once, reused everywhere
    prices = list(Price.objects.filter(
        game=game,
        marketplace__in=['steam', 'epic', 'gog', 'ea', 'plati', 'g2a', 'funpay', 'other']
    ).order_by('price_rub'))

    screenshots = Screenshot.objects.filter(game=game)
    reviews = list(SteamReview.objects.filter(game=game)[:20])
    mid = len(reviews) // 2
    reviews_rows = [reviews[:mid], reviews[mid:]]

    # Track view + achievements using already-fetched prices
    if request.user.is_authenticated:
        GameView.objects.create(user=request.user, game=game)
        check_achievements(request.user)
        if prices:
            min_p = prices[0].price_rub
            avg = sum(p.price_rub for p in prices) / len(prices)
            if min_p <= avg / 2:
                grant_achievement(request.user, 'bargain_hunter')
        if len(prices) >= 5:
            grant_achievement(request.user, 'researcher')
    else:
        GameView.objects.create(session_key=getattr(request.session, 'session_key', None), game=game)

    is_owned = is_wished = False
    if request.user.is_authenticated:
        is_owned = UserLibrary.objects.filter(user=request.user, game=game).exists()
        is_wished = Wishlist.objects.filter(user=request.user, game=game).exists()

    if game.release_date is None and game.steam_appid:
        try:
            from parsers.steam_parser import SteamParser, normalize_steam_release_date
            from datetime import datetime
            details = SteamParser().fetch_game_details(game.steam_appid)
            release_raw = details.get('release_date', {}).get('date', '')
            normalized = normalize_steam_release_date(release_raw)
            for fmt in ('%d %b %Y', '%d %B %Y', '%b %Y', '%B %Y', '%Y'):
                try:
                    game.release_date = datetime.strptime(normalized, fmt).date()
                    game.save(update_fields=['release_date'])
                    break
                except ValueError:
                    continue
        except Exception:
            pass

    from apps.catalog.models import Game as G
    recommendations = G.objects.filter(
        genres__in=game.genres.all()
    ).exclude(pk=game.pk).distinct()[:6]

    prices_by_mp = {p.marketplace: p for p in prices}
    steam_price = prices_by_mp.get('steam')
    
    # We only show marketplaces where price exists
    _MP_META = [
        ('epic', '<img src="/static/img/iqonsP/icons8-epic-games-32.png" width="16" height="16" alt="Epic Games" style="filter: brightness(0) invert(1);">', 'Epic Games'),
        ('gog', '<img src="/static/img/iqonsP/icons8-gog.com-32.png" width="16" height="16" alt="GOG" style="filter: brightness(0) invert(1);">', 'GOG'),
        ('ea',  '⚡', 'EA App'),
    ]
    other_store_prices = [
        {'key': mp, 'icon': icon, 'name': name, 'price': prices_by_mp.get(mp)}
        for mp, icon, name in _MP_META
        if prices_by_mp.get(mp) is not None
    ]

    _RESELLER_META = [
        ('plati', '🛒', 'Plati.ru'),
        ('funpay', '💸', 'FunPay'),
        ('g2a', '🔑', 'G2A'),
        ('other', '🛍', 'Другое'),
    ]
    reseller_prices = [
        {'key': mp, 'icon': icon, 'name': name, 'price': prices_by_mp.get(mp)}
        for mp, icon, name in _RESELLER_META
        if prices_by_mp.get(mp) is not None
    ]

    cheapest_marketplace = prices[0].marketplace if prices else None

    return render(request, 'catalog/product.html', {
        'game': game,
        'steam_price': steam_price,
        'other_store_prices': other_store_prices,
        'reseller_prices': reseller_prices,
        'cheapest_marketplace': cheapest_marketplace,
        'screenshots': screenshots,
        'reviews': reviews,
        'reviews_rows': reviews_rows,
        'is_owned': is_owned,
        'is_wished': is_wished,
        'recommendations': recommendations,
    })


@login_required
@require_POST
def toggle_wishlist(request, game_id):
    game = get_object_or_404(Game, id=game_id)
    entry = Wishlist.objects.filter(user=request.user, game=game).first()
    if entry:
        entry.delete()
        action = 'removed'
    else:
        Wishlist.objects.create(user=request.user, game=game, source='manual')
        ActivityFeed.log(request.user, 'wishlist_add', game.name, f'/catalog/{game.slug}/')
        check_achievements(request.user)
        action = 'added'
    return JsonResponse({'action': action})


@login_required
@require_POST
def toggle_owned(request, game_id):
    import json
    game = get_object_or_404(Game, id=game_id)
    
    platform = 'steam'
    try:
        data = json.loads(request.body)
        if 'platform' in data:
            platform = data['platform']
    except (json.JSONDecodeError, ValueError):
        pass

    entry = UserLibrary.objects.filter(user=request.user, game=game, platform=platform).first()
    if entry:
        entry.delete()
        action = 'removed'
    else:
        UserLibrary.objects.create(user=request.user, game=game, platform=platform, added_via='manual')
        ActivityFeed.log(request.user, 'mark_owned', f'{game.name} ({platform})', f'/catalog/{game.slug}/')
        check_achievements(request.user)
        action = 'added'
    return JsonResponse({'action': action, 'platform': platform})


def set_region(request):
    cc = request.GET.get('cc', 'RU').upper()[:5]
    request.session['region_cc'] = cc
    return redirect(request.META.get('HTTP_REFERER', '/'))


def regional_price_api(request, game_id):
    cc = request.GET.get('cc', 'RU').upper()[:5]
    game = get_object_or_404(Game, id=game_id)
    if not game.steam_appid:
        return JsonResponse({'error': 'no_steam'}, status=400)
    data = get_steam_regional_price(game.steam_appid, cc)
    if not data:
        return JsonResponse({'error': 'unavailable'}, status=404)
    return JsonResponse(data)


def price_history_api(request, game_id):
    """Return price history for a game, grouped by marketplace."""
    game = get_object_or_404(Game, id=game_id)
    marketplace = request.GET.get('marketplace', 'steam')
    from .models import PriceHistory
    entries = list(
        PriceHistory.objects.filter(game=game, marketplace=marketplace)
        .order_by('recorded_at')
        .values('price_rub', 'original_price', 'discount_percent', 'recorded_at')[:90]
    )
    for e in entries:
        e['price_rub'] = float(e['price_rub'])
        e['original_price'] = float(e['original_price']) if e['original_price'] else None
        e['recorded_at'] = e['recorded_at'].strftime('%d.%m.%Y')
    return JsonResponse({'marketplace': marketplace, 'history': entries})


def cheapest_regions_api(request, game_id):
    """Return prices for all regions sorted cheapest first. Supports ?marketplace=steam|gog|epic."""
    import re as _re
    marketplace = request.GET.get('marketplace', 'steam')
    game = get_object_or_404(Game, id=game_id)

    print(f'[cheapest_regions] {marketplace} for {game.name}')
    results = []

    if marketplace == 'steam':
        if not game.steam_appid:
            return JsonResponse({'error': 'no_steam'}, status=400)
        results = get_all_regional_prices(game.steam_appid)

    elif marketplace == 'gog':
        from .models import Price as _Price
        from .regional_pricing import get_all_regional_prices_gog
        price = _Price.objects.filter(game=game, marketplace='gog').first()
        if not price or not price.url:
            return JsonResponse({'error': 'no_gog'}, status=404)
        m = _re.search(r'/game/([^/?#]+)', price.url)
        if not m:
            return JsonResponse({'error': 'no_slug'}, status=400)
        results = get_all_regional_prices_gog(m.group(1), game.name)

    elif marketplace == 'epic':
        from .models import Price as _Price
        from .regional_pricing import get_all_regional_prices_epic
        price = _Price.objects.filter(game=game, marketplace='epic').first()
        if not price or not price.url:
            return JsonResponse({'error': 'no_epic'}, status=404)
        m = _re.search(r'/p/([^/?#]+)', price.url)
        if not m:
            return JsonResponse({'error': 'no_slug'}, status=400)
        results = get_all_regional_prices_epic(m.group(1), game.name)

    else:
        return JsonResponse({'error': 'unsupported marketplace'}, status=400)

    if results:
        results = [r for r in results if r.get('cc', '').upper() != 'UA']
    
    print(f'[cheapest_regions] {marketplace} results: {len(results) if results else 0}')
    return JsonResponse({'results': results})


@staff_member_required
def admin_panel(request):
    from apps.catalog.models import Game
    recent_games = Game.objects.order_by('-created_at')[:20]
    total_games = Game.objects.count()
    return render(request, 'catalog/admin_panel.html', {
        'recent_games': recent_games,
        'total_games': total_games,
    })


@staff_member_required
@require_POST
def admin_import_game(request):
    """Import a single Steam game by appid."""
    import json
    try:
        body = json.loads(request.body)
        appid = int(body.get('appid', 0))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'invalid appid'}, status=400)
    if not appid:
        return JsonResponse({'error': 'appid required'}, status=400)

    try:
        from parsers.steam_parser import import_steam_game
        from parsers.epicgames_parser import EpicGamesParser
        from parsers.gog_parser import GOGParser
        from parsers.keyshop_parser import update_reseller_prices
        game = import_steam_game(appid)
        if not game:
            return JsonResponse({'error': 'Game not found or free-to-play'}, status=404)
        try:
            EpicGamesParser().update_game_price(game)
        except Exception:
            pass
        try:
            GOGParser().update_game_price(game)
        except Exception:
            pass
        try:
            update_reseller_prices(game)
        except Exception:
            pass
        return JsonResponse({'ok': True, 'name': game.name, 'slug': game.slug, 'id': game.pk})
    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=500)


@staff_member_required
@require_POST
def admin_discover_games(request):
    """Trigger Steam chart discovery via Celery task."""
    import json
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        body = {}
    category = body.get('category', 'top_sellers')
    limit = min(int(body.get('limit', 50)), 100)
    if category not in ('top_sellers', 'new_releases', 'specials'):
        return JsonResponse({'error': 'invalid category'}, status=400)

    try:
        from parsers.tasks import discover_and_import_games
        result = discover_and_import_games(category=category, limit=limit)
        return JsonResponse({'ok': True, **result})
    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=500)


@staff_member_required
@require_POST
def admin_steamspy_import(request):
    """Trigger full SteamSpy catalog import."""
    import json
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        body = {}
    min_owners = max(1000, int(body.get('min_owners', 50_000)))
    max_pages = min(50, max(1, int(body.get('max_pages', 5))))

    try:
        from parsers.tasks import import_steamspy_catalog
        result = import_steamspy_catalog(min_owners=min_owners, max_pages=max_pages)
        return JsonResponse({'ok': True, **result})
    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=500)


_SYSREQ_LABEL_RU = {
    'os': 'ОС',
    'os *': 'ОС',
    'processor': 'Процессор',
    'memory': 'Оперативная память',
    'graphics': 'Видеокарта',
    'directx': 'DirectX',
    'network': 'Сеть',
    'storage': 'Место на диске',
    'sound card': 'Звуковая карта',
    'additional notes': 'Дополнительно',
    'vr support': 'Поддержка VR',
    'supported vr headsets': 'VR-гарнитуры',
    'controller support': 'Геймпад',
}


def _translate_label(label: str) -> str:
    return _SYSREQ_LABEL_RU.get(label.lower(), label)


def system_requirements_api(request, game_id):
    """Return PC system requirements. Serves from DB; fetches from Steam and saves on first miss."""
    import requests as _req
    from django.core.cache import cache
    from html.parser import HTMLParser
    from .models import SystemRequirements

    game = get_object_or_404(Game, id=game_id)
    if not game.steam_appid:
        return JsonResponse({'error': 'no_steam'}, status=400)

    # DB first
    try:
        sr = SystemRequirements.objects.get(game=game)
        return JsonResponse({'minimum': sr.minimum, 'recommended': sr.recommended})
    except SystemRequirements.DoesNotExist:
        pass

    # Fetch from Steam
    try:
        r = _req.get(
            'https://store.steampowered.com/api/appdetails/',
            params={'appids': game.steam_appid, 'filters': 'basic,pc_requirements'},
            timeout=10,
        )
        body = r.json()
        root = body.get(str(game.steam_appid), {}) if isinstance(body, dict) else {}
        if not root.get('success'):
            return JsonResponse({'error': 'not_found'}, status=404)
        game_data = root.get('data', {})
        if not isinstance(game_data, dict):
            return JsonResponse({'error': 'no_requirements'}, status=404)
        pc_req = game_data.get('pc_requirements', {})
        if not pc_req or not isinstance(pc_req, dict):
            return JsonResponse({'error': 'no_requirements'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=502)

    class LiParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self._in_li = self._in_strong = False
            self._label = self._value = ''
            self.items = []

        def handle_starttag(self, tag, attrs):
            if tag == 'li':
                self._in_li = True
                self._label = self._value = ''
            elif tag == 'strong' and self._in_li:
                self._in_strong = True

        def handle_endtag(self, tag):
            if tag == 'li':
                label = _translate_label(self._label.strip().rstrip(':').strip())
                value = self._value.strip()
                if label and value:
                    self.items.append({'label': label, 'value': value})
                self._in_li = self._in_strong = False
            elif tag == 'strong':
                self._in_strong = False

        def handle_data(self, data):
            if self._in_li:
                if self._in_strong:
                    self._label += data
                else:
                    self._value += data

    def parse_html(html_str):
        p = LiParser()
        p.feed(html_str or '')
        return p.items

    minimum = parse_html(pc_req.get('minimum', ''))
    recommended = parse_html(pc_req.get('recommended', ''))

    if not minimum and not recommended:
        return JsonResponse({'error': 'no_requirements'}, status=404)

    # Save to DB
    SystemRequirements.objects.update_or_create(
        game=game,
        defaults={'minimum': minimum, 'recommended': recommended},
    )

    return JsonResponse({'minimum': minimum, 'recommended': recommended})


def steamdb_stats_api(request, game_id):
    """
    Server-side proxy that fetches live online count from SteamDB,
    falls back to the official Steam API. Returns cached rating/review_count
    from DB, lazily populating them if absent.
    """
    import requests as _req

    game = get_object_or_404(Game, id=game_id)
    if not game.steam_appid:
        return JsonResponse({'error': 'no_steam'}, status=400)

    appid = game.steam_appid
    result = {
        'online': None,
        'rating': game.steam_rating,
        'review_count': game.steam_review_count,
    }

    # ── Online count: SteamDB → Steam API fallback ──
    _HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': f'https://steamdb.info/app/{appid}/',
        'Accept': 'application/json',
    }
    try:
        r = _req.get(
            'https://steamdb.info/api/GetAppPlayers/',
            params={'appid': appid},
            headers=_HEADERS,
            timeout=6,
        )
        data = r.json()
        # SteamDB returns {"success": true, "data": {"current": 12345, "peak_today": ..., "peak_alltime": ...}}
        current = (data.get('data') or {}).get('current')
        if current is not None:
            result['online'] = current
            result['peak_today'] = (data.get('data') or {}).get('peak_today')
            result['peak_alltime'] = (data.get('data') or {}).get('peak_alltime')
    except Exception:
        pass

    if result['online'] is None:
        # Fallback: Steam's own endpoint
        try:
            r = _req.get(
                'https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/',
                params={'appid': appid},
                timeout=5,
            )
            result['online'] = r.json().get('response', {}).get('player_count')
        except Exception:
            pass

    # ── Rating + review count: lazy DB population ──
    if result['rating'] is None or result['review_count'] is None:
        try:
            from parsers.steam_parser import SteamParser
            summary = SteamParser().fetch_review_summary(appid)
            if summary:
                result['rating'] = summary.get('rating')
                result['review_count'] = summary.get('total')
                game.steam_rating = result['rating']
                game.steam_review_count = result['review_count']
                game.save(update_fields=['steam_rating', 'steam_review_count'])
        except Exception:
            pass

    return JsonResponse(result)
