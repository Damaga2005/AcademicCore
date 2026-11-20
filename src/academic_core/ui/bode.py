# SPDX-License-Identifier: MIT
"""CI-7: el diagrama de Bode del laboratorio (§17.5).

Magnitud (dB) y fase (rad) con **dos ejes verticales** ✓, el eje de frecuencia
**logarítmico** ✓ y la **banda de paso** marcada ✓ — los datos (``BodeData`` ✓)
los da el dominio certificado (``lab.instruments.evaluate_fr_viewer`` ✓).

El widget es una **vista** ✓: no calcula ni un milímetro ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTabWidget, QVBoxLayout, QWidget,
)

#: Unidades de frecuencia que acepta la importación de medidas (factor a Hz).
_FACTOR_F = {"": Decimal(1), "Hz": Decimal(1), "kHz": Decimal(1000),
             "MHz": Decimal(1000000)}

from academic_core.ui.especificacion import PanelEspecificacion
from academic_core.ui.plot import COLORES, Curva, Cursor, Ejes, Marcador, PlotWidget


class BodePlot(QWidget):
    """El diagrama de Bode: la magnitud a la izquierda y la fase a la derecha ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Diagrama de Bode")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Bode")

        self.etiqueta_banda = QLabel("")
        self.etiqueta_banda.setWordWrap(True)
        self.etiqueta_banda.setAccessibleName("Banda de paso")

        # CI-7 (reapertura, §8.9.1): MF/MG, GBW y referencia de −20 dB/déc.
        self.es_lazo = QCheckBox("es ganancia de lazo T(jω) (MF/MG)")
        self.es_lazo.setAccessibleName("Es ganancia de lazo")
        self.es_lazo.setToolTip("MF y MG solo tienen sentido si la curva es la "
                                "ganancia de lazo; márcalo si lo es")
        self.es_lazo.toggled.connect(self._repinta)
        self.etiqueta_marcas = QLabel("")
        self.etiqueta_marcas.setWordWrap(True)
        self.etiqueta_marcas.setAccessibleName("Marcas del Bode")
        self.marcas = None
        self._ultimo = None
        # CI-7 ola 18 (§8.10): medidas reales importadas y diagnóstico guiado.
        self.importar = QPushButton("Importar medidas (CSV)…")
        self.importar.setAccessibleName("Importar medidas reales")
        self.importar.setToolTip("CSV de dos columnas f[Hz],H[dB] (o x,curva,y)")
        self.importar.clicked.connect(self._elige_csv)
        # El orden de columnas es requisito esencial: debe verse, no solo estar en el tooltip.
        self.ayuda_csv = QLabel("Formato CSV: dos columnas f[Hz],H[dB] (o x,curva,y).")
        self.ayuda_csv.setObjectName("AyudaImportarCSV")
        self.ayuda_csv.setAccessibleName("Formato del CSV de medidas")
        self.ayuda_csv.setWordWrap(True)
        self.etiqueta_medidas = QLabel("")
        self.etiqueta_medidas.setWordWrap(True)
        self.etiqueta_medidas.setAccessibleName("Comparación con las medidas")
        self.medida = None
        self.comparacion = None
        self.diagnostico = ()

        # CI-7 ola 38 (§8.9.3): cursores A/B con pendiente en dB/década, pico de
        # resonancia (Mp, Q) y línea de especificación.
        self.cursor_a = QLineEdit()
        self.cursor_a.setAccessibleName("Cursor A (frecuencia, Hz)")
        self.cursor_a.setPlaceholderText("f de A (Hz)")
        self.cursor_b = QLineEdit()
        self.cursor_b.setAccessibleName("Cursor B (frecuencia, Hz)")
        self.cursor_b.setPlaceholderText("f de B (Hz)")
        for campo in (self.cursor_a, self.cursor_b):
            campo.editingFinished.connect(self._repinta)
        self.etiqueta_cursores = QLabel("cursores A/B: sin poner")
        self.etiqueta_cursores.setWordWrap(True)
        self.etiqueta_cursores.setAccessibleName("Lectura de los cursores A/B del Bode")
        self.lectura_log = None
        self.especificacion = PanelEspecificacion("dB", "Hz", log_x=True)
        self.especificacion.cambiado.connect(self._repinta)
        self.pico = None

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Bode")
        self.pestanas.addTab(self.grafica, "Bode")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        forma = QFormLayout()
        forma.setContentsMargins(0, 0, 0, 0)
        forma.addRow(self.etiqueta_banda)
        forma.addRow(self.es_lazo)
        forma.addRow(self.etiqueta_marcas)
        forma.addRow(self.importar)
        forma.addRow(self.ayuda_csv)
        forma.addRow(self.etiqueta_medidas)
        fila_cursores = QHBoxLayout()
        for w in (QLabel("A:"), self.cursor_a, QLabel("B:"), self.cursor_b):
            fila_cursores.addWidget(w)
        forma.addRow("Cursores:", fila_cursores)
        forma.addRow(self.etiqueta_cursores)
        forma.addRow(self.especificacion)
        raiz.addLayout(forma)

    def _elige_csv(self) -> None:
        from pathlib import Path
        ruta, _ = QFileDialog.getOpenFileName(self, "Medidas reales", "",
                                              "CSV (*.csv *.txt)")
        if ruta:
            self.importar_texto(Path(ruta).read_text(encoding="utf-8"))

    def importar_texto(self, texto: str, r_th=None) -> bool:
        """Lee las medidas (|H| en dB contra f) y las compara con la traza.

        Lo que no se entiende se dice en la etiqueta y no se pinta nada.
        """
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.medidas_reales import (
            MedidaReal, importa_medidas,
        )
        try:
            medida = importa_medidas(texto)
            if medida.y_unidad not in ("", "dB"):
                raise EntradaInvalida(
                    f"el Bode compara |H| en dB; las medidas vienen en {medida.y_unidad!r}")
            if medida.x_unidad not in _FACTOR_F:
                raise EntradaInvalida(
                    f"frecuencia en {medida.x_unidad!r}: usa Hz, kHz o MHz")
        except EntradaInvalida as exc:
            self.medida, self.comparacion, self.diagnostico = None, None, ()
            self.etiqueta_medidas.setText(f"medidas no importadas: {exc}")
            self._repinta()
            return False
        k = _FACTOR_F[medida.x_unidad]
        from decimal import localcontext
        with localcontext() as ctx:      # exacto: con 28 cifras redondeaba
            ctx.prec = 80
            puntos = tuple((x * k, y) for x, y in medida.puntos)
        self.medida = MedidaReal("f", "Hz", medida.y_nombre, "dB", puntos,
                                 medida.avisos)
        self._r_th = r_th
        self._repinta()
        return True

    def _compara(self, magnitud) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.medidas_reales import (
            compara_medidas, diagnostico, texto_diagnostico,
        )
        if self.medida is None:
            return              # la etiqueta la deja importar_texto
        if not magnitud:
            self.comparacion, self.diagnostico = None, ()
            self.etiqueta_medidas.setText("medidas importadas: no hay simulación "
                                          "con la que compararlas")
            return
        try:
            self.comparacion = compara_medidas(self.medida, magnitud, en_db=True,
                                               escala_log=True, unidad_simulada="dB")
        except EntradaInvalida as exc:
            self.comparacion, self.diagnostico = None, ()
            self.etiqueta_medidas.setText(f"no se comparan: {exc}")
            return
        self.diagnostico = diagnostico(self.comparacion,
                                       r_th=getattr(self, "_r_th", None))
        texto = texto_diagnostico(self.comparacion, self.diagnostico)
        if self.medida.avisos:
            texto += "\n" + "; ".join(self.medida.avisos)
        self.etiqueta_medidas.setText(texto)

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None and self._ultimo[0] is not None:
            self.fijar(*self._ultimo)
        elif self.medida is not None:
            self.fijar(None)    # solo las medidas: aún no hay simulación

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, bode, asintotas=None) -> None:
        """Pinta un ``BodeData`` ✓: magnitud, fase y banda de paso ✓.

        ``asintotas`` son los puntos de la asintota de la magnitud ✓ (el §17.5
        las pide superpuestas ✓): van con su propio estilo ✓.
        """
        magnitud = []
        fase = []
        for punto in getattr(bode, "points", ()):
            frecuencia = punto.frequency_hz
            if getattr(punto, "db", None) is not None:
                magnitud.append((frecuencia, punto.db))
            if getattr(punto, "unwrapped_rad", None) is not None:
                fase.append((frecuencia, punto.unwrapped_rad))
        ejes = Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB", etiqueta_der="rad",
                    x_log=True)
        curvas = []
        if magnitud:
            curvas.append(Curva(nombre="magnitud", puntos=tuple(magnitud),
                                 eje="izq", estilo="continua",
                                 color=COLORES[0]))
        if fase:
            curvas.append(Curva(nombre="fase", puntos=tuple(fase),
                                 eje="der", estilo="discontinua",
                                 color=COLORES[1]))
        if asintotas:
            puntos_asintota = tuple(
                (Decimal(str(w)), Decimal(str(v))) for w, v in asintotas)
            if puntos_asintota:
                curvas.append(Curva(nombre="asíntota", puntos=puntos_asintota,
                                    eje="izq", estilo="punteada",
                                    color=COLORES[3]))
        from academic_core.domain.circuits.circuits.bode_marcas import (
            marcas_bode,
            texto_marcas,
        )
        self._ultimo = (bode, asintotas)
        self.marcas = marcas_bode(bode, es_lazo=self.es_lazo.isChecked())
        if self.marcas.referencia:
            curvas.append(Curva(nombre="−20 dB/déc (GBW/f)",
                                puntos=self.marcas.referencia, eje="izq",
                                estilo="punteada", color=COLORES[2]))
        cursores = []
        for atributo, etiqueta in (("bandwidth_lo_hz", "paso"),
                                   ("bandwidth_hi_hz", "paso")):
            valor = getattr(bode, atributo, None)
            if valor is not None:
                cursores.append(Cursor(Decimal(str(valor)), etiqueta))
        for valor, etiqueta in ((self.marcas.f_3db, "−3 dB"),
                                (self.marcas.f_unidad, "0 dB"),
                                (self.marcas.f_180, "−180°")):
            if valor is not None:
                cursores.append(Cursor(valor, etiqueta))
        self.etiqueta_marcas.setText(texto_marcas(self.marcas))
        if self.medida is not None:
            curvas.append(Curva(nombre="medida", puntos=self.medida.puntos,
                                eje="izq", estilo="puntos", color=COLORES[4]))
        self._compara(magnitud)
        marcadores = []
        # CI-7 ola 38: pico de resonancia (Mp, Q), cursores A/B y especificación
        marcadores.extend(self._anota_pico(magnitud))
        cursores.extend(self._cursores_ab(magnitud))
        lineas, marcas_spec = self.especificacion.evalua(magnitud)
        curvas.extend(lineas)
        marcadores.extend(marcas_spec)
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores), tuple(marcadores))
        self.etiqueta_banda.setText(self._texto_banda(bode))
        self.pestanas.setTabText(1, "Datos")

    def _anota_pico(self, magnitud) -> list:
        """El pico de resonancia de la magnitud con su Mp y su Q (si los hay)."""
        from academic_core.domain.circuits.circuits.anotaciones import pico_resonancia
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.pico = None
        try:
            pico = pico_resonancia(magnitud) if magnitud else None
        except EntradaInvalida:
            return []
        if pico is None:
            return []
        self.pico = pico
        q = "" if pico.q is None else f" · Q ≈ {float(pico.q):.4g}"
        texto = f"Mp = {float(pico.mp_db):+.4g} dB a {float(pico.f_pico):.6g} Hz{q}"
        previo = self.etiqueta_marcas.text()
        self.etiqueta_marcas.setText(f"{previo}\n{texto}".strip())
        return [Marcador(pico.f_pico, pico.y_pico, f"Mp {float(pico.mp_db):+.3g} dB{q}")]

    def _cursores_ab(self, magnitud) -> list:
        """Cursores A/B con ΔdB y pendiente en dB/década (dominio ``cursores_log``)."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.cursores_log import lectura_log
        self.lectura_log = None
        a = self.cursor_a.text().strip().replace(",", ".")
        b = self.cursor_b.text().strip().replace(",", ".")
        if not a and not b:
            self.etiqueta_cursores.setText("cursores A/B: sin poner")
            return []
        if not a or not b:
            self.etiqueta_cursores.setText("cursores A/B: pon los dos")
            return []
        try:
            lec = lectura_log(magnitud, a, b)
        except EntradaInvalida as exc:
            self.etiqueta_cursores.setText(f"cursores: {exc}")
            return []
        self.lectura_log = lec

        def g(v):
            return "—" if v is None else f"{float(v):.6g}"
        partes = [f"A: f = {g(lec.xa)} Hz, |H| = {g(lec.ya)} dB",
                  f"B: f = {g(lec.xb)} Hz, |H| = {g(lec.yb)} dB",
                  f"Δ = {g(lec.dy)} dB en {g(lec.decadas)} déc ({g(lec.octavas)} oct)",
                  f"pendiente = {g(lec.pendiente_db_decada)} dB/déc "
                  f"({g(lec.pendiente_db_octava)} dB/oct)"]
        if lec.avisos:
            partes.append("; ".join(lec.avisos))
        self.etiqueta_cursores.setText(" · ".join(partes))
        return [Cursor(lec.xa, "A"), Cursor(lec.xb, "B")]

    @staticmethod
    def _texto_banda(bode) -> str:
        """La banda de paso en texto (§17.7 ✓: el resumen verbal ✓)."""
        lo = getattr(bode, "bandwidth_lo_hz", None)
        hi = getattr(bode, "bandwidth_hi_hz", None)
        umbral = getattr(bode, "bandwidth_threshold_db", None)
        if lo is None or hi is None:
            return "banda de paso: no determinada"
        partes = [f"banda de paso: de {lo} a {hi} Hz"]
        if umbral is not None:
            partes.append(f"(umbral {umbral} dB)")
        return " · ".join(partes)
