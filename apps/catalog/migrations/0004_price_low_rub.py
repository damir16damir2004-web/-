from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0003_add_steam_review_count'),
    ]

    operations = [
        migrations.AddField(
            model_name='price',
            name='price_low_rub',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True),
        ),
    ]
