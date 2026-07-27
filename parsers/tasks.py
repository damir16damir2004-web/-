"""Celery tasks for periodic price updates."""
import logging
from celery import shared_task
from django.core.cache import cache

logger = logging.getLogger('parsers')


@shared_task(bind=True, max_retries=3)
def update_all_prices(self):
    """Update prices for all games from all parsers."""
    from apps.catalog.models import Game
    from .steam_parser import SteamParser
    from .epicgames_parser import EpicGamesParser
    from .gog_parser import GOGParser
    from .keyshop_parser import update_reseller_prices

    steam_parser = SteamParser()
    epic_parser = EpicGamesParser()
    gog_parser = GOGParser()

    games = list(Game.objects.all())
    total = len(games)
    logger.info(f'Starting price update for {total} games')

    for game in games:
        try:
            steam_parser.update_game_price(game)
            logger.info(f'[steam] updated {game.name}')
        except Exception as exc:
            logger.error(f'[steam] failed for {game.name}: {exc}')

        try:
            epic_parser.update_game_price(game)
            logger.info(f'[epic] updated {game.name}')
        except Exception as exc:
            logger.error(f'[epic] failed for {game.name}: {exc}')

        try:
            gog_parser.update_game_price(game)
            logger.info(f'[gog] updated {game.name}')
        except Exception as exc:
            logger.error(f'[gog] failed for {game.name}: {exc}')

        try:
            update_reseller_prices(game)
            logger.info(f'[resellers] updated {game.name}')
        except Exception as exc:
            logger.error(f'[resellers] failed for {game.name}: {exc}')

    logger.info(f'Price update complete for {total} games')
    return total
    from .steam_parser import SteamParser
    from .epicgames_parser import EpicGamesParser
    from .gog_parser import GOGParser
    from .keyshop_parser import update_reseller_prices

    steam_parser = SteamParser()
    epic_parser = EpicGamesParser()
    gog_parser = GOGParser()

    games = list(Game.objects.all())
    total = len(games)
    logger.info(f'Starting price update for {total} games')

    for game in games:
        try:
            steam_parser.update_game_price(game)
        except Exception as exc:
            logger.error(f'[steam] failed for {game.name}: {exc}')

        try:
            epic_parser.update_game_price(game)
        except Exception as exc:
            logger.error(f'[epic] failed for {game.name}: {exc}')

        try:
            gog_parser.update_game_price(game)
        except Exception as exc:
            logger.error(f'[gog] failed for {game.name}: {exc}')

        try:
            update_reseller_prices(game)
        except Exception as exc:
            logger.error(f'[resellers] failed for {game.name}: {exc}')

    logger.info(f'Price update complete for {total} games')
    return total


@shared_task
def update_currency_rates():
    """Refresh CBR currency cache."""
    from .currency import get_rates
    cache.delete('cbr_rates')
    rates = get_rates()
    logger.info(f'Currency rates updated: USD={rates.get("USD")}')
    return rates


@shared_task(bind=True, max_retries=2)
def import_steam_catalog(self, appids: list):
    """Import a batch of Steam games by appid list."""
    from .steam_parser import import_steam_game
    results = []
    for appid in appids:
        try:
            game = import_steam_game(appid)
            if game:
                results.append(game.pk)
        except Exception as exc:
            logger.error(f'import_steam_catalog error for {appid}: {exc}')
    return results


@shared_task
def import_steamspy_catalog(min_owners: int = 50_000, max_pages: int = 10):
    """
    Full Steam catalog import via SteamSpy.
    Fetches all apps with ≥ min_owners estimated owners, imports any not yet in DB.
    max_pages × ~1000 entries per page = upper bound on scope.
    """
    from apps.catalog.models import Game
    from .steam_parser import import_steam_game, fetch_steamspy_appids
    from .epicgames_parser import EpicGamesParser
    from .gog_parser import GOGParser
    from .keyshop_parser import update_reseller_prices

    all_appids = fetch_steamspy_appids(min_owners=min_owners, max_pages=max_pages)
    if not all_appids:
        logger.warning('[steamspy] no appids returned')
        return {'total': 0, 'new': 0, 'imported': 0}

    known = set(Game.objects.filter(
        steam_appid__in=all_appids
    ).values_list('steam_appid', flat=True))
    new_appids = [aid for aid in all_appids if aid not in known]

    logger.info(f'[steamspy] {len(all_appids)} total, {len(new_appids)} new to import')

    epic = EpicGamesParser()
    gog = GOGParser()
    imported = 0

    for appid in new_appids:
        try:
            game = import_steam_game(appid)
        except Exception as exc:
            logger.error(f'[steamspy] import error {appid}: {exc}')
            continue
        if not game:
            continue
        for parser in (epic, gog):
            try:
                parser.update_game_price(game)
            except Exception:
                pass
        try:
            update_reseller_prices(game)
        except Exception:
            pass
        imported += 1

    logger.info(f'[steamspy] done: {imported} imported')
    return {'total': len(all_appids), 'new': len(new_appids), 'imported': imported}


@shared_task
def discover_and_import_games(category: str = 'top_sellers', limit: int = 50):
    """Fetch Steam chart, import any games not already in DB, update all store prices."""
    from apps.catalog.models import Game
    from .steam_parser import import_steam_game, fetch_steam_charts
    from .epicgames_parser import EpicGamesParser
    from .gog_parser import GOGParser
    from .keyshop_parser import update_reseller_prices

    chart_appids = fetch_steam_charts(category, limit)
    if not chart_appids:
        logger.warning(f'[discover] no appids returned for category={category}')
        return {'discovered': 0, 'new': 0, 'imported': 0}

    known = set(Game.objects.filter(
        steam_appid__in=chart_appids
    ).values_list('steam_appid', flat=True))
    new_appids = [aid for aid in chart_appids if aid not in known]

    logger.info(f'[discover] {category}: {len(chart_appids)} chart, {len(new_appids)} new to import')

    epic = EpicGamesParser()
    gog = GOGParser()
    imported = 0

    for appid in new_appids:
        try:
            game = import_steam_game(appid)
        except Exception as exc:
            logger.error(f'[discover] import_steam_game({appid}) error: {exc}')
            continue
        if not game:
            continue
        try:
            epic.update_game_price(game)
        except Exception:
            pass
        try:
            gog.update_game_price(game)
        except Exception:
            pass
        try:
            update_reseller_prices(game)
        except Exception:
            pass
        imported += 1

    logger.info(f'[discover] done: {imported} imported')
    return {'discovered': len(chart_appids), 'new': len(new_appids), 'imported': imported}


@shared_task
def sync_steam_reviews(game_id: int):
    """Refresh reviews for a specific game."""
    from apps.catalog.models import Game, SteamReview
    from .steam_parser import SteamParser

    try:
        game = Game.objects.get(pk=game_id)
    except Game.DoesNotExist:
        return

    if not game.steam_appid:
        return

    parser = SteamParser()
    reviews = parser.fetch_reviews(game.steam_appid)

    from .steam_parser import resolve_steam_names
    steam_ids = [rv.get('author', {}).get('steamid', '') for rv in reviews]
    name_map = resolve_steam_names([s for s in steam_ids if s])

    for rv in reviews:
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

@shared_task
def notify_wishlist_discounts():
    """Check for wishlist discounts and send emails to users."""
    from apps.accounts.models import User
    from apps.catalog.models import Wishlist
    from django.core.mail import send_mail
    from django.conf import settings
    
    # Find all users with wishlists and an email
    users = User.objects.exclude(email='').filter(wishlist__isnull=False).distinct()
    
    emails_sent = 0
    for user in users:
        wishlist_items = Wishlist.objects.filter(user=user).select_related('game')
        
        discounted_games = []
        for item in wishlist_items:
            # Get the best current offer for this game
            best_offer = item.game.price_set.filter(is_available=True).order_by('price_rub').first()
            if not best_offer:
                continue
                
            min_price = best_offer.price_rub
            has_discount = best_offer.discount_percent > 0
            
            # Condition 1: Must have an actual discount on the marketplace
            # Condition 2: Price must be lower than the last one we notified about (or first notification)
            if has_discount:
                if item.notified_price is None or min_price < item.notified_price:
                    discounted_games.append({
                        'game': item.game.name,
                        'price': min_price,
                        'discount': best_offer.discount_percent,
                        'marketplace': best_offer.get_marketplace_display(),
                        'item': item
                    })
                elif min_price > item.notified_price:
                    # Price increased but still has discount, update baseline
                    item.notified_price = min_price
                    item.save(update_fields=['notified_price'])
            else:
                # No discount currently, update notified_price so we catch the next drop
                if item.notified_price != min_price:
                    item.notified_price = min_price
                    item.save(update_fields=['notified_price'])
        
        if discounted_games:
            # Send email
            subject = '🔥 Скидки на ваши желанные игры | GameHub'
            
            message = f'Здравствуйте, {user.username}!\n\n'
            message += 'Отличные новости! Игры из вашего списка желаемого на GameHub получили скидку:\n\n'
            for dg in discounted_games:
                message += f"🎮 {dg['game']} — скидка {dg['discount']}%! Теперь от {dg['price']} руб. в {dg['marketplace']}\n"
            message += '\nУспейте забрать по выгодной цене!\n\nС уважением,\nКоманда GameHub'
            
            html_message = f'''
            <html>
                <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6; max-width: 600px; margin: 0 auto;">
                    <h2 style="color: #2c3e50;">Здравствуйте, {user.username}!</h2>
                    <p>Отличные новости! Игры из вашего списка желаемого на <strong>GameHub</strong> получили скидку:</p>
                    <ul style="list-style-type: none; padding: 0;">
            '''
            for dg in discounted_games:
                html_message += f'''
                        <li style="margin-bottom: 15px; padding: 15px; background-color: #f8f9fa; border-left: 4px solid #e74c3c; border-radius: 4px;">
                            <strong style="font-size: 1.1em;">🎮 {dg['game']}</strong><br>
                            <span style="display: inline-block; background-color: #e74c3c; color: white; padding: 2px 8px; border-radius: 4px; font-weight: bold; margin: 5px 0;">-{dg['discount']}%</span><br>
                            Минимальная цена: <span style="color: #e74c3c; font-weight: bold; font-size: 1.1em;">{dg['price']} руб.</span> в <strong>{dg['marketplace']}</strong>
                        </li>
                '''
            html_message += '''
                    </ul>
                    <p>Успейте забрать их по выгодной цене!</p>
                    <br>
                    <p style="font-size: 0.9em; color: #7f8c8d;">С уважением,<br>Команда GameHub</p>
                </body>
            </html>
            '''
            
            from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@game-aggregator.local')
            
            try:
                send_mail(
                    subject,
                    message,
                    from_email,
                    [user.email],
                    html_message=html_message,
                    fail_silently=False,
                )
                emails_sent += 1
                logger.info(f"Sent wishlist discount email to {user.email}")
                
                # Update notified_price after sending the email
                for dg in discounted_games:
                    item = dg['item']
                    item.notified_price = dg['price']
                    item.save(update_fields=['notified_price'])
            except Exception as e:
                logger.error(f"Failed to send email to {user.email}: {e}")
                
    return emails_sent
