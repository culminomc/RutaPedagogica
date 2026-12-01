(function () {
    var capa = document.getElementById("rp-carga");
    if (!capa) return;

    function mostrar() {
        capa.classList.remove("is-done");
        capa.setAttribute("aria-busy", "true");
    }

    function ocultar() {
        capa.classList.add("is-done");
        capa.setAttribute("aria-busy", "false");
    }

    window.addEventListener("load", function () {
        window.setTimeout(ocultar, 220);
    });
    window.addEventListener("pageshow", function (evento) {
        if (evento.persisted) ocultar();
    });
    window.setTimeout(ocultar, 12000);

    document.addEventListener("click", function (evento) {
        if (evento.defaultPrevented || evento.button !== 0) return;
        if (evento.metaKey || evento.ctrlKey || evento.shiftKey || evento.altKey) return;
        var enlace = evento.target.closest("a");
        if (!enlace) return;
        if (enlace.target === "_blank" || enlace.hasAttribute("download")) return;
        var href = enlace.getAttribute("href") || "";
        if (!href || href.indexOf("javascript:") === 0 || href.indexOf("mailto:") === 0 || href.indexOf("tel:") === 0) return;
        if (href.charAt(0) === "#") {
            if (href.length < 2) return;
            mostrar();
            window.setTimeout(ocultar, 480);
            return;
        }
        var destino;
        try {
            destino = new URL(enlace.href, window.location.href);
        } catch (error) {
            return;
        }
        if (destino.origin !== window.location.origin) return;
        if (destino.pathname === window.location.pathname && destino.search === window.location.search) {
            if (!destino.hash) return;
            mostrar();
            window.setTimeout(ocultar, 480);
            return;
        }
        mostrar();
    });

    document.addEventListener("submit", function (evento) {
        if (evento.defaultPrevented) return;
        mostrar();
    });
})();
