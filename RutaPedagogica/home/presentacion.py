"""Tamaño de visualización. El archivo original no se modifica."""

from django import forms
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from wagtail.admin.panels import FieldPanel

from home.uploads import es_video

TAMANOS_IMAGEN = [
    ("original", "Original"),
    ("pequena", "Pequeña"),
    ("mediana", "Mediana"),
    ("grande", "Grande"),
    ("personalizado", "Personalizado"),
]

TAMANOS_VIDEO = [
    ("pequeno", "Pequeño"),
    ("mediano", "Mediano"),
    ("grande", "Grande"),
    ("completo", "Ancho completo"),
    ("personalizado", "Personalizado"),
]

_VALIDOS = {
    "imagen": {clave for clave, _texto in TAMANOS_IMAGEN},
    "video": {clave for clave, _texto in TAMANOS_VIDEO},
}
ALINEACIONES = [
    ("izquierda", "Izquierda"),
    ("centro", "Centro"),
    ("derecha", "Derecha"),
]

_DEFECTO = {"imagen": "grande", "video": "completo"}
_MENSAJE_MEDIDA = "Usá un número entre 40 y 2400."


def campo_tamano(tipo):
    if tipo == "video":
        return models.CharField(
            "tamaño del video",
            max_length=20,
            choices=TAMANOS_VIDEO,
            default="completo",
            help_text=(
                "Define el ancho en la página. El video conserva su proporción: "
                "no se recorta ni se estira. El archivo original no cambia."
            ),
        )
    return models.CharField(
        "tamaño de la imagen",
        max_length=20,
        choices=TAMANOS_IMAGEN,
        default="grande",
        help_text=(
            "Define cómo se muestra. Original usa el tamaño real. "
            "El archivo original no se recorta ni se recomprime."
        ),
    )


def campo_ancho():
    return models.PositiveIntegerField(
        "ancho (px)",
        null=True,
        blank=True,
        validators=[
            MinValueValidator(40, _MENSAJE_MEDIDA),
            MaxValueValidator(2400, _MENSAJE_MEDIDA),
        ],
        help_text="Solo con Personalizado. En el celular no pasa el ancho de la pantalla.",
    )


def campo_alineacion():
    return models.CharField(
        "alineación",
        max_length=20,
        choices=ALINEACIONES,
        default="centro",
        help_text="Si el contenido es más angosto que la página, se apoya a la izquierda, al centro o a la derecha.",
    )


def campo_alto():
    return models.PositiveIntegerField(
        "alto máximo (px)",
        null=True,
        blank=True,
        validators=[
            MinValueValidator(40, _MENSAJE_MEDIDA),
            MaxValueValidator(2400, _MENSAJE_MEDIDA),
        ],
        help_text="Opcional. Si no entra, se reduce y la proporción se mantiene.",
    )


class SelectorTamano(forms.Select):
    def __init__(self, tipo, *args, **kwargs):
        attrs = dict(kwargs.pop("attrs", {}))
        attrs["data-rp-tamano"] = tipo
        super().__init__(*args, attrs=attrs, **kwargs)


def paneles_imagen(campo):
    return [
        FieldPanel(campo),
        FieldPanel(f"{campo}_tamano", widget=SelectorTamano("imagen")),
        FieldPanel(f"{campo}_ancho", classname="rp-medida"),
        FieldPanel(f"{campo}_alto", classname="rp-medida"),
        FieldPanel(f"{campo}_alineacion"),
    ]


def paneles_video(campo="video_archivo"):
    return [
        FieldPanel(campo),
        FieldPanel(f"{campo}_tamano", widget=SelectorTamano("video")),
        FieldPanel(f"{campo}_ancho", classname="rp-medida"),
        FieldPanel(f"{campo}_alto", classname="rp-medida"),
        FieldPanel(f"{campo}_alineacion"),
    ]


def medida(valor):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None
    if numero < 40:
        return None
    return min(numero, 2400)


def normalizar(tamano, tipo):
    valor = (tamano or "").strip()
    if valor in _VALIDOS[tipo]:
        return valor
    return _DEFECTO[tipo]


def clase_marco(tamano, tipo):
    return f"rp-marco rp-marco--{normalizar(tamano, tipo)}"


def clase_alineacion(valor):
    if valor not in {"izquierda", "centro", "derecha"}:
        valor = "centro"
    return f"rp-alinea--{valor}"


def estilo_marco(tamano, ancho, alto, tipo):
    if normalizar(tamano, tipo) != "personalizado":
        return ""
    px = medida(ancho) or 640
    partes = [f"--rp-ancho:{px}px"]
    alto_px = medida(alto)
    if alto_px:
        partes.append(f"--rp-alto:{alto_px}px")
    return ";".join(partes)


def _spec_imagen(tamano, ancho, alto):
    valor = normalizar(tamano, "imagen")
    if valor == "original":
        return None
    if valor == "personalizado":
        px = medida(ancho) or 960
        alto_px = medida(alto) or px
        return f"max-{min(px * 2, 2400)}x{min(alto_px * 2, 2400)}"
    return {
        "pequena": "max-640x640",
        "mediana": "max-1280x1280",
        "grande": "max-1920x1920",
    }[valor]


def contexto_imagen(imagen, tamano, ancho, alto):
    vacio = {"url": "", "width": "", "height": "", "marco": "", "estilo": ""}
    if not imagen:
        return vacio
    try:
        spec = _spec_imagen(tamano, ancho, alto)
        if spec:
            foto = imagen.get_rendition(spec)
            url, width, height = foto.url, foto.width, foto.height
        else:
            url, width, height = imagen.file.url, imagen.width, imagen.height
    except Exception:
        return vacio
    return {
        "url": url,
        "width": width or "",
        "height": height or "",
        "marco": clase_marco(tamano, "imagen"),
        "estilo": estilo_marco(tamano, ancho, alto, "imagen"),
    }


def contexto_video(archivo, tamano, ancho, alto):
    vacio = {"url": "", "marco": "", "estilo": ""}
    if not archivo:
        return vacio
    try:
        url = archivo.url
    except Exception:
        return vacio
    return {
        "url": url,
        "marco": clase_marco(tamano, "video"),
        "estilo": estilo_marco(tamano, ancho, alto, "video"),
    }


@require_GET
def vista_previa_documento(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"ok": False}, status=403)
    try:
        documento_id = int(request.GET.get("id") or 0)
    except (TypeError, ValueError):
        return JsonResponse({"ok": False}, status=400)
    from wagtail.documents import get_document_model

    documento = get_document_model().objects.filter(pk=documento_id).first()
    if not documento:
        return JsonResponse({"ok": False}, status=404)
    nombre = documento.title or ""
    if not es_video(getattr(documento, "filename", "") or ""):
        return JsonResponse({"ok": True, "video": False, "nombre": nombre})
    try:
        url = documento.url
    except Exception:
        return JsonResponse({"ok": False}, status=404)
    return JsonResponse({"ok": True, "video": True, "url": url, "nombre": nombre})
