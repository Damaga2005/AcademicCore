# SPDX-License-Identifier: MIT
"""CI-7: el osciloscopio del laboratorio (§17.5).

La forma de onda con **cursores** y **medidas** ✓, sobre el núcleo de gráficas
compartido (:mod:`academic_core.ui.plot` ✓).

El widget es una **vista** ✓: recibe los datos ya resueltos (los canales del
``ScopeData`` ✓) y los pinta ✓.  Las medidas las calcula el **dominio**
(``circuits.simulacion.mide`` ✓, §8.9.4 ✓) y aquí solo se muestran ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QLabel, QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Cursor, Ejes, PlotWidget


class ScopePlot(QWidget):
    """El osciloscopio: los canales, los cursores y las medidas ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Osciloscopio")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Forma de onda")

        self.etiqueta_medidas = QLabel("")
        self.etiqueta_medidas.setWordWrap(True)
        self.etiqueta_medidas.setAccessibleName("Medidas")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Osciloscopio")
        self.pestanas.addTab(self.grafica, "Forma de onda")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        self._forma = QFormLayout()
        self._forma.setContentsMargins(0, 0, 0, 0)
        self._forma.addRow(self.etiqueta_medidas)
        # CI-7 (reapertura, §8.10): el modo X-Y (Lissajous) con dos canales.
        self.modo_xy = QCheckBox("modo X-Y (canal 1 en X, canal 2 en Y)")
        self.modo_xy.setAccessibleName("Modo X-Y")
        self.modo_xy.setEnabled(False)
        self.modo_xy.toggled.connect(self._repinta)
        self.etiqueta_xy = QLabel("")
        self.etiqueta_xy.setWordWrap(True)
        self.etiqueta_xy.setAccessibleName("Lectura X-Y")
        self._forma.addRow(self.modo_xy)
        self._forma.addRow(self.etiqueta_xy)
        # CI-7 ola 17 (§8.10): la sonda real carga el circuito (R ∥ C).
        self.sonda = QComboBox()
        self.sonda.setAccessibleName("Sonda del osciloscopio")
        for texto, clave in (("ideal (no carga)", None),
                             ("×1: 1 MΩ ∥ 100 pF", "x1"),
                             ("×10: 10 MΩ ∥ 15 pF", "x10")):
            self.sonda.addItem(texto, clave)
        self.etiqueta_sonda = QLabel("")
        self.etiqueta_sonda.setWordWrap(True)
        self.etiqueta_sonda.setAccessibleName("Carga de la sonda")
        self._forma.addRow("Sonda:", self.sonda)
        self._forma.addRow(self.etiqueta_sonda)
        # CI-7 ola 19 (§8.10): ancho de banda finito del canal (un polo).
        from academic_core.domain.circuits.circuits.ancho_banda import (
            ANCHOS_OSCILOSCOPIO,
        )
        self.ancho_banda = QComboBox()
        self.ancho_banda.setAccessibleName("Ancho de banda del osciloscopio")
        for valor in ANCHOS_OSCILOSCOPIO:
            self.ancho_banda.addItem("sin límite" if valor is None else _hz(valor), valor)
        self.ancho_banda.currentIndexChanged.connect(self._repinta)
        self.etiqueta_bw = QLabel("")
        self.etiqueta_bw.setWordWrap(True)
        self.etiqueta_bw.setAccessibleName("Ancho de banda del canal")
        self._forma.addRow("Ancho de banda:", self.ancho_banda)
        self._forma.addRow(self.etiqueta_bw)
        # CI-7 ola 20 (§8.10): medidas reales t[s], v[V] contra el canal 1.
        from academic_core.ui.medidas_import import ImportadorMedidas
        self.medidas = ImportadorMedidas(base_x="s", base_y="V")
        self.medidas.cambiado.connect(self._repinta)
        self._forma.addRow(self.medidas)
        self._ultimo = None
        self.lissajous = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addLayout(self._forma)

    @staticmethod
    def _vista(canal, bw) -> tuple:
        """Los valores del canal vistos con el ancho de banda ``bw``."""
        from academic_core.domain.circuits.circuits.ancho_banda import filtra_canal
        if bw is None:
            return tuple(canal.coupled)
        return filtra_canal(canal.times, canal.coupled, bw)

    @staticmethod
    def _texto_bw(bw) -> str:
        if bw is None:
            return ""
        from academic_core.domain.circuits.circuits.ancho_banda import tiempo_subida
        return (f"canal de {_hz(bw)} (un polo): tiempo de subida ≈ "
                f"{float(tiempo_subida(bw)):.3g} s; las medidas son de la señal "
                "sin filtrar")

    def sonda_real(self):
        """``None`` (ideal), ``"x1"`` o ``"x10"``."""
        return self.sonda.currentData()

    def fijar_carga(self, comparacion) -> None:
        """Lo que la sonda real ha cambiado en las medidas (vacío si nada)."""
        if not comparacion:
            self.etiqueta_sonda.setText("")
            return
        lineas = []
        for clave, ideal, real, desv, detalle in comparacion:
            d = "—" if desv is None else f"{float(desv) * 100:+.4g} %"
            lineas.append(f"{clave}: ideal {ideal} · con sonda {real} · desviación {d}")
        lineas.append(comparacion[0][4])
        self.etiqueta_sonda.setText("\n".join(lineas))

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(*self._ultimo)
        elif self.medidas.medida is not None:
            self.fijar(None)     # solo la medida: aún no hay simulación

    def fijar(self, scope, medidas: dict | None = None) -> None:
        """Pinta los canales de un ``ScopeData`` ✓ con su cursor de disparo ✓.

        ``medidas`` son las que da el dominio (``circuits.simulacion.mide`` ✓):
        aquí solo se muestran ✓.
        """
        self._ultimo = (scope, medidas)
        canales = getattr(scope, "channels", ())
        self.modo_xy.setEnabled(len(canales) >= 2)
        if len(canales) < 2 and self.modo_xy.isChecked():
            self.modo_xy.blockSignals(True)
            self.modo_xy.setChecked(False)
            self.modo_xy.blockSignals(False)
        if self.modo_xy.isChecked():
            self._fijar_xy(scope, medidas)
            return
        self.etiqueta_xy.setText("" if len(canales) >= 2
                                 else "X-Y: hace falta un segundo canal")
        curvas = []
        bw = self.ancho_banda.currentData()
        self.etiqueta_bw.setText(self._texto_bw(bw))
        for indice, canal in enumerate(canales):
            puntos = tuple(zip(canal.times, self._vista(canal, bw)))
            curvas.append(Curva(
                nombre=getattr(canal, "probe_key", f"canal {indice + 1}"),
                puntos=puntos,
                eje="izq",
                estilo="continua" if indice == 0 else "discontinua",
                color=COLORES[indice % len(COLORES)]))
        etiqueta_y = ""
        if canales:
            etiqueta_y = getattr(canales[0], "unit_label", "")
        # la medida se compara con el canal 1 tal como se ve (con su BW)
        medida = self.medidas.curva_y_compara(curvas[0].puntos if curvas else (),
                                              etiqueta_y or None)
        if medida is not None:
            curvas.append(medida)
        ejes = Ejes(etiqueta_x="t", etiqueta_izq=etiqueta_y)
        cursores = []
        disparo = getattr(scope, "trigger_time", None)
        if disparo is not None:
            cursores.append(Cursor(Decimal(str(disparo)), "disparo"))
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores))
        self.etiqueta_medidas.setText(self._texto_medidas(medidas))
        self.pestanas.setTabText(1, "Datos")

    def _fijar_xy(self, scope, medidas) -> None:
        """Lissajous: los pares los forma el dominio (``simulacion.lissajous``)."""
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.simulacion import lissajous
        try:
            xy = lissajous(scope)
        except EntradaInvalida as exc:
            self.lissajous = None
            self.grafica.fijar(Ejes(etiqueta_x="X", etiqueta_izq="Y"), ())
            self.etiqueta_xy.setText(f"X-Y no disponible: {exc}")
            return
        self.lissajous = xy
        ejes = Ejes(etiqueta_x=f"{xy.canal_x} ({xy.unidad_x})",
                    etiqueta_izq=f"{xy.canal_y} ({xy.unidad_y})")
        self.grafica.fijar(ejes, (Curva(nombre=f"{xy.canal_y} contra {xy.canal_x}",
                                        puntos=xy.puntos, eje="izq",
                                        estilo="continua", color=COLORES[0]),))
        if xy.desfase_grados is None:
            texto = f"X-Y: {xy.detalle}"
        else:
            texto = f"X-Y: |φ| ≈ {float(xy.desfase_grados):.4g}° ({xy.detalle})"
        self.etiqueta_xy.setText(texto)
        self.etiqueta_medidas.setText(self._texto_medidas(medidas))
        self.pestanas.setTabText(1, "Datos")

    @staticmethod
    def _texto_medidas(medidas: dict | None) -> str:
        """Las medidas en texto (§17.7 ✓: nunca solo color ✓)."""
        if not medidas:
            return "sin medidas"
        etiquetas = (("media", "media"), ("eficaz", "RMS"), ("max", "máximo"),
                     ("min", "mínimo"), ("pp", "Vpp"), ("periodo", "periodo"))
        partes = []
        for clave, texto in etiquetas:
            if clave in medidas:
                partes.append(f"{texto} = {medidas[clave]}")
        if "puntos" in medidas:
            partes.append(f"puntos = {medidas['puntos']}")
        return " · ".join(partes)


def _hz(valor) -> str:
    v = Decimal(valor)
    for factor, sufijo in ((Decimal(10**6), "MHz"), (Decimal(10**3), "kHz")):
        if v >= factor:
            return f"{(v / factor).normalize():f} {sufijo}"
    return f"{v.normalize():f} Hz"
