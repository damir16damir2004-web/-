from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Q

from .models import Friendship, Group, GroupChatMessage, ActivityFeed
from apps.accounts.models import User
from apps.achievements.service import grant_achievement, check_achievements


@login_required
def friends_view(request):
    user = request.user

    friends = Friendship.objects.filter(
        Q(from_user=user, status='accepted') | Q(to_user=user, status='accepted')
    ).select_related('from_user', 'to_user')

    pending_in = Friendship.objects.filter(to_user=user, status='pending').select_related('from_user')
    pending_out = Friendship.objects.filter(from_user=user, status='pending').select_related('to_user')

    search_query = request.GET.get('q', '').strip()
    search_results = []
    if search_query:
        search_results = User.objects.filter(
            username__icontains=search_query
        ).exclude(pk=user.pk)[:20]

    friend_list = []
    for f in friends:
        friend_user = f.to_user if f.from_user == user else f.from_user
        friend_list.append(friend_user)

    return render(request, 'social/friends.html', {
        'friend_list': friend_list,
        'pending_in': pending_in,
        'pending_out': pending_out,
        'search_query': search_query,
        'search_results': search_results,
    })


@login_required
@require_POST
def send_friend_request(request, user_id):
    to_user = get_object_or_404(User, id=user_id)
    if to_user == request.user:
        return JsonResponse({'error': 'Нельзя добавить себя'}, status=400)

    existing = Friendship.objects.filter(
        Q(from_user=request.user, to_user=to_user) | Q(from_user=to_user, to_user=request.user)
    ).first()

    if existing:
        return JsonResponse({'error': 'Запрос уже существует'}, status=400)

    Friendship.objects.create(from_user=request.user, to_user=to_user)
    ActivityFeed.log(request.user, 'friend_add', to_user.username, f'/accounts/profile/{to_user.pk}/')
    return JsonResponse({'ok': True})


@login_required
@require_POST
def respond_friend_request(request, request_id):
    friendship = get_object_or_404(Friendship, id=request_id, to_user=request.user, status='pending')
    action = request.POST.get('action')

    if action == 'accept':
        friendship.status = 'accepted'
        friendship.save()
        check_achievements(request.user)
        check_achievements(friendship.from_user)
        return JsonResponse({'ok': True, 'status': 'accepted'})
    elif action == 'reject':
        friendship.status = 'rejected'
        friendship.save()
        return JsonResponse({'ok': True, 'status': 'rejected'})

    return JsonResponse({'error': 'Неверное действие'}, status=400)


@login_required
def feed_view(request):
    friend_ids = Friendship.objects.filter(
        Q(from_user=request.user, status='accepted') | Q(to_user=request.user, status='accepted')
    ).values_list('from_user_id', 'to_user_id')

    ids = set()
    for f, t in friend_ids:
        ids.add(f)
        ids.add(t)
    ids.discard(request.user.pk)

    activities = ActivityFeed.objects.filter(
        user_id__in=ids
    ).select_related('user').order_by('-created_at')[:50]

    return render(request, 'social/feed.html', {'activities': activities})


@login_required
def groups_list_view(request):
    my_groups = request.user.game_groups.all()
    all_groups = Group.objects.exclude(members=request.user).order_by('-created_at')[:20]
    return render(request, 'social/groups.html', {
        'my_groups': my_groups,
        'all_groups': all_groups,
    })


@login_required
def group_create_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        avatar = request.FILES.get('avatar')

        if not name:
            messages.error(request, 'Название обязательно')
            return render(request, 'social/group_create.html')

        group = Group(name=name, description=description, creator=request.user)
        if avatar:
            group.avatar = avatar
        group.save()
        group.members.add(request.user)
        grant_achievement(request.user, 'leader')
        ActivityFeed.log(request.user, 'group_create', name, f'/social/group/{group.slug}/')
        return redirect('social:group_detail', slug=group.slug)

    return render(request, 'social/group_create.html')


@login_required
def group_detail_view(request, slug):
    group = get_object_or_404(Group, slug=slug)
    is_member = request.user in group.members.all()
    
    # Get last 50 messages in chronological order
    messages_qs = list(GroupChatMessage.objects.filter(group=group).select_related('user').order_by('-timestamp')[:50])
    messages_qs.reverse()

    # Wishlist of members
    from apps.catalog.models import Wishlist
    member_wishes = Wishlist.objects.filter(
        user__in=group.members.all()
    ).select_related('game', 'user').order_by('-added_at')[:20]

    return render(request, 'social/group_detail.html', {
        'group': group,
        'is_member': is_member,
        'chat_messages': messages_qs,
        'member_wishes': member_wishes,
    })


@login_required
@require_POST
def group_join(request, slug):
    group = get_object_or_404(Group, slug=slug)
    group.members.add(request.user)
    ActivityFeed.log(request.user, 'group_join', group.name, f'/social/group/{group.slug}/')
    return JsonResponse({'ok': True})


@login_required
@require_POST
def group_leave(request, slug):
    group = get_object_or_404(Group, slug=slug)
    group.members.remove(request.user)
    return JsonResponse({'ok': True})


@login_required
@require_POST
def group_kick_member(request, slug, user_id):
    group = get_object_or_404(Group, slug=slug)
    if request.user != group.creator:
        return JsonResponse({'error': 'Только создатель может удалять участников'}, status=403)
    
    member_to_remove = get_object_or_404(User, id=user_id)
    if member_to_remove == group.creator:
        return JsonResponse({'error': 'Нельзя удалить создателя'}, status=400)
        
    group.members.remove(member_to_remove)
    return JsonResponse({'ok': True})


@login_required
@require_POST
def group_delete(request, slug):
    group = get_object_or_404(Group, slug=slug)
    if request.user != group.creator:
        return JsonResponse({'error': 'Только создатель может удалить группу'}, status=403)
        
    group.delete()
    return JsonResponse({'ok': True})


@login_required
@require_POST
def delete_group_message(request, message_id):
    msg = get_object_or_404(GroupChatMessage, id=message_id)
    if msg.user == request.user or msg.group.creator == request.user:
        msg.delete()
        return JsonResponse({'ok': True})
    return JsonResponse({'error': 'Нет прав на удаление'}, status=403)
