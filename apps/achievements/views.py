from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Achievement, UserAchievement


@login_required
def achievements_view(request):
    all_achievements = Achievement.objects.all()
    unlocked = set(UserAchievement.objects.filter(user=request.user).values_list('achievement_id', flat=True))
    unlocked_at = {ua.achievement_id: ua.unlocked_at for ua in UserAchievement.objects.filter(user=request.user)}

    items = []
    for ach in all_achievements:
        items.append({
            'achievement': ach,
            'unlocked': ach.pk in unlocked,
            'unlocked_at': unlocked_at.get(ach.pk),
        })

    return render(request, 'achievements/achievements.html', {
        'items': items,
        'total': all_achievements.count(),
        'unlocked_count': len(unlocked),
    })
