# SPDX-License-Identifier: MIT
"""CI-2: reducción de N almacenadores del mismo tipo a uno equivalente (límite L5/L6).

`transitorio.py` y `transitorio_senoidal.py` resuelven por tres constantes, que
exige **un** almacenador. Antes de esta pieza, cualquier segundo C o L en el
circuito se rehusaba como «orden 2», aunque N condensadores en paralelo o en
serie son, a todos los efectos, uno solo. Aquí se reduce, sin tope de N:

* **paralelo**: dos grupos del mismo tipo entre el mismo par de nodos
  (`C = C₁ + C₂`, `L = L₁·L₂/(L₁ + L₂)`);
* **serie**: dos grupos del mismo tipo unidos por un nodo interno que **solo**
  tocan ellos dos y que no es la referencia (`C = C₁·C₂/(C₁ + C₂)`,
  `L = L₁ + L₂`).

Las dos reglas se aplican hasta el punto fijo, así que reducen también
anidamientos (serie de paralelos, paralelo de series…). Lo que no es serie ni
paralelo (una escalera RC, un C y un L, dos C separados por una resistencia)
**no** se reduce: es orden ≥ 2 de verdad y se sigue rehusando (va por Laplace).

Convenios (declarados, no adivinados):

* el equivalente se llama como el almacenador pedido (`ref`) y va entre los
  nodos exteriores del grupo; la orientación es la del primer elemento;
* `x(t)` es la del **equivalente**: tensión entre sus nodos (C) o corriente de
  su pin 1 a su pin 2 (L). Coincide con la del elemento pedido en C en
  paralelo y L en serie (`x_es_de_ref = True`). En C en serie y L en paralelo
  el reparto entre elementos depende de sus condiciones iniciales
  individuales, que el problema de tres constantes no lleva: se da la del
  equivalente y se dice (`x_es_de_ref = False`);
* un elemento con `ic` propio no se fusiona (su condición se perdería): se
  queda suelto y la regla de un almacenador lo rehúsa.

Aritmética exacta (`Fraction`). **Segundo camino** (`verifica_grupo`, falla
cerrado): la impedancia entre los nodos exteriores del grupo **original**
(solo sus almacenadores, excitados con 1 A) se resuelve con el MNA de alterna
(`solve_ac`, 50 cifras) en tres frecuencias, y su módulo tiene que coincidir
con el del equivalente (`1/(ωC)` o `ωL`) a 10⁻³⁰ relativo. Eso comprueba la
identidad serie/paralelo y que el grupo es de verdad un dipolo. No se contrasta
con el transitorio numérico del circuito original: `solve_transient` convierte
cada `ic` en una fuente en t = 0, y C en paralelo (o L en serie) forman lazos
de fuentes que su matriz no admite (singular).

La dinámica del equivalente no depende del reparto de condiciones iniciales
entre los elementos, porque el nodo interno de una serie no tiene otra
conexión (para C en serie, `d(v₁+v₂)/dt = i·(1/C₁ + 1/C₂)`).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.metodo_comun import (
    REFERENCIAS, a_fraccion,
)
from academic_core.domain.circuits.units import Quantity, parse_unit

__all__ = ["CLAVE_VALOR_EXACTO", "Grupo", "Reduccion", "reduce_almacenadores",
           "verifica_grupo"]

#: metadata del equivalente con su valor exacto (Quantity solo guarda Decimal)
CLAVE_VALOR_EXACTO = "valor_exacto_reduccion"

_TIPOS = ("C", "L")


@dataclass(frozen=True)
class Grupo:
    """Un almacenador (hoja) o la serie/paralelo de dos grupos del mismo tipo.

    `a` y `b` son los nodos exteriores con la orientación del grupo (pin 1 = a).
    En los nodos internos, `hijos` lleva cada hijo con su signo: +1 si la
    orientación a→b del hijo coincide con la del grupo, −1 si va al revés.
    """

    tipo: str
    forma: str                      # "hoja" | "serie" | "paralelo"
    a: str
    b: str
    valor: Fraction
    ref: str | None = None          # solo en las hojas
    hijos: tuple = ()               # ((Grupo, signo), (Grupo, signo))

    def hojas(self) -> list[str]:
        if self.forma == "hoja":
            return [self.ref]
        return [r for h, _s in self.hijos for r in h.hojas()]

    def texto(self) -> str:
        if self.forma == "hoja":
            return self.ref
        sep = " + " if self.forma == "serie" else " ∥ "
        partes = []
        for h, _s in self.hijos:
            t = h.texto()
            partes.append(f"({t})" if h.forma != "hoja" and h.forma != self.forma else t)
        return sep.join(partes)

    def x_es_de_ref(self, ref: str) -> bool:
        """¿La x del grupo es la del elemento `ref`? (C ∥ y L en serie: sí)."""
        if self.forma == "hoja":
            return self.ref.upper() == ref.upper()
        comparte = (self.tipo == "C" and self.forma == "paralelo") or (
            self.tipo == "L" and self.forma == "serie")
        if not comparte:
            return False
        return any(h.x_es_de_ref(ref) for h, _s in self.hijos)

@dataclass(frozen=True)
class Reduccion:
    """El circuito reducido y el grupo que sustituye al almacenador pedido."""

    circuito: Circuit
    grupo: Grupo
    original: Circuit

    @property
    def reducido(self) -> bool:
        return self.grupo.forma != "hoja"


def _hoja(c: Component) -> Grupo:
    return Grupo(c.type.upper(), "hoja", c.pins["1"], c.pins["2"],
                 a_fraccion(c.value, c.ref), ref=c.ref)


def _paralelo(g1: Grupo, g2: Grupo) -> Grupo:
    s2 = 1 if (g2.a, g2.b) == (g1.a, g1.b) else -1
    if g1.tipo == "C":
        v = g1.valor + g2.valor
    else:
        v = g1.valor * g2.valor / (g1.valor + g2.valor)
    return Grupo(g1.tipo, "paralelo", g1.a, g1.b, v, hijos=((g1, 1), (g2, s2)))


def _serie(g1: Grupo, g2: Grupo, n: str) -> Grupo | None:
    a = g1.b if g1.a == n else g1.a
    b = g2.b if g2.a == n else g2.a
    if a == b:
        return None  # los dos cierran un lazo sobre un solo nodo: no es una serie
    s1 = 1 if g1.a == a else -1     # g1 va a→n
    s2 = 1 if g2.b == b else -1     # g2 va n→b
    if g1.tipo == "C":
        v = g1.valor * g2.valor / (g1.valor + g2.valor)
    else:
        v = g1.valor + g2.valor
    return Grupo(g1.tipo, "serie", a, b, v, hijos=((g1, s1), (g2, s2)))


def _contiene(g: Grupo, ref: str) -> bool:
    return any(r.upper() == ref.upper() for r in g.hojas())


def reduce_almacenadores(circuito: Circuit, ref: str) -> Reduccion:
    """Reduce serie/paralelo de C y de L hasta el punto fijo, sin tope de N.

    Devuelve el circuito con el grupo de `ref` sustituido por un único
    componente `ref` equivalente. Si `ref` no forma grupo con nadie, el
    circuito vuelve **sin tocar** (mismo objeto), y el comportamiento de los
    llamantes no cambia.
    """
    if not any(c.ref.upper() == ref.upper() for c in circuito.components):
        return Reduccion(circuito, Grupo("?", "hoja", "", "", Fraction(0), ref=ref),
                         circuito)
    grupos: list[Grupo] = []
    otros: list[Component] = []
    for c in circuito.components:
        if (c.type.upper() in _TIPOS and c.value is not None
                and "ic" not in (c.parameters or {})):
            grupos.append(_hoja(c))
        else:
            otros.append(c)
    refs_net = {n for n in circuito.nets if str(n).strip().upper() in REFERENCIAS}

    cambio = True
    while cambio:
        cambio = False
        # paralelo: mismo par de nodos, mismo tipo
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                g1, g2 = grupos[i], grupos[j]
                if g1.tipo == g2.tipo and {g1.a, g1.b} == {g2.a, g2.b} and g1.a != g1.b:
                    grupos[i] = _paralelo(g1, g2)
                    del grupos[j]
                    cambio = True
                    break
            if cambio:
                break
        if cambio:
            continue
        # serie: nodo interno que solo tocan dos grupos del mismo tipo
        toques: dict[str, list] = {}
        for c in otros:
            for net in c.pins.values():
                toques.setdefault(net, []).append(("otro", c))
            for clave in ("cp", "cn"):  # nodos de control de E/G
                net = (c.parameters or {}).get(clave)
                if isinstance(net, str):
                    toques.setdefault(net, []).append(("otro", c))
        for k, g in enumerate(grupos):
            for net in (g.a, g.b):
                toques.setdefault(net, []).append(("grupo", k))
        for net in sorted(toques, key=str):
            t = toques[net]
            if net in refs_net or len(t) != 2 or any(q != "grupo" for q, _ in t):
                continue
            i, j = sorted(k for _q, k in t)
            if i == j:
                continue
            g1, g2 = grupos[i], grupos[j]
            if g1.tipo != g2.tipo:
                continue
            nuevo = _serie(g1, g2, net)
            if nuevo is None:
                continue
            grupos[i] = nuevo
            del grupos[j]
            cambio = True
            break

    suyo = next(g for g in grupos if _contiene(g, ref))
    if suyo.forma == "hoja":
        return Reduccion(circuito, suyo, circuito)

    original_ref = next(c for c in circuito.components if c.ref.upper() == ref.upper())
    unidad = parse_unit("F" if suyo.tipo == "C" else "H")
    from decimal import Decimal
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        valor_q = Decimal(suyo.valor.numerator) / Decimal(suyo.valor.denominator)
    equivalente = Component(
        original_ref.ref, suyo.tipo, Quantity(valor_q, unidad),
        {"1": suyo.a, "2": suyo.b}, {},
        {**dict(original_ref.metadata or {}), "reduccion": suyo.texto(),
         CLAVE_VALOR_EXACTO: str(suyo.valor)})
    hojas = {r.upper() for r in suyo.hojas()}
    nuevo = Circuit(f"{circuito.name}-reducido")
    for c in circuito.components:
        if c.ref.upper() in hojas:
            if c.ref.upper() == ref.upper():
                nuevo.add(equivalente)
            continue
        nuevo.add(c)
    nuevo.nets.update(n for n in circuito.nets
                      if any(n in c.pins.values() for c in nuevo.components))
    return Reduccion(nuevo, suyo, circuito)


#: frecuencias (Hz) del contraste de impedancias: tres décadas separadas
_FRECUENCIAS = ("1", "1000", "1000000")
_TOL_IMPEDANCIA = "1e-30"


def verifica_grupo(red: Reduccion, traza=None) -> None:
    """|Z| del grupo original (MNA de alterna) frente a la del equivalente.

    Falla cerrado (`InvarianteRota`) si no coincide o si el AC no resuelve.
    """
    from decimal import Decimal
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    from academic_core.domain.circuits.math.linsolve.problem import NumericMode
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context

    g = red.grupo
    if not red.reducido:
        return
    hojas = {r.upper() for r in g.hojas()}
    # si el grupo se dibujó desde la masa («L1 0 2»), la masa del banco es esa punta, no la otra:
    # con las dos a 0 no quedaba nada que resolver
    masa, vivo = (g.a, g.b) if g.a.strip().upper() in ("0", "GND") else (g.b, g.a)
    nudo = {masa: "0"}
    banco = Circuit(f"{red.original.name}-grupo")
    for c in red.original.components:
        if c.ref.upper() in hojas:
            banco.add(Component(c.ref, c.type, c.value,
                                {p: nudo.get(n, n) for p, n in c.pins.items()}))
    usados = {c.ref.upper() for c in red.original.components}
    k = 1
    while f"I{k}" in usados:
        k += 1
    banco.add(Component(f"I{k}", "I", Quantity(Decimal(1), parse_unit("A")),
                        {"+": "0", "-": vivo}))
    peor = Decimal(0)
    with con_precision():
        dos_pi = 2 * decimal_pi(make_context())
        valor = Decimal(g.valor.numerator) / Decimal(g.valor.denominator)
        for f in _FRECUENCIAS:
            sol = solve_ac(banco, f"{f} Hz", NumericMode.HIGH_PRECISION)
            if sol.status != ACStatus.SOLVED:
                raise InvarianteRota(
                    f"la reducción {g.texto()} no se puede contrastar: el AC del "
                    f"grupo original no resuelve ({sol.status})")
            v = sol.voltage_of(vivo)
            if v is None:
                raise InvarianteRota(f"el AC no da la tensión de {vivo}")
            re, im = Decimal(v.re), Decimal(v.im)
            z_num = (re * re + im * im).sqrt()
            w = dos_pi * Decimal(f)
            z_eq = 1 / (w * valor) if g.tipo == "C" else w * valor
            peor = max(peor, abs(z_num - z_eq) / z_eq)
    if peor > Decimal(_TOL_IMPEDANCIA):
        raise InvarianteRota(
            f"la reducción {g.texto()} no reproduce la impedancia del grupo "
            f"original (desvío relativo {peor}): no se usa")
    if traza is not None:
        traza.anade("VERIFY", "TRES_CONSTANTES",
                    f"reducción {g.texto()} contra el grupo original",
                    despues=f"|Z| igual en {', '.join(_FRECUENCIAS)} Hz; "
                            f"peor desvío relativo {peor}",
                    motivo="segundo camino: MNA de alterna del grupo sin reducir")
