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

  // Filas de una tabla («aligned» o «gathered»), sin las marcas «&»; las anidadas no se parten.
  var TABLA = /^\\begin\{(aligned|gathered)\}/;
  function filas(fuente) {
    var cuerpo = fuente.trim().replace(TABLA, "").replace(/\\end\{(aligned|gathered)\}$/, "");
    var salida = [""], prof = 0;
    var trozos = cuerpo.match(/\\begin\{|\\end\{|\\\\|\\[\s\S]|[\s\S]/g) || [];
    for (var j = 0; j < trozos.length; j++) {
      var t = trozos[j];
      if (t === "\\begin{") prof++;
      if (t === "\\end{") prof--;
      if (prof === 0 && t === "\\\\") salida.push("");
      else if (!(prof === 0 && t === "&")) salida[salida.length - 1] += t;
    }
    return salida;
  }

  // Una expresión en modo «inline», que KaTeX sí parte en líneas; si no basta, los paréntesis
  // elásticos (indivisibles) pasan a fijos; lo que aun así no cabe se reduce, hasta un 50 %.
  function parte(caja, tex) {
    var enLinea = Object.assign({}, opciones, { displayMode: false });
    var hueco = caja.clientWidth;
    katex.render("\\displaystyle " + tex, caja, enLinea);
    caja.style.lineHeight = "2.6";
    if (ancho(caja) > hueco) {
      var fijos = tex.replace(/\\left(?![a-zA-Z])/g, "\\bigl").replace(/\\right(?![a-zA-Z])/g, "\\bigr");
      katex.render("\\displaystyle " + fijos, caja, enLinea);
    }
    var medido = ancho(caja);
    if (medido > hueco) caja.style.fontSize = Math.max(0.5, hueco / medido) + "em";
  }

  // Solo donde se pide (data-ajusta): una fórmula más ancha que el paso se parte en varias
  // líneas; una tabla, fila a fila. Se puede repetir al cambiar el ancho.
  function ajusta(el, fuente) {
    el.style.fontSize = el.style.lineHeight = el.style.textAlign = "";
    katex.render(fuente, el, opciones);
    if (!el.clientWidth || ancho(el) <= el.clientWidth) return;
    if (!TABLA.test(fuente.trim())) {
      parte(el, fuente);
      return;
    }
    el.textContent = "";
    el.style.textAlign = "center";
    filas(fuente).forEach(function (fila) {
      var caja = document.createElement("div");
      el.appendChild(caja);
      parte(caja, fila);
    });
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
  function reajusta() {
    var propios = document.querySelectorAll('.tex[data-ajusta][data-ok="1"]');
    for (var k = 0; k < propios.length; k++) {
      ajusta(propios[k], propios[k].getAttribute("data-tex") || "");
    }
  }
  // las fuentes de KaTeX llegan después de la primera medida y cambian los anchos
  if (document.fonts) {
    document.fonts.ready.then(reajusta);
    document.fonts.addEventListener("loadingdone", reajusta);
  }
  // el panel se puede redimensionar (o mostrarse después de cargar): se vuelve a ajustar
  var anchoVisto = window.innerWidth, pendiente = 0;
  window.addEventListener("resize", function () {
    clearTimeout(pendiente);
    pendiente = setTimeout(function () {
      if (window.innerWidth === anchoVisto) return;
      anchoVisto = window.innerWidth;
      reajusta();
    }, 120);
  });
  window.acoreLatex = { ok: ok, errores: errores, mensajes: mensajes, listo: true };
  document.title = "acore-latex:" + ok + ":" + errores;
})();
