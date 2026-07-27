import re

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

IMG_LINK_RE = re.compile(r'<a[^>]*>\s*<img[^>]*>\s*</a>', re.I | re.S)
IMG_TAG_RE = re.compile(r'<img[^>]*>', re.I | re.S)
FIGURE_RE = re.compile(r'<figure[^>]*>.*?</figure>', re.I | re.S)
VIDEO_RE = re.compile(r'<video[^>]*>.*?</video>', re.I | re.S)
SOURCE_RE = re.compile(r'<source[^>]*>', re.I | re.S)


@register.filter(is_safe=True)
def clean_description(value):
    """Remove embedded images and similar media from HTML game descriptions."""
    if value is None:
        return ''

    html = str(value)
    html = IMG_LINK_RE.sub('', html)
    html = IMG_TAG_RE.sub('', html)
    html = FIGURE_RE.sub('', html)
    html = VIDEO_RE.sub('', html)
    html = SOURCE_RE.sub('', html)
    return mark_safe(html)
