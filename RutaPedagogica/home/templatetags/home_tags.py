from django import template

from home.presentacion import clase_alineacion, contexto_imagen, contexto_video
from home.uploads import es_video

register = template.Library()


@register.filter
def es_video_doc(documento):
    if not documento:
        return False
    return es_video(getattr(documento, "filename", "") or "")


@register.inclusion_tag("home/includes/marco_imagen.html")
def imagen_publica(imagen, tamano="grande", ancho=None, alto=None, alt="", clase="", eager="", alineacion="centro"):
    datos = contexto_imagen(imagen, tamano, ancho, alto)
    datos["alt"] = alt or ""
    datos["clase"] = f"{clase_alineacion(alineacion)} {clase or ''}".strip()
    datos["eager"] = str(eager).lower() in ("1", "true", "si", "sí", "yes")
    return datos


@register.inclusion_tag("home/includes/marco_video.html")
def video_publico(archivo, tamano="completo", ancho=None, alto=None, titulo="", clase="", alineacion="centro"):
    datos = contexto_video(archivo, tamano, ancho, alto)
    datos["titulo"] = titulo or ""
    datos["clase"] = f"{clase_alineacion(alineacion)} {clase or ''}".strip()
    return datos
