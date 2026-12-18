import re
from django import template

register = template.Library()


@register.filter
def article_excerpt(text):
    """短文保留全文，长文优先取完整段落；返回普通字符串，由模板转义。"""
    text = str(text)
    if len(text) <= 280:
        return text
    paragraphs = re.split(r'\n\s*\n', text.replace('\r\n', '\n'))
    selected = []
    for paragraph in paragraphs:
        if len('\n\n'.join(selected + [paragraph])) > 200:
            break
        selected.append(paragraph)
    if selected:
        return '\n\n'.join(selected)
    head = text[:200]
    stop = max((head.rfind(mark) for mark in '。！？.!?'), default=-1)
    return head[:stop + 1] if stop >= 79 else head + '…'
