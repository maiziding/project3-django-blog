import logging
from Blog.logging import event_context
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods
from .forms import BlogPostForm, BlogSearchForm
from .models import BlogPost

LOG = logging.getLogger('blog.events')

@require_GET
def index(request):
    form = BlogSearchForm(request.GET)
    posts = BlogPost.objects.select_related('owner').all()
    needs_login = False
    active = bool(request.GET)
    if form.is_valid():
        query = form.cleaned_data['q']
        kind = form.cleaned_data['kind'] or 'all'
        scope = form.cleaned_data['scope'] or 'all'
        active = bool(query or kind != 'all' or scope != 'all')
        if query:
            posts = posts.filter(Q(title__icontains=query) | Q(text__icontains=query))
        if kind in ('normal', 'demo'):
            posts = posts.filter(is_demo=kind == 'demo')
        if scope == 'mine':
            if request.user.is_authenticated:
                posts = posts.filter(owner=request.user)
            else:
                posts = posts.none()
                needs_login = True
    else:
        posts = posts.none()
    return render(request, 'blogs/index.html', {
        'posts': posts, 'filter_form': form, 'has_filters': active, 'needs_login': needs_login})

@require_GET
def detail(request, pk):
    post = get_object_or_404(BlogPost.objects.select_related('owner'), pk=pk)
    earlier = Q(date_added__lt=post.date_added) | Q(date_added=post.date_added, pk__lt=post.pk)
    later = Q(date_added__gt=post.date_added) | Q(date_added=post.date_added, pk__gt=post.pk)
    neighbours = BlogPost.objects.only('pk', 'title', 'date_added')
    previous = neighbours.filter(earlier).order_by('-date_added', '-pk').first()
    following = neighbours.filter(later).order_by('date_added', 'pk').first()
    snapshot = None
    if request.user.is_authenticated and post.owner_id == request.user.pk:
        snapshot = {'userId': request.user.pk, 'postId': post.pk, 'title': post.title, 'text': post.text}
    return render(request, 'blogs/detail.html', {
        'post': post, 'previous_post': previous, 'next_post': following, 'draft_snapshot': snapshot})

def post_form(request, *, post=None):
    """共用新建和编辑流程；编辑入口须先核对作者。"""
    form = BlogPostForm(request.POST if request.method == 'POST' else None, instance=post)
    if request.method == 'POST':
        if form.is_valid():
            article = form.save(commit=False)
            if post is None:
                article.owner = request.user
            article.save()
            LOG.info('post.updated' if post else 'post.created', extra=event_context(request, article.pk))
            messages.success(request, '修改已保存。' if post else '文章已发布。',
                             extra_tags=f'draft-saved-{post.pk if post else "new"}')
            return redirect(article)
        LOG.warning('post.form_invalid', extra=event_context(
            request, post.pk if post else None, invalid_fields=sorted(form.errors)))
    return render(request, 'blogs/form.html', {'form': form, 'post': post})

@login_required
@require_http_methods(['GET', 'POST'])
def new_post(request):
    return post_form(request)

@login_required
@require_http_methods(['GET', 'POST'])
def edit_post(request, pk):
    post = get_object_or_404(BlogPost, pk=pk)
    # 在绑定 POST 数据前检查作者，直接访问和伪造提交都受同一规则约束。
    if post.owner_id != request.user.pk:
        LOG.warning('post.edit_denied', extra=event_context(request, post.pk))
        raise PermissionDenied
    return post_form(request, post=post)

def permission_denied(request, exception):
    return render(request, 'errors/403.html', status=403)

def not_found(request, exception):
    return render(request, 'errors/404.html', status=404)

def server_error(request):
    return render(request, 'errors/500.html', status=500)

def csrf_failure(request, reason=''):
    LOG.warning('request.csrf_denied', extra=event_context(request, status_code=403))
    return render(request, 'errors/csrf.html', status=403)
