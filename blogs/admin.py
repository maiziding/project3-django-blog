from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import AdminSplitDateTime
from django.utils import timezone

from .models import BlogPost


class BackfillPostForm(forms.ModelForm):
    archive_date = forms.SplitDateTimeField(
        label="补录发布时间", required=False, widget=AdminSplitDateTime,
        help_text="留空时使用现在的时间。补录旧文时，可填写该文原来的发布时间。",
    )

    def clean_archive_date(self):
        date = self.cleaned_data["archive_date"]
        if date is not None and date > timezone.now():
            raise forms.ValidationError("补录时间不能晚于现在。")
        return date


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ['title', 'owner', 'date_added', 'date_modified', 'is_demo']
    list_filter = ['date_added', 'owner', 'is_demo']
    search_fields = ['title', 'text', 'owner__username']
    readonly_fields = ['date_added', 'date_modified', 'revision']
    list_select_related = ['owner']

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = BackfillPostForm
        return super().get_form(request, obj, **kwargs)

    def save_model(self, request, obj, form, change):
        if not change and form.cleaned_data["archive_date"] is not None:
            obj.date_added = form.cleaned_data["archive_date"]
        super().save_model(request, obj, form, change)
