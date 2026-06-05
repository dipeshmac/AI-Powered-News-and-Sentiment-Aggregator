from django.db import models
from django.contrib.auth.models import User

class NewsArticle(models.Model):
    title = models.CharField(max_length=500)
    url = models.URLField(max_length=1000)
    image = models.URLField(null=True, blank=True)
    category = models.CharField(max_length=50)
    sentiment = models.CharField(max_length=20)
    source = models.CharField(max_length=100, blank=True, null=True)
    language = models.CharField(max_length=10, default='en')
    response_time = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return self.title
    
# New model to store search queries 
class SearchQuery(models.Model):
    keyword = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.keyword
    
class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    article = models.ForeignKey(NewsArticle, on_delete=models.CASCADE)
    sentiment = models.CharField(max_length=20, default='Neutral')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'article'], name='unique_user_article')
        ]

class DeletedUserLog(models.Model):
    username = models.CharField(max_length=150)
    deleted_at = models.DateTimeField(auto_now_add=True)
    deleted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"{self.username} deleted on {self.deleted_at}"