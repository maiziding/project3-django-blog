from uuid import uuid4

from django import forms
from django.core import signing
from .models import BlogPost


VERSION_SALT = 'blogs.edit-version.v1'

def article_version(post):
    return signing.dumps({'id': post.pk, 'owner': post.owner_id, 'revision': post.revision}, salt=VERSION_SALT)

def read_version(value, post):
    try:
        data = signing.loads(value, salt=VERSION_SALT)
        if (data['id'] != post.pk or data['owner'] != post.owner_id
                or type(data['revision']) is not int or data['revision'] < 1):
            raise ValueError
        return data['revision']
    except (signing.BadSignature, KeyError, ValueError, TypeError):
        raise forms.ValidationError('编辑凭据无效，请保留输入并重新打开文章。')

class BlogPostForm(forms.ModelForm):
    version = forms.CharField(widget=forms.HiddenInput, required=False)
    publish_key = forms.UUIDField(widget=forms.HiddenInput, required=False, initial=uuid4)

    def __init__(self, *args, allow_incomplete=False, draft_revision=None, **kwargs):
        super().__init__(*args, **kwargs)
        if allow_incomplete:
            self.fields['title'].required = False
            self.fields['text'].required = False
        if draft_revision is not None:
            self.fields['draft_revision'] = forms.IntegerField(
                min_value=1, initial=draft_revision, widget=forms.HiddenInput,
                error_messages={'required': '缺少草稿版本，请重新打开草稿。'},
            )
        if self.instance.pk:
            self.fields.pop('publish_key')
            self.fields['version'].required = True
            self.fields['version'].error_messages['required'] = '缺少编辑凭据，请保留输入并重新打开文章。'
            self.initial['version'] = article_version(self.instance)
        else:
            self.fields.pop('version')
            if draft_revision is not None:
                self.fields.pop('publish_key')

    def clean_version(self):
        return read_version(self.cleaned_data['version'], self.instance)

    class Meta:
        model = BlogPost
        # 作者和时间由服务端管理，不接受浏览器传入的值。
        fields = ['title', 'text']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': '给这篇文章起个名字'}),
            'text': forms.Textarea(attrs={'rows': 14, 'placeholder': '从这里开始写正文……'}),
        }
        help_texts = {'title': '最多 160 个字符。', 'text': '最多 20,000 个字符，支持分段。'}


class BlogSearchForm(forms.Form):
    q = forms.CharField(label='搜索博文', max_length=100, required=False,
                        widget=forms.TextInput(attrs={'type': 'search', 'placeholder': '搜索标题或正文'}))
    month = forms.DateField(
        label='归档月份', input_formats=['%Y-%m'], required=False,
        widget=forms.DateInput(format='%Y-%m', attrs={'type': 'month'}),
        error_messages={'invalid': '请输入有效月份，例如 2026-12。'},
    )
    kind = forms.ChoiceField(label='文章类型', required=False, choices=[
        ('all', '全部文章'), ('normal', '普通博文'), ('demo', '实验示例')])
    scope = forms.ChoiceField(label='作者范围', required=False, choices=[
        ('all', '所有作者'), ('mine', '我的文章')])


class BlogDeleteForm(forms.Form):
    version = forms.CharField(widget=forms.HiddenInput)
    confirm = forms.BooleanField(label='我确认删除这篇文章，删除后无法恢复。', required=True,
        error_messages={'required': '请先勾选确认，再删除文章。'})

    def __init__(self, *args, post, **kwargs):
        self.post = post
        super().__init__(*args, label_suffix='', **kwargs)
        self.initial['version'] = article_version(post)

    def clean_version(self):
        return read_version(self.cleaned_data['version'], self.post)
