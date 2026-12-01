from django.template.defaultfilters import filesizeformat

VIDEO_EXTENSIONS = {"mp4", "webm", "mov", "mkv", "avi", "m4v"}
VIDEO_CONTENT_TYPES = {
    "mp4": "video/mp4",
    "m4v": "video/mp4",
    "webm": "video/webm",
    "mov": "video/quicktime",
    "mkv": "video/x-matroska",
    "avi": "video/x-msvideo",
}


def get_ajustes():
    try:
        from home.models import AjustesSitio

        return AjustesSitio.load()
    except Exception:
        return None


def get_max_upload_bytes():
    ajustes = get_ajustes()
    if ajustes:
        return ajustes.video_max_bytes()
    return 200 * 1024 * 1024


def get_max_upload_legible():
    ajustes = get_ajustes()
    if ajustes:
        return ajustes.video_max_legible()
    return "200 MB"


def extension_de(nombre):
    partes = (nombre or "").rsplit(".", 1)
    if len(partes) != 2:
        return ""
    return partes[1].lower()


def es_video(nombre):
    return extension_de(nombre) in VIDEO_EXTENSIONS


def tipo_de_video(nombre):
    return VIDEO_CONTENT_TYPES.get(extension_de(nombre), "")


def validar_archivo(archivo):
    """Devuelve un mensaje de error o None."""
    if archivo is None:
        return None
    max_bytes = get_max_upload_bytes()
    if archivo.size and archivo.size > max_bytes:
        return (
            f"El archivo pesa {filesizeformat(archivo.size)}. "
            f"El máximo configurado es {get_max_upload_legible()} "
            f"({filesizeformat(max_bytes)})."
        )
    return None
