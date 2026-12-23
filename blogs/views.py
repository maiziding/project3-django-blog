import logging
from Blog.logging import event_context
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q, F
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods
from .forms import BlogPostForm, BlogSearchForm, BlogDeleteForm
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
    """新建走 ModelForm；编辑用数据库条件更新阻止旧版本覆盖。"""
    original = (post.title, post.text) if post else None
    form = BlogPostForm(request.POST if request.method == 'POST' else None, instance=post)
    conflict_post = None
    status = 200
    if request.method == 'POST':
        if form.is_valid():
            article = form.save(commit=False)
            if post is None:
                article.owner = request.user
                article.save()
            else:
                expected = form.cleaned_data['version']
                # 版本检查与写入在同一个 SQL 中，避免先检查、后覆盖的竞争窗口。
                matching = BlogPost.objects.filter(pk=post.pk, owner=request.user, revision=expected)
                if original == (article.title, article.text):
                    saved = matching.exists()
                else:
                    saved = matching.update(title=article.title, text=article.text,
                        date_modified=timezone.now(), revision=F('revision')+1)
                if not saved:
                    conflict_post = get_object_or_404(BlogPost, pk=post.pk)
                    form.add_error(None, '文章已在别处修改，本次没有覆盖。请保留当前输入，核对最新正文后再编辑。')
                    status = 409
                    LOG.warning('post.edit_conflict', extra=event_context(request, post.pk))
            if status == 200:
                LOG.info('post.updated' if post else 'post.created', extra=event_context(request, article.pk))
                messages.success(request, '修改已保存。' if post else '文章已发布。',
                                 extra_tags=f'draft-saved-{post.pk if post else "new"}')
                return redirect(article)
        if status != 409:
            LOG.warning('post.form_invalid', extra=event_context(
                request, post.pk if post else None, invalid_fields=sorted(form.errors)))
    return render(request, 'blogs/form.html', {'form': form, 'post': post,
        'conflict_post': conflict_post}, status=status)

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

@login_required
@require_http_methods(['GET', 'POST'])
def delete_post(request, pk):
    post = get_object_or_404(BlogPost, pk=pk)
    if post.owner_id != request.user.pk:
        LOG.warning('post.delete_denied', extra=event_context(request, pk))
        raise PermissionDenied
    form = BlogDeleteForm(request.POST if request.method == 'POST' else None, post=post)
    status = 200
    if request.method == 'POST' and form.is_valid():
        removed, _ = BlogPost.objects.filter(pk=pk, owner=request.user,
            revision=form.cleaned_data['version']).delete()
        if removed:
            LOG.info('post.deleted', extra=event_context(request, pk))
            messages.success(request, '文章已删除。')
            return redirect('blogs:index')
        status = 409
        form.add_error(None, '文章已在别处修改，本次没有删除。请重新打开删除确认页并核对正文。')
        LOG.warning('post.delete_conflict', extra=event_context(request, pk))
    return render(request, 'blogs/delete.html', {'post': post, 'form': form}, status=status)


def permission_denied(request, exception):
    return render(request, 'errors/403.html', status=403)

def not_found(request, exception):
    return render(request, 'errors/404.html', status=404)

def server_error(request):
    return render(request, 'errors/500.html', status=500)

def csrf_failure(request, reason=''):
    LOG.warning('request.csrf_denied', extra=event_context(request, status_code=403))
    return render(request, 'errors/csrf.html', status=403)
