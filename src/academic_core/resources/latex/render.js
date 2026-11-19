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
  var nodos = document.querySelectorAll(".tex");
  for (var i = 0; i < nodos.length; i++) {
    var el = nodos[i];
    var fuente = el.getAttribute("data-tex") || "";
    try {
      katex.render(fuente, el, opciones);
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
