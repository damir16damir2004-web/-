from django.urls import path
from . import api_views

urlpatterns = [
    path('me/', api_views.me_view, name='api-me'),
]
