from django.urls import path
from . import views
app_name = 'blogs'
urlpatterns = [
    path('', views.index, name='index'),
    path('posts/new/', views.new_post, name='new'),
    path('posts/drafts/<uuid:draft_id>/', views.account_draft, name='account_draft'),
    path('posts/<int:pk>/', views.detail, name='detail'),
    path('posts/<int:pk>/edit/', views.edit_post, name='edit'),
    path('posts/<int:pk>/delete/', views.delete_post, name='delete'),
]
