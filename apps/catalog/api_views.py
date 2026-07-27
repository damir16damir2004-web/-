from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Game, Price
from .serializers import GameListSerializer, GameDetailSerializer, PriceSerializer


class GamesListAPI(generics.ListAPIView):
    queryset = Game.objects.prefetch_related('genres', 'price_set').all()
    serializer_class = GameListSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.query_params.get('q')
        if q:
            qs = qs.filter(name__icontains=q)
        return qs


class GameDetailAPI(generics.RetrieveAPIView):
    queryset = Game.objects.prefetch_related('genres', 'price_set', 'screenshots')
    serializer_class = GameDetailSerializer


class PricesAPI(APIView):
    def get(self, request, game_id):
        prices = Price.objects.filter(game_id=game_id).order_by('price_rub')
        return Response(PriceSerializer(prices, many=True).data)
