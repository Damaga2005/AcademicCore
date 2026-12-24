# SPDX-License-Identifier: MIT
"""Laboratorio de Matemáticas: la interfaz de §9 de ``docs/labs/MATH_LAB.md``.

Pestañas por bloque (0 a 7, y 8 a 19 agrupados en «Discreta y códigos»,
«Datos e IA», «Señales y detección» y «Campos y física») más
**Calculadoras** (las 80 operaciones) y **Ejercicios**. Cada pestaña de
bloque es la misma calculadora filtrada a sus operaciones.

- Editor de fórmulas con vista previa en vivo (``mvexpr.preview``); la
  entrada estructurada se escribe como JSON y se previsualizan sus fórmulas.
- Panel de pasos navegable: anterior, siguiente y reproducir; el paso actual
  resalta el trozo afectado (``Step.piece``) dentro de su «antes».
- Gráfica enlazada al resultado (``Resultado.grafica``) con su descripción
  textual, que es la alternativa accesible de §6; y pestaña «Gráfica 3D» con
  curvas y mallas paramétricas rotables cuando el resultado las trae.
- Ejercicios con su insignia de respaldo (E examen, G guía) y sus
  convenciones declaradas; corrección por el corrector del motor.
- Todo con teclado: Ctrl+Intro calcula, Alt+← / Alt+→ recorren los pasos,
  Alt+R reproduce; cada control lleva nombre accesible. En español.

Aquí no se calcula nada: todo pasa por ``contract.calcular``.
"""

from __future__ import annotations

import html
import importlib
import json
import pkgutil
import re

from PySide6.QtCore import QEvent, QObject, Qt, QThreadPool, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QPlainTextEdit, QPushButton, QSpinBox, QSplitter, QStackedWidget, QTextBrowser,
    QVBoxLayout, QWidget,
)

from academic_core.domain.circuits import mathlab as _ml
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.ui.lab_view import PlotView, PlotView3D
from academic_core.ui.latex_view import MODO_LATEX, MODO_TEXTO, LatexStepsView
from academic_core.ui.workers import ServiceWorker

#: §9: bloques 0 a 7 y los cuatro grupos de v2; cada operación en su bloque
BLOQUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("0 · Aritmética y álgebra", ("simplificar", "evaluar", "racional", "factorizar",
                                  "polinomios", "resolver",
                                  "resolver_inequidad", "igualdad", "transformar", "dimensional",
                                  "quintica", "porcentajes", "impuestos", "cotas", "sup_inf", "grupos", "verifica_demostracion")),
    ("1 · Funciones", ("ramas", "caracteristicas", "estudio", "soluciones", "transformacion_grafica",
                       "triangulo")),
    ("2 · Cálculo", ("derivar", "limite", "taylor", "integrar", "primitiva", "riemann", "impropia",
                     "tfc", "inversa", "teorema", "aplicacion_integral", "extremos_absolutos",
                     "a_trozos", "aproximar", "serie", "gamma", "diferenciabilidad",
                     "compleja", "residuo", "laurent", "integral_contorno", "sustitucion_euler")),
    ("3 · Álgebra lineal", ("algebra", "lineal", "matriz", "teorema_lineal", "espacios",
                            "complejo")),
    ("4 · Vectorial", ("rn", "gradiente", "multivar", "multiple", "vectorial", "vectores", "operadores",
                       "comprobar_gradiente")),
    ("5 · EDO y transformadas", ("edo", "laplace", "fourier", "transformada_z", "contorno",
                                 "distribucion", "edp", "especiales", "legendre", "armonicos", "bessel",
                                 "hilbert", "proyeccion_l2", "trayectorias", "trayectorias_ortogonales")),
    ("6 · Probabilidad", ("probabilidad", "variable_aleatoria", "vector_aleatorio",
                          "aproximacion_normal", "estadistica", "intervalo_confianza", "contraste",
                          "regresion", "estimador", "proceso", "tabla_estadistica", "comunicaciones",
                          "montecarlo", "cola_mm1", "grandes_numeros")),
    ("7 · Numéricos", ("metodo_numerico", "numericos", "ieee754", "ieee754_operacion", "matlab", "octave")),
    ("Discreta y códigos", ("discreta", "modular", "codigos", "informacion", "huffman", "grafo",
                            "demuestra", "gestion_proyectos", "cpm", "pert", "evm")),
    ("Datos e IA", ("markov", "refuerzo", "aprende", "finanzas", "ml_avanzado", "autograd", "vae", "gan", "atencion")),
    ("Señales y detección", ("senales", "deteccion", "fasor", "polarizacion", "robotica", "cinematica", "pid", "kalman")),
    ("Campos y física", ("campos", "fisica", "cristalografia", "bragg", "fiabilidad")),
)

#: claves de una entrada estructurada que llevan una fórmula a previsualizar
_FORMULAS = ("expr", "f", "g", "termino", "integrando", "V", "ecuacion", "funcion", "F")

RESPALDO = {"E": "E · sale en exámenes reales", "G": "G · de la guía"}


def operaciones() -> tuple[str, ...]:
    """Todas las operaciones registradas (cargar los módulos las registra)."""
    for m in pkgutil.iter_modules(_ml.__path__):
        importlib.import_module(f"{_ml.__name__}.{m.name}")
    return C.operaciones()


def muestra(op: str) -> str:
    """La entrada de ejemplo de la operación, como se escribe en el editor."""
    from academic_core.domain.circuits.mathlab import pulido as P

    e = P.MUESTRAS.get(op, "")
    return e if isinstance(e, str) else json.dumps(e, ensure_ascii=False)


def desplegable_buscable(combo: QComboBox) -> QCompleter:
    """Convierte el desplegable en buscable: se escribe y filtra por contenido.

    Con 80 operaciones el desplegable plano no se puede recorrer; con este, al
    escribir «deriv» quedan las que lo contienen, sin mayúsculas de por medio.
    El completador es el de Qt (nativo, con su lista accesible), no un filtro
    a mano: menos código y el lector de pantalla ya lo conoce.
    """
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    completer = QCompleter(combo)
    completer.setModel(combo.model())
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    completer.setFilterMode(Qt.MatchFlag.MatchContains)
    completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    completer.popup().setAccessibleName("Operaciones que coinciden")
    combo.setCompleter(completer)
    return completer


def leer_entrada(texto: str) -> object:
    """Texto del editor → entrada: JSON si empieza por «{» o «[», si no la fórmula."""
    t = texto.strip()
    if t[:1] in "{[":
        try:
            return json.loads(t)
        except json.JSONDecodeError as exc:
            raise C.error("BAD_INPUT", f"la entrada estructurada no es JSON válido "
                                       f"(línea {exc.lineno}, columna {exc.colno})") from exc
    return t


def posicion_error(mensaje: str) -> tuple[int, int] | None:
    """(línea, columna) 1-based del fallo según el mensaje del motor, o None.

    El motor escribe la posición de dos formas y solo de dos: «posición N» en la
    fórmula (desplazamiento en caracteres desde el principio) y «(línea L,
    columna C)» en el JSON. Se leen aquí para llevar el cursor del editor al
    fallo; si el motor reescribe el mensaje, esto devuelve None y el mensaje se
    enseña igual —nunca se inventa una posición—.
    """
    m = re.search(r"línea (\d+), columna (\d+)", mensaje)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"posición (\d+)", mensaje)
    if m:
        return 1, int(m.group(1))
    if "al final de la expresión" in mensaje:
        return 1, 10 ** 9
    return None


def llevar_al_error(editor: QPlainTextEdit, posicion: tuple[int, int] | None) -> bool:
    """Mueve el cursor del editor a (línea, columna); False si no se pudo."""
    if posicion is None:
        return False
    linea, columna = posicion
    documento = editor.document()
    bloque = documento.findBlockByLineNumber(linea - 1)
    if not bloque.isValid():
        return False
    # el tope es el documento (bloque.length cuenta su salto de línea y pondría
    # el cursor fuera de rango con un aviso de Qt): nunca más allá del final
    cursor = editor.textCursor()
    cursor.setPosition(min(bloque.position() + max(columna - 1, 0),
                           documento.characterCount() - 1))
    editor.setTextCursor(cursor)
    editor.ensureCursorVisible()
    editor.setFocus()
    return True


#: Desigualdades que el motor acepta pero el lexer de la vista previa no lee;
#: con una de estas en la fuente, la vista muestra el texto tal cual. ``==``
#: queda fuera a propósito: su PARSE_ERROR incluye una pista útil ("usa la
#: calculadora de ecuaciones") que no queremos tapar.
_COMPARACION = ("<", ">", "<=", ">=", "!=")


def _previa_formula(fuente: str) -> str:
    """Previsualiza una fórmula, con respaldo para las desigualdades.

    El motor sí entiende ``<``, ``>``, ``<=``, ``>=`` y ``!=`` (cotas,
    resolver_inequidad…), pero ``mvexpr.preview`` solo lexea expresiones y
    devuelve un PARSE_ERROR. Si eso pasa y la fuente trae una desigualdad, se
    enseña la fuente recortada en vez del error: así la vista no contradice a
    un cálculo que sí es válido. ``==`` conserva la pista del lexer. Nunca lanza.
    """
    try:
        visto = mvexpr_presentacion.preview(fuente)
    except Exception:  # noqa: BLE001 — la vista previa nunca debe lanzar
        if any(op in fuente for op in _COMPARACION):
            return fuente.strip()
        return "⚠ vista previa no disponible"
    if "PARSE_ERROR" in visto and any(op in fuente for op in _COMPARACION):
        return fuente.strip()
    return visto


def vista_previa(texto: str) -> str:
    """Lo que se ve bajo el editor mientras se escribe; nunca lanza."""
    t = texto.strip()
    if not t:
        return ""
    if t[:1] not in "{[":
        return _previa_formula(t)
    try:
        e = json.loads(t)
    except json.JSONDecodeError as exc:
        return f"⚠ JSON incompleto (línea {exc.lineno}, columna {exc.colno})"
    if not isinstance(e, dict):
        return "entrada estructurada (lista)"
    partes = [f"{k} = {_previa_formula(str(e[k]))}" for k in _FORMULAS
              if isinstance(e.get(k), str) and e[k].strip()]
    return "; ".join(partes) or f"entrada estructurada: {', '.join(map(str, e))}"


def paso_html(paso) -> str:
    """El paso con su trozo afectado resaltado dentro del «antes» (§9).

    Desde la tanda MathLab-A, ``PasosPanel`` muestra el paso con ``LatexStepsView``,
    que resalta el trozo igual en modo texto. Se conserva como función pública.
    """
    def marca(texto: str) -> str:
        t = html.escape(texto)
        if paso.piece and paso.piece in texto:
            p = html.escape(paso.piece)
            t = t.replace(p, f"<mark>{p}</mark>", 1)
        return t
    filas = [f"<p><b>{html.escape(paso.label)}</b></p>"]
    if paso.before:
        filas.append(f"<p>antes: {marca(paso.before)}</p>")
    elif paso.piece:
        filas.append(f"<p>trozo: <mark>{html.escape(paso.piece)}</mark></p>")
    if paso.after:
        filas.append(f"<p>después: {html.escape(paso.after)}</p>")
    if paso.why:
        filas.append(f"<p><i>por qué:</i> {html.escape(paso.why)}</p>")
    for metodo, motivo in paso.alternatives:
        filas.append(f"<p>descartado: {html.escape(metodo)} — {html.escape(motivo)}</p>")
    return "".join(filas)


def series_de(grafica) -> list[tuple[str, list[float], list[float]]]:
    """Las series del resultado para ``PlotView``, partidas en sus discontinuidades."""
    out = []
    for s in grafica.series if grafica else ():
        cortes = [0, *sorted(set(s.discontinuities)), len(s.xs)]
        for a, b in zip(cortes, cortes[1:]):
            if b - a > 1:
                out.append((s.name, list(s.xs[a:b]), list(s.ys[a:b])))
    return out


def curvas_de_3d(grafica) -> list[tuple[str, list, list, list]]:
    """Las polilíneas 3D para ``PlotView3D``, partidas en discontinuidades y NaN."""
    out = []
    for s in grafica.series3d if grafica else ():
        n = len(s.xs)
        cortes = [0, *sorted(i for i in set(s.discontinuities) if 0 < i < n), n]
        for a, b in zip(cortes, cortes[1:]):
            tramo = [(x, y, z) for x, y, z in zip(s.xs[a:b], s.ys[a:b], s.zs[a:b])
                     if x == x and y == y and z == z]
            if len(tramo) > 1:
                out.append((s.name, [p[0] for p in tramo], [p[1] for p in tramo],
                            [p[2] for p in tramo]))
    return out


def mallas_de_3d(grafica) -> list[tuple[str, int, int, list]]:
    """Las mallas para ``PlotView3D`` tal cual (el visor salta los NaN)."""
    return [(m.name, m.nu, m.nv, list(m.puntos)) for m in (grafica.mallas if grafica else ())]


def copiar_texto(texto: str) -> None:
    """El texto al portapapeles: lo que se ve es lo que se copia."""
    from PySide6.QtWidgets import QApplication
    QApplication.clipboard().setText(texto)


def exportar_png(widget: QWidget, ruta: str) -> None:
    """El widget a PNG tal como se ve (también vale en offscreen para probar)."""
    imagen = widget.grab()
    if imagen.isNull() or not imagen.save(ruta, "PNG"):
        raise C.error("BAD_INPUT", f"no se pudo exportar la gráfica a {ruta}")


def texto_enviable(r: C.Resultado | None) -> str | None:
    """Lo que se manda a otra calculadora: la expresión exacta si la hay.

    El contrato ya trae `exacto_expr` justo para esto (§8.1 «enviar el resultado
    a otra calculadora»); aquí solo se convierte a texto de editor. Sin
    expresión no hay envío: se dice con False, no con un texto inventado.
    """
    if r is None:
        return None
    e = r.exacto_expr
    if isinstance(e, expresiones_ast.Expr):
        return mvexpr_presentacion.text(e)
    if isinstance(e, str) and e.strip():
        return e
    return None


def texto_resultado(r: C.Resultado) -> str:
    lineas = [f"resultado: {r.exacto}"]
    if r.aproximado is not None:
        lineas.append(f"aproximado: {r.aproximado}")
    if r.error_acotado is not None:
        lineas.append(f"error acotado: {r.error_acotado:.3g}")
    lineas.append(f"sello: {r.sello.verdict} — {r.sello.method}")
    lineas += [f"hipótesis: {h}" for h in r.hipotesis]
    lineas += [f"convención: {c}" for c in r.convenciones.as_lines()]
    lineas += [f"aviso: {a}" for a in r.avisos]
    return "\n".join(lineas)


class PasosPanel(QWidget):
    """Pasos navegables: anterior, siguiente y reproducir, con el trozo resaltado.

    Fase 2 (tanda MathLab-A): el paso actual se muestra en ``LatexStepsView``. Con
    «Fórmulas» marcado (por defecto) un paso con ``latex`` se tipografía con KaTeX;
    sin marcar, o si QtWebEngine no está, se ve en texto con el trozo resaltado. La
    vista web se crea al mostrar el primer paso, no al abrir el panel.
    """

    INTERVALO_MS = 1200

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pasos: list = []
        self.lista = QListWidget()
        self.lista.setAccessibleName("Pasos")
        self.lista.setWordWrap(True)
        self.detalle = LatexStepsView(perezosa=True)
        self.detalle.setAccessibleName("Paso actual")
        self.formulas = QCheckBox("&Fórmulas")
        self.formulas.setChecked(True)
        self.formulas.setAccessibleName("Mostrar las fórmulas tipografiadas")
        self.formulas.setToolTip("Tipografía LaTeX (KaTeX); sin marcar, los pasos en texto")
        self.formulas.toggled.connect(
            lambda si: self.detalle.set_modo(MODO_LATEX if si else MODO_TEXTO))
        self.btn_anterior = QPushButton("&Anterior")
        self.btn_siguiente = QPushButton("&Siguiente")
        self.btn_reproducir = QPushButton("&Reproducir")
        for b, nombre in ((self.btn_anterior, "Paso anterior"), (self.btn_siguiente, "Paso siguiente"),
                          (self.btn_reproducir, "Reproducir los pasos")):
            b.setAccessibleName(nombre)
        self.posicion = QLabel("sin pasos")
        # Navegación con iconos (spec §8.1): los botones de texto quedan ocultos y los
        # IconButton los pulsan y copian su habilitación (``workspace.icon_for``).
        from academic_core.ui.workspace import icon_for
        self.icono_anterior = icon_for(self.btn_anterior, "Paso anterior (Alt+←)", "chevron-left")
        self.icono_siguiente = icon_for(self.btn_siguiente, "Paso siguiente (Alt+→)", "chevron-right")
        self.icono_reproducir = icon_for(self.btn_reproducir, "Reproducir los pasos", "play")
        barra = QHBoxLayout()
        barra.setSpacing(4)
        for w in (self.icono_anterior, self.icono_siguiente, self.icono_reproducir, self.posicion,
                  self.btn_anterior, self.btn_siguiente, self.btn_reproducir):  # estos, ocultos
            barra.addWidget(w)
        barra.addStretch(1)
        barra.addWidget(self.formulas)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(barra)
        split = QSplitter()
        split.addWidget(self.lista)
        split.addWidget(self.detalle)
        split.setSizes([260, 420])
        lay.addWidget(split, 1)
        self.timer = QTimer(self)
        self.timer.setInterval(self.INTERVALO_MS)
        self.timer.timeout.connect(self._avanza)
        self.btn_anterior.clicked.connect(lambda: self.ir(self.lista.currentRow() - 1))
        self.btn_siguiente.clicked.connect(lambda: self.ir(self.lista.currentRow() + 1))
        self.btn_reproducir.clicked.connect(self.reproducir)
        self.lista.currentRowChanged.connect(self._mostrar)
        self._mostrar(-1)

    def poner(self, traza, nivel: str) -> None:
        self.timer.stop()
        self.btn_reproducir.setText("&Reproducir")
        self.icono_reproducir.set_icon("play", "Reproducir los pasos")
        self.pasos = [p for p in (traza.steps if traza else ()) if p.at_level(nivel)]
        self.lista.clear()
        self.lista.addItems([f"{i + 1}. {p.label}" for i, p in enumerate(self.pasos)])
        self.ir(0 if self.pasos else -1)

    def ir(self, i: int) -> None:
        if not self.pasos:
            self._mostrar(-1)
            return
        self.lista.setCurrentRow(max(0, min(i, len(self.pasos) - 1)))

    def reproducir(self) -> None:
        if self.timer.isActive():
            self.timer.stop()
            self.btn_reproducir.setText("&Reproducir")
            self.icono_reproducir.set_icon("play", "Reproducir los pasos")
            return
        if self.lista.currentRow() >= len(self.pasos) - 1:
            self.ir(0)
        self.btn_reproducir.setText("&Pausa")
        self.icono_reproducir.set_icon("square", "Pausa")
        self.timer.start()

    def _avanza(self) -> None:
        if self.lista.currentRow() >= len(self.pasos) - 1:
            self.reproducir()          # al final se para solo
            return
        self.ir(self.lista.currentRow() + 1)

    def _mostrar(self, i: int) -> None:
        hay = 0 <= i < len(self.pasos)
        self.detalle.set_pasos([self.pasos[i]] if hay else [])
        self.posicion.setText(f"paso {i + 1} de {len(self.pasos)}" if hay else "sin pasos")
        self.btn_anterior.setEnabled(hay and i > 0)
        self.btn_siguiente.setEnabled(hay and i < len(self.pasos) - 1)
        self.btn_reproducir.setEnabled(len(self.pasos) > 1)


#: un cálculo que no acaba en este tiempo se detiene y se dice (auditoría 2026-10-12)
PLAZO_SEGUNDOS = 60.0


class CalculadoraView(QWidget):
    """Una calculadora sobre ``ops``: editor, vista previa, resultado, pasos y gráfica."""

    # Botones que el PageHeader refleja (spec §8.1), en el orden en que se reflejan.
    ACCIONES = ("btn_calcular", "btn_cancelar", "btn_ejemplo", "btn_copiar", "btn_exportar", "btn_enviar")

    def __init__(self, ops: tuple[str, ...], parent=None):
        super().__init__(parent)
        self.ultimo: C.Resultado | None = None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)   # el motor tiene límites de tiempo globales
        self.operacion = QComboBox()
        self.operacion.setAccessibleName("Operación (escribe para buscar)")
        self.operacion.addItems(list(ops))
        self.buscador = desplegable_buscable(self.operacion)
        self.nivel = QComboBox()
        self.nivel.setAccessibleName("Nivel de detalle de los pasos")
        self.nivel.addItems(["resumen", "paso", "detallado"])
        self.nivel.setCurrentText("paso")
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName("Entrada: fórmula o JSON")
        self.editor.setTabChangesFocus(True)
        self.editor.setMaximumHeight(90)
        self.previa = QLabel()
        self.previa.setAccessibleName("Vista previa")
        self.previa.setWordWrap(True)
        self.btn_calcular = QPushButton("&Calcular")
        self.btn_calcular.setAccessibleName("Calcular (Ctrl+Intro)")
        self.btn_cancelar = QPushButton("Ca&ncelar")
        self.btn_cancelar.setAccessibleName("Detener el cálculo en curso (Esc)")
        self.btn_cancelar.setEnabled(False)
        self._cancelador: C.Cancelador | None = None
        self.btn_ejemplo = QPushButton("&Ejemplo")
        self.btn_ejemplo.setAccessibleName("Cargar la entrada de ejemplo")
        self.btn_copiar = QPushButton("&Copiar")
        self.btn_copiar.setAccessibleName("Copiar el resultado al portapapeles")
        self.btn_exportar = QPushButton("E&xportar PNG")
        self.btn_exportar.setAccessibleName("Exportar la gráfica a PNG")
        self.btn_exportar.setEnabled(False)
        self.btn_enviar = QPushButton("En&viar a…")
        self.btn_enviar.setAccessibleName("Enviar el resultado a otra calculadora")
        self.btn_enviar.setEnabled(False)
        self.salida = QPlainTextEdit(readOnly=True)
        self.salida.setAccessibleName("Resultado")
        self.pasos = PasosPanel()
        self.grafica = PlotView("Gráfica")
        self.descripcion = QLabel()
        self.descripcion.setWordWrap(True)
        self.descripcion.setAccessibleName("Descripción de la gráfica")
        self.grafica3d = PlotView3D("Gráfica 3D")
        self.descripcion3d = QLabel()
        self.descripcion3d.setWordWrap(True)
        self.descripcion3d.setAccessibleName("Descripción de la gráfica 3D")

        form = QFormLayout()
        form.addRow("Operación", self.operacion)
        form.addRow("Entrada", self.editor)
        form.addRow("Vista previa", self.previa)
        botones = QHBoxLayout()
        for w in (self.btn_calcular, self.btn_cancelar, self.btn_ejemplo, QLabel("Detalle"),
                  self.nivel,
                  self.btn_copiar, self.btn_exportar, self.btn_enviar):
            botones.addWidget(w)
        botones.addStretch(1)
        # Las acciones las enseña el PageHeader de la página y pulsan estos botones (spec
        # §8.1): aquí quedan ocultos, con su lógica de habilitación, atajos y slots intactos.
        for b in self.ACCIONES:
            getattr(self, b).hide()
        izquierda = QWidget()
        li = QVBoxLayout(izquierda)
        li.setContentsMargins(0, 0, 0, 0)
        li.addLayout(form)
        li.addLayout(botones)
        li.addWidget(self.salida, 1)
        from academic_core.ui.workspace import Tabs
        derecha = Tabs()  # spec §7.3
        derecha.addTab(self.pasos, "Pasos")
        figura = QWidget()
        lf = QVBoxLayout(figura)
        lf.addWidget(self.grafica, 1)
        lf.addWidget(self.descripcion)
        derecha.addTab(figura, "Gráfica")
        figura3d = QWidget()
        l3 = QVBoxLayout(figura3d)
        l3.addWidget(self.grafica3d, 1)
        l3.addWidget(self.descripcion3d)
        derecha.addTab(figura3d, "Gráfica 3D")
        self.derecha = derecha
        split = QSplitter()
        split.addWidget(izquierda)
        split.addWidget(derecha)
        lay = QVBoxLayout(self)
        lay.addWidget(split)

        self.editor.textChanged.connect(lambda: self.previa.setText(
            vista_previa(self.editor.toPlainText())))
        # «activated» y no «currentTextChanged»: con el desplegable editable, cada
        # letra tecleada cambiaría el texto y borraría el editor a cada pulsación.
        # Solo la elección explícita carga el ejemplo: clic o Intro en la lista
        # del desplegable, Intro en la del buscador, o Intro con el nombre exacto.
        self.operacion.activated.connect(self.cargar_ejemplo)
        self.buscador.activated.connect(lambda *_: self.cargar_ejemplo())
        self.operacion.lineEdit().returnPressed.connect(self._elegir_escrito)
        self.btn_ejemplo.clicked.connect(self.cargar_ejemplo)
        self.btn_calcular.clicked.connect(self.calcular)
        self.btn_cancelar.clicked.connect(self.cancelar)
        self.btn_copiar.clicked.connect(lambda: copiar_texto(self.salida.toPlainText()))
        self.btn_exportar.clicked.connect(self.exportar)
        self.btn_enviar.clicked.connect(self.pedir_envio)
        self.nivel.currentTextChanged.connect(
            lambda n: self.pasos.poner(self.ultimo.traza if self.ultimo else None, n))
        # cada pestaña tiene su calculadora: el atajo es de la que tiene el foco, si no
        # serían trece atajos iguales en la ventana y Qt no dispararía ninguno
        for tecla, accion in (("Ctrl+Return", self.btn_calcular.click),
                              ("Ctrl+Enter", self.btn_calcular.click),
                              ("Escape", self.btn_cancelar.click),
                              ("Alt+Left", self.pasos.btn_anterior.click),
                              ("Alt+Right", self.pasos.btn_siguiente.click)):
            atajo = QShortcut(QKeySequence(tecla), self, activated=accion)
            atajo.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.cargar_ejemplo()

    def cargar_ejemplo(self, *_):
        self.editor.setPlainText(muestra(self.operacion.currentText()))

    def _elegir_escrito(self) -> None:
        """Intro con el nombre exacto escrito: lo elige y carga su ejemplo."""
        texto = self.operacion.currentText().strip().lower()
        for i in range(self.operacion.count()):
            if self.operacion.itemText(i).lower() == texto:
                self.operacion.setCurrentIndex(i)
                self.cargar_ejemplo()
                return

    def calcular(self) -> None:
        try:
            pet = C.Peticion(self.operacion.currentText(), leer_entrada(self.editor.toPlainText()),
                             nivel=self.nivel.currentText(),
                             limites=C.Limites(timeout_segundos=PLAZO_SEGUNDOS))
        except Exception as exc:  # noqa: BLE001 — el error se enseña, no se propaga
            self._error(exc)
            return
        self.btn_calcular.setEnabled(False)
        self.btn_cancelar.setEnabled(True)
        self.salida.setPlainText("calculando… (Esc para cancelar)")
        k = self._cancelador = C.Cancelador()
        w = ServiceWorker(C.calcular, pet, k)
        # métodos y no lambdas: así Qt entrega la señal en el hilo de la interfaz.
        # Un cálculo cancelado puede responder tarde: solo cuenta el vigente.
        w.signals.cancelador = k
        w.signals.finished.connect(self._resultado)
        w.signals.failed.connect(self._error)
        self.pool.start(w)

    def _caducada(self) -> bool:
        k = getattr(self.sender(), "cancelador", None)
        return k is not None and k is not self._cancelador

    def cancelar(self) -> None:
        if self._cancelador is not None:
            self._cancelador.cancelar("cancelado por el usuario")

    def _resultado(self, r: C.Resultado) -> None:
        if self._caducada():
            return
        self._cancelador = None
        self.btn_cancelar.setEnabled(False)
        self.btn_calcular.setEnabled(True)
        self.ultimo = r
        self.salida.setPlainText(texto_resultado(r))
        self.pasos.poner(r.traza, self.nivel.currentText())
        self.grafica.set_series(series_de(r.grafica))
        self.descripcion.setText(r.grafica.describe() if r.grafica else "este resultado no tiene gráfica")
        self.derecha.setTabEnabled(1, r.grafica is not None)
        curvas, mallas = curvas_de_3d(r.grafica), mallas_de_3d(r.grafica)
        self.grafica3d.set_datos(curvas, mallas)
        hay3d = bool(curvas or mallas)
        self.derecha.setTabEnabled(2, hay3d)
        self.descripcion3d.setText(
            r.grafica.describe() if hay3d else "este resultado no tiene gráfica 3D")
        self.btn_exportar.setEnabled(r.grafica is not None)
        self.btn_enviar.setEnabled(texto_enviable(r) is not None)

    def _error(self, exc) -> None:
        if self._caducada():
            return
        self._cancelador = None
        self.btn_cancelar.setEnabled(False)
        self.btn_calcular.setEnabled(True)
        self.ultimo = None
        msg = getattr(exc, "message", None) or str(exc)
        self.salida.setPlainText(f"⚠ {msg}")
        llevar_al_error(self.editor, posicion_error(msg))
        self.pasos.poner(None, self.nivel.currentText())
        self.grafica.set_series([])
        self.descripcion.setText("")
        self.grafica3d.set_datos([], [])
        self.descripcion3d.setText("")
        self.derecha.setTabEnabled(2, False)
        self.btn_exportar.setEnabled(False)
        self.btn_enviar.setEnabled(False)

    def exportar(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar gráfica", "", "PNG (*.png)")
        if ruta:
            exportar_png(self.grafica, ruta)

    def pedir_envio(self) -> None:
        panel = self.window()
        while panel is not None and not isinstance(panel, MathLabPanel):
            panel = panel.parent()
        if panel is None or self.ultimo is None:
            return
        dialogo = DialogoEnvio(panel.calculadoras["Calculadoras"], self)
        if dialogo.exec():
            enviar_a(panel, self, dialogo.destino())

    def estado(self) -> tuple[str, str, str]:
        """Lo persistente de la vista: operación, entrada y nivel."""
        return (self.operacion.currentText(), self.editor.toPlainText(),
                self.nivel.currentText())

    def poner_estado(self, op: str, entrada: str, nivel: str) -> None:
        """Lo contrario: con lo guardado, sin calcular nada."""
        i = self.operacion.findText(op)
        if i >= 0:
            self.operacion.setCurrentIndex(i)
        if nivel in ("resumen", "paso", "detallado"):
            self.nivel.setCurrentText(nivel)
        self.editor.setPlainText(entrada)


class EjerciciosView(QWidget):
    """Ejercicios sembrados con insignia E/G, convenciones, pistas y corrección (§7, §9)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        from academic_core.domain.circuits.mathlab import ejercicios as E

        self.E = E
        self.ejercicio = None
        self.n_pistas = 0
        self.tema = QComboBox()
        self.tema.setAccessibleName("Tema")
        self.tema.addItems(list(E.TEMAS))
        # El ancho lo pone la página, no el tema más largo (D10: sin scroll horizontal).
        self.tema.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.tema.setMinimumContentsLength(10)
        self.dificultad = QComboBox()
        self.dificultad.setAccessibleName("Dificultad")
        self.dificultad.addItems(["facil", "media", "dificil"])
        self.dificultad.setCurrentText("media")
        self.semilla = QSpinBox()
        self.semilla.setAccessibleName("Semilla")
        self.semilla.setRange(1, 10 ** 6)
        self.btn_generar = QPushButton("&Generar")
        self.insignia = QLabel()
        self.insignia.setAccessibleName("Respaldo del ejercicio")
        self.insignia.setObjectName("Badge")
        self.enunciado = QLabel()
        self.enunciado.setWordWrap(True)
        self.enunciado.setAccessibleName("Enunciado")
        self.convenciones = QLabel()
        self.convenciones.setWordWrap(True)
        self.convenciones.setAccessibleName("Convenciones declaradas")
        self.respuesta = QLineEdit()
        self.respuesta.setAccessibleName("Tu respuesta")
        self.previa = QLabel()
        self.previa.setAccessibleName("Vista previa de la respuesta")
        self.btn_corregir = QPushButton("C&orregir")
        self.btn_pista = QPushButton("&Pista")
        self.btn_solucion = QPushButton("&Ver solución")
        self.salida = QTextBrowser()
        self.salida.setAccessibleName("Corrección, pistas y solución")

        # Etiqueta encima del campo (spec §7.9, D8): la fila cabe en la página (D10).
        from PySide6.QtWidgets import QGridLayout
        arriba = QGridLayout()
        arriba.setHorizontalSpacing(8)
        arriba.setVerticalSpacing(4)
        for col, (etiqueta, w) in enumerate((("Tema", self.tema), ("Dificultad", self.dificultad),
                                             ("Semilla", self.semilla))):
            rotulo = QLabel(etiqueta)
            rotulo.setProperty("role", "key")
            rotulo.setBuddy(w)
            arriba.addWidget(rotulo, 0, col)
            arriba.addWidget(w, 1, col)
        arriba.addWidget(self.btn_generar, 1, 3)
        arriba.setColumnStretch(0, 1)
        arriba.setColumnStretch(4, 1)
        acciones = QHBoxLayout()
        for w in (self.btn_corregir, self.btn_pista, self.btn_solucion):
            acciones.addWidget(w)
        acciones.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(arriba)
        lay.addWidget(self.insignia)
        lay.addWidget(self.enunciado)
        lay.addWidget(self.convenciones)
        form = QFormLayout()
        form.addRow("Respuesta", self.respuesta)
        form.addRow("Vista previa", self.previa)
        lay.addLayout(form)
        lay.addLayout(acciones)
        lay.addWidget(self.salida, 1)

        self.btn_generar.clicked.connect(self.generar)
        self.btn_corregir.clicked.connect(self.corregir)
        self.respuesta.returnPressed.connect(self.btn_corregir.click)
        self.btn_pista.clicked.connect(self.pista)
        self.btn_solucion.clicked.connect(self.solucion)
        self.respuesta.textChanged.connect(lambda t: self.previa.setText(vista_previa(t)))
        self._activa(False)

    def _activa(self, si: bool) -> None:
        for w in (self.respuesta, self.btn_corregir, self.btn_pista, self.btn_solucion):
            w.setEnabled(si)

    def _peticion(self, calculo: str, **extra) -> dict:
        return {"calculo": calculo, "tema": self.tema.currentText(),
                "dificultad": self.dificultad.currentText(), "semilla": self.semilla.value(), **extra}

    def generar(self) -> None:
        try:
            ex = self.E.genera(self.tema.currentText(), self.dificultad.currentText(),
                               self.semilla.value())
        except Exception as exc:  # noqa: BLE001 — se dice por qué, no se inventa uno
            self.ejercicio = None
            self._activa(False)
            self.salida.setPlainText(f"⚠ {getattr(exc, 'message', None) or exc}")
            return
        self.ejercicio, self.n_pistas = ex, 0
        self.insignia.setText(f"[{RESPALDO.get(ex.respaldo, ex.respaldo)}] · {ex.asignatura} · "
                              f"{ex.dificultad} · se entrega: {ex.tipo}")
        self.enunciado.setText(ex.enunciado)
        self.convenciones.setText(
            "convenciones: " + "; ".join(f"{k} = {v}" for k, v in ex.convenciones)
            if ex.convenciones else "convenciones: las del motor por defecto")
        self.respuesta.clear()
        self.salida.clear()
        self._activa(True)
        self.respuesta.setFocus()

    def corregir(self) -> None:
        if self.ejercicio is None:
            return
        try:
            pet = C.Peticion("ejercicio", self._peticion(
                "corrige", respuesta=leer_entrada(self.respuesta.text())),
                limites=C.Limites(timeout_segundos=PLAZO_SEGUNDOS))
        except Exception as exc:  # noqa: BLE001
            self.salida.setPlainText(f"⚠ {getattr(exc, 'message', None) or exc}")
            return
        # fuera del hilo de la interfaz: corregir puede resolver la ecuación entera
        self.btn_corregir.setEnabled(False)
        self.salida.setPlainText("corrigiendo…")
        w = ServiceWorker(C.calcular, pet)
        w.signals.finished.connect(self._corregido)
        w.signals.failed.connect(self._corregido)
        self.pool.start(w)

    def _corregido(self, r) -> None:
        self.btn_corregir.setEnabled(self.ejercicio is not None)
        if isinstance(r, C.Resultado):
            self.salida.setPlainText(f"{r.exacto}\n(sello: {r.sello.verdict})")
        else:
            self.salida.setPlainText(f"⚠ {getattr(r, 'message', None) or r}")

    def pista(self) -> None:
        if self.ejercicio is None:
            return
        self.n_pistas = min(self.n_pistas + 1, len(self.ejercicio.pistas))
        dadas = self.ejercicio.pistas_hasta(self.n_pistas)
        self.salida.setPlainText("\n".join(f"pista {i + 1}: {p}" for i, p in enumerate(dadas))
                                 or "este ejercicio no tiene pistas")

    def solucion(self) -> None:
        if self.ejercicio is None:
            return
        ex = self.ejercicio
        self.salida.setPlainText(f"solución: {ex.solucion}\n\n{ex.solucion_pasos}".rstrip())


class DialogoEnvio(QDialog):
    """Elegir a qué operación mandar el resultado, buscando entre las 80."""

    def __init__(self, vista_destino, parent=None):
        from PySide6.QtWidgets import QDialogButtonBox
        super().__init__(parent)
        self.setWindowTitle("Enviar a otra calculadora")
        self.combo = QComboBox()
        self.combo.setAccessibleName("Operación de destino (escribe para buscar)")
        self.combo.addItems([vista_destino.operacion.itemText(i)
                             for i in range(vista_destino.operacion.count())])
        desplegable_buscable(self.combo)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("El resultado entra como entrada de:"))
        lay.addWidget(self.combo)
        lay.addWidget(botones)

    def destino(self) -> str:
        return self.combo.currentText()


def enviar_a(panel, origen: CalculadoraView, op: str) -> bool:
    """El resultado de una vista como entrada de «Calculadoras» con la operación.

    Pone el texto de la expresión exacta en el editor de destino, cambia a su
    pestaña y le da el foco: el alumno solo pulsa Calcular. False sin expresión
    que mandar o sin destino (no se inventa nada en ningún caso).
    """
    texto = texto_enviable(origen.ultimo)
    destino = panel.calculadoras.get("Calculadoras")
    if texto is None or destino is None:
        return False
    i = destino.operacion.findText(op)
    if i < 0:
        return False
    destino.operacion.setCurrentIndex(i)
    destino.editor.setPlainText(texto)
    panel.pestanas.setCurrentWidget(destino)
    destino.editor.setFocus()
    return True


class _EspejoVista(QObject):
    """Los botones del PageHeader pulsan los de la calculadora visible y siguen su estado."""

    def __init__(self, pila: QStackedWidget, botones: dict[str, QPushButton]):
        super().__init__(pila)
        self.pila = pila
        self.botones = botones
        self.vista: CalculadoraView | None = None
        for nombre, b in botones.items():
            b.clicked.connect(lambda _c=False, n=nombre: self._pulsa(n))
        pila.currentChanged.connect(self._enlaza)
        self._enlaza()

    def _fuentes(self):
        return [getattr(self.vista, n) for n in self.botones] if self.vista is not None else []

    def _enlaza(self, *_a) -> None:
        for f in self._fuentes():
            f.removeEventFilter(self)
        v = self.pila.currentWidget()
        self.vista = v if isinstance(v, CalculadoraView) else None
        for f in self._fuentes():
            f.installEventFilter(self)
        self.sincroniza()

    def _pulsa(self, nombre: str) -> None:
        if self.vista is not None:
            getattr(self.vista, nombre).click()

    def sincroniza(self) -> None:
        for nombre, b in self.botones.items():
            fuente = getattr(self.vista, nombre) if self.vista is not None else None
            b.setEnabled(fuente is not None and fuente.isEnabled())
            b.setToolTip(fuente.accessibleName() if fuente is not None else
                         "Elige una calculadora en «Temas»")

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if event.type() == QEvent.Type.EnabledChange:
            self.sincroniza()
        return False


class MathLabPanel(QWidget):
    """Laboratorio de Matemáticas (§9): bloques, Calculadoras y Ejercicios."""

    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._restaurando = True   # hasta cargar_estado: nada que guardar todavía
        todas = operaciones()
        from academic_core.ui.workspace import ListStack, PageHeader, Panel
        # Los bloques se eligen en una lista «Temas», no en 14 pestañas (spec §7.4, D10).
        self.lista_temas = QListWidget()
        self.lista_temas.setAccessibleName("Temas del laboratorio de matemáticas")
        self.pestanas = ListStack(self.lista_temas)
        self.pestanas.setAccessibleName("Bloques del laboratorio de matemáticas")
        self.calculadoras: dict[str, CalculadoraView] = {}
        for nombre, ops in BLOQUES:
            vista = CalculadoraView(tuple(o for o in ops if o in todas))
            self.calculadoras[nombre] = vista
            self.pestanas.addTab(vista, nombre)
        self.calculadoras["Calculadoras"] = CalculadoraView(todas)
        self.pestanas.addTab(self.calculadoras["Calculadoras"], "Calculadoras")
        self.ejercicios = EjerciciosView()
        self.pestanas.addTab(self.ejercicios, "Ejercicios")
        temas = Panel("Temas")
        temas.add(self.lista_temas, 1)
        temas.setFixedWidth(240)
        trabajo = Panel("Trabajo")
        trabajo.add(self.pestanas, 1)
        cuerpo = QSplitter()
        cuerpo.addWidget(temas)
        cuerpo.addWidget(trabajo)
        cuerpo.setStretchFactor(1, 1)
        cuerpo.setChildrenCollapsible(False)

        # PageHeader (spec §8.1): P «Calcular»; S «Ejemplo», «Copiar»; «Cancelar» solo
        # durante un cálculo; «…»: Exportar PNG, Enviar a…. Actúan sobre la calculadora
        # visible y copian su habilitación; en «Ejercicios» quedan deshabilitados.
        textos = {"btn_calcular": "Calcular", "btn_cancelar": "Cancelar", "btn_ejemplo": "Ejemplo",
                  "btn_copiar": "Copiar", "btn_exportar": "Exportar PNG", "btn_enviar": "Enviar a…"}
        self.acciones = {n: QPushButton(t) for n, t in textos.items()}
        self.page_header = hdr = PageHeader()
        hdr.set_primary(self.acciones["btn_calcular"])
        hdr.add_secondary(self.acciones["btn_ejemplo"])
        hdr.add_secondary(self.acciones["btn_copiar"])
        hdr.add_transient(self.acciones["btn_cancelar"])
        hdr.add_overflow_button(self.acciones["btn_exportar"])
        hdr.add_overflow_button(self.acciones["btn_enviar"])
        hdr.layout().setContentsMargins(12, 12, 12, 0)
        self._espejo = _EspejoVista(self.pestanas, self.acciones)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(hdr)
        lay.addWidget(cuerpo, 1)
        for vista in self.calculadoras.values():
            vista.operacion.currentIndexChanged.connect(lambda *_: self.guardar_estado())
            vista.editor.textChanged.connect(lambda *_: self.guardar_estado())
            vista.nivel.currentIndexChanged.connect(lambda *_: self.guardar_estado())
        self.pestanas.currentChanged.connect(lambda *_: self.guardar_estado())
        self.cargar_estado()

    GRUPO = "mathlab"

    def guardar_estado(self) -> None:
        """Dónde estaba cada calculadora: operación, entrada y nivel, más la pestaña.

        Solo eso —ni resultados ni gráficas—: al abrir se restaura el trabajo, no
        se recalcula nada. Los settings salen de `state_store` para que los tests
        queden aislados con ACORE_DATA_DIR.
        """
        if self._restaurando:
            return                 # restaurar vista a vista dispara señales: sin
                                   # esto, guardar a medias pisaría lo aún no leído
        from academic_core.ui.state_store import shell_settings
        s = shell_settings()
        s.beginGroup(self.GRUPO)
        s.setValue("actual", self.pestanas.currentIndex())
        for i in range(self.pestanas.count()):
            w = self.pestanas.widget(i)
            if isinstance(w, CalculadoraView):
                op, entrada, nivel = w.estado()
                s.setValue(f"vista{i}/op", op)
                s.setValue(f"vista{i}/entrada", entrada)
                s.setValue(f"vista{i}/nivel", nivel)
        s.endGroup()
        # sin sync, otra instancia (u otro arranque) lee lo viejo: cada shell_settings
        # es un objeto distinto y el .ini no se relee solo
        s.sync()

    def cargar_estado(self) -> None:
        """Lo contrario, con topes: pestaña recortada e ignorando lo desconocido."""
        from academic_core.ui.state_store import shell_settings
        s = shell_settings()
        s.beginGroup(self.GRUPO)
        actual = s.value("actual", 0)
        for i in range(self.pestanas.count()):
            w = self.pestanas.widget(i)
            if isinstance(w, CalculadoraView):
                op = s.value(f"vista{i}/op", "")
                entrada = s.value(f"vista{i}/entrada", "")
                nivel = s.value(f"vista{i}/nivel", "paso")
                if op or entrada:
                    w.poner_estado(str(op), str(entrada), str(nivel))
        s.endGroup()
        try:
            actual = int(actual)
        except (TypeError, ValueError):
            actual = 0
        self.pestanas.setCurrentIndex(max(0, min(actual, self.pestanas.count() - 1)))
        self._restaurando = False
