import re
import unicodedata

from home.models import HomePage

SESSION_KEY = "guia_visitante"

PASOS = [
    {
        "ancla": "inicio",
        "titulo": "La bienvenida",
        "texto": (
            "Arriba está el nombre del programa y, debajo, la presentación. "
            "Ahí se cuenta que Rutas Pedagógicas acompaña a las escuelas de Tierra del Fuego "
            "con propuestas de videojuegos, datos e inteligencia artificial, y biotecnología."
        ),
    },
    {
        "ancla": "rutas",
        "titulo": "Las 3 rutas",
        "texto": (
            "Son tres caminos. El rojo es la industria del videojuego. "
            "El azul es ciencia de datos e inteligencia artificial. "
            "El verde es biotecnología y bioeconomía. Cada tarjeta abre su página completa."
        ),
    },
    {
        "ancla": "niveles",
        "titulo": "Los niveles",
        "texto": (
            "Las propuestas están pensadas para Nivel Inicial, Nivel Primario y Nivel Secundario. "
            "Una misma ruta cambia de actividad según la edad."
        ),
    },
    {
        "ancla": "impacto",
        "titulo": "El impacto",
        "texto": (
            "En esta parte se ven las cifras del territorio: rutas, docentes y estudiantes "
            "en Ushuaia, Tolhuin y Río Grande."
        ),
    },
    {
        "ancla": "escuelas",
        "titulo": "Las escuelas",
        "texto": (
            "Acá podés buscar una escuela por ciudad. Están agrupadas en Ushuaia, Tolhuin y Río Grande, "
            "con la ruta en la que participa cada una."
        ),
    },
    {
        "ancla": "galeria",
        "titulo": "La galería",
        "texto": (
            "La galería muestra las jornadas y los testimonios de docentes y estudiantes. "
            "Si hay un video cargado, se reproduce en esa misma sección."
        ),
    },
    {
        "ancla": "biblioteca",
        "titulo": "La biblioteca",
        "texto": (
            "Ahí están los manuales, las guías y el acceso al Campus Virtual de Educación Digital. "
            "También está la guía para defender un proyecto en cinco minutos."
        ),
    },
    {
        "ancla": "contacto",
        "titulo": "El contacto",
        "texto": (
            "Al final podés escribir al equipo. El formulario pide nombre, ciudad, correo, escuela y el mensaje. "
            "No hace falta tener usuario para enviarlo."
        ),
    },
]


def _norm(texto):
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(caracter for caracter in texto if unicodedata.category(caracter) != "Mn")


def _correo():
    try:
        portada = HomePage.objects.first()
    except Exception:
        portada = None
    if portada and portada.email:
        return portada.email
    return "rutaspedagogicas@aif.gob.ar"


def _estado(request):
    return request.session.get(SESSION_KEY) or {"activo": False, "paso": 0}


def _guardar(request, estado):
    request.session[SESSION_KEY] = estado
    request.session.modified = True


def _respuesta(texto, pasos=None, enlaces=None, chips=None, ancla="", tarea=None):
    return {
        "texto": texto,
        "pasos": pasos or [],
        "enlaces": enlaces or [],
        "chips": chips or ["Mostrame la página", "Las 3 rutas", "Cómo contacto"],
        "ir": f"#{ancla}" if ancla else "",
        "tarea": tarea,
    }


def _tarea(paso):
    return {"nombre": "Recorrido", "paso": paso + 1, "total": len(PASOS)}


def _bienvenida(contexto):
    if contexto == "login":
        return _respuesta(
            "¡Hola! Qué bueno que llegaste. Soy la guía de Rutas Pedagógicas, de la Agencia de Innovación Fueguina.\n\n"
            "Si venís a conocer el programa, no necesitás usuario: te muestro la página con calma.\n"
            "Si sos del equipo, en este formulario ingresás con tu usuario y tu contraseña.",
            pasos=[
                "Visitante: te recorro el sitio y respondo dudas.",
                "Equipo: completá usuario y contraseña, y tocá Ingresar.",
            ],
            enlaces=[{"label": "Ir al sitio público", "url": "/"}],
            chips=["Mostrame la página", "No tengo usuario", "¿Qué es el programa?"],
        )
    return _respuesta(
        "¡Hola! Bienvenido a Rutas Pedagógicas. Soy la guía de la Agencia de Innovación Fueguina "
        "y estoy para acompañarte.\n\n"
        "Puedo mostrarte la página de a poco, o responder lo que quieras saber sobre las rutas, "
        "las escuelas y el contacto. No hace falta registrarse para recorrer el sitio.",
        chips=["Mostrame la página", "¿Qué es el programa?", "Las 3 rutas", "Cómo contacto"],
    )


def _paso(request, indice):
    indice = max(0, min(indice, len(PASOS) - 1))
    _guardar(request, {"activo": True, "paso": indice})
    actual = PASOS[indice]
    if indice < len(PASOS) - 1:
        chips = ["Seguir", "Hacer una pregunta"]
        cierre = "Cuando quieras, seguimos con la parte que viene."
    else:
        chips = ["Volver a empezar", "Cómo contacto"]
        cierre = "Este era el último tramo. Si te quedó una duda, preguntame con confianza."
    return _respuesta(
        f"Paso {indice + 1} de {len(PASOS)} · {actual['titulo']}\n\n{actual['texto']}\n\n{cierre}",
        ancla=actual["ancla"],
        chips=chips,
        tarea=_tarea(indice),
        enlaces=[{"label": f"Ver {actual['titulo'].lower()}", "url": f"/#{actual['ancla']}"}],
    )


def _quiere_recorrido(texto):
    return any(
        frase in texto
        for frase in (
            "mostrame",
            "mostrar la pagina",
            "recorre",
            "recorrido",
            "ensen",
            "guia",
            "guía",
            "como se usa",
            "como funciona la pagina",
            "ver la pagina",
            "empez",
            "dale",
            "volver a empezar",
        )
    )


def _pregunta(texto, contexto):
    correo = _correo()
    if any(frase in texto for frase in ("que es", "programa", "de que se trata", "rutas pedagogicas")):
        return _respuesta(
            "Rutas Pedagógicas es el programa de la Agencia de Innovación Fueguina para las escuelas de la provincia. "
            "Ordena propuestas de videojuegos, de datos e inteligencia artificial, y de biotecnología, "
            "desde el Nivel Inicial hasta el Secundario.",
            chips=["Mostrame la página", "Las 3 rutas", "Dónde se hace"],
        )
    if any(frase in texto for frase in ("ruta", "videojuego", "biotecn", "inteligencia", "datos")):
        return _respuesta(
            "Hay tres rutas, y cada una tiene su color:\n"
            "Rojo: industria del videojuego, narrativa y programación.\n"
            "Azul: ciencia de datos e inteligencia artificial, con datos de la provincia.\n"
            "Verde: biotecnología y bioeconomía, ligada al entorno fueguino.\n\n"
            "En la página, la sección Las 3 rutas abre el detalle de cada una.",
            ancla="rutas",
            enlaces=[{"label": "Ver las 3 rutas", "url": "/#rutas"}],
            chips=["Mostrame la página", "Los niveles", "Cómo contacto"],
        )
    if any(frase in texto for frase in ("nivel", "inicial", "primario", "secundario")):
        return _respuesta(
            "Las actividades cambian según la edad. Hay propuestas para Nivel Inicial, Nivel Primario y Nivel Secundario. "
            "En cada ruta vas a ver qué se hace en cada uno.",
            ancla="niveles",
            enlaces=[{"label": "Ver los niveles", "url": "/#niveles"}],
            chips=["Mostrame la página", "Las 3 rutas"],
        )
    if any(frase in texto for frase in ("escuela", "ciudad", "ushuaia", "tolhuin", "rio grande", "donde")):
        return _respuesta(
            "El programa está en Ushuaia, Tolhuin y Río Grande. "
            "En Escuelas podés buscar por ciudad y ver qué ruta trabaja cada institución.",
            ancla="escuelas",
            enlaces=[{"label": "Ver las escuelas", "url": "/#escuelas"}],
            chips=["Mostrame la página", "Cómo contacto"],
        )
    if any(frase in texto for frase in ("contacto", "correo", "escribir", "consultar", "formulario", "duda")):
        return _respuesta(
            f"Podés escribir al equipo a {correo} o usar el formulario del final de la página. "
            "Pide nombre, ciudad, correo, escuela y el mensaje. Llega directo al panel del equipo. "
            "No necesitás una cuenta.",
            ancla="contacto",
            enlaces=[{"label": "Ir al formulario", "url": "/#contacto"}],
            chips=["Mostrame la página", "¿Qué es el programa?"],
        )
    if any(frase in texto for frase in ("campus", "manual", "biblioteca", "material", "guia de pitch", "pitch")):
        return _respuesta(
            "La biblioteca reúne manuales y guías para docentes, y el enlace al Campus Virtual. "
            "También está la guía para presentar un proyecto en cinco minutos.",
            ancla="biblioteca",
            enlaces=[{"label": "Ver la biblioteca", "url": "/#biblioteca"}],
            chips=["Mostrame la página", "Cómo contacto"],
        )
    if any(frase in texto for frase in ("usuario", "contrasena", "clave", "entrar", "ingresar", "login", "no tengo", "registr")):
        if contexto == "login":
            return _respuesta(
                "Esta pantalla es solo para el equipo que carga el sitio. "
                "Si ya te dieron un usuario, escribilo arriba junto con la contraseña y tocá Ingresar.\n\n"
                "Si todavía no tenés cuenta, igual podés ver todo el programa. No se pide registro para recorrerlo "
                "ni para enviar una consulta.",
                enlaces=[{"label": "Conocer el sitio sin entrar", "url": "/"}],
                chips=["Mostrame la página", "Cómo contacto"],
            )
        return _respuesta(
            "Para mirar el sitio no hace falta entrar. El botón Administrar es del equipo de la Agencia. "
            "Si vos querés sumar tu escuela o hacer una pregunta, el formulario de contacto alcanza.",
            ancla="contacto",
            chips=["Cómo contacto", "Mostrame la página"],
        )
    if any(frase in texto for frase in ("gracias", "chau", "listo", "perfecto", "genial")):
        return _respuesta(
            "Me alegra haberte acompañado. Cuando quieras, volvé a llamarme y seguimos. ¡Que tengas un lindo día!",
            chips=["Mostrame la página", "Cómo contacto"],
        )
    return None


def responder(request, mensaje, contexto="publico"):
    if contexto not in {"publico", "login"}:
        contexto = "publico"
    texto = _norm(mensaje)
    if not texto or texto in {"hola", "buenas", "buen dia", "hey", "buenos dias"}:
        _guardar(request, {"activo": False, "paso": 0})
        return _bienvenida(contexto)

    estado = _estado(request)
    if estado.get("activo") and any(frase in texto for frase in ("seguir", "siguiente", "continuar", "sigo")) and "volver" not in texto:
        return _paso(request, int(estado.get("paso") or 0) + 1)
    if _quiere_recorrido(texto):
        inicio = 0 if "volver" in texto or not estado.get("activo") else int(estado.get("paso") or 0)
        return _paso(request, inicio)

    respuesta = _pregunta(texto, contexto)
    if respuesta:
        if estado.get("activo"):
            respuesta["chips"] = ["Seguir el recorrido"] + respuesta["chips"][:2]
            respuesta["tarea"] = _tarea(int(estado.get("paso") or 0))
        return respuesta

    return _respuesta(
        "Te sigo con gusto. Puedo mostrarte la página desde el principio, contarte las tres rutas "
        "o indicarte cómo escribirle al equipo. Decime qué te interesa y lo vemos juntos.",
        chips=["Mostrame la página", "Las 3 rutas", "Cómo contacto", "No tengo usuario"],
    )
