from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('blogs', '0002_blogpost_is_demo')]
    operations = [
        migrations.AddField(model_name='blogpost', name='date_modified',
            field=models.DateTimeField('最后修改时间', null=True, blank=True, editable=False)),
        migrations.AddField(model_name='blogpost', name='revision',
            field=models.PositiveBigIntegerField('修订版本', default=1, editable=False)),
    ]
