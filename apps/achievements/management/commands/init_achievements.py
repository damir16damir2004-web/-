from django.core.management.base import BaseCommand
from apps.achievements.models import Achievement, ACHIEVEMENTS_DATA


class Command(BaseCommand):
    help = 'Create all 20 achievements in database'

    def handle(self, *args, **options):
        created = 0
        for data in ACHIEVEMENTS_DATA:
            _, was_created = Achievement.objects.update_or_create(
                code=data['code'],
                defaults={
                    'name': data['name'],
                    'description': data['description'],
                    'icon': data['icon'],
                    'order': data['order'],
                }
            )
            if was_created:
                created += 1

        self.stdout.write(self.style.SUCCESS(
            f'Achievements initialized: {created} new, {len(ACHIEVEMENTS_DATA) - created} updated'
        ))
