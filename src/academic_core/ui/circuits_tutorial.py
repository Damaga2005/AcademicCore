# SPDX-License-Identifier: MIT
"""CI-16 G2 (§17.9): tutorial interactivo dentro de la página «Circuitos».

Un panel bajo la cabecera, **no modal**: la página sigue funcionando entera mientras está abierto.
Seis pasos, los de §17.9 (colocar una resistencia, simular, cambiar de modo) más lo que hace
falta antes y entre medias:

1. elegir o crear un proyecto;
2. crear un circuito;
3. añadir una resistencia;
4. añadir una fuente de tensión que comparta un nodo con la resistencia, con el otro terminal a
   tierra (nodo ``0``);
5. resolver el punto de trabajo (menú «Análisis» → «Punto de trabajo…»);
6. cambiar de vista: «Netlist», «Componentes», «Transformar» o «Control».

Cada paso se da por hecho **cuando la página está en ese estado**, no al pulsar «Siguiente»:
el panel lo comprueba cada `INTERVALO_MS` mientras está visible. «Mostrar dónde» lleva el foco
del teclado al control del paso (también sirve sin ratón); «Saltar paso» avanza sin hacerlo, y
el resumen final dice cuántos pasos se hicieron y cuántos se saltaron. El texto del paso es el
nombre y la descripción accesibles del panel, y se avisa a la tecnología de apoyo al cambiar.

Los pasos 5 y 6 cuentan solo lo hecho **después** de empezar el tutorial (un cálculo o una vista
de antes no valen); los cuatro primeros miran el estado, así que quien ya tiene un proyecto y un
circuito con pila y resistencia los ve hechos al empezar.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

INTERVALO_MS = 250


@dataclass(frozen=True)
class PasoTutorial:
    id: str
    titulo: str
    texto: str
    objetivo: str                    # atributo de la página con el control del paso
    hecho: Callable                  # (página, tutorial) -> bool


def _circuito(pagina):
    if not (pagina.project and pagina.circuit_name):
        return None
    try:
        return pagina._view_circuit()
    except Exception:  # noqa: BLE001 — sin circuito legible el paso no está hecho
        return None


def _tiene(pagina, tipo: str) -> bool:
    c = _circuito(pagina)
    return c is not None and any(x.type.upper() == tipo for x in c.components)


def _pila_cerrada(pagina) -> bool:
    c = _circuito(pagina)
    if c is None:
        return False
    fuentes = [x for x in c.components if x.type.upper() == "V"]
    resistencias = [x for x in c.components if x.type.upper() == "R"]
    redes_r = {red for r in resistencias for red in r.pins.values()}
    return any("0" in v.pins.values() and set(v.pins.values()) & redes_r for v in fuentes)


def _vista_cambiada(pagina) -> bool:
    actual = pagina.view_stack.currentWidget()
    return actual is not pagina.schematic and actual is not pagina.empty


PASOS = (
    PasoTutorial("proyecto", "Elige o crea un proyecto",
                 "Un proyecto reúne tus circuitos. Pulsa «Nuevo proyecto», escribe un nombre e Intro; "
                 "después elígelo en la lista «Proyectos».",
                 "btn_new_proj", lambda p, t: bool(p.project)),
    PasoTutorial("circuito", "Crea un circuito",
                 "Pulsa «Nuevo circuito», escribe un nombre (por ejemplo «divisor») e Intro.",
                 "btn_new_ckt", lambda p, t: bool(p.project and p.circuit_name)),
    PasoTutorial("resistencia", "Coloca una resistencia",
                 "Pulsa «Añadir componente», elige «R · Resistencia», escribe los nodos de sus dos "
                 "terminales (por ejemplo in y 0) y el valor (1 kohm o 1k).",
                 "btn_add_comp", lambda p, t: _tiene(p, "R")),
    PasoTutorial("fuente", "Añade una fuente y ciérrala a tierra",
                 "Pulsa otra vez «Añadir componente» y elige «V · Fuente de tensión». Pon su "
                 "terminal positivo en un nodo de la resistencia (in) y el negativo en 0, que es "
                 "tierra, y un valor como 10 V.",
                 "btn_add_comp", lambda p, t: _pila_cerrada(p)),
    PasoTutorial("simular", "Simula: resuelve el punto de trabajo",
                 "Abre el menú «Análisis» y elige «Punto de trabajo…». Verás la tensión de cada "
                 "nodo y la corriente de cada rama; cierra el resultado con Escape.",
                 "menu_analisis",
                 lambda p, t: "Punto de trabajo" in p.calculos_hechos[t.calculos_al_empezar:]),
    PasoTutorial("vista", "Cambia de vista",
                 "Pulsa «Netlist» para ver el circuito como texto, o «Componentes», «Transformar» "
                 "o «Control». «Esquema» vuelve al dibujo.",
                 "btn_view_netlist", lambda p, t: _vista_cambiada(p)),
)


class TutorialPanel(QFrame):
    """El panel del tutorial (§17.9). `empieza()` lo muestra en el paso 1."""

    def __init__(self, pagina, parent=None):
        super().__init__(parent)
        self.pagina = pagina
        self.setObjectName("Tutorial")
        self.setProperty("role", "inset")
        self.indice = 0
        self.saltados: set[str] = set()
        self.hechos: set[str] = set()
        self.calculos_al_empezar = 0
        caja = QVBoxLayout(self)
        caja.setContentsMargins(12, 8, 12, 8)
        self.titulo = QLabel()
        self.titulo.setProperty("role", "section")
        self.texto = QLabel()
        self.texto.setWordWrap(True)
        self.progreso = QLabel()
        self.progreso.setProperty("role", "caption")
        fila = QHBoxLayout()
        self.btn_donde = QPushButton("Mostrar dónde")
        self.btn_donde.setToolTip("Lleva el foco del teclado al control de este paso")
        self.btn_saltar = QPushButton("Saltar paso")
        self.btn_cerrar = QPushButton("Cerrar tutorial")
        for b in (self.btn_donde, self.btn_saltar, self.btn_cerrar):
            b.setProperty("class", "subtle")
            fila.addWidget(b)
        fila.addStretch(1)
        caja.addWidget(self.titulo)
        caja.addWidget(self.texto)
        caja.addWidget(self.progreso)
        caja.addLayout(fila)
        self.btn_donde.clicked.connect(self.muestra_donde)
        self.btn_saltar.clicked.connect(self.salta)
        self.btn_cerrar.clicked.connect(self.cierra)
        self._reloj = QTimer(self)
        self._reloj.setInterval(INTERVALO_MS)
        self._reloj.timeout.connect(self.comprueba)
        self.setAccessibleName("Tutorial")
        self.hide()

    # -- estado -------------------------------------------------------------------------------
    @property
    def terminado(self) -> bool:
        return self.indice >= len(PASOS)

    @property
    def paso(self) -> PasoTutorial | None:
        return None if self.terminado else PASOS[self.indice]

    def empieza(self) -> None:
        self.indice = 0
        self.saltados.clear()
        self.hechos.clear()
        self.calculos_al_empezar = len(self.pagina.calculos_hechos)
        self.show()
        self._reloj.start()
        self.comprueba()
        self.btn_donde.setFocus()

    def comprueba(self) -> None:
        """Avanza por los pasos que ya están hechos (puede ser más de uno de golpe)."""
        avanzo = False
        while not self.terminado:
            try:
                hecho = bool(self.paso.hecho(self.pagina, self))
            except Exception:  # noqa: BLE001 — una comprobación que falla no da el paso por hecho
                hecho = False
            if not hecho:
                break
            self.hechos.add(self.paso.id)
            self.indice += 1
            avanzo = True
        if avanzo or not self.titulo.text():
            self._pinta()

    def salta(self) -> None:
        if not self.terminado:
            self.saltados.add(self.paso.id)
            self.indice += 1
            self._pinta()
            self.comprueba()

    def cierra(self) -> None:
        self._reloj.stop()
        self.hide()

    def muestra_donde(self) -> None:
        if self.terminado:
            return
        w = getattr(self.pagina, self.paso.objetivo, None)
        destino = self._visible_para(w)
        if destino is not None:
            destino.setFocus()

    def _visible_para(self, boton):
        """El control que se ve para `boton`: él mismo o el icono que lo representa."""
        if boton is None:
            return None
        if boton.isVisible():
            return boton
        for w in self.pagina.findChildren(QAbstractButton):
            if w.isVisible() and w.property("button") is boton:
                return w
        return None

    # -- pintado ------------------------------------------------------------------------------
    def _pinta(self) -> None:
        n = len(PASOS)
        if self.terminado:
            self._reloj.stop()
            hechos, saltados = len(self.hechos), len(self.saltados)
            self.titulo.setText("Tutorial completado")
            texto = f"Has hecho {hechos} de {n} pasos"
            texto += f" y has saltado {saltados}." if saltados else "."
            texto += " Puedes volver a empezarlo desde el menú «…» de la cabecera."
            self.texto.setText(texto)
            self.progreso.setText("")
            self.btn_donde.setEnabled(False)
            self.btn_saltar.setEnabled(False)
        else:
            p = self.paso
            self.titulo.setText(f"Paso {self.indice + 1} de {n}: {p.titulo}")
            self.texto.setText(p.texto)
            self.progreso.setText(f"Hechos {len(self.hechos)}, saltados {len(self.saltados)}")
            self.btn_donde.setEnabled(True)
            self.btn_saltar.setEnabled(True)
        self.setAccessibleName(f"Tutorial: {self.titulo.text()}")
        self.setAccessibleDescription(self.texto.text())
        from PySide6.QtGui import QAccessible, QAccessibleEvent
        if QAccessible.isActive():
            QAccessible.updateAccessibility(QAccessibleEvent(self, QAccessible.Event.NameChanged))


__all__ = ["INTERVALO_MS", "PASOS", "PasoTutorial", "TutorialPanel"]
