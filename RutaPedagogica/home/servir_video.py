"""Entrega los videos para que el navegador los reproduzca, no solo los descargue."""

import os
import re

from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404

from home.uploads import es_video, tipo_de_video


class _Trozo:
    """Lee solo el tramo que pidió el reproductor."""

    def __init__(self, ruta, inicio, largo):
        self._archivo = open(ruta, "rb")
        self._archivo.seek(inicio)
        self._resto = largo

    def read(self, n=-1):
        if self._resto <= 0:
            return b""
        if n is None or n < 0 or n > self._resto:
            n = self._resto
        datos = self._archivo.read(n)
        self._resto -= len(datos)
        return datos

    def close(self):
        self._archivo.close()


def _respuesta(request, ruta, tipo):
    tamano = os.path.getsize(ruta)
    rango = (request.headers.get("Range") or "").strip()
    coincidencia = re.fullmatch(r"bytes=(\d*)-(\d*)", rango)
    if not coincidencia or tamano <= 0:
        respuesta = FileResponse(open(ruta, "rb"), content_type=tipo)
        respuesta["Accept-Ranges"] = "bytes"
        respuesta["Content-Disposition"] = "inline"
        return respuesta

    inicio_txt, fin_txt = coincidencia.groups()
    if inicio_txt == "":
        cantidad = int(fin_txt or "0")
        inicio = max(tamano - cantidad, 0)
        fin = tamano - 1
    else:
        inicio = int(inicio_txt)
        fin = int(fin_txt) if fin_txt else tamano - 1
    fin = min(fin, tamano - 1)
    if inicio >= tamano or inicio > fin:
        respuesta = HttpResponse(status=416)
        respuesta["Content-Range"] = f"bytes */{tamano}"
        return respuesta

    largo = fin - inicio + 1
    respuesta = FileResponse(_Trozo(ruta, inicio, largo), status=206, content_type=tipo)
    respuesta["Content-Length"] = str(largo)
    respuesta["Content-Range"] = f"bytes {inicio}-{fin}/{tamano}"
    respuesta["Accept-Ranges"] = "bytes"
    respuesta["Content-Disposition"] = "inline"
    return respuesta


def vista_documento(request, document_id, document_filename):
    from wagtail.documents import get_document_model
    from wagtail.documents.views.serve import serve

    documento = get_object_or_404(get_document_model(), id=document_id)
    if documento.filename != document_filename:
        raise Http404("Este documento no coincide con el nombre pedido.")
    respuesta = respuesta_si_es_video(documento, request)
    if respuesta is not None:
        return respuesta
    return serve(request, document_id, document_filename)


def respuesta_si_es_video(documento, request):
    nombre = getattr(documento, "filename", "") or ""
    tipo = tipo_de_video(nombre)
    if not es_video(nombre) or not tipo:
        return None
    try:
        restricciones = list(documento.collection.get_view_restrictions())
    except Exception:
        return None
    for restriccion in restricciones:
        if not restriccion.accept_request(request):
            return None
    try:
        ruta = documento.file.path
    except Exception:
        return None
    if not ruta or not os.path.isfile(ruta):
        return None
    return _respuesta(request, ruta, tipo)
