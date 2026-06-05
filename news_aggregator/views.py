import time
import os
import requests
import json
from .models import DeletedUserLog
from django.conf import settings
from .models import NewsArticle
from django.http import JsonResponse
from django.shortcuts import render, redirect
from dotenv import load_dotenv
from google import genai
from .models import NewsArticle, SearchQuery, Favorite
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.core.cache import cache

load_dotenv()

def dashboard(request):
    category_filter = request.GET.get('category')
    
    if category_filter:
        articles = NewsArticle.objects.filter(category=category_filter).order_by('-created_at')
    else:
        articles = NewsArticle.objects.all().order_by('-created_at')

    context = {
        'articles': articles,
        'current_category': category_filter or 'All News',
    }
    return render(request, 'news_aggregator/index.html', context)

# VIEW HISTORY: Shows articles for a secific user
@login_required
def user_history(request, user_id):
    if not request.user.is_staff:
        return redirect('news_home')
    
    target_user = get_object_or_404(User, id=user_id)
    user_articles = NewsArticle.objects.filter(user=target_user).order_by('-id')

    return render(request, 'news_aggregator/user_history.html', {
        'target_user': target_user,
        'articles': user_articles
    })

# RESET BOARD: Deletes all articles associated with a user
@login_required
def reset_user_board(request, user_id):
    if not request.user.is_staff:
        return redirect('news_home')

    if request.method != 'POST':
        return redirect('admin_dashboard')

    target_user = get_object_or_404(User, id=user_id)
    NewsArticle.objects.filter(user=target_user).delete()

    return redirect('admin_dashboard')

@login_required
def admin_dashboard(request):
    if not request.user.is_staff:
        return redirect('news_home')

    recent_logs = NewsArticle.objects.all().order_by('-id')[:20]
    all_users = User.objects.all().order_by('-last_login')
    deletion_logs = DeletedUserLog.objects.all().order_by('-deleted_at')

    total = NewsArticle.objects.count()
    pos = NewsArticle.objects.filter(sentiment='Positive').count()
    neg = NewsArticle.objects.filter(sentiment='Negative').count()
    neu = NewsArticle.objects.filter(sentiment='Neutral').count()

    # Calculate percentages for the UI badges
    pos_p = round((pos / total * 100), 1) if total > 0 else 0
    neg_p = round((neg / total * 100), 1) if total > 0 else 0
    neu_p = round((neu / total * 100), 1) if total > 0 else 0

    context = {
        'users': all_users,
        'deletion_logs': deletion_logs,
        'recent_logs': recent_logs,  # Variable must exist above
        'current_time' : timezone.now(), # Send current server time
        'total_articles': total,
        'pos': pos, 'neg': neg, 'neu': neu,
        'pos_percent': pos_p,
        'neg_percent': neg_p,
        'neu_percent': neu_p,
        'current_model': "Gemini 2.5 Flash",
    }
    return render(request, 'news_aggregator/admin_panel.html', context)


def news_reels(request):
    api_key = settings.YOUTUBE_API_KEY
    category = request.GET.get('cat', 'world news')
    search_url = 'https://www.googleapis.com/youtube/v3/search'
    
    params = {
        'part': 'snippet',
        'q': f'{category} news shorts', 
        'type': 'video',
        'videoEmbeddable': 'true',
        'maxResults': 20,
        'key': api_key,
    }

    reels_data = []
    try:
        response = requests.get(search_url, params=params)
        items = response.json().get('items', [])
        
        for item in items:
            video_id = item['id']['videoId']
            title = item['snippet']['title']
            desc = item['snippet']['description'] # Add description check

            # BETTER CHECK: Is it a Short? (Usually found in title or tags)
            is_vertical = any(x in title.lower() or x in desc.lower() for x in ["shorts", "#short", "reel"])

            reels_data.append({
                'title': title,
                'source': item['snippet']['channelTitle'],
                'video_url': f'https://www.youtube.com/embed/{video_id}?enablejsapi=1&origin=http://127.0.0.1:8000&rel=0',
                'is_vertical': is_vertical
            })
    except Exception as e:
        print(f"YouTube API Error: {e}")

    return render(request, 'news_aggregator/news_reels.html', {
        'reels': reels_data,
        'active_cat': category
    })

def get_weather_data():
    # Cache weather for 10 minutes to avoid repeated API calls
    cache_key = 'weather_data_anand'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    # Use the variable name from settings.py
    api_key = getattr(settings, 'WEATHER_API_KEY', None)
    city = "Anand,IN"
    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&units=metric&appid={api_key}"

    try:
        response = requests.get(url, timeout=5)
        data = response.json()

        # Check if the API returned an error message
        if data.get('cod') != 200:
            print(f"Weather API Error: {data.get('message')}")
            return None

        result = {
            'temp': round(data['main']['temp']),
            'desc': data['weather'][0]['description'].title(),
            'city': data['name']
        }
        cache.set(cache_key, result, 600)  # Cache for 10 minutes
        return result
    except Exception as e:
        print(f"Weather System Error: {e}")
        return None
    
def chart_data_api(request):
    # Fetch the same 7 articles used in your dashboard
    if request.user.is_authenticated:
        recent = NewsArticle.objects.filter(user=request.user).exclude(response_time=0).order_by('-id')[:7]
    else:
        recent = NewsArticle.objects.all().order_by('-id')[:7]

    data = [a.response_time for a in reversed(recent)]
    
    if not data:
        data = [0, 0, 0, 0, 0, 0, 0]

    # Return as JSON for JavaScript to read
    return JsonResponse({
        'speed_data': data,
        'success_count': NewsArticle.objects.exclude(sentiment='Neutral').count()  
        })

# Page 1: Main News Feed
def news_home(request):
    # 1. Get parameters from URL
    user_lang = request.GET.get('lang', 'en')
    selected_category = request.GET.get('category') # Get 'category' from buttons
    search_q = request.GET.get('q') # Get the 'q' from our new button links

    # 2. Get Weather Data
    weather = get_weather_data()
    recent_searches = SearchQuery.objects.all().order_by('-created_at')[:5]

    # 3. Filter Logic: 
    if selected_category:
        if request.user.is_authenticated:
            articles = NewsArticle.objects.filter(user=request.user, category__iexact=selected_category).order_by('-id')
        else:
            articles = NewsArticle.objects.filter(category__iexact=selected_category).order_by('-id')
        # 2. If the DB is empty for this category, trigger the scraper
        if not articles.exists() and search_q:
            # This redirects to the fetch view and comes back here
            return redirect(f'/fetch-news/?q={search_q}&category={selected_category}&lang={user_lang}')

        # 3. Standardize DB articles to match the template's 'combined_news' format
        combined_news = []
        for item in articles:
            combined_news.append({
                'title': item.title,
                'image': item.image,
                'url': item.url,
                'source': item.source,
                'sentiment': item.sentiment,
                'description': "AI Analyzed Content"
            })

        # 4. Calculate stats for the chart (IMPORTANT: index.html needs this!)
        stats = {
            'positive': articles.filter(sentiment='Positive').count(),
            'negative': articles.filter(sentiment='Negative').count(),
            'neutral': articles.filter(sentiment='Neutral').count(),
            'total': articles.count()
        }

    else:
        # API 1: NewsData.io
        newsdata_key = os.getenv('NEWS_API_KEY')
        newsdata_url = f"https://newsdata.io/api/1/news?apikey={newsdata_key}&language={user_lang}"
        data_nd = requests.get(newsdata_url).json().get('results', [])

        # API 2: NewsAPI
        newsapi_key = os.getenv('NEWSAPI_KEY')
        newsapi_url = f"https://newsapi.org/v2/top-headlines?language={user_lang}&apiKey={newsapi_key}"
        data_na = requests.get(newsapi_url).json().get('articles', [])
        
        combined_news = []
        stats = {'positive': 0, 'negative': 0, 'neutral': 0, 'total': 0}
        # (Keep your existing loops for data_nd and data_na here...)
        for item in data_nd:
            combined_news.append({
                'title': item.get('title'),
                'image': item.get('image_url'),
                'url': item.get('link'),
                'source': item.get('source_id', 'NewsData'),
                'sentiment': 'Neutral'
            })
        for item in data_na:
            combined_news.append({
                'title': item.get('title'),
                'image': item.get('urlToImage'),
                'url': item.get('url'),
                'source': item.get('source', {}).get('name', 'NewsAPI'),
                'sentiment': 'Neutral'
            })

    context = {
        'news': combined_news,
        'weather': weather,
        'current_lang': user_lang,
        'recent_searches': recent_searches,
        'stats': stats, # The chart will now work
        'query': selected_category or ""
        }
    return render(request, 'news_aggregator/index.html', context)

# Page 2: Sentiment Analytics

def sentiment_view(request):
    if request.user.is_authenticated:
        user_articles = NewsArticle.objects.filter(user=request.user)
    else:
        user_articles = NewsArticle.objects.none()

    if not user_articles.exists():
        user_articles = NewsArticle.objects.all()
    
    pos_count = user_articles.filter(sentiment='Positive').count()
    neg_count = user_articles.filter(sentiment='Negative').count()
    neu_count = user_articles.filter(sentiment='Neutral').count()
    total = user_articles.count()

    context = {
        'pos': pos_count,
        'neg': neg_count,
        'neu': neu_count,
        'total': total,
        'articles': user_articles.order_by('-id')[:10], # Latest 10 for the user
    }
    return render(request, 'news_aggregator/sentiment_dashboard.html', context)

# Page 3: AI Pro Dashboard
def ai_final_dashboard(request):
    # 1. Success
    success_count = NewsArticle.objects.exclude(sentiment = 'Neutral').count()
    # 2. Errors
    error_count = NewsArticle.objects.filter(sentiment = 'Neutral').count()

    recent_articles = NewsArticle.objects.exclude(response_time=0).order_by('-id')[:7]
    speed_data = [a.response_time for a in reversed(recent_articles)]

    if not speed_data:
        speed_data = [0, 0, 0, 0, 0, 0, 0]

    metrics = {
        'Success': success_count,
        'Errors': error_count,
        'Queue': 0,
        # 'Latency': '1.2s',
        'Latency': f"{speed_data[-1] if speed_data else 0}ms", # Show latest speed
        'Models': 'Gemini-2.5',
        'Uptime': '99.9%'
    }
    # speed_data = [120, 140, 110, 150, 130, 160, 125]

    # Fetch the last 5 analyzed articles to display in a table
    recent_table_data = NewsArticle.objects.order_by('-id')[:5]
    
    return render(request, 'news_aggregator/ai_dashboard.html', {
        # 'ai_stats': ai_stats,
        'metrics': metrics,
        'speed_data': speed_data,
        'recent_articles': recent_table_data # Pass this to the template
    })

def fetch_india_news(request):
    query = request.GET.get('q', 'India').strip()
    # ADD THIS LINE: Capture the category from the nav bar click
    category_label = request.GET.get('category', 'General')

    user_lang = request.GET.get('lang', 'en')
    
    weather = get_weather_data()
    recent_searches = SearchQuery.objects.all().order_by('-created_at')[:5]
    news_key = os.getenv('NEWS_API_KEY')

    if query:
        SearchQuery.objects.get_or_create(keyword=query)

    # 1. Fetch from NewsData API (with caching for 5 minutes)
    cache_key = f'news_api_{query}_{user_lang}'
    cached_articles = cache.get(cache_key)

    if cached_articles is not None:
        articles = cached_articles
    else:
        url = f"https://newsdata.io/api/1/latest?apikey={news_key}&country=in&language={user_lang}"
        if query:
            url += f"&q={query}"

        try:
            response = requests.get(url)
            articles = response.json().get('results', [])[:5]
            cache.set(cache_key, articles, 300)  # Cache for 5 minutes
        except Exception as e:
            print(f"News API Error: {e}")
            articles = []

    # 2. AI Sentiment Logic with Caching
    if articles:
        # Check if the user is logged in before filtering/saving.
        current_user = request.user if request.user.is_authenticated else None
        
        for article in articles:
            link = article.get('link')

            if not NewsArticle.objects.filter(url=link, user=current_user).exists():
                sentiment_val = "Neutral"
                duration = 0
                
                try:
                    client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))
                    # START TIMER
                    start_time = time.time()
                    
                    ai_response = client.models.generate_content(
                        # model='gemini-3-flash-preview',   # use this or below when resource exhausted
                        # model='gemini-2.5-flash-lite',
                        model = 'gemini-2.5-flash',
                        contents=f"Return ONLY one word (Positive, Negative, or Neutral) for: {article.get('title')}"
                    )
                    
                    # END TIMER & CONVERT TO MILLISECONDS
                    duration = round((time.time() - start_time) * 1000)
                    sentiment_val = ai_response.text.strip().replace('.', '') if ai_response and ai_response.text else "Neutral"
                except Exception as ai_err:
                    print(f"AI Error: {ai_err}")
                    sentiment_val = "Neutral"

                NewsArticle.objects.create(
                    user=current_user,
                    title=article.get('title'),
                    url=link,
                    sentiment=sentiment_val,
                    source=article.get('source_id'),
                    response_time=duration, # SAVE REAL SPEED
                    image=article.get('image_url'),
                    language=user_lang,
                    category=category_label
                    )
                # Removed time.sleep(1) to improve load time

    # 3. Pull results from DB for display (filtered by language for showing relevant articles)
    if request.user.is_authenticated:
        user_scope = NewsArticle.objects.filter(user=request.user)
    else:
        user_scope = NewsArticle.objects.all()

    # For display: Filter articles by language to show relevant news
    display_scope = user_scope.filter(language=user_lang) if user_lang != 'en' else user_scope

    # Get ONLY the 10 for the UI (filtered by language for relevant news list)
    display_news = display_scope.order_by('-id')[:10]

    # 4. Calculate Stats
    stats = {
        'positive': user_scope.filter(sentiment='Positive').count(),
        'negative': user_scope.filter(sentiment='Negative').count(),
        'neutral': user_scope.filter(sentiment='Neutral').count(),
        'total': user_scope.count()
    }

    return render(request, 'news_aggregator/index.html', {
        'news': display_news,
        'query': query,
        'stats': stats,
        'recent_searches': recent_searches,
        'weather': weather,  # Pass weather data to the template
        'current_lang': user_lang,
    })

# to delete user's account.
@login_required
def delete_user(request, user_id):
    if not request.user.is_staff:
        return redirect('news_home')

    if request.method != 'POST':
        return redirect('admin_dashboard')

    if request.user.id == user_id:
        return redirect('admin_dashboard')

    target_user = get_object_or_404(User, id=user_id)

    DeletedUserLog.objects.create(
        username=target_user.username,
        deleted_by=request.user
    )

    target_user.delete()

    return redirect('admin_dashboard')