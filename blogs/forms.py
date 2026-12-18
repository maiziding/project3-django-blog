from django import forms
from .models import BlogPost

class BlogPostForm(forms.ModelForm):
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
    kind = forms.ChoiceField(label='文章类型', required=False, choices=[
        ('all', '全部文章'), ('normal', '普通博文'), ('demo', '实验示例')])
    scope = forms.ChoiceField(label='作者范围', required=False, choices=[
        ('all', '所有作者'), ('mine', '我的文章')])
