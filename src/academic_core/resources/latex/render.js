// SPDX-License-Identifier: MIT
// Fase 2 (pasos LaTeX): tipografía con KaTeX de cada elemento .tex de la vista de pasos.
//
// - Lee la fuente LaTeX de data-tex (el HTML la trae escapada; nunca se inserta como HTML).
// - trust:false: KaTeX no acepta \href, \url, \includegraphics ni \htmlXxx.
// - Si la fórmula no es válida, se muestra la fuente con el mensaje de KaTeX y la clase
//   tex-error: el fallo se ve, no se esconde (regla 6 de AGENTS.md).
// - El resultado se deja en window.acoreLatex = {ok, errores, mensajes} para que la vista
//   (y los tests) lo lean con runJavaScript.
(function () {
  "use strict";
  var ok = 0, errores = 0, mensajes = [];
  var opciones = {
    displayMode: true,
    throwOnError: true,
    trust: false,
    strict: "ignore",
    maxSize: 20,
    maxExpand: 500,
    output: "htmlAndMathml"
  };
  // ancho real de lo tipografiado (en modo «display» la caja mide siempre lo que la página)
  function ancho(el) {
    var izquierda = el.getBoundingClientRect().left, derecha = izquierda;
    var cajas = el.querySelectorAll(".katex-html .base");
    for (var j = 0; j < cajas.length; j++) {
      derecha = Math.max(derecha, cajas[j].getBoundingClientRect().right);
    }
    return derecha - izquierda;
  }

  // Solo donde se pide (data-ajusta): una fórmula más ancha que el paso se parte en los «=»,
  // sumas y productos de primer nivel (KaTeX parte líneas en modo «inline»); lo que no tiene
  // por dónde partirse (tablas, fracciones largas) se reduce, hasta un 55 %.
  function ajusta(el, fuente) {
    var hueco = el.clientWidth;
    if (!hueco || ancho(el) <= hueco) return;
    if (fuente.indexOf("\\begin{aligned}") !== 0) {
      katex.render("\\displaystyle " + fuente, el,
                   Object.assign({}, opciones, { displayMode: false }));
      el.style.lineHeight = "2.6";
    }
    var medido = ancho(el);
    if (medido > hueco) el.style.fontSize = Math.max(0.5, hueco / medido) + "em";
  }

  var nodos = document.querySelectorAll(".tex");
  for (var i = 0; i < nodos.length; i++) {
    var el = nodos[i];
    var fuente = el.getAttribute("data-tex") || "";
    try {
      katex.render(fuente, el, opciones);
      if (el.hasAttribute("data-ajusta")) ajusta(el, fuente);
      el.setAttribute("data-ok", "1");
      ok++;
    } catch (e) {
      errores++;
      var msg = (e && e.message) ? String(e.message) : String(e);
      mensajes.push(msg);
      el.textContent = "";
      el.classList.add("tex-error");
      el.setAttribute("data-ok", "0");
      var code = document.createElement("code");
      code.textContent = fuente;
      var aviso = document.createElement("div");
      aviso.className = "tex-error-msg";
      aviso.textContent = "LaTeX no válido: " + msg;
      el.appendChild(code);
      el.appendChild(aviso);
    }
  }
  window.acoreLatex = { ok: ok, errores: errores, mensajes: mensajes, listo: true };
  document.title = "acore-latex:" + ok + ":" + errores;
})();
