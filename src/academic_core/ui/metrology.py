# SPDX-License-Identifier: MIT
"""La GUM con pasos y la calculadora de tolerancias (CI-12.3 §13.4.1 y §13.7).

El diálogo es una vista: llama al **dominio** (``gum``, ``metrology``) y
muestra lo que vuelve, incluido su estado.  No recalcula nada: el balance, la
cobertura, el Monte Carlo y el rendimiento salen del motor ✓.

Los pasos son los del curso (O1…O5 de la capa ``metrology``):

1. **Modelo**: el modelo de medida ``Y = f(X₁…X_N)`` y las entradas con su
   incertidumbre (tipo A o B y su distribución) ✓;
2. **Balance**: la tabla de incertidumbre con la contribución de cada entrada y
   la dominancia señalada ✓;
3. **Resultado**: ``u_c``, los grados efectivos, ``k`` y ``U``, con el redondeo
   que pide el GUM ✓;
4. **Monte Carlo**: la verificación por simulación sembrada y su veredicto ✓;
5. **Tolerancias**: peor caso, RSS y rendimiento (spec §13.7) ✓.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QPushButton, QSpinBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from academic_core.ui.calculo_en_hilo import calcula
from academic_core.domain.circuits.gum import (
    GUMResult,
    InputQuantity,
    MeasurementModel,
    evaluate_gum,
)
from academic_core.domain.circuits.metrology.o6_tolerances import (
    ResultadoTolerancias,
    Tolerancia,
    analizar_tolerancias,
)
from academic_core.domain.circuits.metrology.o7_montecarlo import (
    MAX_MUESTRAS_GUM,
    ResultadoMonteCarlo,
    simular_gum,
)
from academic_core.ui.dialogs import DialogFrame

COLUMNAS_ENTRADA = ("Magnitud", "Nominal", "u(X)", "Tipo", "Distribución", "ν", "Unidad")
COLUMNAS_BALANCE = ("Magnitud", "u(X)", "Distribución", "ν", "c = ∂Y/∂x", "|c·u|", "%")

#: Las distribuciones que el motor sabe muestrear.
DISTRIBUCIONES = ("rectangular", "triangular", "ushape", "normal", "student_t", "explicit")


def _decimal(texto: str) -> Decimal:
    """El texto como ``Decimal``; si no es un número, se lanza ``ValueError``."""
    limpio = str(texto).strip()
    if not limpio:
        raise ValueError("valor vacío")
    return Decimal(limpio)


class MetrologyDialog(DialogFrame):
    """La GUM con pasos: modelo, balance, resultado, Monte Carlo y tolerancias."""

    def __init__(self, parent=None):
        super().__init__(
            parent, "Incertidumbre de medida (GUM)",
            context="Modelo de medida, propagación de la incertidumbre (GUM), "
                    "verificación por Monte Carlo y calculadora de tolerancias "
                    "(§13.4.1 y §13.7).",
            primary="Calcular", secondary="Cerrar", min_width=760)
        self.ultimo_resultado: GUMResult | None = None
        self.ultimo_montecarlo: ResultadoMonteCarlo | None = None
        self.ultimo_tolerancias: ResultadoTolerancias | None = None
        self.estado = ""

        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Flujo de la GUM")
        self.body.addWidget(self.tabs)

        self._pestana_modelo()
        self._pestana_balance()
        self._pestana_resultado()
        self._pestana_montecarlo()
        self._pestana_tolerancias()

        self.btn_primary.setText("Calcular")
        self.btn_primary.clicked.disconnect()
        self.btn_primary.clicked.connect(self.calcular)
        self.btn_secondary.setText("Cerrar")

    # -- 1. Modelo ------------------------------------------------------------
    def _pestana_modelo(self) -> None:
        pagina = QWidget()
        raiz = QVBoxLayout(pagina)
        raiz.setContentsMargins(0, 0, 0, 0)

        formulario = QFormLayout()
        self.edit_magnitud = QLineEdit("R")
        self.edit_magnitud.setAccessibleName("Magnitud")
        self.edit_ecuacion = QLineEdit("V/I")
        self.edit_ecuacion.setAccessibleName("Modelo de medida")
        self.edit_unidad = QLineEdit("ohm")
        self.edit_unidad.setAccessibleName("Unidad de la magnitud")
        self.caja_cobertura = QComboBox()
        self.caja_cobertura.setAccessibleName("Nivel de cobertura")
        for texto, valor in (("95 %", 0.95), ("99 %", 0.99), ("90 %", 0.90)):
            self.caja_cobertura.addItem(texto, valor)
        formulario.addRow("Magnitud", self.edit_magnitud)
        formulario.addRow("Modelo Y = f(X)", self.edit_ecuacion)
        formulario.addRow("Unidad de salida", self.edit_unidad)
        formulario.addRow("Cobertura", self.caja_cobertura)
        raiz.addLayout(formulario)

        self.tabla_entradas = QTableWidget(0, len(COLUMNAS_ENTRADA))
        self.tabla_entradas.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla_entradas.setHorizontalHeaderLabels(COLUMNAS_ENTRADA)
        self.tabla_entradas.setAccessibleName("Entradas del modelo de medida")
        self.tabla_entradas.verticalHeader().hide()
        self.tabla_entradas.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        raiz.addWidget(self.tabla_entradas)

        fila = QHBoxLayout()
        self.btn_anadir = QPushButton("Añadir entrada")
        self.btn_anadir.setProperty("class", "subtle")
        self.btn_anadir.clicked.connect(self.anadir_entrada)
        self.btn_quitar = QPushButton("Quitar la última")
        self.btn_quitar.setProperty("class", "subtle")
        self.btn_quitar.clicked.connect(self.quitar_ultima_entrada)
        fila.addWidget(self.btn_anadir)
        fila.addWidget(self.btn_quitar)
        fila.addStretch(1)
        raiz.addLayout(fila)

        self.tabs.addTab(pagina, "1. Modelo")

    # -- 2. Balance ------------------------------------------------------------
    def _pestana_balance(self) -> None:
        pagina = QWidget()
        raiz = QVBoxLayout(pagina)
        raiz.setContentsMargins(0, 0, 0, 0)
        self.tabla_balance = QTableWidget(0, len(COLUMNAS_BALANCE))
        self.tabla_balance.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla_balance.setHorizontalHeaderLabels(COLUMNAS_BALANCE)
        self.tabla_balance.setAccessibleName("Balance de incertidumbre")
        self.tabla_balance.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla_balance.verticalHeader().hide()
        self.tabla_balance.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        raiz.addWidget(self.tabla_balance)
        self.etiqueta_dominancia = QLabel("")
        self.etiqueta_dominancia.setWordWrap(True)
        self.etiqueta_dominancia.setAccessibleName("Dominancia")
        raiz.addWidget(self.etiqueta_dominancia)
        self.tabs.addTab(pagina, "2. Balance")

    # -- 3. Resultado ----------------------------------------------------------
    def _pestana_resultado(self) -> None:
        pagina = QWidget()
        raiz = QVBoxLayout(pagina)
        raiz.setContentsMargins(0, 0, 0, 0)
        self.texto_resultado = QTextEdit(readOnly=True)
        self.texto_resultado.setAccessibleName("Resultado de la incertidumbre")
        self.texto_resultado.setObjectName("Output")
        raiz.addWidget(self.texto_resultado)
        self.tabs.addTab(pagina, "3. Resultado")

    # -- 4. Monte Carlo --------------------------------------------------------
    def _pestana_montecarlo(self) -> None:
        pagina = QWidget()
        raiz = QVBoxLayout(pagina)
        raiz.setContentsMargins(0, 0, 0, 0)

        formulario = QFormLayout()
        self.edit_semilla = QLineEdit("20261020")
        self.edit_semilla.setAccessibleName("Semilla del Monte Carlo")
        self.caja_muestras = QSpinBox()
        self.caja_muestras.setRange(2, MAX_MUESTRAS_GUM)   # CI-16 E6: el tope del dominio
        self.caja_muestras.setValue(10000)
        self.caja_muestras.setAccessibleName("Muestras del Monte Carlo")
        formulario.addRow("Semilla", self.edit_semilla)
        formulario.addRow("Muestras", self.caja_muestras)
        raiz.addLayout(formulario)

        fila = QHBoxLayout()
        self.btn_simular = QPushButton("Simular")
        self.btn_simular.setProperty("class", "primary")
        self.btn_simular.clicked.connect(self.simular)
        fila.addWidget(self.btn_simular)
        fila.addStretch(1)
        raiz.addLayout(fila)

        self.texto_montecarlo = QTextEdit(readOnly=True)
        self.texto_montecarlo.setAccessibleName("Verificación por Monte Carlo")
        self.texto_montecarlo.setObjectName("Output")
        raiz.addWidget(self.texto_montecarlo)
        self.tabs.addTab(pagina, "4. Monte Carlo")

    # -- 5. Tolerancias --------------------------------------------------------
    def _pestana_tolerancias(self) -> None:
        pagina = QWidget()
        raiz = QVBoxLayout(pagina)
        raiz.setContentsMargins(0, 0, 0, 0)

        self.tabla_tolerancias = QTableWidget(0, 5)
        self.tabla_tolerancias.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla_tolerancias.setHorizontalHeaderLabels(
            ("Magnitud", "Nominal", "Tolerancia ±", "Sensibilidad c", "Distribución"))
        self.tabla_tolerancias.setAccessibleName("Tolerancias")
        self.tabla_tolerancias.verticalHeader().hide()
        self.tabla_tolerancias.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        raiz.addWidget(self.tabla_tolerancias)

        formulario = QFormLayout()
        self.edit_limite = QLineEdit("")
        self.edit_limite.setPlaceholderText("límite de especificación (opcional)")
        self.edit_limite.setAccessibleName("Límite de especificación")
        formulario.addRow("Especificación", self.edit_limite)
        raiz.addLayout(formulario)

        self.btn_tolerancias = QPushButton("Calcular tolerancias")
        self.btn_tolerancias.setProperty("class", "subtle")
        self.btn_tolerancias.clicked.connect(self.calcular_tolerancias)
        raiz.addWidget(self.btn_tolerancias)

        self.texto_tolerancias = QTextEdit(readOnly=True)
        self.texto_tolerancias.setAccessibleName("Resultado de tolerancias")
        self.texto_tolerancias.setObjectName("Output")
        raiz.addWidget(self.texto_tolerancias)
        self.tabs.addTab(pagina, "5. Tolerancias")

    # -- las entradas ----------------------------------------------------------
    def anadir_entrada(self, nombre: str = "X", nominal: str = "1",
                       incertidumbre: str = "0.1", tipo: str = "B",
                       distribucion: str = "rectangular", dof: str = "",
                       unidad: str = "") -> None:
        """Añade una entrada al modelo (con valores opcionales, para las pruebas)."""
        fila = self.tabla_entradas.rowCount()
        self.tabla_entradas.insertRow(fila)
        valores = (nombre, nominal, incertidumbre, tipo, distribucion, dof, unidad)
        for columna, texto in enumerate(valores):
            item = QTableWidgetItem(str(texto))
            flags = (Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if columna != 5:
                flags |= Qt.ItemFlag.ItemIsEditable
            item.setFlags(flags)
            self.tabla_entradas.setItem(fila, columna, item)

    def quitar_ultima_entrada(self) -> None:
        if self.tabla_entradas.rowCount() > 0:
            self.tabla_entradas.removeRow(self.tabla_entradas.rowCount() - 1)

    def _entradas(self) -> tuple[dict[str, InputQuantity], dict[str, str]]:
        """Las entradas de la tabla, como magnitudes del dominio, y sus unidades."""
        entradas: dict[str, InputQuantity] = {}
        unidades: dict[str, str] = {}
        for fila in range(self.tabla_entradas.rowCount()):
            def texto(columna: int) -> str:
                item = self.tabla_entradas.item(fila, columna)
                return item.text().strip() if item is not None else ""

            nombre = texto(0)
            if not nombre:
                raise ValueError(f"la entrada {fila + 1} no tiene nombre")
            nominal = _decimal(texto(1))
            u = _decimal(texto(2))
            tipo = (texto(3) or "B").upper()
            distribucion = (texto(4) or "rectangular").strip().lower()
            if distribucion not in DISTRIBUCIONES:
                raise ValueError(f"distribución desconocida: {distribucion!r}")
            dof = texto(5)
            unidad = texto(6)
            unidades[nombre] = unidad
            if tipo == "A":
                if not dof:
                    raise ValueError(f"la entrada {nombre} es de tipo A y necesita sus grados de libertad")
                entradas[nombre] = InputQuantity(
                    name=nombre, nominal_value=nominal, standard_uncertainty=u,
                    unit=unidad,
                    uncertainty_type="A", distribution="student_t",
                    degrees_of_freedom=float(_decimal(dof)),
                )
            else:
                entradas[nombre] = InputQuantity(
                    name=nombre, nominal_value=nominal, standard_uncertainty=u,
                    unit=unidad,
                    uncertainty_type="B", distribution=distribucion,
                    degrees_of_freedom=float("inf"),
                )
        return entradas, unidades

    # -- 1→3: el cálculo -------------------------------------------------------
    def _modelo(self, entradas: dict[str, InputQuantity], unidades: dict[str, str]) -> MeasurementModel:
        return MeasurementModel(
            measurand=self.edit_magnitud.text().strip() or "Y",
            equation=self.edit_ecuacion.text().strip(),
            input_names=tuple(sorted(entradas)),
            output_unit=self.edit_unidad.text().strip(),
            input_units=unidades,
        )

    def calcular(self) -> None:
        """Propaga la incertidumbre (el dominio) y llena el balance y el resultado."""
        self.estado = ""
        try:
            entradas, unidades = self._entradas()
        except (InvalidOperation, ValueError) as exc:
            self._error(f"las entradas no son válidas: {exc}")
            return
        if not entradas:
            self._error("el modelo necesita al menos una entrada")
            return
        try:
            modelo = self._modelo(entradas, unidades)
            resultado = calcula(   # CI-16 E10: fuera del hilo de la interfaz, con plazo
                self, "Incertidumbre (GUM)", evaluate_gum, modelo, entradas,
                coverage_probability=float(self.caja_cobertura.currentData()),
            )
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            self._error(str(exc))
            return
        self.ultimo_resultado = resultado
        self._pintar_balance(resultado)
        self._pintar_resultado(resultado)

    def _pintar_balance(self, resultado: GUMResult) -> None:
        filas = resultado.budget.rows
        self.tabla_balance.setRowCount(len(filas))
        for indice, fila in enumerate(filas):
            valores = (
                fila.quantity,
                str(fila.standard_uncertainty),
                fila.distribution,
                "∞" if fila.degrees_of_freedom == float("inf") else str(fila.degrees_of_freedom),
                str(fila.sensitivity_coefficient),
                str(abs(fila.contribution)),
                str(fila.relative_contribution_pct),
            )
            for columna, texto in enumerate(valores):
                self.tabla_balance.setItem(indice, columna, QTableWidgetItem(str(texto)))
        # La dominancia se mide por la contribución (en valor absoluto) al
        # cuadrado, que es la varianza que aporta cada entrada.
        dominante = (max(filas, key=lambda f: abs(f.variance_contribution)).quantity
                     if filas else "")
        self.etiqueta_dominancia.setText(
            f"Dominancia: {dominante}" if dominante else "")

    def _pintar_resultado(self, resultado: GUMResult) -> None:
        lineas = [
            resultado.summary(),
            "",
            f"u_c (incertidumbre estándar combinada) = {resultado.combined_standard_uncertainty}",
            f"ν_eff (grados efectivos de libertad) = {resultado.effective_degrees_of_freedom}",
            f"k (factor de cobertura) = {resultado.coverage_factor}",
            f"U (incertidumbre expandida) = {resultado.expanded_uncertainty}",
            "",
            "Balance:",
        ]
        for fila in resultado.budget.rows:
            lineas.append(
                f"  {fila.quantity}: u = {fila.standard_uncertainty}, "
                f"c = {fila.sensitivity_coefficient}, |c·u| = {abs(fila.contribution)} "
                f"({fila.relative_contribution_pct} %)")
        self.texto_resultado.setPlainText("\n".join(lineas))

    # -- 4: el Monte Carlo -----------------------------------------------------
    def simular(self) -> None:
        """Verifica el GUM por simulación sembrada (GUM-S1)."""
        if self.ultimo_resultado is None:
            self._error("primero hay que calcular el GUM (pestaña «Resultado»)")
            self.tabs.setCurrentIndex(3)
            return
        try:
            semilla = int(self.edit_semilla.text().strip())
        except ValueError:
            self._error("la semilla debe ser un entero")
            return
        try:
            entradas, unidades = self._entradas()
            modelo = self._modelo(entradas, unidades)
            montecarlo = calcula(
                self, "Monte Carlo (GUM-S1)", simular_gum, modelo, entradas, semilla=semilla,
                muestras=self.caja_muestras.value(), resultado=self.ultimo_resultado,
            )
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            self._error(str(exc))
            return
        self.ultimo_montecarlo = montecarlo
        veredicto = "confirma el GUM" if montecarlo.concordancia else "NO confirma el GUM"
        lineas = [
            f"Muestras: {montecarlo.muestras} (semilla {montecarlo.semilla})",
            f"u_c (analítica) = {montecarlo.u_analitica}",
            f"u_MC (simulada) = {montecarlo.desviacion}",
            f"Diferencia relativa = {montecarlo.diferencia_relativa}",
            f"Intervalo de cobertura {montecarlo.cobertura}: "
            f"[{montecarlo.intervalo[0]}, {montecarlo.intervalo[1]}]",
            f"Veredicto: {veredicto}",
        ]
        if montecarlo.avisos:
            lineas.append("")
            lineas.append("Avisos:")
            lineas.extend("  " + aviso for aviso in montecarlo.avisos)
        self.texto_montecarlo.setPlainText("\n".join(lineas))

    # -- 5: las tolerancias ----------------------------------------------------
    def calcular_tolerancias(self) -> None:
        """La calculadora del spec §13.7: peor caso, RSS y rendimiento."""
        entradas: list[Tolerancia] = []
        for fila in range(self.tabla_tolerancias.rowCount()):
            def texto(columna: int) -> str:
                item = self.tabla_tolerancias.item(fila, columna)
                return item.text().strip() if item is not None else ""

            try:
                entradas.append(Tolerancia(
                    nombre=texto(0) or f"X{fila + 1}",
                    nominal=_decimal(texto(1)),
                    semi_ancho=_decimal(texto(2)),
                    sensibilidad=_decimal(texto(3)),
                    distribucion=(texto(4) or "uniforme"),
                ))
            except (InvalidOperation, ValueError) as exc:
                self._error(f"la tolerancia {fila + 1} no es válida: {exc}")
                return
        if not entradas:
            self._error("la calculadora de tolerancias necesita al menos una entrada")
            return
        limite = None
        if self.edit_limite.text().strip():
            try:
                limite = _decimal(self.edit_limite.text())
            except (InvalidOperation, ValueError) as exc:
                self._error(f"el límite no es válido: {exc}")
                return
        try:
            resultado = calcula(self, "Tolerancias", analizar_tolerancias, entradas, limite=limite)
        except Exception as exc:  # noqa: BLE001 — el motor explica su error
            self._error(str(exc))
            return
        self.ultimo_tolerancias = resultado
        lineas = [
            f"Y nominal = {resultado.nominal_salida}",
            f"Peor caso (Σ|c_i|·Δ_i) = {resultado.peor_caso}",
            f"RSS de tolerancias (√Σ(c_i·Δ_i)²) = {resultado.rss}",
            f"σ (incertidumbre combinada) = {resultado.sigma}",
        ]
        if resultado.rendimiento_normal is not None:
            lineas.append(
                f"Rendimiento P(Y ≤ {resultado.limite}) con la normal = "
                f"{resultado.rendimiento_normal}")
        if resultado.convenciones:
            lineas.append("")
            lineas.append("Convenciones:")
            lineas.extend("  " +convencion for convencion in resultado.convenciones)
        if resultado.avisos:
            lineas.append("")
            lineas.append("Avisos:")
            lineas.extend("  " + aviso for aviso in resultado.avisos)
        self.texto_tolerancias.setPlainText("\n".join(lineas))

    # -- errores ---------------------------------------------------------------
    def _error(self, mensaje: str) -> None:
        self.estado = mensaje
        self.texto_resultado.setPlainText(mensaje)
        self.texto_montecarlo.setPlainText(mensaje)
        self.texto_tolerancias.setPlainText(mensaje)
