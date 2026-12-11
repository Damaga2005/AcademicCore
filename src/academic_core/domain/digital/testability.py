# SPDX-License-Identifier: MIT
"""Testabilidad combinacional (DL-4 y §7.6): soporte, fallos *stuck-at* y ATPG por miter.

- :func:`soporte`: variables de las que la función depende de verdad (los cofactores
  difieren); el resto son **entradas que nunca influyen**.
- :func:`fallos_stuck_at`: un fallo por red (entrada o salida de puerta) y valor
  (0 o 1). Las entradas con varios destinos se modelan en el tronco (un solo fallo).
- :func:`atpg`: para cada fallo aún no cubierto, el vector de prueba es el contraejemplo
  mínimo del *miter* circuito bueno ⊕ circuito con fallo (tabla, BDD o SAT, como
  :func:`equiv.equivalencia`). Si el miter es 0 el fallo es **redundante** (ninguna
  entrada lo detecta). Cada vector nuevo se simula contra los fallos pendientes
  (simulación de fallos) para no generar vectores de más. Si un método no concluye,
  el fallo queda «no concluyente», nunca «detectado».
- Cobertura = detectados / (total − no concluyentes), y se dan las tres cifras.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Const,
    Not,
    Var,
    _natural,
    evaluate,
    variables,
)
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.testability.diseno_tiene_bucle_combinacional": "el diseño tiene un bucle combinacional",
    "dd.testability.mas_fallos_circuito_demasiado": "más de {max_fallos} fallos: circuito demasiado grande para el ATPG",
    "dd.testability.fallos_stuck_at_2": "Fallos stuck-at: {n} (2 por red). Detectados: {n2}; redundantes: {n3}; no "
                                        "concluyentes: {n4}. Cobertura: {cobertura_texto}",
    "dd.testability.vectores_prueba": "Vectores de prueba ({n}):",
    "dd.testability.redundantes_ninguna_entrada_detecta": "Redundantes (ninguna entrada los detecta: lógica que "
                                                          "sobra): ",
    "dd.testability.circuito_tiene_errores_diseno": "el circuito tiene errores de diseño: ",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.testability.a.no_concluyentes": "No concluyentes: ",
    "dd.testability.a.metodos_usados": "Métodos usados: ",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.testability.b.detecta": "  {k}: {bits}   detecta {v}",
}
registrar(TEXTOS)

MAX_FALLOS = 400


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_DESIGN: {msg}"), msg)


def soporte(e: BoolExpr, nombres=None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(variables que influyen, variables que nunca influyen), con BDD."""
    from academic_core.domain.digital.boolean.bdd import BDD
    nombres = tuple(nombres) if nombres is not None else tuple(
        sorted(variables(e), key=lambda s: (_natural(s), s)))
    b = BDD(nombres)
    f = b.desde_expr(e)
    usadas = set()
    vistos, pila = set(), [f]
    while pila:
        k = pila.pop()
        if k in vistos or k in (0, 1):
            continue
        vistos.add(k)
        nv, lo, hi = b.nodos[k]
        usadas.add(b.orden[nv])
        pila += [lo, hi]
    return (tuple(v for v in nombres if v in usadas), tuple(v for v in nombres if v not in usadas))


@dataclass(frozen=True)
class Fallo:
    red: str
    valor: int

    @property
    def nombre(self) -> str:
        return f"{self.red} s-a-{self.valor}"


def _traducir(elements: Mapping[str, Mapping], wires: Iterable, fallo: Fallo | None
              ) -> tuple[dict[str, BoolExpr], tuple[tuple[str, str], ...], tuple[str, ...]]:
    """Expresión de cada puerta con un fallo opcional (red forzada a una constante)."""
    from academic_core.domain.digital.circuit_expr import (
        _GATE,
        CONSTS,
        OUTPUT,
        nombres_de_variables,
    )
    wires = list(wires)
    names = nombres_de_variables(e for e, d in elements.items() if d.get("type") == "INPUT")
    var_of = dict(names)
    src = {(d, p): s for s, d, p in wires}
    fanout: dict[str, int] = {}
    for s, _, _ in wires:
        fanout[s] = fanout.get(s, 0) + 1
    consts = {e: CONSTS[d["type"]] for e, d in elements.items() if d.get("type") in CONSTS}
    gates = {g: e for g, e in elements.items() if e.get("type") != "INPUT" and g not in consts}
    exprs: dict[str, BoolExpr] = {}

    def valor_de(s: str) -> BoolExpr:
        if fallo is not None and s == fallo.red:
            return Const(fallo.valor)
        if s in consts:
            return Const(consts[s])
        return exprs[s] if s in gates else Var(var_of[s])

    pendientes = dict(gates)
    while pendientes:
        avance = False
        for g, e in list(pendientes.items()):
            ins = [src[(g, p)] for p in range(1 if e["type"] == OUTPUT else int(e["n"]))]
            if any(s in gates and s not in exprs for s in ins):
                continue
            args = [valor_de(s) for s in ins]
            if e["type"] == OUTPUT:
                ex = args[0]
            else:
                ex = Not(args[0]) if e["type"] == "NOT" else _GATE[e["type"]](*args)
            exprs[g] = ex
            del pendientes[g]
            avance = True
        if not avance:
            raise _bad(_m("dd.testability.diseno_tiene_bucle_combinacional"))
    explicitas = [g for g, e in gates.items() if e["type"] == OUTPUT]
    salidas = tuple(sorted(explicitas or (g for g in gates if fanout.get(g, 0) == 0),
                           key=lambda s: (_natural(s), s)))
    out = {}
    for s in salidas:
        out[s] = Const(fallo.valor) if fallo is not None and s == fallo.red else exprs[s]
    return out, names, salidas


def fallos_stuck_at(elements: Mapping[str, Mapping]) -> list[Fallo]:
    """Un fallo por red y valor. Las salidas explícitas (OUTPUT) no son redes propias
    (muestran la red de su fuente) y las constantes ya están fijas: no se cuentan."""
    redes = sorted((e for e, d in elements.items()
                    if d["type"] not in ("OUTPUT", "CONST0", "CONST1")),
                   key=lambda s: (elements[s]["type"] != "INPUT", _natural(s), s))
    out = [Fallo(r, v) for r in redes for v in (0, 1)]
    if len(out) > MAX_FALLOS:
        raise _bad(_m("dd.testability.mas_fallos_circuito_demasiado", max_fallos=_v(MAX_FALLOS)))
    return out


@dataclass(frozen=True)
class InformeATPG:
    fallos: tuple[Fallo, ...]
    detectados: tuple[tuple[Fallo, int], ...]     # (fallo, índice del vector que lo detecta)
    redundantes: tuple[Fallo, ...]
    no_concluyentes: tuple[Fallo, ...]
    vectores: tuple[dict[str, int], ...]          # por id de entrada
    entradas: tuple[str, ...]
    metodos: tuple[str, ...]

    @property
    def cobertura(self) -> Fraction:
        """Fracción exacta detectados / (total − no concluyentes)."""
        base = len(self.fallos) - len(self.no_concluyentes)
        return Fraction(len(self.detectados), base) if base else Fraction(1)

    @property
    def cobertura_texto(self) -> str:
        c = self.cobertura * 1000
        decimas = (c.numerator * 2 + c.denominator) // (2 * c.denominator)   # redondeo
        return f"{decimas // 10}.{decimas % 10} %"

    def explicacion(self) -> str:
        resumen = (_m("dd.testability.fallos_stuck_at_2", n=_v(len(self.fallos)), n2=_v(len(self.detectados)),
                      n3=_v(len(self.redundantes)), n4=_v(len(self.no_concluyentes)),
                      cobertura_texto=_v(self.cobertura_texto)))
        out = [resumen,
               _m("dd.testability.vectores_prueba", n=_v(len(self.vectores)))]
        for k, v in enumerate(self.vectores):
            dets = [f.nombre for f, i in self.detectados if i == k]
            bits = " ".join(f"{e}={v[e]}" for e in self.entradas)
            out.append(_m("dd.testability.b.detecta", k=_v(k), bits=_v(bits), v=_v(', '.join(dets))))
        if self.redundantes:
            out.append(_junto(_m("dd.testability.redundantes_ninguna_entrada_detecta"),
                              ", ".join(f.nombre for f in self.redundantes)))
        if self.no_concluyentes:
            out.append(_junto(_m("dd.testability.a.no_concluyentes"),
                              ", ".join(f.nombre for f in self.no_concluyentes)))
        out.append(_junto(_m("dd.testability.a.metodos_usados"), ", ".join(sorted(set(self.metodos)))))
        return _lineas(out)


def atpg(elements: Mapping[str, Mapping], wires: Iterable, metodo: str = "auto") -> InformeATPG:
    """Vectores de prueba para todos los fallos stuck-at detectables (ATPG por miter)."""
    from academic_core.domain.digital.boolean.equiv import equivalencia
    from academic_core.domain.digital.drc import check_design
    wires = list(wires)
    errores = [h for h in check_design(elements, wires) if h.gravedad == "error"]
    if errores:
        raise _bad(_junto(_m("dd.testability.circuito_tiene_errores_diseno"),
                          _Compuesto((f"{h.elemento}: {h.mensaje}" for h in errores[:3]), "; ")))
    bueno, names, salidas = _traducir(elements, wires, None)
    orden = tuple(v for _, v in names)
    id_de = {v: i for i, v in names}
    fallos = fallos_stuck_at(elements)
    malos = {f: _traducir(elements, wires, f)[0] for f in fallos}
    pendientes = list(fallos)
    detectados: list[tuple[Fallo, int]] = []
    redundantes, nc, vectores, metodos = [], [], [], []
    while pendientes:
        f = pendientes.pop(0)
        r = equivalencia(bueno, malos[f], metodo, nombres=orden)
        metodos.append(r.metodo)
        if r.equivalentes is None:
            nc.append(f)
            continue
        if r.equivalentes:
            redundantes.append(f)
            continue
        env = r.contraejemplo
        k = len(vectores)
        vectores.append({id_de[v]: env[v] for v in orden})
        detectados.append((f, k))
        ob = {s: evaluate(e, env) for s, e in bueno.items()}
        resto = []
        for g in pendientes:     # simulación de fallos con el vector nuevo
            if any(evaluate(malos[g][s], env) != ob[s] for s in salidas):
                detectados.append((g, k))
            else:
                resto.append(g)
        pendientes = resto
    orden_f = {f: i for i, f in enumerate(fallos)}
    detectados.sort(key=lambda x: orden_f[x[0]])
    return InformeATPG(tuple(fallos), tuple(detectados), tuple(redundantes), tuple(nc),
                       tuple(vectores), tuple(id_de[v] for v in orden), tuple(metodos))


__all__ = ["Fallo", "InformeATPG", "atpg", "fallos_stuck_at", "soporte"]
