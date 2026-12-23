# SPDX-License-Identifier: MIT
"""DL-5: riesgos (hazards) estáticos de una realización en dos niveles (§7.5).

Alcance declarado: **riesgos estáticos de un solo cambio de entrada** en una SOP (riesgo de 1)
o en una POS (riesgo de 0), tal como se escribe la expresión (la cubierta de la realización
AND-OR u OR-AND, no la función):

- SOP: dos celdas del conjunto ON que difieren en una variable ``x`` forman un riesgo de 1 si
  ningún producto de la cubierta contiene a las dos. Al cambiar ``x``, un producto se apaga y
  otro se enciende; si el que se apaga lo hace antes, la salida baja un instante.
- POS: dual con las celdas del conjunto OFF y las sumas (riesgo de 0).
- Arreglo propuesto: el **término de consenso** de un producto que cubre una celda y otro que
  cubre la otra (sin el literal de ``x``); es un implicante, así que no cambia la función,
  y cubre las dos celdas. Se añaden los consensos que hagan falta (sin repetidos ni
  contenidos en otros).

Fuera de este módulo: riesgos dinámicos, de varios cambios simultáneos y de circuitos
multinivel, que analiza ``digital2.carreras`` para cualquier retardo (y se observan
simulando con ``digital2.glitches``).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Not,
    Or,
    Var,
    variables,
)
from academic_core.domain.digital.boolean.qm import Implicante
from academic_core.domain.digital.mensajes import con_detalle as _con_detalle
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.hazards.expresion_tiene_ser_suma": "la expresión tiene que ser una suma de productos (o un producto de "
                                                "sumas) de literales, tal como se va a construir",
    "dd.bool.hazards.termino_contiene_siempre": "un término contiene {v} y {v2}' (siempre {v3})",
    "dd.bool.hazards.forma_sop_pos": "forma «sop» o «pos»",
    "dd.bool.hazards.constante_no_tiene_riesgos": "una constante no tiene riesgos",
    "dd.bool.hazards.sin_mas_variables": "sin más variables",
    "dd.bool.hazards.riesgo_cambiar_celdas_lo": "riesgo {tipo} al cambiar {variable} con {ctx} (celdas {v} y {v2}); lo "
                                                "quita el término {v3}",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.hazards.a.estatico_1": "estático de 1",
    "dd.bool.hazards.a.estatico_0": "estático de 0",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return _con_detalle(ValidationError(msg), msg)


def _literal(e: BoolExpr) -> tuple[str, bool]:
    """(variable, negada)."""
    if isinstance(e, Var):
        return e.name, False
    if isinstance(e, Not) and isinstance(e.arg, Var):
        return e.arg.name, True
    raise _bad(_m("dd.bool.hazards.expresion_tiene_ser_suma"))


def _termino(e: BoolExpr, nombres: Sequence[str], forma: str) -> Implicante:
    lits = e.args if isinstance(e, And if forma == "sop" else Or) else (e,)
    n = len(nombres)
    fijos = valor = 0
    for x in lits:
        v, neg = _literal(x)
        bit = 1 << (n - 1 - nombres.index(v))
        # SOP: el producto vale 1 donde x = 1 (o 0 si negada). POS: la suma vale 0 donde x = 0.
        uno = (not neg) if forma == "sop" else neg
        if fijos & bit and bool(valor & bit) != uno:
            raise _bad(_m("dd.bool.hazards.termino_contiene_siempre", v=_v(v), v2=_v(v),
                          v3=_v('0' if forma == 'sop' else '1')))
        fijos |= bit
        valor |= bit if uno else 0
    return Implicante(n, valor, ((1 << n) - 1) & ~fijos)


def cubierta(e: BoolExpr, nombres: Sequence[str] | None = None, forma: str = "sop"
             ) -> tuple[tuple[str, ...], list[Implicante]]:
    """Variables y cubos de la expresión. En POS cada cubo es donde su suma vale 0."""
    if forma not in ("sop", "pos"):
        raise _bad(_m("dd.bool.hazards.forma_sop_pos"))
    nombres = tuple(nombres) if nombres else variables(e)
    if isinstance(e, Const):
        raise _bad(_m("dd.bool.hazards.constante_no_tiene_riesgos"))
    terminos = e.args if isinstance(e, Or if forma == "sop" else And) else (e,)
    return nombres, [_termino(t, nombres, forma) for t in terminos]


@dataclass(frozen=True)
class Riesgo:
    tipo: str                     # "estático de 1" o "estático de 0"
    variable: str
    celdas: tuple[int, int]
    contexto: tuple[tuple[str, int], ...]     # valores de las demás variables
    consenso: Implicante

    def texto(self, nombres: Sequence[str], forma: str) -> str:
        ctx = ", ".join(f"{v} = {b}" for v, b in self.contexto) or _m("dd.bool.hazards.sin_mas_variables")
        return (_m("dd.bool.hazards.riesgo_cambiar_celdas_lo", tipo=_v(self.tipo), variable=_v(self.variable),
                   ctx=_v(ctx), v=_v(self.celdas[0]), v2=_v(self.celdas[1]), v3=_v(_txt(self.consenso, nombres,
                                                                                        forma))))


def _txt(imp: Implicante, nombres: Sequence[str], forma: str) -> str:
    from academic_core.domain.digital.boolean.expr import to_text
    return to_text(imp.expr(nombres, forma), "ascii")


@dataclass
class InformeRiesgos:
    nombres: tuple[str, ...]
    forma: str
    cubos: list[Implicante]
    riesgos: list[Riesgo]
    anadidos: list[Implicante] = field(default_factory=list)
    verificado: bool = False

    @property
    def sin_riesgos(self) -> bool:
        return not self.riesgos

    def arreglada(self) -> BoolExpr:
        from academic_core.domain.digital.boolean.expr import and_, or_
        ts = [c.expr(self.nombres, self.forma) for c in self.cubos + self.anadidos]
        return (or_ if self.forma == "sop" else and_)(*ts) if len(ts) > 1 else ts[0]


def _conjunto(cubos: Sequence[Implicante]) -> set[int]:
    return {m for c in cubos for m in c.minterminos()}


def _riesgos(nombres, cubos, forma) -> list[Riesgo]:
    n = len(nombres)
    zona = _conjunto(cubos)              # SOP: celdas a 1; POS: celdas a 0
    out = []
    for m in sorted(zona):
        for k, v in enumerate(nombres):
            b = 1 << (n - 1 - k)
            m2 = m ^ b
            if m2 < m or m2 not in zona:
                continue
            if any(c.cubre(m) and c.cubre(m2) for c in cubos):
                continue
            a = next(c for c in cubos if c.cubre(m))
            bb = next(c for c in cubos if c.cubre(m2))
            fijos = (~a.guiones | ~bb.guiones) & ((1 << n) - 1) & ~b
            consenso = Implicante(n, m & fijos, ((1 << n) - 1) & ~fijos)
            ctx = tuple((w, (m >> (n - 1 - j)) & 1) for j, w in enumerate(nombres) if j != k)
            out.append(Riesgo(_m("dd.bool.hazards.a.estatico_1") if forma == "sop"
                              else _m("dd.bool.hazards.a.estatico_0"), v,
                              (m, m2), ctx, consenso))
    return out


def riesgos_estaticos(e: BoolExpr, nombres: Sequence[str] | None = None,
                      forma: str = "sop") -> InformeRiesgos:
    nombres, cubos = cubierta(e, nombres, forma)
    rs = _riesgos(nombres, cubos, forma)
    anadidos: list[Implicante] = []
    for r in rs:
        c = r.consenso
        if any(x.contiene(c) for x in cubos + anadidos):
            continue
        anadidos = [x for x in anadidos if not c.contiene(x)] + [c]
    inf = InformeRiesgos(nombres, forma, cubos, rs, anadidos)
    # Sello: los añadidos no cambian la función y la cubierta nueva no tiene riesgos.
    zona = _conjunto(cubos)
    ok = all(set(c.minterminos()) <= zona for c in anadidos)
    ok = ok and not _riesgos(nombres, cubos + anadidos, forma)
    ok = ok and all(any(c.cubre(r.celdas[0]) and c.cubre(r.celdas[1]) for c in cubos + anadidos)
                    for r in rs)
    inf.verificado = ok
    return inf
