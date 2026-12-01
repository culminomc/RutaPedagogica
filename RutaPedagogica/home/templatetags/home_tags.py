from django import template

from home.uploads import es_video

register = template.Library()


@register.filter
def es_video_doc(documento):
    if not documento:
        return False
    return es_video(getattr(documento, "filename", "") or "")
