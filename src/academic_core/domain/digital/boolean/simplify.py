# SPDX-License-Identifier: MIT
"""Reducción algebraica guiada por fases (DL-1, §4.4).

Objetivos: ``"sop"`` (suma de productos) y ``"pos"`` (producto de sumas, el dual).
Fases, cada una con pasos verificados (``rewrite.paso``):

1. **Normalización**: definiciones de →, ↔, ⊙, NAND, NOR y ⊕; De Morgan, doble
   negación y negación de constantes hasta que los NOT quedan sobre variables.
2. **Aplanado**: lo hace el propio árbol (asociativa/conmutativa implícitas; no
   generan pasos).
3. **Expansión** con la distributiva hasta la forma objetivo.
4. **Reducción** hasta punto fijo, por prioridad: identidad, nulo, idempotencia y
   complemento; absorción; adyacencia (duplicando antes un término por
   idempotencia si hace falta para usarlo dos veces, como en §4.7); absorción
   generalizada; consenso (quitar el término redundante); y «añadir el consenso
   y absorber» cuando eso **reduce** literales (salir de un mínimo local, §4.4.5).
5. **Mínimo** (DL-2): se compara con el mínimo **certificado** por
   Quine-McCluskey + Petrick (``qm``, mínimo de literales y luego de términos).
   Si coincide en literales y términos, ``minima=True``; si no, ``minima=False`` y
   el aviso da el mínimo. Con más de ``qm.MAX_VARIABLES_QM`` variables, o si el
   certificado no se obtiene, ``minima=None`` («reducida, no certificada»).
6. **Verificación** final original ≡ resultado por tabla; si fallara, error interno.

Límites: ``max_pasos`` (500 por defecto) y ``max_terminos`` de la forma expandida;
al alcanzarlos se devuelve lo obtenido marcado como **parcial**.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.canonical import StepVerificationError
from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Not,
    Or,
    Var,
    and_,
    or_,
    to_text,
    variables,
)
from academic_core.domain.digital.boolean.laws import (
    POR_ID,
    Coincidencia,
    coincidencia_en,
    coincidencias,
    reemplazar,
)
from academic_core.domain.digital.boolean.rewrite import (
    PasoAlgebra,
    comparar,
    coste,
    paso,
    paso_de,
    resultado_contrato,
)
from academic_core.domain.digital.boolean.truth import MAX_VARIABLES
from academic_core.domain.digital.control import comprobar
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import lista as _lista
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.simplify.reducida_no_certificada_como": "Reducida, no certificada como mínima (sin certificado de "
                                                     "Quine-McCluskey para esta expresión)",
    "dd.bool.simplify.alcanzo_tope_pasos": "se alcanzó el tope de {max_pasos} pasos",
    "dd.bool.simplify.forma_expandida_supera_terminos": "la forma expandida supera {max_terminos} términos",
    "dd.bool.simplify.forma_expandida_supera_terminos_2": "la forma expandida supera {max_terminos} términos",
    "dd.bool.simplify.forma_n_aria_reparte": "forma n-aria: se reparte sobre todos los términos",
    "dd.bool.simplify.duplica_usarlo_dos_veces": "se duplica {v} para usarlo dos veces",
    "dd.bool.simplify.no_reencontro_adyacencia": "no se reencontró la adyacencia",
    "dd.bool.simplify.anade_consenso_absorber_termino": "se añade el consenso {v} para absorber {n} término(s)",
    "dd.bool.simplify.anade_consenso_combinarlo_despues": "se añade el consenso {v} para combinarlo después por "
                                                          "adyacencia",
    "dd.bool.simplify.no_reduccion_algebraica_usa": "{v} no es una reducción algebraica: usa la síntesis a puertas "
                                                    "(Karnaugh y síntesis)",
    "dd.bool.simplify.objetivo_desconocido_sop_pos": "objetivo desconocido {objetivo} (sop o pos)",
    "dd.bool.simplify.mas_variables_no_puede": "más de {max_variables} variables: no se puede verificar cada paso por "
                                               "tabla (BDD/SAT llegan en DL-4)",
    "dd.bool.simplify.resultado_parcial": "Resultado parcial: {lim}",
    "dd.bool.simplify.resultado_no_equivale_original": "el resultado no equivale al original ({cx})",
    "dd.bool.simplify.forma_objetivo_tiene_mas": "La forma objetivo tiene más literales que la expresión de partida "
                                                 "(la expansión a suma de productos o producto de sumas puede crecer)",
    "dd.bool.simplify.minima_coincide_minimo_certificado": "Mínima: coincide con el mínimo certificado por "
                                                           "Quine-McCluskey + Petrick ({lits} literales, {terms} "
                                                           "términos).",
    "dd.bool.simplify.reducida_no_minima_minimo": "Reducida, no mínima: el mínimo certificado por Quine-McCluskey "
                                                  "tiene {literales} literales y {terminos} términos: F = {v} (el "
                                                  "álgebra se quedó en {lits} literales, {terms} términos).",
    "dd.bool.simplify.resultado_no_respeta_filas": "el resultado no respeta las filas especificadas",
    "dd.bool.simplify.indiferentes_tomados_como_1": "Indiferentes tomados como 1: {v}; como 0: {v2} (elegidos donde "
                                                    "reducen, según el mínimo de Quine-McCluskey). El resultado es "
                                                    "válido solo para las combinaciones especificadas.",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.simplify.a.minimo_puertas": "mínimo de puertas",
    "dd.bool.simplify.a.limite_fan_in": "límite de fan-in",
    "dd.bool.simplify.w.ninguno": "ninguno",
}
registrar(TEXTOS)

OBJETIVOS = ("sop", "pos")
#: Objetivos de §4.4 que DL-1 no implementa (se rechazan con explicación).
#: Objetivos que no son reescritura algebraica: van por la síntesis (``synth``, DL-2).
OBJETIVOS_DL2 = {"nand": "solo NAND", "nor": "solo NOR", "min_puertas": _m("dd.bool.simplify.a.minimo_puertas"),
                 "fan_in": _m("dd.bool.simplify.a.limite_fan_in")}
AVISO_MINIMO = (_m("dd.bool.simplify.reducida_no_certificada_como"))

_NORMALIZA = ("implicacion", "equivalencia", "xnor_def", "nand_def", "nor_def", "xor_def")
_NEGACION = ("involucion", "negacion_0", "negacion_1", "demorgan_and", "demorgan_or")


@dataclass
class Simplificacion:
    original: BoolExpr
    final: BoolExpr
    objetivo: str
    pasos: list[PasoAlgebra] = field(default_factory=list)
    parcial: bool = False
    avisos: list[str] = field(default_factory=list)
    minima: bool | None = None   # None: sin certificado; True/False frente a QM
    minimo: object | None = None  # qm.Solucion de referencia cuando hay certificado

    indiferentes_a_1: tuple[int, ...] = ()   # §4.8: los que se tomaron como 1
    indiferentes_a_0: tuple[int, ...] = ()

    def resultado_contrato(self):
        return resultado_contrato(self.original, self.final, self.pasos, self.avisos)

    @property
    def digest(self) -> str:
        """Huella reproducible de la traza (``dl-steps/1``)."""
        from academic_core.domain.digital.boolean.canonical import digest_pasos
        return digest_pasos(self.pasos)


class _Limite(Exception):
    pass


class _Motor:
    def __init__(self, e: BoolExpr, objetivo: str, max_pasos: int, max_terminos: int):
        self.cur = e
        self.pasos: list[PasoAlgebra] = []
        self.ya_anadidos: set[frozenset] = set()   # consensos añadidos (nunca dos veces)
        self.max_pasos = max_pasos
        self.max_terminos = max_terminos
        sop = objetivo == "sop"
        self.S, self.T = (Or, And) if sop else (And, Or)
        self.s_, self.t_ = (or_, and_) if sop else (and_, or_)
        d = (lambda i: i) if sop else (lambda i: POR_ID[i].dual)
        self.p1 = [d(i) for i in ("idempotencia_and", "complemento_and", "nulo_and",
                                  "identidad_or", "identidad_and", "idempotencia_or",
                                  "complemento_or", "nulo_or")]
        self.l_abs, self.l_ady = d("absorcion_or"), d("adyacencia_or")
        self.l_gen, self.l_cons = d("absorcion_gen_or"), d("consenso_or")
        self.l_idem_s, self.l_dist = d("idempotencia_or"), d("distributiva_and")

    # -- utilidades ------------------------------------------------------------------------
    def add(self, p: PasoAlgebra) -> None:
        if len(self.pasos) >= self.max_pasos:
            raise _Limite(_m("dd.bool.simplify.alcanzo_tope_pasos", max_pasos=_v(self.max_pasos)))
        self.pasos.append(p)
        comprobar("álgebra", len(self.pasos))
        self.cur = p.despues

    def primera(self, ids, ruta=None) -> Coincidencia | None:
        for i in ids:
            cs = coincidencias(self.cur, POR_ID[i], ruta_fija=ruta, limite=1)
            if cs:
                return cs[0]
        return None

    def aplica(self, c: Coincidencia) -> None:
        self.add(paso_de(c, self.cur))

    def terminos(self) -> list[BoolExpr]:
        return list(self.cur.args) if isinstance(self.cur, self.S) else [self.cur]

    @staticmethod
    def literales(t: BoolExpr, T) -> frozenset | None:
        items = t.args if isinstance(t, T) else (t,)
        out = set()
        for x in items:
            if isinstance(x, Var):
                out.add((x.name, 1))
            elif isinstance(x, Not) and isinstance(x.arg, Var):
                out.add((x.arg.name, 0))
            else:
                return None
        return frozenset(out)

    # -- fases -----------------------------------------------------------------------------
    def normalizar(self) -> None:
        while (c := self.primera(_NORMALIZA + _NEGACION)) is not None:
            self.aplica(c)

    def distribuir(self) -> bool:
        """Distributiva n-aria en el primer T con un hijo S: T(r…, S(b1…bn)) → S(T(r…, bi))."""
        S, T = self.S, self.T
        stack = [((), self.cur)]
        while stack:
            ruta, n = stack.pop()
            if isinstance(n, T):
                for i, a in enumerate(n.args):
                    if isinstance(a, S):
                        resto = [x for j, x in enumerate(n.args) if j != i]
                        nuevo = self.s_(*(self.t_(*resto, b) for b in a.args))
                        if isinstance(nuevo, S) and len(nuevo.args) > self.max_terminos:
                            raise _Limite(_m("dd.bool.simplify.forma_expandida_supera_terminos",
                                             max_terminos=_v(self.max_terminos)))
                        despues = reemplazar(self.cur, ruta, nuevo)
                        if isinstance(despues, S) and len(despues.args) > self.max_terminos:
                            raise _Limite(_m("dd.bool.simplify.forma_expandida_supera_terminos_2",
                                             max_terminos=_v(self.max_terminos)))
                        op = "+" if S is Or else "·"
                        sust = f"A := {to_text(self.t_(*resto))}, B {op} C := {to_text(a)}"
                        self.add(paso(POR_ID[self.l_dist], self.cur, despues, n, nuevo, sust,
                                      nota=_m("dd.bool.simplify.forma_n_aria_reparte")))
                        return True
            for i in reversed(range(len(n.children))):
                stack.append(((*ruta, i), n.children[i]))
        return False

    def adyacencia(self) -> bool:
        cs = coincidencias(self.cur, POR_ID[self.l_ady], ruta_fija=(), limite=400)
        if not cs:
            return False
        c = cs[0]
        if c.indices:
            terms = self.terminos()
            par = [terms[i] for i in c.indices]
            otros = [t for j, t in enumerate(terms) if j not in c.indices]
            for t in par:
                if self._tiene_otro_vecino(t, otros):
                    # duplicar t por idempotencia (X = X + X) para poder usarlo otra vez
                    nuevo = self.S(*terms, t)
                    self.add(paso(POR_ID[self.l_idem_s], self.cur, nuevo, t, self.S(t, t), "",
                                  sentido="←", nota=_m("dd.bool.simplify.duplica_usarlo_dos_veces", v=_v(to_text(t)))))
                    nuevos = self.terminos()
                    idx = tuple(sorted({nuevos.index(par[0]),
                                        len(nuevos) - 1 - nuevos[::-1].index(par[1])}))
                    c2 = coincidencia_en(self.cur, POR_ID[self.l_ady], (), idx)
                    if c2 is None:
                        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.simplify.no_reencontro_adyacencia"))
                    self.aplica(c2)
                    return True
        self.aplica(c)
        return True

    def _tiene_otro_vecino(self, t: BoolExpr, otros: list[BoolExpr]) -> bool:
        lt = self.literales(t, self.T)
        if lt is None:
            return False
        for u in otros:
            lu = self.literales(u, self.T)
            if lu is None or {v for v, _ in lu} != {v for v, _ in lt}:
                continue
            if len(lt ^ lu) == 2:
                return True
        return False

    def consenso_y_absorcion(self) -> bool:
        """Añade un consenso si después absorbe términos con ganancia neta de literales."""
        terms = self.terminos()
        lits = [self.literales(t, self.T) for t in terms]
        if any(x is None for x in lits):
            return False
        presentes = set(lits)
        for i in range(len(terms)):
            for j in range(i + 1, len(terms)):
                a, b = lits[i], lits[j]
                opuestas = {v for v, p in a if (v, 1 - p) in b}
                if len(opuestas) != 1:
                    continue
                x = opuestas.pop()
                c = frozenset(l for l in a | b if l[0] != x)
                if not c or c in presentes:
                    continue
                absorbidos = [t for t in lits if c < t]
                ganancia = sum(len(t) for t in absorbidos) - len(c)
                habilita = (c not in self.ya_anadidos and self._habilita_adyacencia(c, lits))
                if (absorbidos and ganancia > 0) or habilita:
                    self.ya_anadidos.add(c)
                    def lit(v, p):
                        return Var(v) if p else Not(Var(v))
                    ce = self.t_(*(lit(v, p) for v, p in sorted(c)))
                    nuevo = self.S(*terms, ce)
                    ra = self.t_(*(lit(v, p) for v, p in sorted(a) if v != x))
                    rb = self.t_(*(lit(v, p) for v, p in sorted(b) if v != x))
                    self.add(paso(POR_ID[self.l_cons], self.cur, nuevo, self.S(terms[i], terms[j]),
                                  self.S(terms[i], terms[j], ce),
                                  f"A := {x}, B := {to_text(ra)}, C := {to_text(rb)}", sentido="←",
                                  nota=(_m("dd.bool.simplify.anade_consenso_absorber_termino", v=_v(to_text(ce)),
                                           n=_v(len(absorbidos)))) if absorbidos and
                                  ganancia > 0 else (_m("dd.bool.simplify.anade_consenso_combinarlo_despues",
                                                        v=_v(to_text(ce))))))
                    return True
        return False

    @staticmethod
    def _habilita_adyacencia(c: frozenset, lits: list[frozenset]) -> bool:
        """¿``c`` combina por adyacencia con algún término en uno más corto y nuevo?"""
        vars_c = {v for v, _ in c}
        for u in lits:
            if {v for v, _ in u} == vars_c and len(c ^ u) == 2:
                m = c & u
                if m and not any(t <= m for t in lits):
                    return True
        return False

    def ejecutar(self) -> None:
        self.normalizar()
        while True:
            if (c := self.primera(self.p1)) is not None:
                self.aplica(c)
                continue
            if self.distribuir():
                continue
            if (c := self.primera([self.l_abs], ruta=())) is not None:
                self.aplica(c)
                continue
            if self.adyacencia():
                continue
            if (c := self.primera([self.l_gen, self.l_cons], ruta=())) is not None:
                self.aplica(c)
                continue
            if self.consenso_y_absorcion():
                continue
            break


def simplificar(e: BoolExpr, objetivo: str = "sop", *, max_pasos: int = 500,
                max_terminos: int = 256) -> Simplificacion:
    """Reduce ``e`` con pasos verificados hacia una suma (``sop``) o producto (``pos``)."""
    if objetivo in OBJETIVOS_DL2:
        raise _err(ValidationError, "INVALID_STRATEGY",
                   _m("dd.bool.simplify.no_reduccion_algebraica_usa", v=_v(OBJETIVOS_DL2[objetivo])))
    if objetivo not in OBJETIVOS:
        raise _err(ValidationError, "INVALID_STRATEGY",
                   _m("dd.bool.simplify.objetivo_desconocido_sop_pos", objetivo=_campo(objetivo, repr)))
    if len(variables(e)) > MAX_VARIABLES:
        raise _err(ValidationError, "INVALID_EXPR",
                   _m("dd.bool.simplify.mas_variables_no_puede", max_variables=_v(MAX_VARIABLES)))
    m = _Motor(e, objetivo, max_pasos, max_terminos)
    res = Simplificacion(e, e, objetivo)
    try:
        m.ejecutar()
    except _Limite as lim:
        res.parcial = True
        res.avisos.append(_m("dd.bool.simplify.resultado_parcial", lim=_v(lim)))
    res.pasos, res.final = m.pasos, m.cur
    ok, _, cx = comparar(e, res.final)
    if not ok:  # pragma: no cover - cada paso ya está verificado
        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.simplify.resultado_no_equivale_original", cx=_v(cx)))
    _certificar(res)
    if coste(res.final).literales > coste(e).literales:
        res.avisos.append(_m("dd.bool.simplify.forma_objetivo_tiene_mas"))
    return res


def _n_terminos(e: BoolExpr, objetivo: str) -> int:
    from academic_core.domain.digital.boolean.expr import Const
    if isinstance(e, Const):
        # Como Quine-McCluskey: el 1 de una suma es un producto vacío (un término) y el 0
        # de un producto, una suma vacía; la otra constante no tiene términos. Antes se
        # contaba siempre 0 y un resultado ``1`` (SOP) se declaraba «no mínima» (DL-13 c10).
        return int(e.value == (1 if objetivo == "sop" else 0))
    top = Or if objetivo == "sop" else And
    return len(e.args) if isinstance(e, top) else 1


def _certificar(res: Simplificacion) -> None:
    """Compara con el mínimo certificado de Quine-McCluskey (DL-2)."""
    from academic_core.domain.digital.boolean.qm import (
        MAX_VARIABLES_QM,
        quine_mccluskey,
    )
    from academic_core.domain.digital.boolean.truth import truth_table

    names = tuple(sorted(variables(res.original)))
    if not names or len(names) > MAX_VARIABLES_QM or res.parcial:
        res.avisos.append(AVISO_MINIMO)
        return
    ones = truth_table(res.original, names).minterms()
    q = quine_mccluskey(len(names), ones, nombres=names, forma=res.objetivo)
    if not q.certificado:
        res.avisos.append(AVISO_MINIMO)
        return
    best = q.minima
    lits, terms = coste(res.final).literales, _n_terminos(res.final, res.objetivo)
    res.minimo = best
    if (lits, terms) == (best.coste.literales, best.coste.terminos):
        res.minima = True
        res.avisos.append(_m("dd.bool.simplify.minima_coincide_minimo_certificado", lits=_v(lits), terms=_v(terms)))
    else:
        res.minima = False
        res.avisos.append(_m("dd.bool.simplify.reducida_no_minima_minimo", literales=_v(best.coste.literales),
                             terminos=_v(best.coste.terminos), v=_v(best.texto()), lits=_v(lits), terms=_v(terms)))


def simplificar_funcion(nombres, unos, indiferentes=(), objetivo: str = "sop", *,
                        max_pasos: int = 500) -> Simplificacion:
    """Reducción con pasos de una función dada por sus unos y sus indiferentes (§4.8).

    Los indiferentes se usan **solo donde reducen**: se toma la asignación de la solución
    mínima certificada (Quine-McCluskey) y se parte de la canónica de esa función
    completada. La traza dice qué indiferentes se tomaron como 1 y cuáles como 0, y
    avisa de que el resultado es válido solo en las combinaciones especificadas.
    """
    from academic_core.domain.digital.boolean.canonical import (
        pos_canonica,
        sop_canonica,
    )
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    from academic_core.domain.digital.boolean.truth import (
        truth_table,
        truth_table_from_indices,
    )

    nombres = tuple(nombres)
    unos, indif = tuple(sorted(set(unos))), tuple(sorted(set(indiferentes)))
    if not indif:
        tabla = truth_table_from_indices(nombres, unos)
        e = sop_canonica(tabla) if objetivo == "sop" else pos_canonica(tabla)
        return simplificar(e, objetivo, max_pasos=max_pasos)
    q = quine_mccluskey(len(nombres), unos, indif, nombres=nombres, forma=objetivo)
    a1 = tuple(sorted(q.minima.indiferentes_a_1))
    a0 = tuple(x for x in indif if x not in a1)
    completa = truth_table_from_indices(nombres, unos + a1)
    e = sop_canonica(completa) if objetivo == "sop" else pos_canonica(completa)
    r = simplificar(e, objetivo, max_pasos=max_pasos)
    r.indiferentes_a_1, r.indiferentes_a_0 = a1, a0
    tt = truth_table(r.final, nombres)
    cuidado = set(range(1 << len(nombres))) - set(indif)
    if any(tt.value(m) != (1 if m in unos else 0) for m in cuidado):  # pragma: no cover
        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.simplify.resultado_no_respeta_filas"))
    lista = lambda xs: _lista(xs) if xs else _m("dd.bool.simplify.w.ninguno")
    r.avisos.insert(0, _m("dd.bool.simplify.indiferentes_tomados_como_1", v=lista(a1), v2=lista(a0)))
    return r

