(function () {
    var raiz = document.getElementById("rp-guia");
    if (!raiz || raiz.dataset.listo) return;
    raiz.dataset.listo = "1";

    var contexto = raiz.getAttribute("data-contexto") || "publico";
    var url = raiz.getAttribute("data-url") || "/guia/";
    var token = (raiz.querySelector("[name=csrfmiddlewaretoken]") || {}).value
        || (document.cookie.match(/csrftoken=([^;]+)/) || [])[1]
        || "";

    var capa = document.createElement("div");
    capa.innerHTML = ''
        + '<button type="button" class="rp-guia-toggle" aria-expanded="false">Hola, te ayudo</button>'
        + '<section class="rp-guia" aria-label="Guía para visitantes">'
        + '<header><p><strong>Guía de Rutas Pedagógicas</strong><span id="rp-guia-estado">Estoy para acompañarte</span></p>'
        + '<button type="button" aria-label="Cerrar">×</button></header>'
        + '<div class="rp-guia-log"></div>'
        + '<div class="rp-guia-chips"></div>'
        + '<form><input type="text" placeholder="Escribí tu pregunta…" autocomplete="off"><button type="submit">Enviar</button></form>'
        + '</section>';
    raiz.appendChild(capa);

    var boton = raiz.querySelector(".rp-guia-toggle");
    var panel = raiz.querySelector(".rp-guia");
    var cerrar = panel.querySelector("header button");
    var log = raiz.querySelector(".rp-guia-log");
    var chips = raiz.querySelector(".rp-guia-chips");
    var form = raiz.querySelector("form");
    var input = form.querySelector("input");
    var estado = document.getElementById("rp-guia-estado");
    var ocupado = false;
    var abierto = false;

    function abrir() {
        panel.classList.add("is-open");
        boton.setAttribute("aria-expanded", "true");
        if (!abierto) {
            abierto = true;
            enviar("hola", true);
        }
        input.focus();
    }

    function pintar(rol, data) {
        var div = document.createElement("div");
        div.className = "rp-guia-msg" + (rol === "user" ? " rp-guia-msg--user" : "");
        if (typeof data === "string") {
            div.textContent = data;
        } else {
            div.textContent = data.texto || "";
            if (data.pasos && data.pasos.length) {
                var lista = document.createElement("ol");
                data.pasos.forEach(function (paso) {
                    var item = document.createElement("li");
                    item.textContent = paso;
                    lista.appendChild(item);
                });
                div.appendChild(lista);
            }
            if (data.enlaces && data.enlaces.length) {
                var linea = document.createElement("p");
                data.enlaces.forEach(function (enlace, indice) {
                    if (indice) linea.appendChild(document.createTextNode(" · "));
                    var a = document.createElement("a");
                    a.href = enlace.url;
                    a.textContent = enlace.label;
                    linea.appendChild(a);
                });
                div.appendChild(linea);
            }
            if (data.tarea) {
                estado.textContent = data.tarea.nombre + " · paso " + data.tarea.paso + " de " + data.tarea.total;
            } else if (rol === "bot") {
                estado.textContent = "Estoy para acompañarte";
            }
            if (data.ir) {
                var destino = document.querySelector(data.ir);
                if (destino) destino.scrollIntoView({ behavior: "smooth", block: "start" });
            }
        }
        log.appendChild(div);
        log.scrollTop = log.scrollHeight;
        chips.innerHTML = "";
        (data.chips || []).forEach(function (texto) {
            var opcion = document.createElement("button");
            opcion.type = "button";
            opcion.textContent = texto;
            opcion.addEventListener("click", function () { enviar(texto, false); });
            chips.appendChild(opcion);
        });
    }

    function enviar(texto, silencioso) {
        if (ocupado) return;
        ocupado = true;
        if (!silencioso && texto) pintar("user", texto);
        fetch(url, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json", "X-CSRFToken": token },
            body: JSON.stringify({ mensaje: texto, contexto: contexto })
        })
            .then(function (respuesta) { return respuesta.json(); })
            .then(function (data) { pintar("bot", data); })
            .catch(function () { pintar("bot", "Ahora no pude responder. Probá de nuevo en un momento."); })
            .then(function () { ocupado = false; });
    }

    boton.addEventListener("click", function () {
        if (panel.classList.contains("is-open")) {
            panel.classList.remove("is-open");
            boton.setAttribute("aria-expanded", "false");
        } else {
            abrir();
        }
    });
    cerrar.addEventListener("click", function () {
        panel.classList.remove("is-open");
        boton.setAttribute("aria-expanded", "false");
    });
    form.addEventListener("submit", function (evento) {
        evento.preventDefault();
        var texto = input.value.trim();
        if (!texto) return;
        input.value = "";
        enviar(texto, false);
    });

    var clave = "rp-guia-" + contexto;
    if (!window.sessionStorage.getItem(clave)) {
        window.sessionStorage.setItem(clave, "1");
        window.setTimeout(abrir, contexto === "login" ? 600 : 900);
    }
})();
