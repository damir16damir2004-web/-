from django.contrib import admin
from .models import Game, Genre, Price, Screenshot, SteamReview, UserLibrary, Wishlist


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ('name', 'steam_appid', 'product_type', 'platform', 'get_min_price', 'updated_at')
    list_filter = ('product_type', 'platform', 'genres')
    search_fields = ('name', 'steam_appid')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Price)
class PriceAdmin(admin.ModelAdmin):
    list_display = ('game', 'marketplace', 'price_rub', 'discount_percent', 'updated_at')
    list_filter = ('marketplace',)


admin.site.register(Screenshot)
admin.site.register(SteamReview)
admin.site.register(UserLibrary)
admin.site.register(Wishlist)
