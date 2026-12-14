import logging
from Blog.logging import event_context
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
LOG = logging.getLogger('blog.events')

@require_http_methods(['GET', 'POST'])
def signup(request):
    if request.user.is_authenticated:
        return redirect('blogs:index')
    form = UserCreationForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save()
            login(request, user)
            LOG.info('account.created', extra=event_context(request, user_id=user.pk))
            messages.success(request, '账户已创建，现在可以发布文章了。')
            return redirect('blogs:index')
        LOG.warning('account.signup_invalid', extra=event_context(request, invalid_fields=sorted(form.errors)))
    return render(request, 'accounts/signup.html', {'form': form})
