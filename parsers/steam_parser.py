"""Steam Store price parser + SteamDB online graph + Steam reviews."""
import re
import logging
import requests
from .base import BaseParser
from .currency import to_rub

logger = logging.getLogger('parsers')

STEAM_API_DETAILS = 'https://store.steampowered.com/api/appdetails'
STEAM_REVIEW_URL = 'https://store.steampowered.com/appreviews/{appid}'

RUS_MONTHS = {
    'янв': 'Jan', 'фев': 'Feb', 'мар': 'Mar', 'апр': 'Apr', 'май': 'May', 'июн': 'Jun',
    'июл': 'Jul', 'авг': 'Aug', 'сен': 'Sep', 'окт': 'Oct', 'ноя': 'Nov', 'дек': 'Dec',
    'января': 'Jan', 'февраля': 'Feb', 'марта': 'Mar', 'апреля': 'Apr', 'мая': 'May',
    'июня': 'Jun', 'июля': 'Jul', 'августа': 'Aug', 'сентября': 'Sep', 'октября': 'Oct',
    'ноября': 'Nov', 'декабря': 'Dec',
}


def normalize_steam_release_date(raw_date: str) -> str:
    if not raw_date:
        return ''
    release = raw_date.strip()
    release = release.replace(',', '')
    release = release.replace('.', '')
    release = re.sub(r'\bг\b', '', release, flags=re.IGNORECASE)
    release = release.strip()
    for rus, eng in RUS_MONTHS.items():
        release = re.sub(rf'\b{re.escape(rus)}\b', eng, release, flags=re.IGNORECASE)
    release = release.title()
    return release.strip()


class SteamParser(BaseParser):
    marketplace = 'steam'

    def fetch_price(self, game):
        if not game.steam_appid:
            return None

        # Try RU first, then KZ, then US as fallback regions
        for cc in ('ru', 'kz', 'us'):
            try:
                resp = self.session.get(
                    STEAM_API_DETAILS,
                    params={'appids': game.steam_appid, 'cc': cc, 'l': 'russian'},
                    timeout=15
                )
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                logger.error(f'[steam] appdetails error for {game.steam_appid}: {e}')
                if '403 Client Error' in str(e) or '429 Client Error' in str(e):
                    raise Exception(f"Steam API Rate Limited: {e}")
                continue

            appdata = data.get(str(game.steam_appid), {})
            if not appdata.get('success'):
                continue

            app = appdata.get('data', {})
            if not isinstance(app, dict):
                continue

            # Skip free-to-play
            if app.get('is_free'):
                return None

            price_overview = app.get('price_overview')
            if not price_overview:
                continue

            from apps.catalog.regional_pricing import _rate_to_rub
            currency = price_overview.get('currency', 'RUB')
            raw_final = price_overview.get('final', 0) / 100
            raw_initial = price_overview.get('initial', price_overview.get('final', 0)) / 100
            discount = price_overview.get('discount_percent', 0)

            if cc == 'ru':
                price_rub = raw_final
                original = raw_initial
            else:
                rate = _rate_to_rub(currency)
                price_rub = round(raw_final * rate, 2)
                original = round(raw_initial * rate, 2)

            url = f'https://store.steampowered.com/app/{game.steam_appid}/'
            return {
                'price_rub': price_rub,
                'original_price': original,
                'discount': discount,
                'url': url,
            }

        return None

    def fetch_game_details(self, appid: int) -> dict:
        """Fetch full game data from Steam API for catalog population."""
        try:
            resp = self.session.get(
                STEAM_API_DETAILS,
                params={'appids': appid, 'cc': 'ru', 'l': 'russian'},
                timeout=15
            )
            resp.raise_for_status()
            data = resp.json().get(str(appid), {})
            if not data.get('success'):
                return {}
            return data.get('data', {})
        except Exception as e:
            logger.error(f'[steam] details error {appid}: {e}')
            return {}

    def fetch_reviews(self, appid: int, count: int = 20) -> list:
        """Fetch reviews from Steam store API."""
        try:
            resp = self.session.get(
                f'https://store.steampowered.com/appreviews/{appid}',
                params={
                    'json': 1,
                    'num_per_page': count,
                    'language': 'russian',
                    'filter': 'recent',
                },
                timeout=15
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get('reviews', [])
        except Exception as e:
            logger.error(f'[steam] reviews error {appid}: {e}')
            return []

    def fetch_review_summary(self, appid: int) -> dict:
        """Return {'rating': float 0-1, 'total': int} from Steam review summary."""
        try:
            resp = self.session.get(
                f'https://store.steampowered.com/appreviews/{appid}',
                params={'json': 1, 'num_per_page': 0, 'language': 'all'},
                timeout=10,
            )
            resp.raise_for_status()
            summary = resp.json().get('query_summary', {})
            total = summary.get('total_reviews', 0)
            positive = summary.get('total_positive', 0)
            if total > 0:
                return {'rating': positive / total, 'total': total}
        except Exception as e:
            logger.error(f'[steam] review summary error {appid}: {e}')
        return {}

    def fetch_online_count(self, appid: int) -> int | None:
        """Scrape SteamDB for current online count."""
        try:
            soup = self.soup(f'https://steamdb.info/app/{appid}/graphs/')
            if not soup:
                return None
            # SteamDB renders JS, so try simpler endpoint
            resp = self.session.get(
                f'https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/',
                params={'appid': appid},
                timeout=10
            )
            resp.raise_for_status()
            return resp.json().get('response', {}).get('player_count')
        except Exception as e:
            logger.error(f'[steam] online count error {appid}: {e}')
            return None


def resolve_steam_names(steamids: list) -> dict:
    """Return {steamid: personaname} for a list of Steam IDs using GetPlayerSummaries."""
    from django.conf import settings
    api_key = getattr(settings, 'STEAM_API_KEY', '')
    if not api_key or not steamids:
        return {}
    result = {}
    for i in range(0, len(steamids), 100):
        batch = steamids[i:i + 100]
        try:
            r = requests.get(
                'https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/',
                params={'key': api_key, 'steamids': ','.join(batch)},
                timeout=10,
            )
            r.raise_for_status()
            for p in r.json().get('response', {}).get('players', []):
                result[p['steamid']] = p['personaname']
        except Exception as exc:
            logger.error(f'[steam] resolve_steam_names error: {exc}')
    return result


def fetch_steamspy_page(page: int = 0) -> dict:
    """Fetch one page (~1000 entries) from SteamSpy sorted by owners."""
    try:
        r = requests.get(
            'https://steamspy.com/api.php',
            params={'request': 'all', 'page': page},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    except Exception as exc:
        logger.error(f'[steamspy] page {page} error: {exc}')
        return {}


def fetch_steamspy_appids(min_owners: int = 50_000, max_pages: int = 10) -> list:
    """Return Steam appids from SteamSpy filtered by minimum estimated owner count."""
    result = []
    for page in range(max_pages):
        games = fetch_steamspy_page(page)
        if not games:
            break
        for appid_str, info in games.items():
            try:
                owners_str = info.get('owners', '0 .. 0')
                min_est = int(owners_str.split(' .. ')[0].replace(',', '').strip())
                if min_est >= min_owners:
                    result.append(int(appid_str))
            except (ValueError, AttributeError):
                continue
        if len(games) < 900:
            break
    logger.info(f'[steamspy] collected {len(result)} appids (min_owners={min_owners}, pages={page + 1})')
    return result


def fetch_steam_charts(category: str = 'top_sellers', limit: int = 60) -> list:
    """Return list of Steam appids from a featured category: top_sellers, new_releases, specials."""
    try:
        r = requests.get(
            'https://store.steampowered.com/api/featuredcategories/',
            params={'cc': 'ru', 'l': 'russian'},
            timeout=15,
        )
        r.raise_for_status()
        items = r.json().get(category, {}).get('items', [])
        return [item['id'] for item in items[:limit] if 'id' in item]
    except Exception as exc:
        logger.error(f'[steam] fetch_steam_charts ({category}) error: {exc}')
        return []


def import_steam_game(appid: int):
    """Create or update Game record from Steam API."""
    from apps.catalog.models import Game, Genre, Screenshot, SteamReview

    parser = SteamParser()
    data = parser.fetch_game_details(appid)
    if not data:
        return None

    # Skip free-to-play games
    if data.get('is_free', False):
        return None

    name = data.get('name', f'App {appid}')
    description = data.get('detailed_description', '')
    short_desc = data.get('short_description', '')
    header = data.get('header_image', '')
    genres_raw = [g['description'] for g in data.get('genres', [])]
    release_raw = data.get('release_date', {}).get('date', '')
    developer = ', '.join(data.get('developers', []))
    publisher = ', '.join(data.get('publishers', []))
    metacritic = data.get('metacritic', {}).get('score')

    # Trailer
    movies = data.get('movies', [])
    trailer_id = None
    if movies:
        highlight = movies[0].get('highlight')
        youtube_re = re.search(r'youtube\.com.*v=([^&]+)', str(movies[0]))
        if youtube_re:
            trailer_id = youtube_re.group(1)

    # Release date
    from datetime import datetime
    release_date = None
    normalized_raw = normalize_steam_release_date(release_raw)
    for fmt in ('%d %b %Y', '%d %B %Y', '%b %Y', '%B %Y', '%Y'):
        try:
            release_date = datetime.strptime(normalized_raw, fmt).date()
            break
        except ValueError:
            continue

    review_summary = parser.fetch_review_summary(appid)
    steam_rating = review_summary.get('rating')
    steam_review_count = review_summary.get('total')

    game, _ = Game.objects.update_or_create(
        steam_appid=appid,
        defaults={
            'name': name,
            'description': description,
            'short_description': short_desc,
            'header_image': header,
            'developer': developer,
            'publisher': publisher,
            'release_date': release_date,
            'metacritic_score': metacritic,
            'trailer_youtube_id': trailer_id,
            'steam_rating': steam_rating,
            'steam_review_count': steam_review_count,
        }
    )

    # Genres
    for g_name in genres_raw:
        genre, _ = Genre.objects.get_or_create(name=g_name)
        game.genres.add(genre)

    # Screenshots
    Screenshot.objects.filter(game=game).delete()
    for i, ss in enumerate(data.get('screenshots', [])[:10]):
        Screenshot.objects.create(
            game=game,
            url=ss.get('path_full', ''),
            thumbnail_url=ss.get('path_thumbnail', ''),
            order=i
        )

    # Reviews
    reviews_raw = parser.fetch_reviews(appid)
    steam_ids = [rv.get('author', {}).get('steamid', '') for rv in reviews_raw]
    steam_ids = [sid for sid in steam_ids if sid]
    name_map = resolve_steam_names(steam_ids)
    for rv in reviews_raw:
        rid = rv.get('recommendationid', '')
        author_data = rv.get('author', {})
        sid = author_data.get('steamid', '')
        author_name = name_map.get(sid) or sid or 'Unknown'
        playtime = author_data.get('playtime_forever', 0) // 60
        try:
            SteamReview.objects.get_or_create(
                steam_review_id=rid,
                defaults={
                    'game': game,
                    'author': author_name[:200],
                    'content': rv.get('review', '')[:2000],
                    'is_positive': rv.get('voted_up', True),
                    'playtime_hours': playtime,
                }
            )
        except Exception:
            pass

    # Price
    parser.update_game_price(game)

    return game
