from django.urls import path
from . import api_views

urlpatterns = [
    path('friends/', api_views.friends_list, name='api-friends'),
]
