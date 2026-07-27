from rest_framework import serializers
from .models import Game, Price, Genre, Screenshot


class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ('id', 'name', 'slug')


class PriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Price
        fields = ('marketplace', 'price_rub', 'original_price', 'discount_percent', 'url', 'updated_at')


class ScreenshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Screenshot
        fields = ('url', 'thumbnail_url')


class GameListSerializer(serializers.ModelSerializer):
    genres = GenreSerializer(many=True)
    min_price = serializers.SerializerMethodField()

    class Meta:
        model = Game
        fields = ('id', 'name', 'slug', 'header_image', 'genres', 'product_type', 'platform', 'min_price')

    def get_min_price(self, obj):
        return obj.get_min_price()


class GameDetailSerializer(serializers.ModelSerializer):
    genres = GenreSerializer(many=True)
    prices = PriceSerializer(source='price_set', many=True)
    screenshots = ScreenshotSerializer(many=True)
    min_price = serializers.SerializerMethodField()

    class Meta:
        model = Game
        fields = (
            'id', 'steam_appid', 'name', 'slug', 'description', 'short_description',
            'genres', 'product_type', 'platform', 'release_date', 'developer',
            'publisher', 'header_image', 'trailer_youtube_id', 'metacritic_score',
            'steam_rating', 'prices', 'screenshots', 'min_price',
        )

    def get_min_price(self, obj):
        return obj.get_min_price()
