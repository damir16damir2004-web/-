from django.core.cache import cache
from django.utils import timezone

class ActiveUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Кешируем статус "онлайн" на 5 минут при каждом запросе
            cache_key = f'user_online_{request.user.pk}'
            cache.set(cache_key, True, 300)
            
        response = self.get_response(request)
        return response
