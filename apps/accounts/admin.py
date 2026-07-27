from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'steam_id', 'steam_synced_at', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('Steam', {'fields': ('steam_id', 'avatar', 'avatar_local', 'steam_synced_at', 'bio', 'visit_streak')}),
    )
