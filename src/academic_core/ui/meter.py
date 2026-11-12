# SPDX-License-Identifier: MIT
"""CI-7: el multímetro del laboratorio (§17.5).

Las lecturas de la corrida (`MeasurementResult` ✓) en una **tabla** ✓: la
magnitud, el valor con su unidad y el estado ✓ — con la lectura **fallida**
dicho como fallida ✓ (nunca como un cero ✓).

Es una vista ✓: los datos los da el dominio (`lab.instruments.evaluate_meter` ✓
y `evaluate_transient_meter` ✓) y aquí solo se muestran ✓.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QHeaderView, QLabel, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

#: Los estados de una medida (los del dominio ✓).
ESTADOS = ("ok", "unavailable", "unsupported", "invalid", "not_applicable")


class MeterPanel(QWidget):
    """El multímetro: las lecturas de la corrida en tabla ✓."""

    COLUMNAS = ("Magnitud", "Valor", "Unidad", "Estado")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Multímetro")

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setHorizontalHeaderLabels(list(self.COLUMNAS))
        self.tabla.setAccessibleName("Lecturas del multímetro")
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)

        self.resumen = QLabel("")
        self.resumen.setWordWrap(True)
        self.resumen.setAccessibleName("Resumen de las lecturas")

        # CI-7 (reapertura, §8.10): el multímetro real carga el circuito.
        self.real = QCheckBox("multímetro real: 10 MΩ de entrada, shunt de 0,1 Ω")
        self.real.setAccessibleName("Multímetro real")
        self.real.setToolTip("Se simula el circuito con la resistencia del "
                             "instrumento y se compara con la lectura ideal")
        self.carga = QLabel("")
        self.carga.setWordWrap(True)
        self.carga.setAccessibleName("Efecto de carga del multímetro")

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.real)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.resumen)
        raiz.addWidget(self.carga)

    def fijar_carga(self, comparacion) -> None:
        """Lecturas real e ideal y su desviación (las da el dominio).

        ``comparacion``: ``[(clave, ideal, real, desviación|None, detalle)]``.
        """
        if not comparacion:
            self.carga.setText("")
            return
        lineas = []
        for clave, ideal, real, desv, detalle in comparacion:
            d = "sin desviación relativa (la ideal es 0)" if desv is None \
                else f"desviación {float(desv) * 100:+.4g} %"
            lineas.append(f"{clave}: real {real} · ideal {ideal} · {d} ({detalle})")
        self.carga.setText("\n".join(lineas))

    def fijar(self, medidas) -> None:
        """Muestra las medidas de la corrida ✓."""
        filas = []
        for medida in medidas or ():
            valor = getattr(medida, "value", None)
            if valor is None:
                texto, unidad = "—", ""
            else:
                texto = str(getattr(valor, "value", valor))
                unidad = getattr(valor, "unit_label", "")
            estado = str(getattr(medida, "status", ""))
            motivo = getattr(medida, "reason", "")
            filas.append((str(getattr(medida, "key", "")), texto, unidad,
                          f"{estado} {motivo}".strip()))
        self.tabla.setRowCount(len(filas))
        for indice, (clave, texto, unidad, estado) in enumerate(filas):
            for columna, valor in enumerate((clave, texto, unidad, estado)):
                self.tabla.setItem(indice, columna, QTableWidgetItem(valor))
        leidas = sum(1 for _c, _t, _u, e in filas if e.startswith("ok"))
        self.resumen.setText(
            f"lecturas: {leidas} de {len(filas)}" if filas else "sin lecturas")
