from django.templatetags.static import static
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.sidebar import ActionMenuItem as SidebarActionMenuItem
from wagtail.admin.ui.components import Component

from home import presentacion, views_asistente


class GuiaPanel(Component):
    order = 10

    def render_html(self, parent_context):
        return mark_safe(
            """
            <section class="rp-admin-guide">
                <h2>Cómo editar el sitio</h2>
                <p>Desde acá se administra toda la página pública. No hace falta tocar código.</p>
                <ol>
                    <li><strong>Asistente:</strong> el botón naranja de la esquina inferior derecha. Pedile la tarea completa en castellano: arma la página, el usuario o el cambio, y te deja el paso siguiente.</li>
                    <li><strong>Página de inicio:</strong> menú lateral → Página de inicio. El formulario es la página completa: portada, carrusel, escuelas, Galería de experiencias, biblioteca y contacto. En la galería, cada fila es una experiencia. Después, Publicar.</li>
                    <li><strong>Las 3 rutas:</strong> en el menú lateral, “Ruta: Videojuego”, “Ruta: Datos e IA” y “Ruta: Biotecnología”. En <em>video de la página</em>, o en cada bloque, elegí el video que ya está en Documentos. Después, Publicar.</li>
                    <li><strong>Descubrí más:</strong> menú lateral → Descubrí más. Ese es el contenido del botón naranja de la portada.</li>
                    <li><strong>Archivos:</strong> Imágenes y Documentos. Un video (MP4, WebM, MOV) se sube en Documentos. En la página, cada imagen o video es un bloque: se arrastra para cambiarlo de lugar, y adentro se elige el tamaño y si queda a la izquierda, al centro o a la derecha. El archivo original no se modifica. El peso máximo se cambia en Ajustes de carga y videos.</li>
                    <li><strong>Usuarios:</strong> Configuración → Usuarios. Al crear una cuenta elegí el perfil: Administrador, Carga o Visor.</li>
                    <li><strong>Consultas del formulario:</strong> Consultas de Vinculación Educativa.</li>
                </ol>
            </section>
            """
        )


@hooks.register("construct_homepage_panels")
def agregar_guia(request, panels):
    panels.append(GuiaPanel())


@hooks.register("insert_global_admin_css")
def css_del_admin():
    return format_html(
        '<link rel="stylesheet" href="{}?v=aif3"><link rel="stylesheet" href="{}?v=aif3"><link rel="stylesheet" href="{}?v=aif7">',
        static("css/medios.css"),
        static("css/asistente.css"),
        static("css/admin.css"),
    )


@hooks.register("insert_global_admin_js")
def js_del_admin():
    salir = reverse("wagtailadmin_logout")
    return mark_safe(
        f'<script src="{static("js/asistente.js")}?v=aif4" defer></script>'
        f'<script src="{static("js/presentacion.js")}?v=aif2" defer></script>'
        "<script>document.addEventListener('DOMContentLoaded',function(){"
        "var zona=document.getElementById('w-slim-header-buttons');"
        "if(!zona||document.querySelector('.rp-salir-btn'))return;"
        "var token=(document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)||[])[1]||'';"
        "var form=document.createElement('form');"
        f"form.method='post';form.action='{salir}';form.className='rp-salir-form';"
        "form.innerHTML='<input type=\"hidden\" name=\"csrfmiddlewaretoken\" value=\"'+decodeURIComponent(token)+'\"><button class=\"rp-salir-btn\" type=\"submit\">Salir</button>';"
        "zona.appendChild(form);"
        "});</script>"
    )


@hooks.register("register_admin_urls")
def urls_asistente():
    return [
        path("asistente/chat/", views_asistente.chat_asistente, name="asistente_chat"),
        path("documento-preview/", presentacion.vista_previa_documento, name="documento_preview"),
    ]


class SalirMenuItem(MenuItem):
    def render_component(self, request):
        return SidebarActionMenuItem(
            "salir",
            "Salir",
            reverse("wagtailadmin_logout"),
            icon_name="logout",
            classname="rp-salir",
        )


def _item_edicion(page_id, label, order, icon="doc-full"):
    if not page_id:
        return None
    return MenuItem(
        label,
        reverse("wagtailadmin_pages:edit", args=[page_id]),
        icon_name=icon,
        order=order,
    )


def _datos_menu():
    from django.core.cache import cache

    from home.models import DescubriMasPage, HomePage, RutaTematicaPage

    datos = cache.get("rp-menu-paginas")
    if datos is not None:
        return datos
    datos = {
        "inicio": HomePage.objects.values_list("id", flat=True).first(),
        "rutas": list(
            RutaTematicaPage.objects.order_by("path").values_list("id", "slug", "title")
        ),
        "descubri": DescubriMasPage.objects.values_list("id", flat=True).first(),
    }
    cache.set("rp-menu-paginas", datos, 120)
    return datos


def _olvidar_menu(request, page):
    from django.core.cache import cache

    cache.delete("rp-menu-paginas")


hooks.register("after_publish_page", _olvidar_menu)
hooks.register("after_unpublish_page", _olvidar_menu)
hooks.register("after_delete_page", _olvidar_menu)


@hooks.register("construct_main_menu")
def menu_paginas_editables(request, menu_items):
    menu_items.append(
        MenuItem("Asistente IA", "#rp-asistente", icon_name="help", order=145)
    )
    datos = _datos_menu()
    item = _item_edicion(datos["inicio"], "Página de inicio", 200, "home")
    if item:
        menu_items.append(item)

    etiquetas = {
        "industria-del-videojuego": ("Ruta: Videojuego", 230),
        "ciencia-de-datos-e-inteligencia-artificial": ("Ruta: Datos e IA", 231),
        "biotecnologia-y-bioeconomia": ("Ruta: Biotecnología", 232),
    }
    for page_id, slug, title in datos["rutas"]:
        label, order = etiquetas.get(slug, (title, 233))
        item = _item_edicion(page_id, label, order)
        if item:
            menu_items.append(item)

    item = _item_edicion(datos["descubri"], "Descubrí más", 234, "plus-inverse")
    if item:
        menu_items.append(item)
    menu_items.append(SalirMenuItem("Salir", reverse("wagtailadmin_logout"), icon_name="logout", order=900))
