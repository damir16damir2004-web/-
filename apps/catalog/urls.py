from django.urls import path
from . import views

app_name = 'catalog'

urlpatterns = [
    path('', views.catalog_view, name='index'),
    path('recommendations/', views.recommendations_view, name='recommendations'),
    path('action/region/', views.set_region, name='set_region'),
    path('action/wishlist/<int:game_id>/', views.toggle_wishlist, name='toggle_wishlist'),
    path('action/owned/<int:game_id>/', views.toggle_owned, name='toggle_owned'),
    path('api/regional-price/<int:game_id>/', views.regional_price_api, name='regional_price_api'),
    path('api/system-requirements/<int:game_id>/', views.system_requirements_api, name='system_requirements_api'),
    path('api/steamdb-stats/<int:game_id>/', views.steamdb_stats_api, name='steamdb_stats_api'),
    path('api/cheapest-regions/<int:game_id>/', views.cheapest_regions_api, name='cheapest_regions_api'),
    path('api/price-history/<int:game_id>/', views.price_history_api, name='price_history_api'),
    path('admin-panel/', views.admin_panel, name='admin_panel'),
    path('admin-panel/import/', views.admin_import_game, name='admin_import_game'),
    path('admin-panel/discover/', views.admin_discover_games, name='admin_discover_games'),
    path('admin-panel/steamspy/', views.admin_steamspy_import, name='admin_steamspy_import'),
    path('<slug:slug>/', views.product_view, name='product'),
]
