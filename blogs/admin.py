from django.contrib import admin
from .models import BlogPost

@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ['title', 'owner', 'date_added', 'is_demo']
    list_filter = ['date_added', 'owner', 'is_demo']
    search_fields = ['title', 'text', 'owner__username']
    readonly_fields = ['date_added']
    list_select_related = ['owner']
