from django.urls import path
from . import views

app_name = 'social'

urlpatterns = [
    path('friends/', views.friends_view, name='friends'),
    path('friends/request/<int:user_id>/', views.send_friend_request, name='friend_request'),
    path('friends/respond/<int:request_id>/', views.respond_friend_request, name='friend_respond'),
    path('feed/', views.feed_view, name='feed'),
    path('groups/', views.groups_list_view, name='groups'),
    path('groups/create/', views.group_create_view, name='group_create'),
    path('group/<slug:slug>/', views.group_detail_view, name='group_detail'),
    path('group/<slug:slug>/join/', views.group_join, name='group_join'),
    path('group/<slug:slug>/leave/', views.group_leave, name='group_leave'),
    path('group/<slug:slug>/kick/<int:user_id>/', views.group_kick_member, name='group_kick'),
    path('group/<slug:slug>/delete/', views.group_delete, name='group_delete'),
    path('messages/<int:message_id>/delete/', views.delete_group_message, name='delete_message'),
]
