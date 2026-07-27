from django.urls import path
from . import api_views

urlpatterns = [
    path('games/', api_views.GamesListAPI.as_view(), name='api-games'),
    path('games/<int:pk>/', api_views.GameDetailAPI.as_view(), name='api-game-detail'),
    path('prices/<int:game_id>/', api_views.PricesAPI.as_view(), name='api-prices'),
]
