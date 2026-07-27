"""
Steam OpenID authentication.
Реализует OpenID 2.0 discovery + verification без сторонних библиотек.
"""
import re
import requests
import logging
from urllib.parse import urlencode, urlparse, parse_qs
from django.conf import settings

logger = logging.getLogger('accounts')

STEAM_OPENID_URL = 'https://steamcommunity.com/openid/login'
STEAM_API_URL = 'https://api.steampowered.com'


def build_auth_url(return_to: str, realm: str) -> str:
    params = {
        'openid.ns': 'http://specs.openid.net/auth/2.0',
        'openid.mode': 'checkid_setup',
        'openid.return_to': return_to,
        'openid.realm': realm,
        'openid.identity': 'http://specs.openid.net/auth/2.0/identifier_select',
        'openid.claimed_id': 'http://specs.openid.net/auth/2.0/identifier_select',
    }
    return f'{STEAM_OPENID_URL}?{urlencode(params)}'


def validate_steam_response(params) -> str | None:
    """Validate OpenID response, return steam_id or None.

    params may be a Django QueryDict or a plain dict.
    QueryDict.get() returns a string; plain dict values may be lists.
    """
    def _get(key):
        val = params.get(key, '')
        return val[0] if isinstance(val, list) else val

    # Build flat dict for Steam's check_authentication endpoint
    validation_params = {k: _get(k) for k in params}
    validation_params['openid.mode'] = 'check_authentication'

    try:
        resp = requests.post(STEAM_OPENID_URL, data=validation_params, timeout=10)
        if 'is_valid:true' not in resp.text:
            return None
    except requests.RequestException:
        return None

    claimed_id = _get('openid.claimed_id')
    match = re.search(r'https://steamcommunity\.com/openid/id/(\d+)', claimed_id)
    return match.group(1) if match else None


def get_steam_user_info(steam_id: str) -> dict:
    """Fetch user profile from Steam API."""
    if not settings.STEAM_API_KEY or 'your-steam-api-key' in settings.STEAM_API_KEY:
        logger.warning(f"Steam API Key is missing or placeholder. Cannot fetch info for {steam_id}")
        return {}
    try:
        url = f'{STEAM_API_URL}/ISteamUser/GetPlayerSummaries/v2/'
        resp = requests.get(url, params={'key': settings.STEAM_API_KEY, 'steamids': steam_id}, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0'
        })
        resp.raise_for_status()
        players = resp.json().get('response', {}).get('players', [])
        if not players:
            logger.warning(f"No player data found for steam_id {steam_id}")
        return players[0] if players else {}
    except Exception as e:
        logger.error(f"Error fetching steam info for {steam_id}: {e}")
        return {}
