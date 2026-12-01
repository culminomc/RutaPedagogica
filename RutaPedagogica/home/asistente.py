import re
import secrets
import unicodedata

from django.contrib.auth import get_user_model
from django.utils.html import escape
from django.utils.text import slugify
from wagtail.documents import get_document_model
from wagtail.images import get_image_model
from wagtail.models import Page

from home.models import AjustesSitio, ContenidoPage, HomePage
from home.permisos import PERFILES, asegurar_grupos
from home.uploads import es_video, get_max_upload_legible, validar_archivo

SESSION_KEY = "asistente_flujo"
User = get_user_model()

CHIPS_INICIO = [
    "Crear una página",
    "Subir imagen o video",
    "Administrar usuarios",
    "Editar la portada",
]

TAREAS = {
    "crear_pagina": {"nombre": "Crear página", "total": 3},
    "crear_usuario": {"nombre": "Crear usuario", "total": 2},
    "config_video": {"nombre": "Límite de videos", "total": 1},
}

COLORES = {
    "crema": "#fdf6e3",
    "negro": "#1a1a1a",
    "verde": "#38a169",
    "azul": "#0056b3",
    "rojo": "#e53e3e",
    "naranja": "#e06a12",
    "blanco": "#ffffff",
}
CAMPOS_COLOR = (
    ("fondo", "color_fondo", "fondo"),
    ("texto", "color_texto", "texto"),
    ("verde", "color_verde", "verde"),
    ("azul", "color_azul", "azul"),
    ("rojo", "color_rojo", "rojo"),
    ("acento", "color_acento", "acento"),
)

FRASES = (
    ("crear_pagina", ("crear una pagina", "crear pagina", "crear otra pagina", "nueva pagina", "agregar pagina")),
    ("crear_usuario", ("crear usuario", "nuevo usuario", "alta de usuario")),
    ("usuarios", ("administrar usuarios", "listar usuarios", "ver usuarios")),
    ("video", ("limite de videos", "limite de video", "tamano de video")),
    ("media", ("subir imagen o video", "subir imagen", "subir video", "subir archivo")),
    ("portada", ("editar la portada", "editar portada")),
    ("consulta", ("ver consultas", "consultas")),
    ("paginas", ("ver paginas", "listar paginas")),
)


def _norm(texto):
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _estado(request):
    base = {
        "flujo": "",
        "paso": 0,
        "datos": {},
        "pregunta": "",
        "chips_flujo": [],
        "ultima_pagina": None,
        "ultima_titulo": "",
        "archivo": None,
    }
    base.update(request.session.get(SESSION_KEY) or {})
    return base


def _guardar(request, estado):
    request.session[SESSION_KEY] = estado
    request.session.modified = True


def _cerrar_flujo(request):
    estado = _estado(request)
    estado["flujo"] = ""
    estado["paso"] = 0
    estado["datos"] = {}
    estado["pregunta"] = ""
    estado["chips_flujo"] = []
    _guardar(request, estado)
    return estado


def _recordar_pagina(request, page):
    estado = _estado(request)
    estado["ultima_pagina"] = page.id
    estado["ultima_titulo"] = page.title
    _guardar(request, estado)
    return estado


def _tarea_de(estado, pausada=False):
    meta = TAREAS.get(estado.get("flujo") or "")
    if not meta:
        return None
    return {
        "nombre": meta["nombre"],
        "paso": estado.get("paso") or 1,
        "total": meta["total"],
        "pausada": pausada,
    }


def _respuesta(request, texto, pasos=None, enlaces=None, chips=None, subir=False, tarea=None):
    estado = _estado(request)
    chips = CHIPS_INICIO if chips is None else chips
    if estado.get("flujo"):
        estado["pregunta"] = texto
        estado["chips_flujo"] = chips
        _guardar(request, estado)
        if tarea is None:
            tarea = _tarea_de(estado)
    return {
        "texto": texto,
        "pasos": pasos or [],
        "enlaces": enlaces or [],
        "chips": chips,
        "subir": subir,
        "tarea": tarea,
    }


def _es_cancelar(texto):
    n = _norm(texto)
    return n in {"cancelar", "cancela", "cancela", "salir del asistente", "menu", "inicio", "otra cosa"}


def _intencion_fuerte(texto):
    n = _norm(texto).strip()
    for intent, frases in FRASES:
        if any(n == frase or n.startswith(frase + " ") or n.startswith(frase + ":") for frase in frases):
            return intent
    return ""


def procesar(request, mensaje, archivo=None):
    if archivo is not None:
        return _subir_archivo(request, archivo, mensaje)

    texto = (mensaje or "").strip()
    if not texto:
        return _bienvenida(request)

    if _es_cancelar(texto):
        _cerrar_flujo(request)
        return _respuesta(request, "Listo, cerré la tarea en curso. ¿Qué hacemos ahora?")

    n = _norm(texto)
    if n in {"ponerlo en la portada", "usar en la portada"}:
        return _asignar_archivo(request, "portada")
    if n in {"ponerlo en la pagina", "ponerlo en la ultima pagina", "usarlo en la pagina"}:
        return _asignar_archivo(request, "ultima")
    if n in {"dejarlo en la biblioteca", "dejarlo ahi"}:
        estado = _estado(request)
        aviso = "Quedó en la biblioteca. No lo puse en ninguna página."
        if estado.get("flujo") and estado.get("pregunta"):
            return _respuesta(
                request,
                aviso + "\n\nSeguimos con la tarea:\n" + estado["pregunta"],
                chips=estado.get("chips_flujo") or ["Cancelar"],
            )
        return _respuesta(request, aviso, chips=["Ponerlo en la portada", "Crear una página"])

    estado = _estado(request)
    if estado.get("flujo"):
        intent = _intencion_fuerte(texto)
        if intent and intent != estado["flujo"]:
            nombre = TAREAS[estado["flujo"]]["nombre"]
            paso = estado.get("paso") or 1
            _cerrar_flujo(request)
            resp = _ejecutar(request, texto)
            resp["texto"] = f"Corté «{nombre}» en el paso {paso} y seguí con este pedido:\n\n" + resp["texto"]
            return resp
        if intent == estado["flujo"] and any(p in n for p in ("otra", "nueva", "nuevo")):
            _cerrar_flujo(request)
            return _ejecutar(request, texto)
        return _continuar(request, texto, _estado(request))

    if n in {"publicar", "publicar ahora", "publicarla", "publicarlo"}:
        return _publicar_ultima(request)

    return _ejecutar(request, texto)


def _bienvenida(request):
    estado = _estado(request)
    extra = ""
    if estado.get("ultima_titulo"):
        extra = f" La última página que toqué es «{estado['ultima_titulo']}»."
    return _respuesta(
        request,
        "Decime la tarea y la hago. Si ya traés los datos, no te los vuelvo a preguntar." + extra,
        pasos=[
            "«Crear una página sobre talleres. Bajada: para secundario. Texto: …»",
            "«Crear usuario ana.perez correo ana@escuela.edu.ar perfil carga»",
            "«Color de fondo a verde» o «límite de videos 500 MB»",
        ],
    )


def _ejecutar(request, texto):
    intent = _intencion_fuerte(texto)
    n = _norm(texto)
    if intent == "crear_pagina" or any(p in n for p in ("crear pagina", "nueva pagina", "agregar pagina")):
        return _iniciar_pagina(request, texto)
    if intent == "crear_usuario" or (("usuario" in n or "usuarios" in n) and any(p in n for p in ("crear", "nuevo", "alta"))):
        return _iniciar_usuario(request, texto)
    if intent == "usuarios" or n in {"usuarios", "permisos", "perfiles"}:
        if "listar" in n or "ver" in n or "quienes" in n:
            return _listar_usuarios(request)
        return _ayuda_usuarios(request)
    if intent == "video" or re.search(r"\d+\s*(mb|gb)\b", n):
        return _iniciar_video(request, texto)
    if intent == "consulta" or "consulta" in n:
        return _respuesta(
            request,
            "Las consultas del formulario público están en un solo lugar. Ahí marcás si ya las gestionaste.",
            enlaces=[{"label": "Abrir consultas", "url": "/admin/snippets/home/consulta/"}],
            chips=["Crear una página", "Editar la portada"],
        )
    if intent == "paginas":
        return _listar_paginas(request)
    if intent == "portada" or "portada" in n or _cambio_portada(texto):
        return _portada(request, texto)
    if intent == "media" or any(p in n for p in ("subir", "imagen", "video", "documento", "archivo", "multimedia")):
        return _ayuda_media(request)
    if "editar" in n or "modificar" in n:
        return _ayuda_editar(request, texto)
    baja = _desactivar_usuario(request, texto)
    if baja:
        return baja
    if n in {"ayuda", "que podes", "hola", "buenas", "hey", "buen dia"}:
        return _bienvenida(request)
    return _respuesta(
        request,
        "No ligué ese pedido con una tarea. Elegí una y la encadeno: creo, subo o publico, y te digo el paso que sigue.",
        chips=["Crear una página", "Subir imagen o video", "Administrar usuarios", "Editar la portada"],
    )


def _continuar(request, texto, estado):
    flujo = estado.get("flujo")
    if flujo == "crear_pagina":
        return _flujo_pagina(request, texto, estado)
    if flujo == "crear_usuario":
        return _flujo_usuario(request, texto, estado)
    if flujo == "config_video":
        return _flujo_video(request, texto)
    _cerrar_flujo(request)
    return _ejecutar(request, texto)


def _html_parrafos(texto):
    partes = [p.strip() for p in re.split(r"\n+", texto or "") if p.strip()]
    if not partes:
        return "<p></p>"
    return "".join(f"<p>{escape(p)}</p>" for p in partes)


def _extraer_pagina(texto):
    datos = {}
    crudo = (texto or "").strip()
    citado = re.search(r"[«\"]([^»\"]{2,180})[»\"]", crudo)
    if citado:
        datos["title"] = citado.group(1).strip()
    bajada = re.search(
        r"bajada\s*[:\-]\s*(.+?)(?=\s+(?:texto|contenido)\s*[:\-]|$)",
        crudo,
        re.I | re.S,
    )
    if bajada and bajada.group(1).strip(" ."):
        datos["intro"] = bajada.group(1).strip(" .")[:500]
    cuerpo = re.search(r"(?:texto|contenido)\s*[:\-]\s*(.+)$", crudo, re.I | re.S)
    if cuerpo and cuerpo.group(1).strip():
        datos["cuerpo"] = _html_parrafos(cuerpo.group(1).strip())
    if "title" not in datos:
        match = re.search(
            r"p[aá]gina(?:\s+nueva)?(?:\s+(?:sobre|de|llamada|titulada))?\s*(.*)$",
            crudo,
            re.I | re.S,
        )
        if match:
            resto = match.group(1).strip()
            resto = re.split(r"\s+bajada\s*[:\-]", resto, maxsplit=1, flags=re.I)[0]
            resto = re.split(r"\s+(?:texto|contenido)\s*[:\-]", resto, maxsplit=1, flags=re.I)[0]
            resto = resto.strip(" .")
            if resto and _norm(resto) not in {"una", "nueva", "la", "el"}:
                datos["title"] = resto[:180]
    return datos


def _texto_breve(titulo, intro=""):
    bajada = intro or f"Propuesta de {titulo} en Rutas Pedagógicas, Agencia de Innovación Fueguina."
    cuerpo = _html_parrafos(
        f"{titulo} forma parte de las Rutas Pedagógicas de Tierra del Fuego. "
        "En esta página se comparte la propuesta, a quién está dirigida y cómo participar."
    )
    return bajada[:500], cuerpo


def _iniciar_pagina(request, texto):
    datos = _extraer_pagina(texto)
    if datos.get("title") and (datos.get("cuerpo") or datos.get("intro")):
        if not datos.get("cuerpo"):
            _, datos["cuerpo"] = _texto_breve(datos["title"], datos.get("intro", ""))
        return _confirmar_pagina(request, datos)
    if datos.get("title"):
        _guardar(request, {**_estado(request), "flujo": "crear_pagina", "paso": 2, "datos": datos})
        return _respuesta(
            request,
            f"Título listo: «{datos['title']}».\n"
            "Escribí la bajada y el texto, o toco «Armar texto breve» y la dejo lista para publicar.\n"
            "También podés mandarlo junto: Bajada: … Texto: …",
            pasos=["1. Título listo", "2. Falta el texto", "3. Confirmar y publicar"],
            chips=["Armar texto breve", "Cancelar"],
        )
    _guardar(request, {**_estado(request), "flujo": "crear_pagina", "paso": 1, "datos": {}})
    return _respuesta(
        request,
        "Vamos a crear la página. Pasame el título, o todo junto:\n"
        "«Crear una página sobre talleres. Bajada: para secundario. Texto: la propuesta del taller.»",
        pasos=["1. Título", "2. Texto", "3. Publicar"],
        chips=["Cancelar"],
    )


def _confirmar_pagina(request, datos):
    _guardar(request, {**_estado(request), "flujo": "crear_pagina", "paso": 3, "datos": datos})
    return _respuesta(
        request,
        f"Dejé armada «{datos['title']}».\n"
        f"Bajada: {datos.get('intro') or 'sin bajada'}.\n"
        "Si está bien, la publico ahora. Si preferís revisarla, la guardo en borrador.",
        pasos=["1. Título listo", "2. Texto listo", "3. Falta tu ok"],
        chips=["Publicar", "Borrador", "Cancelar"],
    )


def _flujo_pagina(request, texto, estado):
    paso = estado.get("paso") or 1
    datos = dict(estado.get("datos") or {})
    if paso == 1:
        extra = _extraer_pagina(texto)
        if extra.get("title"):
            datos.update(extra)
        elif _norm(texto) not in {"armar texto breve", "texto breve"}:
            datos["title"] = texto.strip()[:180]
        if not datos.get("title"):
            return _respuesta(request, "Necesito un título para la página.", chips=["Cancelar"])
        if datos.get("cuerpo") or datos.get("intro"):
            if not datos.get("cuerpo"):
                _, datos["cuerpo"] = _texto_breve(datos["title"], datos.get("intro", ""))
            return _confirmar_pagina(request, datos)
        _guardar(request, {**estado, "paso": 2, "datos": datos})
        return _respuesta(
            request,
            f"Título listo: «{datos['title']}». Ahora el texto, o «Armar texto breve».",
            pasos=["1. Título listo", "2. Falta el texto", "3. Publicar"],
            chips=["Armar texto breve", "Cancelar"],
        )
    if paso == 2:
        if _norm(texto) in {"armar texto breve", "texto breve"}:
            datos["intro"], datos["cuerpo"] = _texto_breve(datos.get("title") or "Página", datos.get("intro", ""))
        else:
            extra = _extraer_pagina("pagina " + texto)
            if extra.get("intro"):
                datos["intro"] = extra["intro"]
            if extra.get("cuerpo"):
                datos["cuerpo"] = extra["cuerpo"]
            if not datos.get("cuerpo"):
                partes = re.split(r"(?<=\.)\s+", texto.strip(), maxsplit=1)
                datos["intro"] = (datos.get("intro") or partes[0])[:500]
                datos["cuerpo"] = _html_parrafos(partes[1] if len(partes) > 1 else texto.strip())
        return _confirmar_pagina(request, datos)
    if paso == 3:
        if _norm(texto) in {"publicar", "publicar ahora", "si", "sí", "ok", "dale", "confirmar"}:
            return _crear_pagina(request, datos, publicar=True)
        if "borrador" in _norm(texto):
            return _crear_pagina(request, datos, publicar=False)
        return _respuesta(
            request,
            "Para seguir, elegí Publicar o Borrador.",
            chips=["Publicar", "Borrador", "Cancelar"],
        )
    return _iniciar_pagina(request, texto)


def _crear_pagina(request, datos, publicar=True):
    home = HomePage.objects.first()
    if home is None:
        _cerrar_flujo(request)
        return _respuesta(request, "No encontré la portada. Abrí Páginas y creá primero el sitio raíz.")
    slug = slugify(datos["title"], allow_unicode=True) or "nueva-pagina"
    base = slug
    n = 2
    while Page.objects.filter(slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    page = ContenidoPage(
        title=datos["title"],
        slug=slug,
        intro=datos.get("intro") or "",
        cuerpo=datos.get("cuerpo") or "<p></p>",
        live=False,
    )
    home.add_child(instance=page)
    revision = page.save_revision(user=request.user)
    if publicar:
        revision.publish(user=request.user)
        estado_txt = "publicada"
    else:
        estado_txt = "guardada en borrador"
    _cerrar_flujo(request)
    _recordar_pagina(request, page)
    edit = f"/admin/pages/{page.id}/edit/"
    return _respuesta(
        request,
        f"La página «{page.title}» quedó {estado_txt}. "
        "Siguiente paso: sumale una imagen o un video y, si todavía es borrador, publicala.",
        pasos=[
            "Adjuntá el archivo en el clip, o abrí Imágenes / Documentos.",
            "Después tocá «Ponerlo en la página».",
            "Si quedó en borrador, tocá Publicar.",
        ],
        enlaces=[
            {"label": "Seguir editando", "url": edit},
            {"label": "Verla en el sitio", "url": page.url or "/"},
        ],
        chips=["Subir imagen o video", "Publicar", "Crear otra página"],
    )


def _listar_paginas(request):
    enlaces = []
    for page in Page.objects.exclude(depth=1).order_by("path")[:8]:
        enlaces.append({"label": page.title, "url": f"/admin/pages/{page.id}/edit/"})
    return _respuesta(
        request,
        "Estas son las páginas del sitio. Abrí una para editarla, o decime «crear una página sobre…».",
        enlaces=enlaces,
        chips=["Crear una página", "Editar la portada"],
    )


def _ayuda_editar(request, texto):
    n = _norm(texto)
    consulta = re.sub(r"^(editar|modificar|cambiar|abrir)\s+(la\s+)?(pagina\s+)?(de\s+)?", "", n).strip()
    if consulta and consulta not in {"pagina", "contenido", "textos"}:
        pagina = Page.objects.filter(title__icontains=consulta).order_by("-latest_revision_created_at").first()
        if pagina is None:
            especifica = Page.objects.exclude(depth=1).specific()
            for candidata in especifica:
                if consulta in _norm(candidata.title):
                    pagina = candidata
                    break
        if pagina is not None:
            _recordar_pagina(request, pagina)
            return _respuesta(
                request,
                f"Encontré «{pagina.title}». La dejo como página en curso: si subís un archivo, lo puedo poner ahí.",
                enlaces=[{"label": "Editar esta página", "url": f"/admin/pages/{pagina.id}/edit/"}],
                chips=["Subir imagen o video", "Publicar", "Ver páginas"],
            )
    home = HomePage.objects.first()
    enlaces = [{"label": "Todas las páginas", "url": "/admin/pages/"}]
    if home:
        enlaces.insert(0, {"label": "Editar la portada", "url": f"/admin/pages/{home.id}/edit/"})
    return _respuesta(
        request,
        "Abrí la página, cambiá los campos y pulsá Publicar. Si me decís el nombre, te llevo directo.",
        enlaces=enlaces,
        chips=["Editar la portada", "Ver páginas", "Crear una página"],
    )


def _cambio_portada(texto):
    n = _norm(texto)
    if re.search(r"color\s+de\s+\w+", n):
        return True
    return any(p in n for p in ("nombre del sitio", "marca", "color de fondo", "color de texto", "color verde", "color azul", "color rojo", "color de acento"))


def _valor_color(texto):
    match = re.search(r"#[0-9a-fA-F]{6}", texto or "")
    if match:
        return match.group(0).lower()
    n = _norm(texto)
    for nombre, hexa in COLORES.items():
        if re.search(rf"\b{nombre}\b", n):
            return hexa
    return ""


def _portada(request, texto):
    home = HomePage.objects.first()
    if home is None:
        return _respuesta(request, "No encontré la página de inicio.")
    n = _norm(texto)
    cambios = []
    borrador = home.get_latest_revision().as_object() if home.get_latest_revision() else home
    color = _valor_color(texto)
    if color:
        for frase, campo, etiqueta in CAMPOS_COLOR:
            if re.search(rf"color\s+(de\s+)?{frase}", n):
                setattr(borrador, campo, color)
                cambios.append(f"{etiqueta} {color}")
                break
    citado = re.search(r"[«\"]([^»\"]{2,180})[»\"]", texto or "")
    if citado and any(p in n for p in ("nombre del sitio", "marca", "titulo del sitio")):
        borrador.marca_titulo = citado.group(1).strip()[:80]
        cambios.append(f"nombre «{borrador.marca_titulo}»")
    elif "nombre del sitio" in n or "marca titulo" in n:
        resto = re.split(r"nombre del sitio\s*(a|es|:)?\s*", texto, maxsplit=1, flags=re.I)
        if len(resto) == 3 and resto[2].strip():
            borrador.marca_titulo = resto[2].strip(" .")[:80]
            cambios.append(f"nombre «{borrador.marca_titulo}»")
    if not cambios:
        _recordar_pagina(request, home)
        return _respuesta(
            request,
            "La portada se edita en Página de inicio. También lo hago desde acá. Por ejemplo: «color de fondo a verde» o «nombre del sitio a Rutas Pedagógicas».",
            enlaces=[{"label": "Abrir página de inicio", "url": f"/admin/pages/{home.id}/edit/"}],
            chips=["Color de fondo a verde", "Subir imagen o video", "Publicar"],
        )
    borrador.save_revision(user=request.user)
    _cerrar_flujo(request)
    _recordar_pagina(request, home)
    return _respuesta(
        request,
        "Actualicé la portada: " + ", ".join(cambios) + ". Todavía no se ve en el sitio público. El siguiente paso es publicarla.",
        enlaces=[{"label": "Revisar la portada", "url": f"/admin/pages/{home.id}/edit/"}],
        chips=["Publicar", "Editar la portada", "Subir imagen o video"],
    )


def _publicar_ultima(request):
    estado = _estado(request)
    if not estado.get("ultima_pagina"):
        return _respuesta(
            request,
            "Decime qué página publicar, o creá una y la publico al final.",
            enlaces=[{"label": "Páginas", "url": "/admin/pages/"}],
            chips=["Ver páginas", "Crear una página"],
        )
    page = Page.objects.filter(pk=estado["ultima_pagina"]).first()
    if page is None:
        return _respuesta(request, "La página que tenía en curso ya no está.")
    page = page.specific
    revision = page.get_latest_revision() or page.save_revision(user=request.user)
    revision.publish(user=request.user)
    return _respuesta(
        request,
        f"Publiqué «{page.title}». Ya se ve en el sitio.",
        enlaces=[
            {"label": "Ver en el sitio", "url": page.url or "/"},
            {"label": "Seguir editando", "url": f"/admin/pages/{page.id}/edit/"},
        ],
        chips=["Crear una página", "Subir imagen o video", "Editar la portada"],
    )


def _ayuda_media(request):
    return _respuesta(
        request,
        "Adjuntá la imagen o el video con el clip y lo subo ahora. "
        f"El tope de video es {get_max_upload_legible()}. "
        "Cuando termine, te ofrezco ponerlo en la última página o en la portada.",
        enlaces=[
            {"label": "Imágenes", "url": "/admin/images/"},
            {"label": "Documentos y videos", "url": "/admin/documents/"},
        ],
        chips=["Límite de videos", "Editar la portada"],
        subir=True,
    )


def _subir_archivo(request, archivo, titulo=""):
    error = validar_archivo(archivo)
    if error:
        return _respuesta(request, error, subir=True)
    nombre = archivo.name or "archivo"
    titulo = (titulo or "").strip() or nombre.rsplit(".", 1)[0]
    from wagtail.models import Collection

    coleccion = Collection.get_first_root_node()
    if nombre.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
        Image = get_image_model()
        obj = Image(title=titulo[:255], collection=coleccion)
        obj.file.save(nombre, archivo, save=True)
        url = f"/admin/images/{obj.id}/"
        tipo = "imagen"
    else:
        Document = get_document_model()
        obj = Document(title=titulo[:255], collection=coleccion)
        obj.file.save(nombre, archivo, save=True)
        url = f"/admin/documents/{obj.id}/"
        tipo = "video" if es_video(nombre) else "documento"
    estado = _estado(request)
    estado["archivo"] = {"tipo": tipo, "id": obj.id, "title": obj.title}
    _guardar(request, estado)
    chips = ["Ponerlo en la portada", "Dejarlo en la biblioteca"]
    if estado.get("ultima_pagina"):
        chips.insert(0, "Ponerlo en la página")
    texto = (
        f"Subí {tipo} «{obj.title}». Ya está en la biblioteca.\n"
        "Siguiente paso: lo pongo en la página en curso o en la portada."
    )
    if estado.get("flujo") and estado.get("pregunta"):
        texto += f"\n\nDespués seguimos con {TAREAS[estado['flujo']]['nombre']}: {estado['pregunta']}"
        chips = (estado.get("chips_flujo") or ["Cancelar"]) + chips[:2]
    return _respuesta(
        request,
        texto,
        enlaces=[{"label": f"Abrir {tipo}", "url": url}],
        chips=chips,
        subir=True,
    )


def _asignar_archivo(request, destino):
    estado = _estado(request)
    info = estado.get("archivo") or {}
    if not info:
        return _respuesta(request, "Primero adjuntá una imagen o un video con el clip.", subir=True)
    if destino == "portada":
        page = HomePage.objects.first()
    else:
        page = Page.objects.filter(pk=estado.get("ultima_pagina")).first()
        page = page.specific if page else None
    if page is None:
        return _respuesta(
            request,
            "No tengo una página en curso. Decime «editar la página de …» o «ponerlo en la portada».",
            chips=["Editar la portada", "Ver páginas"],
        )
    borrador = page.get_latest_revision().as_object() if page.get_latest_revision() else page
    if info["tipo"] == "imagen" and hasattr(borrador, "imagen_portada_id") and (destino == "portada" or not hasattr(borrador, "imagen_id")):
        borrador.imagen_portada_id = info["id"]
        donde = "la imagen de la portada"
    elif info["tipo"] == "imagen" and hasattr(borrador, "imagen_id"):
        borrador.imagen_id = info["id"]
        donde = "la imagen principal"
    elif info["tipo"] == "video" and hasattr(borrador, "video_archivo_id"):
        borrador.video_archivo_id = info["id"]
        donde = "el video"
    else:
        return _respuesta(
            request,
            f"«{page.title}» no tiene un campo directo para ese {info['tipo']}. Abrila y elegilo en el editor.",
            enlaces=[{"label": "Abrir la página", "url": f"/admin/pages/{page.id}/edit/"}],
        )
    borrador.save_revision(user=request.user)
    _recordar_pagina(request, page)
    return _respuesta(
        request,
        f"Puse «{info['title']}» en {donde} de «{page.title}». Falta publicarla para verla en el sitio.",
        enlaces=[{"label": "Revisar", "url": f"/admin/pages/{page.id}/edit/"}],
        chips=["Publicar", "Subir imagen o video"],
    )


def _ayuda_usuarios(request):
    asegurar_grupos()
    return _respuesta(
        request,
        "Hay tres perfiles: Administrador, Carga y Visor. "
        "Pasame los datos juntos y solo te pido confirmar. "
        "Ejemplo: «crear usuario ana.perez correo ana@escuela.edu.ar perfil carga».",
        pasos=[
            "Administrador: crea cuentas y administra todo.",
            "Carga: sube y publica páginas, imágenes y videos.",
            "Visor: consulta el panel, sin guardar cambios.",
        ],
        enlaces=[{"label": "Usuarios", "url": "/admin/users/"}],
        chips=["Crear usuario", "Listar usuarios"],
    )


def _listar_usuarios(request):
    filas = []
    for usuario in User.objects.order_by("username")[:20]:
        activo = "activo" if usuario.is_active else "desactivado"
        rol = "administrador" if usuario.is_superuser else ", ".join(g.name for g in usuario.groups.all()) or "sin perfil"
        filas.append(f"{usuario.username} · {rol} · {activo}")
    texto = "Usuarios del panel:\n" + "\n".join(filas) if filas else "Todavía no hay usuarios."
    return _respuesta(request, texto, enlaces=[{"label": "Administrar usuarios", "url": "/admin/users/"}], chips=["Crear usuario"])


def _extraer_usuario(texto):
    datos = {}
    crudo = texto or ""
    n = _norm(crudo)
    correo = re.search(r"[\w.+\-]+@[\w.\-]+\.[A-Za-z]{2,}", crudo)
    if correo:
        datos["email"] = correo.group(0)
    if "administrador" in n or re.search(r"\badmin\b", n):
        datos["perfil"] = "administrador"
    elif "visor" in n:
        datos["perfil"] = "visor"
    elif "carga" in n:
        datos["perfil"] = "carga"
    clave = re.search(r"(?:clave|contrasena|contraseña|password)\s*[:\-]?\s*(\S+)", crudo, re.I)
    if clave and len(clave.group(1)) >= 8:
        datos["password"] = clave.group(1)
    usuario = re.search(r"usuario\s+(\S+)", n)
    if usuario and "@" not in usuario.group(1):
        datos["username"] = usuario.group(1)
    return datos


def _fusionar_usuario(datos, texto):
    datos = dict(datos or {})
    datos.update({k: v for k, v in _extraer_usuario(texto).items() if v})
    n = _norm(texto)
    reservadas = {"confirmar", "cancelar", "publicar", "borrador", "si", "ok", "dale", "crear", "carga", "visor", "administrador", "admin"}
    if (
        not datos.get("username")
        and "crear usuario" not in n
        and "@" not in texto
        and n not in reservadas
        and not any(p in n for p in ("administrador", "visor", "carga", "correo", "perfil", "clave"))
    ):
        token = re.sub(r"\s+", "", texto)
        if token:
            datos["username"] = token
    if not datos.get("perfil"):
        if n in {"administrador", "admin"}:
            datos["perfil"] = "administrador"
        elif n == "visor":
            datos["perfil"] = "visor"
        elif n == "carga":
            datos["perfil"] = "carga"
    return datos


def _faltantes_usuario(datos):
    etiquetas = {"username": "nombre de usuario", "email": "correo", "perfil": "perfil (Administrador, Carga o Visor)"}
    return [etiquetas[k] for k in ("username", "email", "perfil") if not datos.get(k)]


def _iniciar_usuario(request, texto):
    if not request.user.is_superuser:
        return _respuesta(request, "Solo un administrador puede crear usuarios.")
    datos = _fusionar_usuario({}, texto)
    return _pedir_usuario(request, datos)


def _pedir_usuario(request, datos):
    aviso = ""
    if datos.get("username") and User.objects.filter(username__iexact=datos["username"]).exists():
        aviso = f"«{datos['username']}» ya existe. "
        datos["username"] = ""
    faltan = _faltantes_usuario(datos)
    if faltan:
        _guardar(request, {**_estado(request), "flujo": "crear_usuario", "paso": 1, "datos": datos})
        return _respuesta(
            request,
            aviso + "Para el alta me falta: " + ", ".join(faltan) + ".\n"
            "Podés mandarlo junto, por ejemplo: ana.perez correo ana@escuela.edu.ar perfil carga.",
            pasos=["1. Completar los datos que faltan", "2. Confirmar y crear"],
            chips=["Cancelar"],
        )
    if not datos.get("password"):
        datos["password"] = secrets.token_urlsafe(9)
    _guardar(request, {**_estado(request), "flujo": "crear_usuario", "paso": 2, "datos": datos})
    return _respuesta(
        request,
        f"Voy a crear {datos['username']} ({datos['email']}) como {datos['perfil']}.\n"
        f"Contraseña: {datos['password']}\n"
        "Confirmá y la cuenta queda lista. Copiá la contraseña ahora.",
        pasos=["1. Datos completos", "2. Falta confirmar"],
        chips=["Confirmar", "Cancelar"],
    )


def _flujo_usuario(request, texto, estado):
    datos = _fusionar_usuario(estado.get("datos") or {}, texto)
    if (estado.get("paso") or 1) >= 2 and _norm(texto) in {"confirmar", "si", "sí", "ok", "dale", "crear"}:
        return _crear_usuario(request, estado.get("datos") or datos)
    return _pedir_usuario(request, datos)


def _crear_usuario(request, datos):
    if not request.user.is_superuser:
        _cerrar_flujo(request)
        return _respuesta(request, "Solo un administrador puede crear usuarios.")
    if User.objects.filter(username__iexact=datos["username"]).exists():
        return _respuesta(request, "Ese usuario ya existe. Probá con otro nombre.", chips=["Cancelar"])
    grupos = asegurar_grupos()
    usuario = User.objects.create_user(
        username=datos["username"],
        email=datos.get("email") or "",
        password=datos["password"],
    )
    usuario.is_staff = True
    perfil = datos.get("perfil") or "carga"
    if perfil == "administrador":
        usuario.is_superuser = True
    usuario.save()
    grupo = grupos.get(perfil)
    if grupo:
        usuario.groups.add(grupo)
    _cerrar_flujo(request)
    return _respuesta(
        request,
        f"Creé a {usuario.username} con perfil {PERFILES.get(perfil, perfil)}. Ya puede entrar a /admin/.\n"
        f"Contraseña: {datos['password']}",
        enlaces=[{"label": "Ver usuarios", "url": "/admin/users/"}],
        chips=["Crear usuario", "Listar usuarios"],
    )


def _iniciar_video(request, texto=""):
    parsed = _parse_tamano(texto)
    if parsed and _norm(texto) not in {"limite de videos", "limite de video", "tamano de video"}:
        return _guardar_limite(request, *parsed)
    _guardar(request, {**_estado(request), "flujo": "config_video", "paso": 1, "datos": {}})
    return _respuesta(
        request,
        f"Hoy el máximo de video es {get_max_upload_legible()}. Escribí el nuevo tope, por ejemplo «500 MB» o «1 GB».",
        chips=["200 MB", "500 MB", "1 GB", "Cancelar"],
    )


def _flujo_video(request, texto):
    parsed = _parse_tamano(texto)
    if not parsed:
        return _respuesta(request, "No entendí el tamaño. Probá «200 MB» o «1 GB».", chips=["200 MB", "500 MB", "1 GB", "Cancelar"])
    return _guardar_limite(request, *parsed)


def _parse_tamano(texto):
    n = _norm(texto).replace(",", ".")
    match = re.search(r"(\d+(?:\.\d+)?)\s*(gb|mb|giga|mega)", n)
    if not match:
        return None
    valor = float(match.group(1))
    unidad = "GB" if match.group(2).startswith("g") else "MB"
    return (int(valor) if valor >= 1 else 1), unidad


def _guardar_limite(request, valor, unidad):
    if not request.user.is_superuser and not request.user.is_staff:
        return _respuesta(request, "No tenés permiso para cambiar este ajuste.")
    ajustes = AjustesSitio.load()
    ajustes.video_max_valor = valor
    ajustes.video_max_unidad = unidad
    ajustes.save()
    _cerrar_flujo(request)
    return _respuesta(
        request,
        f"Listo: máximo {valor} {unidad} por video. El siguiente video que subas ya usa este tope. "
        f"El techo del servidor sigue en {ajustes.techo_servidor_mb} MB.",
        enlaces=[{"label": "Ajustes de carga", "url": "/admin/settings/home/ajustessitio/"}],
        chips=["Subir imagen o video", "Crear una página"],
    )


def _desactivar_usuario(request, texto):
    n = _norm(texto)
    match = re.search(r"(desactivar|eliminar|borrar)\s+usuario\s+(\S+)", n)
    if not match:
        return None
    username = match.group(2)
    accion = match.group(1)
    if not request.user.is_superuser:
        return _respuesta(request, "Solo un administrador puede desactivar o borrar usuarios.")
    usuario = User.objects.filter(username__iexact=username).first()
    if usuario is None:
        return _respuesta(request, f"No encontré el usuario {username}.", chips=["Listar usuarios"])
    if usuario.pk == request.user.pk:
        return _respuesta(request, "No podés desactivarte a vos mismo.")
    if accion == "desactivar":
        usuario.is_active = False
        usuario.save()
        return _respuesta(request, f"{usuario.username} quedó desactivado y ya no puede entrar.", chips=["Listar usuarios"])
    usuario.delete()
    return _respuesta(request, f"Eliminé el usuario {username}.", chips=["Listar usuarios"])
