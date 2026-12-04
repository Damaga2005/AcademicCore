# SPDX-License-Identifier: MIT
"""Síntesis a puertas (DL-2, §5.6): dos niveles, solo NAND, solo NOR, fan-in.

Parte del **mínimo certificado** de Quine-McCluskey (``qm``) y construye una red
de puertas:

- ``and_or``: SOP mínima → NOT de las variables negadas, AND por término, OR final.
- ``or_and``: POS mínima → NOT, OR por suma, AND final.
- ``nand``: SOP mínima → NAND-NAND, con la transformación mostrada paso a paso
  (doble negación + De Morgan); un inversor es ``NAND(x, x)``.
- ``nor``: POS mínima → NOR-NOR (dual); un inversor es ``NOR(x, x)``.

``fan_in`` limita las entradas por puerta: una puerta más ancha se descompone en
un árbol (AND/OR directamente; NAND/NOR con AND/OR intermedios hechos con la
misma puerta y un inversor).

Cada paso algebraico y la red final se **verifican por tabla** frente a la
función (en las filas especificadas: los indiferentes quedan libres). La red se
puede volcar al editor (``Red.a_elementos`` → ``digital_lab.diseno_de_red``) y simular
con el motor F8-Q.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.canonical import StepVerificationError
from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    and_,
    or_,
    to_text,
)
from academic_core.domain.digital.boolean.qm import Solucion, quine_mccluskey
from academic_core.domain.digital.boolean.truth import truth_table
from academic_core.errors import ValidationError

OBJETIVOS_SINTESIS = {
    "and_or": "dos niveles AND-OR (SOP mínima)",
    "or_and": "dos niveles OR-AND (POS mínima)",
    "nand": "solo NAND (desde la SOP mínima)",
    "nor": "solo NOR (desde la POS mínima)",
    "aoi": "AND-OR-INVERT (AOI: la SOP mínima de F' y un NOR final)",
    "oai": "OR-AND-INVERT (OAI: la POS mínima de F' y un NAND final)",
}
MAX_PUERTAS_EDITOR = 60   # el editor admite 64 elementos (entradas incluidas)


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_SYNTHESIS: {msg}")


@dataclass(frozen=True)
class Puerta:
    id: str
    tipo: str                     # NOT, AND, OR, NAND, NOR
    entradas: tuple[str, ...]     # ids de entrada (variables) o de puerta


@dataclass(frozen=True)
class Informe:
    por_tipo: tuple[tuple[str, int], ...]
    puertas: int
    entradas: int
    niveles: int
    fanout_max: int
    literales: int

    def texto(self) -> str:
        tipos = ", ".join(f"{n} {t}" for t, n in self.por_tipo) or "ninguna"
        return (f"{self.puertas} puertas ({tipos}); {self.entradas} entradas de puerta; "
                f"{self.niveles} niveles; fan-out máximo {self.fanout_max}; "
                f"{self.literales} literales en la expresión")


@dataclass(frozen=True)
class Red:
    nombres: tuple[str, ...]
    puertas: tuple[Puerta, ...]
    salidas: tuple[tuple[str, str], ...]          # (nombre de salida, id de red)
    constantes: tuple[tuple[str, int], ...] = ()  # salidas constantes (sin puertas)

    def exprs(self) -> dict[str, BoolExpr]:
        val: dict[str, BoolExpr] = {v: Var(v) for v in self.nombres}
        for p in self.puertas:
            ins = [val[i] for i in p.entradas]
            if p.tipo == "NOT":
                val[p.id] = Not(ins[0])
            else:
                val[p.id] = {"AND": And, "OR": Or, "NAND": Nand, "NOR": Nor}[p.tipo](*ins)
        out = {s: val[i] for s, i in self.salidas}
        out.update({s: Const(c) for s, c in self.constantes})
        return out

    def informe(self, literales: int = 0) -> Informe:
        tipos: dict[str, int] = {}
        nivel: dict[str, int] = {v: 0 for v in self.nombres}
        fan: dict[str, int] = {}
        for p in self.puertas:
            tipos[p.tipo] = tipos.get(p.tipo, 0) + 1
            nivel[p.id] = 1 + max(nivel[i] for i in p.entradas)
            for i in p.entradas:
                fan[i] = fan.get(i, 0) + 1
        prof = max((nivel[i] for _, i in self.salidas), default=0)
        return Informe(tuple(sorted(tipos.items())), len(self.puertas),
                       sum(len(p.entradas) for p in self.puertas), prof,
                       max(fan.values(), default=0), literales)

    def a_elementos(self) -> tuple[dict[str, dict], list[tuple[str, str, int]]]:
        """La red como elementos y cables de ``digital-design/1`` (sin estímulos: los pone la
        capa de aplicación). Falla si no tiene puertas o no cabe en el editor."""
        if not self.puertas:
            raise _bad("la función no necesita puertas (constante o una variable sola)")
        if len(self.puertas) + len(self.nombres) > 64:
            raise _bad("la red no cabe en el editor (máximo 64 elementos)")
        elements: dict[str, dict] = {}
        wires: list[tuple[str, str, int]] = []
        for k, v in enumerate(self.nombres):
            elements[v] = {"type": "INPUT", "x": 0, "y": 60 * k}
        nivel: dict[str, int] = {v: 0 for v in self.nombres}
        fila: dict[int, int] = {}
        for p in self.puertas:
            nivel[p.id] = 1 + max(nivel[i] for i in p.entradas)
            y = fila.get(nivel[p.id], 0)
            fila[nivel[p.id]] = y + 1
            elements[p.id] = {"type": p.tipo, "x": 140 * nivel[p.id], "y": 60 * y,
                              "n": len(p.entradas)}
            for pin, src in enumerate(p.entradas):
                wires.append((src, p.id, pin))
        return elements, wires


class _Constructor:
    """Crea puertas sin duplicar (la misma puerta con las mismas entradas se reutiliza)."""

    def __init__(self, nombres: Sequence[str], fan_in: int | None):
        self.nombres = tuple(nombres)
        self.fan_in = fan_in
        self.puertas: list[Puerta] = []
        self._hash: dict[tuple[str, tuple[str, ...]], str] = {}
        self._k: dict[str, int] = {}
        self._por_id: dict[str, Puerta] = {}

    def usadas(self, salidas: Iterable[str]) -> tuple[Puerta, ...]:
        """Las puertas alcanzables desde las salidas, renumeradas por tipo y en orden."""
        vivos = set()
        pila = [x for x in salidas if x in self._por_id]
        while pila:
            g = pila.pop()
            if g in vivos:
                continue
            vivos.add(g)
            pila.extend(i for i in self._por_id[g].entradas if i in self._por_id)
        quedan = [p for p in self.puertas if p.id in vivos]
        nuevo, cuenta = {}, {}
        for p in quedan:
            cuenta[p.tipo] = cuenta.get(p.tipo, 0) + 1
            nuevo[p.id] = f"{p.tipo.lower()}{cuenta[p.tipo]}"
        self.renombre = nuevo
        return tuple(Puerta(nuevo[p.id], p.tipo, tuple(nuevo.get(i, i) for i in p.entradas))
                     for p in quedan)

    def puerta(self, tipo: str, entradas: Sequence[str]) -> str:
        ents = tuple(entradas)
        if tipo in ("AND", "OR", "NAND", "NOR") and len(ents) > 1:
            ents = tuple(sorted(ents)) if len(set(ents)) > 1 else ents
        clave = (tipo, ents)
        if clave in self._hash:
            return self._hash[clave]
        k = self._k.get(tipo, 0) + 1
        self._k[tipo] = k
        gid = f"{tipo.lower()}{k}"
        self.puertas.append(Puerta(gid, tipo, ents))
        self._por_id[gid] = self.puertas[-1]
        self._hash[clave] = gid
        return gid

    def inversor(self, x: str, familia: str) -> str:
        previa = self._por_id.get(x)
        if previa is not None and (previa.tipo == "NOT" or (
                previa.tipo == familia and len(set(previa.entradas)) == 1)):
            return previa.entradas[0]          # (x')' = x: no se apilan dos inversores
        if familia in ("NAND", "NOR"):
            return self.puerta(familia, (x, x))
        return self.puerta("NOT", (x,))

    def ancha(self, tipo: str, entradas: Sequence[str]) -> str:
        """Puerta de ``tipo`` con fan-in limitado (árbol)."""
        ents = list(entradas)
        k = self.fan_in
        if k is None or len(ents) <= k:
            return self.puerta(tipo, ents)
        if tipo in ("AND", "OR"):
            while len(ents) > k:
                ents = [self.puerta(tipo, ents[i:i + k]) if len(ents[i:i + k]) > 1 else ents[i]
                        for i in range(0, len(ents), k)]
            return self.puerta(tipo, ents)
        # NAND(x1..xm) = NAND(AND(trozo1), AND(trozo2), …) con AND = inversor(NAND)
        base = "AND" if tipo == "NAND" else "OR"
        trozos = []
        for i in range(0, len(ents), k):
            t = ents[i:i + k]
            trozos.append(t[0] if len(t) == 1 else self.inversor(self.puerta(tipo, t), tipo))
        if len(trozos) > k:
            sub = self._arbol_base(base, trozos, tipo)
            return self.inversor(sub, tipo)
        return self.puerta(tipo, trozos)

    def _arbol_base(self, base: str, ents: list[str], familia: str) -> str:
        k = self.fan_in
        while len(ents) > 1:
            nuevos = []
            for i in range(0, len(ents), k):
                t = ents[i:i + k]
                nuevos.append(t[0] if len(t) == 1 else self.inversor(self.puerta(familia, t), familia))
            ents = nuevos
        return ents[0]


@dataclass(frozen=True)
class PasoSintesis:
    descripcion: str
    expr: BoolExpr


@dataclass
class Sintesis:
    objetivo: str
    nombres: tuple[str, ...]
    solucion: Solucion
    red: Red
    pasos: list[PasoSintesis] = field(default_factory=list)
    informe: Informe | None = None
    avisos: list[str] = field(default_factory=list)

    def explicacion(self) -> str:
        out = [f"Síntesis {OBJETIVOS_SINTESIS[self.objetivo]}:"]
        for i, p in enumerate(self.pasos, 1):
            out.append(f"{i}. {p.descripcion}: F = {to_text(p.expr)}   ✔")
        out.append("Red: " + ("; ".join(f"{p.id} = {p.tipo}({', '.join(p.entradas)})"
                                          for p in self.red.puertas) or "sin puertas"))
        if self.informe:
            out.append("Informe: " + self.informe.texto())
        out += self.avisos
        return "\n".join(out)


def _iguales_en_cuidado(a: BoolExpr, b: BoolExpr, nombres: Sequence[str], cuidado: set[int]) -> bool:
    ta = truth_table(a, nombres)
    tb = truth_table(b, nombres)
    return all(ta.value(r) == tb.value(r) for r in cuidado)


def sintetizar(nombres: Sequence[str], unos: Iterable[int], indiferentes: Iterable[int] = (), *,
               objetivo: str = "and_or", fan_in: int | None = None,
               criterio: str = "literales", not_gratis: bool = True) -> Sintesis:
    """Red de puertas para la función, desde su mínimo certificado."""
    if objetivo not in OBJETIVOS_SINTESIS:
        raise _bad(f"objetivo desconocido {objetivo!r}: {', '.join(OBJETIVOS_SINTESIS)}")
    if fan_in is not None and (not isinstance(fan_in, int) or isinstance(fan_in, bool) or fan_in < 2):
        raise _bad("el fan-in máximo debe ser un entero ≥ 2")
    nombres = tuple(nombres)
    unos, indif = tuple(sorted(set(unos))), tuple(sorted(set(indiferentes)))
    n = len(nombres)
    inverso = objetivo in ("aoi", "oai")
    forma = "sop" if objetivo in ("and_or", "nand", "aoi") else "pos"
    base = unos
    if inverso:   # AOI/OAI realizan F = (G)' con G la forma mínima de F'
        base = tuple(i for i in range(1 << n) if i not in set(unos) | set(indif))
    r = quine_mccluskey(n, base, indif, nombres=nombres, forma=forma, criterio=criterio,
                        not_gratis=not_gratis)
    sol = r.minima
    cuidado = set(range(1 << n)) - set(indif)
    F = Not(sol.expr) if inverso else sol.expr
    nombre_forma = "SOP" if forma == "sop" else "POS"
    if inverso:
        pasos = [PasoSintesis(f"F = (G)', con G = {nombre_forma} mínima de F' (Quine-McCluskey "
                              "sobre los ceros)", F)]
    else:
        pasos = [PasoSintesis(f"{nombre_forma} mínima (Quine-McCluskey)", F)]
    c = _Constructor(nombres, fan_in)
    terms = [p.literales_de(nombres, forma) for p in sol.implicantes]

    def lit_expr(v, neg):
        return Not(Var(v)) if neg else Var(v)

    salida: str | None = None
    constante: int | None = None
    familia = {"nand": "NAND", "nor": "NOR"}.get(objetivo, "NOT")

    def lit_red(v: str, neg: bool) -> str:
        return c.inversor(v, familia) if neg else v

    if isinstance(sol.expr, Const):
        constante = (1 - sol.expr.value) if inverso else sol.expr.value
    elif any(not t for t in terms):          # término sin literales: función constante
        constante = 1 if forma == "sop" else 0
        constante = 1 - constante if inverso else constante
    elif inverso:
        prim, fin = ("AND", "NOR") if forma == "sop" else ("OR", "NAND")
        if len(terms) > 1:
            nets = [c.ancha(prim, [lit_red(v, ng) for v, ng in t]) if len(t) > 1
                    else lit_red(*t[0]) for t in terms]
            salida = c.ancha(fin, nets)
        else:
            t = terms[0]
            if len(t) > 1:
                salida = c.ancha("NAND" if prim == "AND" else "NOR",
                                 [lit_red(v, ng) for v, ng in t])
            else:
                v, ng = t[0]
                salida = v if ng else c.inversor(v, "NOT")
    elif objetivo in ("and_or", "or_and"):
        prim, seg = ("AND", "OR") if forma == "sop" else ("OR", "AND")
        nets = [c.ancha(prim, [lit_red(v, ng) for v, ng in t]) if len(t) > 1 else lit_red(*t[0])
                for t in terms]
        salida = c.ancha(seg, nets) if len(nets) > 1 else nets[0]
    else:
        fam = "NAND" if objetivo == "nand" else "NOR"
        inner = [and_(*(lit_expr(v, ng) for v, ng in t)) if forma == "sop"
                 else or_(*(lit_expr(v, ng) for v, ng in t)) for t in terms]
        outer = or_ if forma == "sop" else and_
        neg_inner = [Not(x) for x in inner]
        pasos.append(PasoSintesis("doble negación", Not(Not(outer(*inner)))))
        dm = Not(and_(*neg_inner)) if forma == "sop" else Not(or_(*neg_inner))
        pasos.append(PasoSintesis("De Morgan sobre la negación interior", dm))
        G = Nand if fam == "NAND" else Nor

        def como_puerta(t):
            if len(t) > 1:
                return G(*(lit_expr(v, ng) for v, ng in t))
            v, ng = t[0]
            return Var(v) if ng else G(Var(v), Var(v))   # (x')' = x ; (x)' = G(x,x)

        if len(terms) > 1:
            final = G(*(como_puerta(t) for t in terms))
        else:
            t = terms[0]
            final = G(como_puerta(t), como_puerta(t)) if len(t) > 1 else (
                G(Var(t[0][0]), Var(t[0][0])) if t[0][1] else Var(t[0][0]))
        pasos.append(PasoSintesis(f"cada término negado es una {fam}; un literal x se niega "
                                  f"con {fam}(x, x)", final))

        def inv_lits(e: BoolExpr) -> BoolExpr:
            if isinstance(e, Not) and isinstance(e.arg, Var):
                return G(e.arg, e.arg)
            if isinstance(e, (Var, Const)):
                return e
            return type(e)(*(inv_lits(a) for a in e.args))

        final2 = inv_lits(final)
        if final2 != final:
            pasos.append(PasoSintesis(f"las variables negadas con {fam}(x, x)", final2))

        def red_term(t):
            if len(t) > 1:
                return c.ancha(fam, [lit_red(v, ng) for v, ng in t])
            v, ng = t[0]
            return v if ng else c.inversor(v, fam)

        if len(terms) > 1:
            salida = c.ancha(fam, [red_term(t) for t in terms])
        else:
            t = terms[0]
            if len(t) > 1:
                salida = c.inversor(c.ancha(fam, [lit_red(v, ng) for v, ng in t]), fam)
            else:
                v, ng = t[0]
                salida = c.inversor(v, fam) if ng else v

    puertas = c.usadas([salida] if salida is not None else [])
    if salida is not None:
        salida = c.renombre.get(salida, salida)
    red = Red(nombres, puertas, (("F", salida),) if salida is not None else (),
              (("F", constante),) if constante is not None else ())
    for p in pasos:   # cada paso, verificado
        if not _iguales_en_cuidado(p.expr, F, nombres, cuidado):
            raise StepVerificationError(f"INTERNAL: el paso «{p.descripcion}» no equivale")
    if not _iguales_en_cuidado(red.exprs()["F"], F, nombres, cuidado):
        raise StepVerificationError("INTERNAL: la red no implementa la función")
    tt_f = truth_table(F, nombres)
    if any(tt_f.value(m) != 1 for m in unos) or any(tt_f.value(m) != 0 for m in cuidado - set(unos)):
        raise StepVerificationError("INTERNAL: la expresión mínima no es la función")
    s = Sintesis(objetivo, nombres, sol, red, pasos, red.informe(sol.coste.literales))
    if constante is not None:
        s.avisos.append(f"La función es constante ({constante}): no hace falta ninguna puerta.")
    elif not red.puertas:
        s.avisos.append(f"F = {salida}: basta un cable, sin puertas.")
    if fan_in is not None:
        s.avisos.append(f"Fan-in máximo {fan_in}: las puertas más anchas se descomponen en árbol.")
    return s


def sintetizar_multisalida(nombres: Sequence[str],
                           funciones: Sequence[tuple[str, Iterable[int], Iterable[int]]],
                           *, not_gratis: bool = True):
    """Red AND-OR multisalida con términos compartidos (``qm.qm_multisalida``)."""
    from academic_core.domain.digital.boolean.qm import qm_multisalida
    nombres = tuple(nombres)
    res = qm_multisalida(len(nombres), funciones, nombres=nombres, not_gratis=not_gratis)
    c = _Constructor(nombres, None)
    salidas, constantes = [], []
    for s, ts in res.usados:
        if not ts:
            constantes.append((s, 0))
            continue
        if any(p.literales == 0 for p in ts):
            constantes.append((s, 1))
            continue
        nets = []
        for p in ts:
            lits = [c.inversor(v, "NOT") if ng else v for v, ng in p.literales_de(nombres)]
            nets.append(c.puerta("AND", lits) if len(lits) > 1 else lits[0])
        salidas.append((s, c.puerta("OR", nets) if len(nets) > 1 else nets[0]))
    puertas = c.usadas([g for _, g in salidas])
    salidas = [(s, c.renombre.get(g, g)) for s, g in salidas]
    red = Red(nombres, puertas, tuple(salidas), tuple(constantes))
    ex = red.exprs()
    for (s, unos, indif), (_, e) in zip(funciones, res.exprs):
        cuidado = set(range(1 << len(nombres))) - set(indif)
        if not _iguales_en_cuidado(ex[s], e, nombres, cuidado):
            raise StepVerificationError(f"INTERNAL: la red no implementa {s}")
    return res, red
