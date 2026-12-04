from django import template

from apps.tro_ly import giong

register = template.Library()


@register.simple_tag
def nghe_duoc():
    """True khi máy chủ có mô hình nhận giọng nói (hiện nút micro)."""
    return giong.san_sang()
