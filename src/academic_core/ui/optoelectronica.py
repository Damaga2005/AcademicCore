# SPDX-License-Identifier: MIT
"""CI-9: la optoelectronica del §9.7 (materiales y LED).

Dos paneles pequenos y una tabla cada uno ✓: los **saltos de banda** de una
heterounion ✓ (con la comprobacion de rango del spec ✓) y el **LED** ✓ (el
color ✓, las eficiencias ✓, la potencia optica ✓ y la resistencia
limitadora ✓).

Los datos los da el dominio (`circuits/optoelectronica.py` ✓); la vista solo
los muestra ✓.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class _PanelTabla(QWidget):
    """Un panel con una tabla y una etiqueta de veredicto ✓."""

    COLUMNAS: tuple = ()

    def __init__(self, nombre: str, columnas: tuple, parent=None):
        super().__init__(parent)
        self.setAccessibleName(nombre)
        self.tabla = self._tabla(columnas, nombre)
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName(f"{nombre}: veredicto")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.etiqueta)

    @staticmethod
    def _tabla(columnas, nombre) -> QTableWidget:
        tabla = QTableWidget(0, len(columnas))
        tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        tabla.setHorizontalHeaderLabels(list(columnas))
        tabla.setAccessibleName(nombre)
        tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tabla.verticalHeader().hide()
        tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        return tabla

    def _llena(self, filas) -> None:
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            for columna, texto in enumerate(fila):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

    def _vacia(self, vista) -> None:
        self.tabla.setRowCount(0)
        self.etiqueta.setText(getattr(vista, "motivo", "") or
                              "no se pudo calcular")


class HeterounionPanel(_PanelTabla):
    """Los saltos de banda y el potencial interno de una heterounion ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("Heterounión", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("ΔEc", vista.d_ec, "|χ1 − χ2|"),
            ("ΔEv", vista.d_ev, "|(χ1 + Eg1) − (χ2 + Eg2)|"),
            ("ΔEg", vista.d_eg, "|Eg1 − Eg2|"),
            ("Comprobación ΔEc + ΔEv − ΔEg", vista.comprobacion,
             "debe dar cero (rango del §9.7)"),
            ("Potencial interno Vbi", vista.vbi,
             "Eg1 − (χ1 − χ2) − δ1 − δ2"),
        )
        self._llena(filas)
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "ΔEc + ΔEv = ΔEg, con los saltos en magnitud")


class LedPanel(_PanelTabla):
    """El LED: el color, las eficiencias, la potencia y la resistencia ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("LED", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("Longitud de onda", vista.lam_um, "λ = 1,24/Eg  [µm]"),
            ("Eficiencia cuántica interna", vista.eta_int,
             "η_int = τ_nr/(τ_r + τ_nr)"),
            ("Eficiencia cuántica externa", vista.eta_ext,
             "η_ext = η_int·extracción"),
            ("Potencia óptica", vista.potencia, "P = η_ext·(I_F/q)·Eg  [W]"),
            ("Resistencia limitadora", vista.r_limitadora,
             "R = (Vs − V_F)/I_F  [Ω]"),
        )
        self._llena(filas)
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "λ[µm] = 1,24/Eg[eV]; η_int = τ_nr/(τ_r + τ_nr)")



class FotodetectorPanel(_PanelTabla):
    """El fotodetector: la responsividad, ISC/VOC y el ruido ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("Fotodetector", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("Responsividad", vista.responsividad, "R = η·λ/1,24  [A/W]"),
            ("Corriente de cortocircuito", vista.isc, "ISC = R·P  [A]"),
            ("Tensión de abierto", vista.voc, "VOC = VT·ln(1 + IL/IS)  [V]"),
            ("Ruido shot", vista.i_shot, "i_n = √(2·q·I·B)  [A]"),
            ("Ruido térmico", vista.i_thermal, "i_n = √(4·k·T·B/R)  [A]"),
            ("NEP", vista.nep, "NEP = i_n/R  [W/√Hz]"),
        )
        self._llena(filas)
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "R = η·λ/1,24 A/W; ISC = R·P; VOC = VT·ln(1 + IL/IS)")


class CelulaSolarPanel(_PanelTabla):
    """La celula solar: la I-V, el MPP, el factor de forma y el η ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("Célula solar", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("Corriente de cortocircuito", vista.isc, "ISC = IL"),
            ("Tensión de abierto", vista.voc, "VOC = n·VT·ln(1 + IL/IS)"),
            ("Tensión del MPP", vista.v_mpp, "dP/dV = 0, por bisección"),
            ("Corriente del MPP", vista.i_mpp, "I(V_mpp)"),
            ("Potencia máxima", vista.p_mpp, "P_mpp = V_mpp·I_mpp"),
            ("Factor de forma", vista.ff, "FF = P_mpp/(ISC·VOC)"),
            ("FF por Green (segundo camino)", vista.ff_green,
             "(v_oc − ln(v_oc+0,72))/(v_oc+1)"),
            ("Rendimiento", vista.eficiencia, "η = P_mpp/(irradiancia·area)"),
        )
        self._llena(filas)
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "I(V) = IL − IS·(exp(V/(n·VT)) − 1); MPP por bisección")


class LaserPanel(_PanelTabla):
    """El laser: el modo, el umbral, la eficiencia y la potencia ✓."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")

    def __init__(self, parent=None):
        super().__init__("Láser", self.COLUMNAS, parent)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self._vacia(vista)
            return
        filas = (
            ("Modo de la cavidad", vista.lam_um, "λ = 2·n·L/m  [µm]"),
            ("Separación entre modos", vista.d_lam_um, "Δλ = λ²/(2·n·L)  [µm]"),
            ("Pérdidas del espejo", vista.alpha_m,
             "α_m = ln(1/(R1·R2))/(2L)  [cm⁻¹]"),
            ("Ganancia de umbral", vista.g_th, "Γ·g_th = α_i + α_m  [cm⁻¹]"),
            ("Densidad de umbral", vista.n_th,
             "N_th = N_tr + g_th/a  [cm⁻³]"),
            ("Corriente de umbral", vista.i_th, "I_th = q·V·N_th/τ  [A]"),
            ("Eficiencia diferencial", vista.eta_d,
             "η_d = η_i·α_m/(α_i + α_m)"),
            ("Pendiente de la L-I", vista.pendiente,
             "dP/dI = η_d·(hc/λ)/q  [W/A]"),
            ("Potencia de salida", vista.potencia, "P = dP/dI·(I − I_th)  [W]"),
        )
        self._llena(filas)
        estado = "por encima del umbral" if getattr(vista, "encendido", False) \
            else "por debajo del umbral (sin emisión estimulada)"
        self.etiqueta.setText(
            (getattr(vista, "convencion", "") or
             "ganancia = pérdidas; I_th = q·V·N_th/τ") + " · " + estado)
