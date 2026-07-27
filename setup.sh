#!/bin/bash
# Quick local dev setup

set -e

echo "=== GameHub Setup ==="

# Copy env
cp .env.example .env
echo "✓ .env created (edit it with your settings)"

# Install deps
pip install -r requirements.txt
echo "✓ Dependencies installed"

# Create logs dir
mkdir -p logs

# DB migrations
python manage.py migrate
echo "✓ Database migrated"

# Init achievements
python manage.py init_achievements
echo "✓ Achievements initialized"

# Create superuser (optional)
echo ""
echo "Create superuser? (y/n)"
read -r ans
if [ "$ans" = "y" ]; then
    python manage.py createsuperuser
fi

# Import sample Steam games
echo ""
echo "Import sample games from Steam? (y/n)"
read -r ans2
if [ "$ans2" = "y" ]; then
    python manage.py import_steam
fi

echo ""
echo "=== Setup complete! ==="
echo "Run: python manage.py runserver"
echo "Or:  daphne game_aggregator.asgi:application"
