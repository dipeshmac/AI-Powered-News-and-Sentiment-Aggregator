import os
import requests
from google import genai
from .models import NewsArticle

def background_news_update():
    news_key = os.getenv('NEWS_API_KEY')
    # Fetch general Indian news
    url = f"https://newsdata.io/api/1/latest?apikey={news_key}&country=in&language=en"
    
    try:
        response = requests.get(url)
        articles = response.json().get('results', [])[:10]
        
        if articles:
            client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))
            headlines = "\n".join([a.get('title') for a in articles])
            prompt = f"Analyze sentiment (Positive, Negative, or Neutral) for each. Return as comma-separated list:\n{headlines}"
            
            ai_res = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
            sentiments = ai_res.text.strip().split(',')

            for i, article in enumerate(articles):
                s_val = sentiments[i].strip() if i < len(sentiments) else "Neutral"
                NewsArticle.objects.get_or_create(
                    url=article.get('link'),
                    defaults={
                        'title': article.get('title'),
                        'sentiment': s_val,
                        'source': article.get('source_id')
                    }
                )
            print("Background Update Successful!")
    except Exception as e:
        print(f"Background Task Error: {e}")