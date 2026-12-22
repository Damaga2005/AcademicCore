# SPDX-License-Identifier: MIT
"""Formulario de datos de una operación de Física, sincronizado con su JSON.

El JSON del editor sigue siendo la fuente de verdad: el formulario lo lee y, cuando el usuario
cambia un campo, lo reescribe. Un texto que no es número se pasa tal cual, así que el motor
sigue admitiendo cantidades con unidad («36 km/h»).
"""

from __future__ import annotations

import json
import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QLabel, QLineEdit, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget,
)

from academic_core.domain.circuits.physics import formulas
from academic_core.domain.circuits.physics.simbolos_nombres import GRIEGAS, unidad_de_clave

_SUPER = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
#: tildes para lo que se pinta (los identificadores del motor van sin ellas)
_TILDES = dict(zip(*[iter((
    "aberracion aberración accion acción aceleracion aceleración acustica acústica acustico acústico "
    "adiabatica adiabática adiabatico adiabático amperimetre amperímetre analisis análisis "
    "analitica analítica anarmonicos anarmónicos angulo ángulo angulos ángulos aplicacion aplicación "
    "armonico armónico armonicos armónicos asferico asférico asfericos asféricos asintotica asintótica "
    "atenuacion atenuación atmosfera atmósfera atomica atómica atomicos atómicos atomos átomos "
    "barometrica barométrica bateria batería busqueda búsqueda calculo cálculo calibracion calibración "
    "calorifica calorífica canonica canónica canonico canónico cinematica cinemática cinetica cinética "
    "cinetico cinético circulacion circulación circulo círculo ciclotron ciclotrón clasica clásica "
    "clasicamente clásicamente clasificacion clasificación codigo código colision colisión "
    "composicion composición compresion compresión comun común concentracion concentración "
    "conduccion conducción conveccion convección confusion confusión conica cónica conicas cónicas "
    "conico cónico conservacion conservación contraccion contracción cristalografia cristalografía "
    "critico crítico criticos críticos cuantico cuántico decada década decadas décadas "
    "deformacion deformación degeneracion degeneración difraccion difracción difusion difusión "
    "dimension dimensión dinamica dinámica dioptrias dioptrías direccion dirección dispersion dispersión "
    "distorsion distorsión distribucion distribución duracion duración elastica elástica elastico elástico "
    "electrica eléctrica electrico eléctrico electronica electrónica electrostatica electrostática "
    "electrostaticos electrostáticos emision emisión energetico energético energia energía "
    "entalpia entalpía entropia entropía enantiomerico enantiomérico esferica esférica esferico esférico "
    "especifica específica especifico específico estadistica estadística estandar estándar "
    "estatica estática estatico estático evaluacion evaluación excitacion excitación expansion expansión "
    "extraccion extracción fisica física fonicos fónicos formacion formación formula fórmula "
    "fotonica fotónica fraccion fracción friccion fricción frio frío fria fría fusion fusión "
    "generacion generación geometria geometría geometrias geometrías gravitacion gravitación "
    "harmonico harmónico hidrodinamica hidrodinámica hidrostatica hidrostática histeresis histéresis "
    "inclinacion inclinación induccion inducción inelastica inelástica insercion inserción "
    "instantaneas instantáneas interaccion interacción intrinseca intrínseca intrinsecas intrínsecas "
    "inversion inversión isotropo isótropo lamina lámina lineas líneas liquida líquida liquido líquido "
    "litografia litografía magnetizacion magnetización magnetostatica magnetostática maxima máxima "
    "maximo máximo mecanica mecánica mecanico mecánico metodo método minima mínima minimo mínimo "
    "modulacion modulación moleculas moléculas monotona monótona nucleon nucleón numerica numérica "
    "numerico numérico numero número numeros números optica óptica optico óptico opticos ópticos "
    "optima óptima orbita órbita orientacion orientación oscilacion oscilación parabolica parabólica "
    "parabolico parabólico parametro parámetro parametros parámetros pendulo péndulo perdida pérdida "
    "perdidas pérdidas perimetro perímetro periodica periódica plastica plástica poblacion población "
    "polarizacion polarización polinomico polinómico posicion posición precesion precesión "
    "prediccion predicción presion presión produccion producción propagacion propagación "
    "proyeccion proyección quimica química radiacion radiación reaccion reacción "
    "reconstruccion reconstrucción reflexion reflexión refraccion refracción region región regimen régimen "
    "regresion regresión relacion relación relajacion relajación resolucion resolución "
    "restitucion restitución retencion retención rotacion rotación saturacion saturación seccion sección "
    "separacion separación simetria simetría simulacion simulación solido sólido tension tensión "
    "termica térmica termico térmico termodinamica termodinámica termodinamico termodinámico "
    "transformacion transformación transicion transición transito tránsito transmision transmisión "
    "traslacion traslación triangulacion triangulación ubicacion ubicación union unión "
    "vaporizacion vaporización variacion variación verificacion verificación vibracion vibración "
    "volumetrica volumétrica "
).split())] * 2))


def acentuar(texto: str) -> str:
    """Pone las tildes a las palabras sueltas de ``texto`` que las llevan."""
    def una(p: str) -> str:
        t = _TILDES.get(p.lower())
        return p if t is None else (t[0].upper() + t[1:] if p[:1].isupper() else t)
    return " ".join(map(una, texto.split(" ")))


def nombre_de(operacion: str) -> str:
    """Nombre legible de una operación."""
    return acentuar(formulas.nombre_legible(operacion))


def unidad_bonita(unidad: str) -> str:
    """``m/s^2`` → ``m/s²``."""
    trozos = unidad.split("^")
    salida = trozos[0]
    for t in trozos[1:]:
        t = t.lstrip("(")
        n = 1 if t[:1] == "-" else 0
        while n < len(t) and t[n].isdigit():
            n += 1
        salida += t[:n].translate(_SUPER) + t[n:].removeprefix(")")
    return salida


def etiqueta_de(clave: str) -> tuple[str, str]:
    """``("Velocidad inicial", "m/s")`` para ``velocidad_inicial_m_s``."""
    nombre, unidad = unidad_de_clave(clave)
    palabras = [GRIEGAS.get(p, p) for p in nombre.split("_") if p]
    texto = acentuar(" ".join(palabras) or clave)
    # un símbolo corto (t, v0, mu) se deja como está; una palabra va con mayúscula
    if len(palabras[0] if palabras else "") > 2:
        texto = texto[0].upper() + texto[1:]
    return texto, unidad_bonita(unidad)


def a_texto(valor) -> str:
    return valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False)


def a_valor(texto: str, original):
    """El texto de un campo, con el tipo que tenía el dato."""
    if isinstance(original, str):
        return texto
    limpio = texto.strip()
    if isinstance(original, (int, float)) and "." not in limpio and limpio.count(",") == 1:
        limpio = limpio.replace(",", ".")  # coma decimal
    try:
        valor = json.loads(limpio)
    except ValueError:
        try:
            valor = float(limpio)  # «.5», «5.», «+3»
        except ValueError:
            return texto
    if isinstance(valor, float) and not math.isfinite(valor):
        return texto
    if isinstance(original, float) and isinstance(valor, int) and not isinstance(valor, bool):
        return float(valor)
    return valor


class FormularioEntrada(QScrollArea):
    """Un campo por dato del JSON de ``editor``."""

    editado = Signal()     # el usuario ha terminado de cambiar un campo
    calcular = Signal()    # Intro en un campo

    def __init__(self, editor: QPlainTextEdit, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.campos: dict[str, QWidget] = {}
        self._datos: dict = {}
        self._escribiendo = False
        self._sucio = False
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAccessibleName("Datos de entrada de la operación")
        self.setObjectName("PageScroll")
        self.setMinimumHeight(120)
        editor.textChanged.connect(self.sincronizar)
        self.sincronizar()

    def sincronizar(self) -> None:
        if self._escribiendo:
            return
        try:
            datos = json.loads(self.editor.toPlainText() or "{}")
            if not isinstance(datos, dict):
                raise ValueError("se esperaba un objeto")
        except ValueError as exc:
            self._datos = {}
            self._construir(f"El JSON no es válido: {exc}")
            return
        if list(datos) == list(self._datos) and all(
                type(datos[k]) is type(self._datos[k]) for k in datos):
            self._datos = datos
            for clave, campo in self.campos.items():
                if isinstance(campo, QCheckBox):
                    campo.setChecked(datos[clave])
                else:
                    campo.setText(a_texto(datos[clave]))
                    campo.setCursorPosition(0)
            return
        self._datos = datos
        self._construir("" if datos else "Esta operación no necesita datos.")

    def _construir(self, aviso: str) -> None:
        self.campos = {}
        cuerpo = QWidget()
        rejilla = QGridLayout()
        rejilla.setContentsMargins(0, 0, 4, 0)
        rejilla.setHorizontalSpacing(8)
        rejilla.setVerticalSpacing(6)
        rejilla.setColumnStretch(1, 1)
        for fila, (clave, valor) in enumerate(self._datos.items()):
            nombre, unidad = etiqueta_de(clave)
            etiqueta = QLabel(nombre)
            etiqueta.setProperty("role", "key")
            etiqueta.setWordWrap(True)
            etiqueta.setMaximumWidth(170)
            etiqueta.setToolTip(clave)
            if isinstance(valor, bool):
                campo = QCheckBox()
                campo.setChecked(valor)
                campo.toggled.connect(lambda si, k=clave: self._cambiar(k, si))
            else:
                campo = QLineEdit(a_texto(valor))
                campo.setCursorPosition(0)
                campo.textEdited.connect(lambda t, k=clave: self._cambiar(k, a_valor(t, self._datos[k]), False))
                campo.editingFinished.connect(self._terminado)
                campo.returnPressed.connect(self._intro)
            campo.setToolTip(clave)
            campo.setAccessibleName(f"{nombre} ({unidad})" if unidad else nombre)
            etiqueta.setBuddy(campo)
            rejilla.addWidget(etiqueta, fila, 0, Qt.AlignmentFlag.AlignVCenter)
            rejilla.addWidget(campo, fila, 1)
            medida = QLabel(unidad)
            medida.setProperty("role", "metric-unit")
            medida.setMinimumWidth(36)
            rejilla.addWidget(medida, fila, 2)
            self.campos[clave] = campo
        columna = QVBoxLayout(cuerpo)
        columna.setContentsMargins(0, 0, 0, 0)
        if aviso:
            texto = QLabel(aviso)
            texto.setWordWrap(True)
            texto.setProperty("role", "key")
            columna.addWidget(texto)
        columna.addLayout(rejilla)
        columna.addStretch(1)
        self.setWidget(cuerpo)

    def _cambiar(self, clave: str, valor, terminado: bool = True) -> None:
        self._datos[clave] = valor
        self._escribiendo = True
        try:
            self.editor.setPlainText(json.dumps(self._datos, indent=2, ensure_ascii=False))
        finally:
            self._escribiendo = False
        self._sucio = True
        if terminado:
            self._terminado()

    def _intro(self) -> None:
        self._sucio = False  # se calcula ya: el editingFinished que sigue no lo repite
        self.calcular.emit()

    def _terminado(self) -> None:
        if self._sucio:
            self._sucio = False
            self.editado.emit()
