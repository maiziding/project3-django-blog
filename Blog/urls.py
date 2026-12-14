from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('', include('blogs.urls')),
]
handler403 = 'blogs.views.permission_denied'
handler404 = 'blogs.views.not_found'
handler500 = 'blogs.views.server_error'
