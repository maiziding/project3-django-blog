import logging
from difflib import SequenceMatcher
from uuid import uuid4
from Blog.logging import event_context
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q, F
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods
from .forms import BlogPostForm, BlogSearchForm, BlogDeleteForm
from .forms import article_version
from .models import BlogPost, PublishRequest

LOG = logging.getLogger('blog.events')
ARCHIVE_PAGE_SIZE = 12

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
    # 分页在 SQL 查询之前应用，模板只读取当前页的文章。
    paginator = Paginator(posts.order_by('date_added', 'pk'), ARCHIVE_PAGE_SIZE)
    try:
        page_number = max(1, int(request.GET.get('page', '1')))
    except ValueError:
        page_number = 1
    page = paginator.get_page(page_number)
    return render(request, 'blogs/index.html', {
        'posts': page.object_list, 'archive_page': page,
        'filter_form': form, 'has_filters': active, 'needs_login': needs_login})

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

def publish_once(article, owner, key):
    """先在事务中登记请求，文章和登记记录一起提交。"""
    try:
        with transaction.atomic():
            receipt = PublishRequest.objects.create(owner=owner, key=key)
            article.owner = owner
            article.save()
            receipt.post = article
            receipt.save(update_fields=['post'])
    except IntegrityError:
        receipt = PublishRequest.objects.select_related('post').filter(owner=owner, key=key).first()
        if receipt is None:
            raise
        return receipt.post, False
    return article, True


def compare_lines(saved, submitted):
    saved_lines = saved.splitlines(keepends=True)
    submitted_lines = submitted.splitlines(keepends=True)
    if max(len(saved_lines), len(submitted_lines)) > 300:
        return [(saved, saved != submitted)], [(submitted, saved != submitted)]
    changes = SequenceMatcher(None, saved_lines, submitted_lines, autojunk=False)
    left, right = [], []
    for op, i, j, k, l in changes.get_opcodes():
        left.append((''.join(saved_lines[i:j]), op != 'equal'))
        right.append((''.join(submitted_lines[k:l]), op != 'equal'))
    return left, right


def post_form(request, *, post=None):
    """新建走 ModelForm；编辑用数据库条件更新阻止旧版本覆盖。"""
    original = (post.title, post.text) if post else None
    data = request.POST if request.method == 'POST' else None
    if post and data is not None and data.get('reviewed_version'):
        data = data.copy()
        data['version'] = data['reviewed_version']
    form = BlogPostForm(data, instance=post)
    conflict_post = None
    status = 200
    if request.method == 'POST':
        if form.is_valid():
            article = form.save(commit=False)
            if post is None:
                key = form.cleaned_data['publish_key'] or uuid4()
                article, created = publish_once(article, request.user, key)
                if not created:
                    if article is not None:
                        messages.info(request, '这次提交已经发布。')
                        return redirect(article)
                    form.add_error(None, '这次提交对应的文章已删除。请重新打开写文章页面。')
                    status = 410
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
        if status == 200:
            LOG.warning('post.form_invalid', extra=event_context(
                request, post.pk if post else None, invalid_fields=sorted(form.errors)))
    context = {'form': form, 'post': post, 'conflict_post': conflict_post}
    if conflict_post:
        saved, submitted = compare_lines(conflict_post.text, article.text)
        context.update(saved_lines=saved, submitted_lines=submitted,
                       submitted_title=article.title, reviewed_version=article_version(conflict_post))
    return render(request, 'blogs/form.html', context, status=status)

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
