# SPDX-License-Identifier: MIT
"""CI-9 (ola 11): el panel de la estabilidad del lazo (10.8).

Muestra el resultado del solver de estabilidad tal cual lo da el dominio
(`circuits/estabilidad.py`): el **diagnóstico** (estable, marginal o
inestable), los polos de lazo cerrado, la tabla de **Routh** de `1+T` con sus
cambios de signo, el **rango de K** y su **K crítica** por los dos caminos
(Routh y Bode), los **márgenes** con sus frecuencias de cruce, las **asíntotas
y rupturas** del LGR, y las medidas del **escalón** con su comparación frente
a `ζ`. La UI no recalcula nada.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


def _texto(valor, sufijo: str = "") -> str:
    return "" if valor is None else f"{valor}{sufijo}"


def _polo(re_texto: str, im_texto: str) -> str:
    """Un polo de lazo cerrado, sin el ruido numérico de una parte imaginaria."""
    try:
        re = Decimal(re_texto)
        im = Decimal(im_texto)
    except Exception:  # noqa: BLE001 - si el motor da texto, se muestra tal cual
        return f"{re_texto} {im_texto}"
    if im.copy_abs() <= re.copy_abs() * Decimal("1e-12"):
        return str(re)
    signo = "+" if im > 0 else "−"
    return f"{re} {signo} j{im.copy_abs()}"


class EstabilidadPanel(QWidget):
    """El lazo: el diagnóstico, Routh, los márgenes y el escalón."""

    COLUMNAS = ("Magnitud", "Valor", "De donde sale")
    COLUMNAS_ROUTH = ("Potencia de s", "Primera columna")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Estabilidad del lazo")
        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Estabilidad: magnitudes")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.tabla_routh = QTableWidget(0, len(self.COLUMNAS_ROUTH))
        self.tabla_routh.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla_routh.setHorizontalHeaderLabels(list(self.COLUMNAS_ROUTH))
        self.tabla_routh.setAccessibleName("Estabilidad: tabla de Routh")
        self.tabla_routh.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla_routh.verticalHeader().hide()
        self.tabla_routh.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.verificacion = QLabel("")
        self.verificacion.setWordWrap(True)
        self.verificacion.setAccessibleName("Estabilidad: verificación")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Estabilidad: convención")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.tabla_routh)
        raiz.addWidget(self.verificacion)
        raiz.addWidget(self.etiqueta)

    def fijar(self, vista) -> None:
        if getattr(vista, "estado", "SOLVED") != "SOLVED":
            self.tabla.setRowCount(0)
            self.tabla_routh.setRowCount(0)
            self.verificacion.setText("")
            self.etiqueta.setText(getattr(vista, "motivo", "") or
                                  "no se pudo estudiar la estabilidad")
            return
        polos = "; ".join(_polo(re, im)
                          for re, im in getattr(vista, "polos_cerrados", ()))
        asintotas = getattr(vista, "asintotas", ())
        if len(asintotas) == 3:
            texto_asintotas = (f"centroide {asintotas[0]}"
                               f" {asintotas[1]}; ángulos "
                               + ", ".join(f"{a}°" for a in asintotas[2]))
        else:
            texto_asintotas = ""
        rupturas = "; ".join(f"{s} (K = {k})"
                             for s, k in getattr(vista, "rupturas", ()))
        routh = getattr(vista, "routh_veredicto", "")
        if getattr(vista, "routh_cambios", None) is not None:
            routh += (f" ({vista.routh_cambios} "
                      f"{'cambio' if vista.routh_cambios == 1 else 'cambios'} de signo)")
        gm = _texto(vista.margen_ganancia)
        if vista.margen_ganancia_db is not None:
            gm += f" ({vista.margen_ganancia_db} dB)"
        filas = (
            ("Diagnóstico", getattr(vista, "diagnostico", ""),
             "estable, marginal o inestable (§10.8)"),
            ("Polos de lazo cerrado", polos, "raíces de 1 + T(s) = 0"),
            ("Routh de 1 + T", routh, "primera columna de la tabla"),
            ("Rango de K", "; ".join(getattr(vista, "rango_k", ())),
             "las desigualdades de Routh"),
            ("K crítica (Routh)", _texto(vista.k_critico),
             "borde del rango de K"),
            ("K crítica (Bode)", _texto(vista.k_critico_bode),
             "cruce con el eje jω, 1/|T(jω)|"),
            ("Margen de fase", _texto(vista.margen_fase, "°"),
             "180° + ∠T(jωc) con |T| = 1"),
            ("Margen de ganancia", gm,
             "1/|T(jω180)| con ∠T = -180°"),
            ("ω de cruce de ganancia",
             _texto(vista.omega_cruce_ganancia, " rad/s"),
             "|T(jω)| = 1"),
            ("ω de cruce de fase", _texto(vista.omega_cruce_fase, " rad/s"),
             "∠T(jω) = -180°"),
            ("Asíntotas del LGR", texto_asintotas,
             "n − m ramas y su centroide"),
            ("Puntos de ruptura", rupturas, "dK/ds = 0 sobre el LGR"),
            ("ζ de los polos", _texto(vista.zeta),
             "par complejo dominante de lazo cerrado"),
            ("ζ ≈ MF/100", _texto(vista.zeta_mf),
             "aproximación declarada, no igualdad"),
            ("Sobreimpulso medido", _texto(vista.sobreimpulso, " %"),
             "medido en el escalón"),
            ("Sobreimpulso teórico", _texto(vista.sobreimpulso_teorico, " %"),
             "100·exp(−πζ/√(1−ζ²))"),
            ("Asentamiento (2 %)", _texto(vista.asentamiento, " s"),
             "medido en el escalón"),
        )
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            for columna, texto in enumerate(fila):
                self.tabla.setItem(
                    indice, columna,
                    QTableWidgetItem("" if texto is None else str(texto)))

        tabla = getattr(vista, "routh_tabla", ())
        self.tabla_routh.setRowCount(len(tabla))
        grado = len(tabla) - 1
        for indice, fila in enumerate(tabla):
            primera = fila[0] if fila else ""
            self.tabla_routh.setItem(
                indice, 0, QTableWidgetItem(f"s^{grado - indice}"))
            self.tabla_routh.setItem(indice, 1, QTableWidgetItem(str(primera)))

        lineas = []
        for nombre, ok, detalle in getattr(vista, "verificacion", ()):
            lineas.append(f"{'✔' if ok else '✘'} {nombre}: {detalle}")
        self.verificacion.setText("\n".join(lineas))
        self.etiqueta.setText(
            getattr(vista, "convencion", "") or
            "1+T(s)=0 por Routh y por sus raíces; MF y MG por Bode; "
            "el escalón comprueba el sobreimpulso")
