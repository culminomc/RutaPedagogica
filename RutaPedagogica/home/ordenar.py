"""Arma la lista ordenable a partir del contenido que ya estaba cargado."""


def _limpio(html):
    texto = (html or "").strip()
    if texto in {"<p></p>", "<p><br></p>", "<p><br/></p>"}:
        return ""
    return texto


def tuplas_de(imagen_id=None, imagen_tamano="grande", imagen_ancho=None, imagen_alto=None, imagen_alineacion="centro", video_id=None, video_tamano="completo", video_ancho=None, video_alto=None, video_alineacion="centro", video_url="", texto=""):
    piezas = []
    if imagen_id:
        piezas.append((
            "imagen",
            {
                "imagen": imagen_id,
                "imagen_tamano": imagen_tamano or "grande",
                "imagen_ancho": imagen_ancho,
                "imagen_alto": imagen_alto,
                "alineacion": imagen_alineacion or "centro",
            },
        ))
    if (video_url or "").strip():
        piezas.append(("enlace", {"url": video_url.strip()}))
    elif video_id:
        piezas.append((
            "video",
            {
                "video": video_id,
                "video_tamano": video_tamano or "completo",
                "video_ancho": video_ancho,
                "video_alto": video_alto,
                "alineacion": video_alineacion or "centro",
            },
        ))
    cuerpo = _limpio(texto)
    if cuerpo:
        piezas.append(("texto", cuerpo))
    return piezas
