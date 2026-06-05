import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from news_aggregator.models import NewsArticle

# Update anything with 'T20' or 'World Cup' to Sports
NewsArticle.objects.filter(title__icontains='T20').update(category='Sports')
NewsArticle.objects.filter(title__icontains='World Cup').update(category='Sports')

# Update anything with 'Tech' or 'AI' to Tech
NewsArticle.objects.filter(title__icontains='AI').update(category='Tech')

print("Database categories updated!")