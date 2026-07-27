import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
import apps.social.routing

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'game_aggregator.settings')

application = ProtocolTypeRouter({
    'http': get_asgi_application(),
    'websocket': AuthMiddlewareStack(
        URLRouter(apps.social.routing.websocket_urlpatterns)
    ),
})
