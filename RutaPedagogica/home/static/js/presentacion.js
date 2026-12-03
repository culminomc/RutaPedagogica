(function () {
    var NOTAS = {
        imagen: {
            original: "Original: se ve en su tamaño real y se achica si la pantalla es más chica.",
            pequena: "Pequeña: hasta 320 px de ancho. La proporción se mantiene.",
            mediana: "Mediana: hasta 640 px de ancho. La proporción se mantiene.",
            grande: "Grande: hasta 960 px de ancho, o el ancho del espacio si es menor."
        },
        video: {
            pequeno: "Pequeño: hasta 360 px de ancho. No se recorta ni se estira.",
            mediano: "Mediano: hasta 640 px de ancho. No se recorta ni se estira.",
            grande: "Grande: hasta 960 px de ancho. No se recorta ni se estira.",
            completo: "Ancho completo: ocupa todo el espacio y conserva la proporción del video."
        }
    };
    var cache = {};

    function porNombre(nombre) {
        var seguro = window.CSS && CSS.escape ? CSS.escape(nombre) : nombre;
        return document.querySelector('[name="' + seguro + '"]');
    }

    function campo(select, sufijo) {
        return select.name.replace(/_tamano$/, sufijo);
    }

    function numero(input, respaldo) {
        var valor = input ? parseInt(input.value, 10) : NaN;
        if (!valor || valor < 40) return respaldo;
        return Math.min(valor, 2400);
    }

    function imagenElegida(input) {
        var nodo = input;
        var i;
        for (i = 0; i < 5 && nodo; i += 1) {
            if (nodo.querySelector) {
                var img = nodo.querySelector("img[data-chooser-image]");
                if (img) return img;
            }
            nodo = nodo.parentElement;
        }
        return null;
    }

    function filaMedida(input) {
        return input.closest(".w-panel__wrapper") || input.closest(".rp-medida");
    }

    function asegurar(select) {
        var caja = select.closest(".w-panel__wrapper") || select.parentElement;
        var vista = caja.querySelector(".rp-vista");
        if (vista) return vista;
        vista = document.createElement("div");
        vista.className = "rp-vista";
        vista.innerHTML = '<p class="rp-vista-nota"></p><div class="rp-vista-marco"></div>';
        caja.appendChild(vista);
        return vista;
    }

    function ponerMedio(marco, etiqueta) {
        var medio = marco.querySelector(".rp-media");
        if (!medio || medio.tagName.toLowerCase() !== etiqueta) {
            marco.textContent = "";
            medio = document.createElement(etiqueta);
            medio.className = "rp-media";
            if (etiqueta === "video") {
                medio.controls = true;
                medio.playsInline = true;
                medio.preload = "metadata";
            }
            medio.alt = "";
            marco.appendChild(medio);
        }
        return medio;
    }

    function vacio(marco, texto) {
        marco.textContent = "";
        var aviso = document.createElement("p");
        aviso.className = "rp-vista-vacio";
        aviso.textContent = texto;
        marco.appendChild(aviso);
    }

    function aplicarMarco(marco, select, ancho, alto, alineacion) {
        var valor = select.value || "";
        marco.className = "rp-marco rp-marco--" + valor + " rp-alinea--" + ((alineacion && alineacion.value) || "centro");
        marco.style.removeProperty("--rp-ancho");
        marco.style.removeProperty("--rp-alto");
        if (valor === "personalizado") {
            marco.style.setProperty("--rp-ancho", numero(ancho, 640) + "px");
            if (alto && parseInt(alto.value, 10) >= 40) {
                marco.style.setProperty("--rp-alto", numero(alto, 40) + "px");
            }
        }
    }

    function notaDe(select, ancho, alto, alineacion) {
        var tipo = select.getAttribute("data-rp-tamano") || "imagen";
        if (select.value === "personalizado") {
            var altoTxt = alto && parseInt(alto.value, 10) >= 40 ? ", alto máximo " + numero(alto, 40) + " px" : ", alto según el archivo";
            var ladoPersonal = alineacion && alineacion.selectedOptions.length ? " Alineación: " + alineacion.selectedOptions[0].text + "." : "";
            return "Personalizado: " + numero(ancho, 640) + " px de ancho" + altoTxt + ". No se deforma." + ladoPersonal;
        }
        var mapa = NOTAS[tipo] || {};
        var base = mapa[select.value] || "Vista previa del tamaño en la página.";
        var lado = alineacion && alineacion.selectedOptions.length ? alineacion.selectedOptions[0].text : "";
        return lado ? base + " Alineación: " + lado + "." : base;
    }

    function mostrarImagen(marco, input) {
        var previa = imagenElegida(input);
        if (!previa || !previa.getAttribute("src")) {
            vacio(marco, "Elegí una imagen para ver la vista previa.");
            return;
        }
        var foto = ponerMedio(marco, "img");
        if (foto.getAttribute("src") !== previa.getAttribute("src")) {
            foto.src = previa.src;
        }
    }

    function mostrarVideo(marco, input) {
        var id = input && input.value;
        if (!id) {
            vacio(marco, "Elegí un video para ver la vista previa.");
            return;
        }
        if (Object.prototype.hasOwnProperty.call(cache, id)) {
            pintarVideo(marco, cache[id]);
            return;
        }
        fetch("/admin/documento-preview/?id=" + encodeURIComponent(id), { credentials: "same-origin" })
            .then(function (respuesta) { return respuesta.json(); })
            .then(function (datos) {
                cache[id] = datos || {};
                if (input.value === id) pintarVideo(marco, cache[id]);
            })
            .catch(function () {
                vacio(marco, "La vista previa no cargó. Al publicar, el video se ve en la página.");
            });
    }

    function pintarVideo(marco, datos) {
        if (!datos || !datos.video || !datos.url) {
            vacio(marco, datos && datos.nombre ? "Este archivo no es un video." : "Elegí un video para ver la vista previa.");
            return;
        }
        var video = ponerMedio(marco, "video");
        if (video.getAttribute("src") !== datos.url) video.src = datos.url;
    }

    function actualizar(select) {
        if (!select || select.closest("template")) return;
        var ancho = porNombre(campo(select, "_ancho"));
        var alto = porNombre(campo(select, "_alto"));
        var archivo = porNombre(campo(select, ""));
        var alineacion = porNombre(campo(select, "_alineacion"));
        [ancho, alto].forEach(function (input) {
            if (!input) return;
            var fila = filaMedida(input);
            if (fila) fila.classList.toggle("is-on", select.value === "personalizado");
        });
        var firma = [
            select.value,
            ancho && ancho.value,
            alto && alto.value,
            archivo && archivo.value,
            alineacion && alineacion.value,
            archivo && (imagenElegida(archivo) || {}).src
        ].join("|");
        if (select.dataset.rpFirma === firma && select.dataset.rpListo === "1") return;
        select.dataset.rpFirma = firma;
        var vista = asegurar(select);
        vista.querySelector(".rp-vista-nota").textContent = notaDe(select, ancho, alto, alineacion);
        var marco = vista.querySelector(".rp-vista-marco");
        aplicarMarco(marco, select, ancho, alto, alineacion);
        if ((select.getAttribute("data-rp-tamano") || "imagen") === "video") mostrarVideo(marco, archivo);
        else mostrarImagen(marco, archivo);
        select.dataset.rpListo = "1";
    }

    function enlazar(select) {
        if (select.dataset.rpEscucha === "1" || select.closest("template")) return;
        select.dataset.rpEscucha = "1";
        select.addEventListener("change", function () { actualizar(select); });
        ["_ancho", "_alto"].forEach(function (sufijo) {
            var input = porNombre(campo(select, sufijo));
            if (!input || input.dataset.rpEscucha === "1") return;
            input.dataset.rpEscucha = "1";
            input.addEventListener("input", function () { actualizar(select); });
        });
        var alineacion = porNombre(campo(select, "_alineacion"));
        if (alineacion && alineacion.dataset.rpEscucha !== "1") {
            alineacion.dataset.rpEscucha = "1";
            alineacion.addEventListener("change", function () { actualizar(select); });
        }
        actualizar(select);
    }

    function revisar() {
        document.querySelectorAll("select[data-rp-tamano]").forEach(function (select) {
            enlazar(select);
            actualizar(select);
        });
    }

    var pendiente = false;
    function programar() {
        if (pendiente) return;
        pendiente = true;
        window.requestAnimationFrame(function () {
            pendiente = false;
            revisar();
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        if (!document.querySelector("select[data-rp-tamano]")) return;
        revisar();
        var formulario = document.querySelector("form");
        if (!formulario) return;
        new MutationObserver(programar).observe(formulario, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ["src", "hidden"]
        });
    });
})();
