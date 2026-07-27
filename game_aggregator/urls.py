from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', RedirectView.as_view(url='/catalog/', permanent=False)),
    path('accounts/', include('apps.accounts.urls')),
    path('catalog/', include('apps.catalog.urls')),
    path('social/', include('apps.social.urls')),
    path('achievements/', include('apps.achievements.urls')),
    # API
    path('api/accounts/', include('apps.accounts.api_urls')),
    path('api/catalog/', include('apps.catalog.api_urls')),
    path('api/social/', include('apps.social.api_urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
