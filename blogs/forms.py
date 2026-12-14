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
