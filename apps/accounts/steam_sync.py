"""
Synchronize Steam library and wishlist for a user.
"""
import requests
import logging
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('parsers')

STEAM_API = 'https://api.steampowered.com'
STORE_API = 'https://store.steampowered.com'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}


def sync_owned_games(user):
    if not user.steam_id:
        return 0
    
    if not settings.STEAM_API_KEY or 'your-steam-api-key' in settings.STEAM_API_KEY:
        logger.warning(f"Steam API Key is missing or placeholder for user {user.username}")
        return 0

    try:
        url = f'{STEAM_API}/IPlayerService/GetOwnedGames/v1/'
        params = {
            'key': settings.STEAM_API_KEY,
            'steamid': user.steam_id,
            'include_appinfo': 1,
            'include_played_free_games': 1,
        }
        resp = requests.get(url, params=params, timeout=30, headers=HEADERS)
        resp.raise_for_status()
        data = resp.json()
        
        response_data = data.get('response', {})
        games = response_data.get('games', [])
        
        if not games:
             if not response_data:
                 logger.warning(f"Steam returned empty response for {user.username} ({user.steam_id}). This usually means the profile or game library is PRIVATE.")
             else:
                 logger.info(f"User {user.username} has 0 games in Steam library (or all are hidden).")
             return 0
             
    except Exception as e:
        logger.error(f'sync_owned_games error for {user}: {e}')
        return 0

    from apps.catalog.models import Game, UserLibrary, Wishlist
    count = 0
    steam_appids = set()
    for g in games:
        appid = g.get('appid')
        steam_appids.add(appid)
        name = g.get('name', f'App {appid}')
        playtime = g.get('playtime_forever', 0)

        game, _ = Game.objects.get_or_create(
            steam_appid=appid,
            defaults={'name': name}
        )
        lib, created = UserLibrary.objects.get_or_create(
            user=user, game=game,
            defaults={'added_via': 'steam_api', 'playtime_minutes': playtime}
        )
        if not created:
            lib.playtime_minutes = playtime
            lib.save(update_fields=['playtime_minutes'])
        
        # If the game is in the library, it shouldn't be in the wishlist
        Wishlist.objects.filter(user=user, game=game).delete()
        
        count += 1

    # Remove games from library that are no longer owned on Steam
    removed_count = UserLibrary.objects.filter(
        user=user,
        added_via='steam_api'
    ).exclude(
        game__steam_appid__in=steam_appids
    ).delete()[0]
    
    if removed_count > 0:
        logger.info(f"Removed {removed_count} games from {user.username}'s library that are no longer on Steam")

    user.steam_synced_at = timezone.now()
    user.save(update_fields=['steam_synced_at'])
    return count


def sync_wishlist(user):
    if not user.steam_id:
        return 0
    
    if not settings.STEAM_API_KEY or 'your-steam-api-key' in settings.STEAM_API_KEY:
        logger.warning(f"Steam API Key is missing or placeholder for user {user.username}")
        return 0

    try:
        # Use the Web API service which is much more reliable
        url = 'https://api.steampowered.com/IWishlistService/GetWishlist/v1/'
        resp = requests.get(url, params={
            'key': settings.STEAM_API_KEY,
            'steamid': user.steam_id,
        }, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        items = data.get('response', {}).get('items', [])
        if not items:
            logger.info(f"sync_wishlist for {user}: No items returned from Web API.")
            return 0
    except Exception as e:
        logger.error(f'sync_wishlist error for {user} using Web API: {e}')
        # Fallback to Store API might still fail, so we just return 0
        return 0

    from apps.catalog.models import Game, Wishlist
    from parsers.steam_parser import import_steam_game
    
    steam_appids = set()
    for item in items:
        appid = item.get('appid')
        if appid:
            steam_appids.add(appid)

    # 1. Remove items from DB wishlist that are NOT in the current Steam wishlist
    # (only for items marked as source='steam')
    removed_count = Wishlist.objects.filter(
        user=user, 
        source='steam'
    ).exclude(
        game__steam_appid__in=steam_appids
    ).delete()[0]
    
    if removed_count > 0:
        logger.info(f"Removed {removed_count} items from {user.username}'s wishlist that are no longer on Steam")

    # 2. Add new items
    added_count = 0
    for appid in steam_appids:
        game = Game.objects.filter(steam_appid=appid).first()
        if not game:
            # Game not in catalog, try to import it
            try:
                game = import_steam_game(appid)
            except Exception as e:
                logger.error(f"Error importing game {appid} during wishlist sync: {e}")
                continue
        
        if not game:
            continue

        # Add to user's wishlist
        _, created = Wishlist.objects.get_or_create(
            user=user, game=game,
            defaults={'source': 'steam'}
        )
        if created:
            added_count += 1

    logger.info(f"Synced wishlist for {user.username}: {added_count} added, {removed_count} removed")
    return len(steam_appids)
