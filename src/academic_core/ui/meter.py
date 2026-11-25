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
    QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

#: Modelo de precisión declarado (§8.10: «±(% lectura + dígitos)»): el de un
#: polímetro de 4 cifras, ±(0,5 % + 2 dígitos); la resolución es el último
#: dígito de una pantalla de 4 cifras para esa lectura.
PRECISION_PCT = "0.5"
PRECISION_DIGITOS = 2

#: Los estados de una medida (los del dominio ✓).
ESTADOS = ("ok", "unavailable", "unsupported", "invalid", "not_applicable")


class MeterPanel(QWidget):
    """El multímetro: las lecturas de la corrida en tabla ✓."""

    COLUMNAS = ("Magnitud", "Valor", "Unidad", "Estado", "Precisión")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Multímetro")

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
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

        # CI-7 ola 34 (§8.10): R, continuidad, diodo y capacidad, sin alimentar
        self.funcion = QComboBox()
        self.funcion.setAccessibleName("Función del multímetro sin alimentar")
        for clave, texto in (("R", "Resistencia (Ω)"), ("continuidad", "Continuidad"),
                             ("diodo", "Prueba de diodo"), ("C", "Capacidad (F)")):
            self.funcion.addItem(texto, clave)
        self.punta_roja = QLineEdit()
        self.punta_roja.setAccessibleName("Punta roja (nodo)")
        self.punta_roja.setPlaceholderText("nodo, p. ej. out")
        self.punta_negra = QLineEdit("0")
        self.punta_negra.setAccessibleName("Punta negra (nodo)")
        self.boton_medir = QPushButton("Medir sin alimentar")
        self.boton_medir.setAccessibleName("Medir con las fuentes apagadas")
        self.boton_medir.clicked.connect(self.medir_pasivo)
        self.lectura_pasiva = QLabel("")
        self.lectura_pasiva.setWordWrap(True)
        self.lectura_pasiva.setAccessibleName("Lectura sin alimentar")
        self.ultima_pasiva = None
        #: quien da el circuito a medir (la página lo fija)
        self.fuente_circuito = None

        fila = QHBoxLayout()
        for w in (self.funcion, QLabel("roja:"), self.punta_roja, QLabel("negra:"),
                  self.punta_negra, self.boton_medir):
            fila.addWidget(w)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.real)
        raiz.addWidget(self.tabla)
        raiz.addWidget(self.resumen)
        raiz.addWidget(self.carga)
        raiz.addLayout(fila)
        raiz.addWidget(self.lectura_pasiva)

    def medir_pasivo(self) -> None:
        """Mide con las fuentes apagadas (lo calcula ``lab.multimetro_pasivo``)."""
        from academic_core.domain.circuits.circuits.prefijos_si import con_prefijo
        from academic_core.domain.circuits.lab.multimetro_pasivo import FUNCIONES
        circuito = self.fuente_circuito() if callable(self.fuente_circuito) else None
        if circuito is None:
            self.lectura_pasiva.setText("sin circuito: corre antes una simulación")
            return
        roja = self.punta_roja.text().strip()
        negra = self.punta_negra.text().strip() or "0"
        if not roja:
            self.lectura_pasiva.setText("pon la punta roja en un nodo")
            return
        lectura = FUNCIONES[self.funcion.currentData()](circuito, roja, negra)
        self.ultima_pasiva = lectura
        if lectura.valor is None:
            texto = f"{lectura.funcion}: sin lectura — {lectura.detalle}"
        else:
            texto = f"{lectura.funcion}: {con_prefijo(lectura.valor, lectura.unidad)}"
            if lectura.pita is not None:
                texto += " · ♪ pita" if lectura.pita else " · no pita"
            texto += f" ({lectura.detalle})"
        self.lectura_pasiva.setText(texto)

    @staticmethod
    def texto_precision(valor) -> str:
        """``± cota`` del modelo declarado para una lectura (``realismo.precision``)."""
        from decimal import Decimal
        from academic_core.domain.circuits.lab.realismo import precision
        v = Decimal(str(valor))
        resolucion = Decimal(10) ** (v.adjusted() - 3) if v != 0 else Decimal("0.001")
        cota = precision(v, Decimal(PRECISION_PCT), PRECISION_DIGITOS, resolucion)
        return f"±{float(cota):.3g}"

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
            try:
                prec = self.texto_precision(texto) if valor is not None else ""
            except Exception:  # noqa: BLE001 — un valor no numérico: sin cota
                prec = ""
            filas.append((str(getattr(medida, "key", "")), texto, unidad,
                          f"{estado} {motivo}".strip(), prec))
        self.tabla.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            for columna, valor in enumerate(fila):
                self.tabla.setItem(indice, columna, QTableWidgetItem(valor))
        leidas = sum(1 for f in filas if f[3].startswith("ok"))
        self.resumen.setText(
            f"lecturas: {leidas} de {len(filas)}" if filas else "sin lecturas")
