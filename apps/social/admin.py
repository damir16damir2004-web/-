from django.contrib import admin
from .models import Friendship, Group, GroupChatMessage, ActivityFeed


@admin.register(Friendship)
class FriendshipAdmin(admin.ModelAdmin):
    list_display = ('from_user', 'to_user', 'status', 'created_at')
    list_filter = ('status',)


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'creator', 'created_at')
    prepopulated_fields = {'slug': ('name',)}


admin.site.register(GroupChatMessage)
admin.site.register(ActivityFeed)
