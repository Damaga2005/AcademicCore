# SPDX-License-Identifier: MIT
"""CI-7: la curva I-V del diodo con su recta de carga (§17.5).

La caracteristica del diodo (o del par) con la **recta de carga** de la red
que lo rodea y el **punto de operacion** marcado donde se cortan ✓.

Los datos (`SolucionCaracteristica` ✓) los da el dominio
(`circuits.tramos.caracteristica_i_v` ✓); la vista solo los pinta ✓.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.dialogs import DialogFrame
from academic_core.ui.plot import COLORES, Curva, Ejes, Marcador, PlotWidget


def _dec(valor) -> Decimal:
    """El valor como ``Decimal`` (el motor a tramos trabaja en ``Fraction`` ✓)."""
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, Fraction):
        return Decimal(valor.numerator) / Decimal(valor.denominator)
    return Decimal(str(valor))


def _con_unidad(valor: Decimal, unidad: str) -> str:
    """El valor con su unidad, en notación legible («4,3 mA» ✓).

    Es solo el **rótulo** ✓: el valor exacto lo da el dominio ✓.
    """
    escalas = {
        "A": ((Decimal("1e6"), "M"), (Decimal("1e3"), "k"), (Decimal(1), ""),
              (Decimal("1e-3"), "m"), (Decimal("1e-6"), "µ"), (Decimal("1e-9"), "n")),
        "V": ((Decimal("1e6"), "M"), (Decimal("1e3"), "k"), (Decimal(1), "")),
    }
    magnitud = abs(valor)
    for factor, prefijo in escalas.get(unidad, ((Decimal(1), ""),)):
        if magnitud >= factor:
            return f"{valor / factor:.4g} {prefijo}{unidad}"
    return f"{valor:.4g} {unidad}"


class IvPlot(QWidget):
    """La curva I-V con la recta de carga y el punto de operacion ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Curva I-V")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("I-V")

        self.etiqueta_operacion = QLabel("")
        self.etiqueta_operacion.setWordWrap(True)
        self.etiqueta_operacion.setAccessibleName("Punto de operación")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("I-V")
        self.pestanas.addTab(self.grafica, "Curva I-V")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.etiqueta_operacion)
        # CI-7 ola 40 (§8.9.3): línea de especificación sobre la característica.
        from academic_core.ui.especificacion import PanelEspecificacion
        self.especificacion = PanelEspecificacion("V", "A")
        self.especificacion.cambiado.connect(self._repinta)
        raiz.addWidget(self.especificacion)
        self._ultimo = None

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(self._ultimo)

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, solucion) -> None:
        """Pinta la caracteristica, la recta de carga y el punto de operacion ✓."""
        self._ultimo = solucion
        puntos = tuple((_dec(p.entrada), _dec(p.salida))
                       for p in getattr(solucion, "puntos", ()))
        recta = tuple((_dec(i), _dec(v))
                      for i, v in getattr(solucion, "recta", ()))
        ejes = Ejes(etiqueta_x="i", unidad_x="A", etiqueta_izq="v", unidad_izq="V")
        curvas = []
        if puntos:
            curvas.append(Curva(nombre="característica", puntos=puntos, eje="izq",
                                 estilo="continua", color=COLORES[0]))
        if len(recta) == 2:
            # La recta de carga va con su propio estilo: el color no es la
            # unica senal (§17.7 ✓).
            curvas.append(Curva(nombre="recta de carga", puntos=recta, eje="izq",
                                 estilo="discontinua", color=COLORES[1]))
        cursores = []
        marcadores = []
        interseccion = getattr(solucion, "interseccion", None)
        if interseccion:
            marcadores.append(Marcador(_dec(interseccion[0]),
                                       _dec(interseccion[1]),
                                       "operación"))
        # la especificación se comprueba sobre la característica (no la recta)
        lineas, marcas_spec = self.especificacion.evalua(puntos)
        curvas.extend(lineas)
        marcadores.extend(marcas_spec)
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores), tuple(marcadores))
        if interseccion:
            i_op, v_op = (_dec(interseccion[0]), _dec(interseccion[1]))
            self.etiqueta_operacion.setText(
                f"punto de operación: i = {_con_unidad(i_op, 'A')}, "
                f"v = {_con_unidad(v_op, 'V')}")
        else:
            self.etiqueta_operacion.setText("punto de operación: no hay corte")
        self.pestanas.setTabText(1, "Datos")


class IvDialog(DialogFrame):
    """El diálogo de la caracteristica I-V: la curva, la recta y el punto ✓."""

    #: CI-7 ola 42: las curvas que son del puerto (``salida``, ``0``) de la I-V
    CURVAS_DEL_PUERTO = ("característica", "recta de carga")

    def __init__(self, parent, vista, red=None, marca_red=None):
        super().__init__(
            parent, "Curva I-V del diodo",
            context="La caracteristica del diodo con la recta de carga de la red que "
                    "lo rodea y el punto de operacion donde se cortan (§17.5).",
            primary="Cerrar", secondary=None, min_width=720)
        self.vista = vista
        self.grafica = IvPlot()
        solucion = getattr(vista, "solucion", None)
        if solucion is not None:
            self.grafica.fijar(solucion)
        self.body.addWidget(self.grafica)
        # CI-7 ola 42 (§8.9.3): un clic en la característica o en la recta de
        # carga marca en el editor del proyecto la red del puerto (su nodo +)
        self.red = red
        self._marca_red = marca_red
        self.etiqueta_enlace = QLabel("")
        self.etiqueta_enlace.setWordWrap(True)
        self.etiqueta_enlace.setAccessibleName("Enlace de la traza con el esquema")
        self.body.addWidget(self.etiqueta_enlace)
        self.grafica.grafica.curva_elegida.connect(self._traza_a_red)
        detalle = getattr(vista, "detalle", "")
        operacion = getattr(vista, "operacion", "")
        if detalle:
            etiqueta = QLabel(detalle)
            etiqueta.setWordWrap(True)
            self.body.addWidget(etiqueta)
        if operacion:
            etiqueta = QLabel(f"punto de operación: {operacion}")
            etiqueta.setWordWrap(True)
            self.body.addWidget(etiqueta)

    def _traza_a_red(self, _indice, nombre) -> None:
        if nombre not in self.CURVAS_DEL_PUERTO:
            self.etiqueta_enlace.setText(f"la traza «{nombre}» no es del puerto: no hay red que marcar")
            return
        if self._marca_red is None or self.red is None:
            self.etiqueta_enlace.setText("esta curva no viene de un esquema abierto")
            return
        motivo = self._marca_red(self.red)
        self.etiqueta_enlace.setText(
            f"traza «{nombre}» → red «{self.red}» (puerto {self.red}–0) marcada en el editor"
            if motivo is None else f"la red «{self.red}» no se marca en el editor: {motivo}")
