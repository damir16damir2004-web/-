from django.http import JsonResponse
from django.contrib.auth.decorators import login_required


@login_required
def me_view(request):
    u = request.user
    return JsonResponse({
        'id': u.id,
        'username': u.username,
        'avatar': u.get_avatar_url(),
        'steam_id': u.steam_id,
        'steam_synced_at': u.steam_synced_at.isoformat() if u.steam_synced_at else None,
    })
