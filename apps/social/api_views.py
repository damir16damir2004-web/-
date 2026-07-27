from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from .models import Friendship


@login_required
def friends_list(request):
    friendships = Friendship.objects.filter(
        Q(from_user=request.user, status='accepted') | Q(to_user=request.user, status='accepted')
    ).select_related('from_user', 'to_user')

    friends = []
    for f in friendships:
        friend = f.to_user if f.from_user == request.user else f.from_user
        friends.append({'id': friend.pk, 'username': friend.username, 'avatar': friend.get_avatar_url()})

    return JsonResponse({'friends': friends})
