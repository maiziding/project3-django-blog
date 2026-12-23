from django.contrib import admin
from .models import BlogPost

@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ['title', 'owner', 'date_added', 'date_modified', 'is_demo']
    list_filter = ['date_added', 'owner', 'is_demo']
    search_fields = ['title', 'text', 'owner__username']
    readonly_fields = ['date_added', 'date_modified', 'revision']
    list_select_related = ['owner']
