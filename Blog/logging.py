"""结构化动作日志：保留定位信息，对已知请求值脱敏。"""
import json
import logging
from datetime import datetime, timezone

SENSITIVE_FIELDS = {'title', 'text', 'password', 'password1', 'password2', 'csrfmiddlewaretoken'}

def event_context(request, post_id=None, **extra):
    """只取路由名和编号，不复制查询串、请求正文或完整请求对象到 JSON。"""
    if request is None:
        return extra
    user = getattr(request, 'user', None)
    return {
        'request': request,  # 格式化时仅用于脱敏，不序列化。
        'method': request.method,
        'route': getattr(getattr(request, 'resolver_match', None), 'view_name', None),
        'user_id': user.pk if user and user.is_authenticated else None,
        'post_id': post_id, **extra,
    }

def redact(text, request):
    if request is None:
        return text
    try:
        values = []
        for data in (request.POST, request.GET):
            for key in SENSITIVE_FIELDS:
                values.extend(value for value in data.getlist(key) if value.strip())
        values.extend(value for value in request.COOKIES.values() if value)
        authorization = request.META.get('HTTP_AUTHORIZATION', '')
        if authorization:
            values.extend([authorization, authorization.split()[-1]])
        # 同时覆盖原文与异常消息中常见的转义形式；先处理长值避免部分替换。
        variants = set()
        for value in values:
            variants.update([value, repr(value)[1:-1], json.dumps(value)[1:-1]])
        for value in sorted(variants, key=len, reverse=True):
            if value:
                text = text.replace(value, '[REDACTED]')
        return text
    except Exception:
        # 请求解析本身可能失败；此时不让日志再次抛错，也不输出未检查的详情。
        return '[details withheld: request values could not be inspected]'

class EventFormatter(logging.Formatter):
    def format(self, record):
        request = getattr(record, 'request', None)
        row = {
            'timestamp_utc': datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            'level': record.levelname,
            'event': redact(record.getMessage(), request),
        }
        for name in ('user_id', 'post_id', 'status_code', 'method', 'route', 'invalid_fields'):
            if hasattr(record, name):
                row[name] = getattr(record, name)
        if record.exc_info:
            row['traceback'] = redact(self.formatException(record.exc_info), request)
        return json.dumps(row, ensure_ascii=False)
