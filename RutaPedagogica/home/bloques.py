"""Bloques que se arrastran para armar el contenido de una página."""

from wagtail import blocks
from wagtail.documents.blocks import DocumentChooserBlock
from wagtail.fields import StreamField
from wagtail.images.blocks import ImageChooserBlock

from home.presentacion import ALINEACIONES, TAMANOS_IMAGEN, TAMANOS_VIDEO, SelectorTamano

FEATURES = ["h2", "h3", "bold", "italic", "ol", "ul", "link", "document-link", "image", "embed"]
AYUDA = (
    "Agregá texto, imágenes y videos. Arrastrá cada bloque para cambiarlo de lugar. "
    "El tamaño y la alineación se eligen dentro del bloque. "
    "No hace falta volver a subir el archivo. En el celular el contenido se acomoda al ancho de la pantalla."
)


class TextoBloque(blocks.RichTextBlock):
    def __init__(self, **kwargs):
        kwargs.setdefault("features", FEATURES)
        kwargs.setdefault("label", "Texto")
        super().__init__(**kwargs)

    class Meta:
        icon = "pilcrow"
        label = "Texto"
        template = "home/blocks/texto.html"


class ImagenBloque(blocks.StructBlock):
    imagen = ImageChooserBlock(label="imagen")
    imagen_tamano = blocks.ChoiceBlock(
        choices=TAMANOS_IMAGEN,
        default="grande",
        label="tamaño de la imagen",
        help_text="El archivo original no se modifica.",
        widget=SelectorTamano("imagen"),
    )
    imagen_ancho = blocks.IntegerBlock(
        required=False,
        min_value=40,
        max_value=2400,
        label="ancho (px)",
        form_classname="rp-medida",
    )
    imagen_alto = blocks.IntegerBlock(
        required=False,
        min_value=40,
        max_value=2400,
        label="alto máximo (px)",
        form_classname="rp-medida",
    )
    alineacion = blocks.ChoiceBlock(
        choices=ALINEACIONES,
        default="centro",
        required=False,
        label="alineación",
    )

    class Meta:
        icon = "image"
        label = "Imagen"
        template = "home/blocks/imagen.html"


class VideoBloque(blocks.StructBlock):
    video = DocumentChooserBlock(label="video")
    video_tamano = blocks.ChoiceBlock(
        choices=TAMANOS_VIDEO,
        default="completo",
        label="tamaño del video",
        help_text="El video conserva su proporción.",
        widget=SelectorTamano("video"),
    )
    video_ancho = blocks.IntegerBlock(
        required=False,
        min_value=40,
        max_value=2400,
        label="ancho (px)",
        form_classname="rp-medida",
    )
    video_alto = blocks.IntegerBlock(
        required=False,
        min_value=40,
        max_value=2400,
        label="alto máximo (px)",
        form_classname="rp-medida",
    )
    alineacion = blocks.ChoiceBlock(
        choices=ALINEACIONES,
        default="centro",
        required=False,
        label="alineación",
    )

    class Meta:
        icon = "media"
        label = "Video"
        template = "home/blocks/video.html"


class EnlaceVideoBloque(blocks.StructBlock):
    url = blocks.URLBlock(label="enlace de YouTube o Vimeo")

    class Meta:
        icon = "link"
        label = "YouTube o Vimeo"
        template = "home/blocks/enlace_video.html"


class PiezasStreamBlock(blocks.StreamBlock):
    texto = TextoBloque()
    imagen = ImagenBloque()
    video = VideoBloque()
    enlace = EnlaceVideoBloque()

    class Meta:
        form_classname = "rp-piezas"
        required = False


def campo_piezas(etiqueta):
    return StreamField(
        PiezasStreamBlock(),
        blank=True,
        null=True,
        default=list,
        verbose_name=etiqueta,
        help_text=AYUDA,
        use_json_field=True,
    )
