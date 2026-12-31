import logging
from difflib import SequenceMatcher
from uuid import NAMESPACE_URL, uuid4, uuid5
from Blog.logging import event_context
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.signing import BadSignature
from django.core.paginator import Paginator
from django.http import Http404, HttpResponseBadRequest, QueryDict
from django.urls import reverse
from django.db import IntegrityError, transaction
from django.db.models import Q, F
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .forms import BlogPostForm, BlogSearchForm, BlogDeleteForm
from .forms import article_version
from .archive import after_position, before_position, cursor_page, read_cursor
from .models import AccountDraft, ArchiveSupplement, BlogPost, PublishRequest, SavedArticle

LOG = logging.getLogger('blog.events')
ARCHIVE_PAGE_SIZE = 12

ARCHIVE_FILTER_KEYS = ('q', 'kind', 'scope', 'month')
ARCHIVE_NAVIGATION_KEYS = (*ARCHIVE_FILTER_KEYS, 'paging', 'page', 'cursor', 'backfill', 'backfill_seen')


def archive_params(query, keys):
    params = QueryDict(mutable=True)
    for key in keys:
        if query.get(key):
            params[key] = query[key]
    return params


def archive_scope(params, user):
    scope = [params.get(key, '') for key in ARCHIVE_FILTER_KEYS]
    if params.get('scope') == 'mine':
        scope.append(user.pk)
    return scope


def archive_reader(request, *, create=False):
    secret = request.session.get('archive_reader')
    if not secret and create:
        secret = request.session['archive_reader'] = uuid4().hex
    return salted_hmac('blogs.archive-reader', secret).hexdigest() if secret else None


@require_GET
def index(request):
    form = BlogSearchForm(request.GET)
    posts = BlogPost.objects.select_related('owner').all()
    filters = archive_params(request.GET, ARCHIVE_FILTER_KEYS)
    needs_login = False
    active = bool(filters)
    scope = 'all'
    if form.is_valid():
        query = form.cleaned_data['q']
        kind = form.cleaned_data['kind'] or 'all'
        scope = form.cleaned_data['scope'] or 'all'
        month = form.cleaned_data['month']
        active = bool(query or kind != 'all' or scope != 'all' or month)
        if query:
            posts = posts.filter(Q(title__icontains=query) | Q(text__icontains=query))
        if kind in ('normal', 'demo'):
            posts = posts.filter(is_demo=kind == 'demo')
        if month:
            posts = posts.filter(date_added__year=month.year, date_added__month=month.month)
        if scope == 'mine':
            if request.user.is_authenticated:
                posts = posts.filter(owner=request.user)
            else:
                posts = posts.none()
                needs_login = True
    else:
        posts = posts.none()

    offset = request.GET.get('paging') == 'offset' or (
        'page' in request.GET and request.GET.get('paging') != 'cursor')
    current = filters.copy()
    previous_url = next_url = None
    invalid_cursor = False
    lost_position = False
    backfill_count = 0
    opened_supplement = None
    backfill_page = None
    backfill_query = ""
    backfill_url = ""
    page = None
    if offset:
        current['paging'] = 'offset'
        try:
            number = max(1, int(request.GET.get('page', '1')))
        except ValueError:
            number = 1
        page = Paginator(posts.order_by('date_added', 'pk'), ARCHIVE_PAGE_SIZE).get_page(number)
        selected = page.object_list
        if page.number != 1:
            current['page'] = page.number
    else:
        token = request.GET.get('cursor', '')
        notice_enabled = getattr(settings, 'BLOG_ARCHIVE_BACKFILL', True)
        keep_supplements = getattr(settings, 'BLOG_ARCHIVE_RETAIN_SUPPLEMENTS', True)
        reader = None
        if notice_enabled and keep_supplements and form.is_valid() and not needs_login:
            reader = archive_reader(request, create=True)
        window = cursor_page(posts, token, archive_scope(filters, request.user), ARCHIVE_PAGE_SIZE, filters,
                             notice_enabled=notice_enabled, reader=reader)
        selected, previous_url, next_url = window.articles, window.previous_url, window.next_url
        invalid_cursor = window.invalid
        lost_position = bool(token and not invalid_cursor and not selected and form.is_valid() and not needs_login)
        if token and not invalid_cursor:
            current['cursor'] = token
        if window.backfill is not None:
            notices = Paginator(window.backfill, ARCHIVE_PAGE_SIZE)
            backfill_count = notices.count
            notice_query = current.copy()
            notice_query['backfill'] = 1
            if backfill_count:
                backfill_url = '?' + notice_query.urlencode() + '#archive-backfill'
            if 'backfill' in request.GET:
                seen = request.GET.get('backfill_seen', '')
                if window.trail and seen.isascii() and seen.isdecimal() and len(seen) <= 18:
                    opened_supplement = posts.filter(pk__in=ArchiveSupplement.objects.filter(
                        trail=window.trail, opened=True, article_id=int(seen)).values('article_id')).first()
                if backfill_count:
                    backfill_page = notices.get_page(request.GET.get('backfill'))
                    notice_query['backfill'] = backfill_page.number
                    backfill_query = notice_query.urlencode()

    start_url = reverse('blogs:index')
    active_filters = []
    clear_filters_url = start_url
    share_filters_url = ''
    if active and not needs_login and form.is_valid():
        labels = {}
        if query:
            labels['q'] = f'关键词 {query}'
        if month:
            labels['month'] = f'{month.year} 年 {month.month} 月'
        if kind != 'all':
            labels['kind'] = dict(form.fields['kind'].choices)[kind]
        if scope == 'mine':
            labels['scope'] = '我的文章'
        selected_filters = archive_params(filters, labels)
        if query:
            selected_filters['q'] = query
        if month:
            selected_filters['month'] = month.strftime('%Y-%m')
        if offset:
            selected_filters['paging'] = 'offset'
            clear_filters_url += '?paging=offset'
        for key, label in labels.items():
            remaining = selected_filters.copy()
            del remaining[key]
            remove_url = start_url + ('?' + remaining.urlencode() if remaining else '')
            active_filters.append({'label': label, 'remove_url': remove_url})
        if scope != 'mine':
            share_filters_url = request.build_absolute_uri(start_url + '?' + selected_filters.urlencode())
    return render(request, 'blogs/index.html', {
        'posts': selected, 'archive_page': page,
        'filter_form': form, 'has_filters': active, 'needs_login': needs_login,
        'active_filters': active_filters, 'clear_filters_url': clear_filters_url,
        'share_filters_url': share_filters_url,
        'offset_paging': offset, 'archive_query': current.urlencode(),
        'previous_url': previous_url, 'next_url': next_url,
        'show_archive_restart': bool(current.get('cursor') and selected),
        'invalid_cursor': invalid_cursor, 'lost_position': lost_position,
        'backfill_count': backfill_count, 'backfill_page': backfill_page,
        'opened_supplement': opened_supplement,
        'backfill_url': backfill_url, 'backfill_query': backfill_query,
        'cursor_home': start_url + ('?' + filters.urlencode() if filters else ''),
        'offset_home': start_url + '?' + (filters.urlencode() + '&' if filters else '') + 'paging=offset',
    })


@require_GET
def detail(request, pk):
    post = get_object_or_404(BlogPost.objects.select_related('owner'), pk=pk)
    earlier = before_position(post.date_added, post.pk)
    later = after_position(post.date_added, post.pk)
    neighbours = BlogPost.objects.only('pk', 'title', 'date_added')
    previous = neighbours.filter(earlier).order_by('-date_added', '-pk').first()
    following = neighbours.filter(later).order_by('date_added', 'pk').first()
    snapshot = None
    if request.user.is_authenticated and post.owner_id == request.user.pk:
        snapshot = {'userId': request.user.pk, 'postId': post.pk, 'title': post.title, 'text': post.text}
    return_url = reverse('blogs:index') + '#archive'
    return_label = '返回全部文章'
    neighbour_query = ''
    if 'archive' in request.GET:
        # 只重建站内归档查询，回传值不能指定跳转地址。
        params = archive_params(QueryDict(request.GET.get('archive', '')[:4096]), ARCHIVE_NAVIGATION_KEYS)
        params.pop('backfill_seen', None)
        if params.get('backfill') and params.get('cursor'):
            try:
                position = read_cursor(params['cursor'], archive_scope(params, request.user), archive_reader(request))
            except (BadSignature, ValueError, OverflowError, TypeError, KeyError):
                position = None
            if position and position[6] and ArchiveSupplement.objects.filter(
                    trail=position[6], article=post).update(opened=True):
                params['backfill_seen'] = str(post.pk)
        query = '?' + params.urlencode() if params else ''
        origin = request.GET.get("archive_origin", "")
        if not (len(origin) <= 19 and origin.isascii() and origin.isdecimal() and not origin.startswith("0")):
            origin = str(post.pk)
        return_url = reverse("blogs:index") + query + f"#post-{origin}"
        trail = QueryDict(mutable=True)
        trail["archive"] = params.urlencode()
        trail["archive_origin"] = origin
        neighbour_query = trail.urlencode()
        return_label = '返回搜索结果' if (params.get('q') or params.get('month')
            or params.get('kind') in ('demo', 'normal') or params.get('scope') == 'mine') else '返回归档位置'
    return render(request, 'blogs/detail.html', {
        'post': post, 'previous_post': previous, 'next_post': following, 'draft_snapshot': snapshot,
        'archive_return_url': return_url, 'archive_return_label': return_label,
        'archive_neighbour_query': neighbour_query,
        'saved_for_later': request.user.is_authenticated and SavedArticle.objects.filter(
            reader=request.user, article=post).exists()})

@login_required
@require_GET
@never_cache
def read_later(request):
    saved = SavedArticle.objects.filter(reader=request.user).select_related('article', 'article__owner')
    page = Paginator(saved, ARCHIVE_PAGE_SIZE).get_page(request.GET.get('page'))
    return render(request, 'blogs/read_later.html', {'saved_page': page})


@login_required
@require_POST
def update_read_later(request, pk):
    post = get_object_or_404(BlogPost, pk=pk)
    action = request.POST.get('action')
    if action == 'save':
        SavedArticle.objects.get_or_create(reader=request.user, article=post)
    elif action == 'remove':
        SavedArticle.objects.filter(reader=request.user, article=post).delete()
    else:
        return HttpResponseBadRequest('稍后读操作无效。')

    if request.POST.get('from_list') == '1':
        page_url = reverse('blogs:read_later')
        page = request.POST.get('page', '')
        if len(page) <= 10 and page.isascii() and page.isdecimal():
            page_url += '?page=' + page
        return redirect(page_url)

    detail_url = post.get_absolute_url()
    tail = archive_params(request.GET, ('archive', 'archive_origin'))
    if 'archive' in tail:
        tail['archive'] = tail['archive'][:2048]
    if 'archive_origin' in tail:
        tail['archive_origin'] = tail['archive_origin'][:19]
    return redirect(detail_url + ('?' + tail.urlencode() if tail else ''))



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
    if request.method != 'POST' or 'save_account_draft' not in request.POST:
        return post_form(request)

    form = BlogPostForm(request.POST, allow_incomplete=True)
    draft = None
    status = 200
    if form.is_valid():
        title, text = form.cleaned_data['title'], form.cleaned_data['text']
        if title or text:
            submission = form.cleaned_data['publish_key'] or uuid4()
            # A repeated save from one new-article form resumes that draft.
            draft_id = uuid5(NAMESPACE_URL, f'blog:account-draft:{request.user.pk}:{submission}')
            with transaction.atomic():
                draft, created = AccountDraft.objects.get_or_create(pk=draft_id, owner=request.user,
                                                                   defaults={'title': title, 'text': text})
                receipt = PublishRequest.objects.filter(owner=request.user, key=draft_id).first()
                if receipt is not None and created:
                    draft.delete()
            if receipt is not None:
                if receipt.post_id:
                    return redirect('blogs:detail', pk=receipt.post_id)
                status = 410
                form.add_error(None, '这份草稿对应的已发布文章已删除，请另写新文。')
            elif created or (draft.title == title and draft.text == text):
                messages.success(request, '账号草稿已保存。')
                return redirect('blogs:account_draft', draft_id=draft.pk)
            else:
                status = 409
                form.add_error(None, '这份草稿已保存且内容不同。请保留当前输入，再打开草稿核对。')
        else:
            form.add_error(None, '请填写标题或正文后再保存草稿。')
    return render(request, 'blogs/form.html', {'form': form, 'saved_draft': draft if status == 409 else None},
                  status=status)


@login_required
@require_GET
@never_cache
def account_drafts(request):
    drafts = AccountDraft.objects.filter(owner=request.user).order_by('-updated_at', 'pk')
    page = Paginator(drafts, ARCHIVE_PAGE_SIZE).get_page(request.GET.get('page'))
    return render(request, 'blogs/drafts.html', {'draft_page': page})

@login_required
@require_http_methods(['GET', 'POST'])
@never_cache
def account_draft(request, draft_id):
    owned = AccountDraft.objects.filter(owner=request.user, pk=draft_id)
    draft = owned.first()
    if draft is None:
        if request.method == 'POST':
            receipt = PublishRequest.objects.filter(owner=request.user, key=draft_id).first()
            if receipt is not None and receipt.post_id is not None:
                return redirect('blogs:detail', pk=receipt.post_id)
        raise Http404

    bound_data = request.POST if request.method == 'POST' else None
    saving = request.method == "POST" and "save_account_draft" in request.POST
    discarding = request.method == "POST" and "discard_account_draft" in request.POST
    form = BlogPostForm(bound_data, initial={'title': draft.title, 'text': draft.text},
                        allow_incomplete=saving or discarding, draft_revision=draft.revision)
    status = 200
    if request.method == 'POST' and form.is_valid():
        current = owned.filter(revision=form.cleaned_data['draft_revision'])
        if discarding:
            removed, _ = current.delete()
            if removed:
                messages.success(request, "账号草稿已丢弃。")
                return redirect("blogs:account_drafts")
        elif saving:
            if current.update(title=form.cleaned_data['title'], text=form.cleaned_data['text'],
                              revision=F('revision') + 1, updated_at=timezone.now()):
                messages.success(request, '账号草稿已保存。')
                return redirect('blogs:account_draft', draft_id=draft_id)
        else:
            with transaction.atomic():
                if current.update(revision=F('revision') + 1):
                    article, _ = publish_once(form.save(commit=False), request.user, draft_id)
                    if article is None:
                        transaction.set_rollback(True)
                        form.add_error(None, '此草稿对应的已发布文章已删除。请保留输入后另写新文。')
                        return render(request, 'blogs/form.html', {
                            'form': form, 'account_draft': draft,
                        }, status=410)
                    owned.delete()
                    messages.success(request, '文章已发布。')
                    return redirect(article)
            receipt = PublishRequest.objects.filter(owner=request.user, key=draft_id).first()
            if receipt is not None and receipt.post_id is not None:
                return redirect('blogs:detail', pk=receipt.post_id)
        status = 409
        form.add_error(None, '账号草稿已在别处修改或发布。请先保留当前输入，再打开最新草稿核对。')
    return render(request, 'blogs/form.html', {'form': form, 'account_draft': draft}, status=status)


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
