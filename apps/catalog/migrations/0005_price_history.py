from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0004_price_low_rub'),
    ]

    operations = [
        migrations.CreateModel(
            name='PriceHistory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('marketplace', models.CharField(choices=[
                    ('steam', 'Steam'), ('epic', 'Epic Games'), ('ea', 'EA app'),
                    ('gog', 'GOG'), ('plati', 'Plati.ru'), ('eneba', 'Eneba'),
                    ('g2a', 'G2A'), ('funpay', 'FunPay'), ('other', 'Другое'),
                ], max_length=50)),
                ('price_rub', models.DecimalField(decimal_places=2, max_digits=10)),
                ('original_price', models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ('discount_percent', models.IntegerField(default=0)),
                ('recorded_at', models.DateTimeField(auto_now_add=True)),
                ('game', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='price_history',
                    to='catalog.game',
                )),
            ],
            options={
                'verbose_name': 'История цен',
                'ordering': ['-recorded_at'],
            },
        ),
        migrations.AddIndex(
            model_name='pricehistory',
            index=models.Index(fields=['game', 'marketplace'], name='catalog_pri_game_id_marketplace_idx'),
        ),
        migrations.AddIndex(
            model_name='pricehistory',
            index=models.Index(fields=['recorded_at'], name='catalog_pri_recorded_at_idx'),
        ),
    ]
