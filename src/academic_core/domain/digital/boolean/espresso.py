# SPDX-License-Identifier: MIT
"""Minimizador heurístico al estilo Espresso (DL-2, §5.5), para funciones grandes.

Bucle ``EXPAND → IRREDUNDANT → REDUCE`` sobre cubos (:class:`qm.Implicante`), con los
conjuntos ON, DC y OFF como máscaras de bits de la tabla de verdad (hasta 20
variables, el tope de la tabla):

- **EXPAND**: cada cubo pierde literales mientras no toque el OFF (orden de literales
  fijo y, en vueltas sucesivas, rotado); se quitan los cubos contenidos en otro.
- **IRREDUNDANT**: se quita cada cubo cuyos unos ya cubren los demás (los más
  pequeños primero).
- **REDUCE**: cada cubo se encoge al menor cubo que contiene los unos que solo él
  cubre, para que el siguiente EXPAND pueda crecer en otra dirección.

Se repite mientras baje el coste (literales, luego cubos) y como mucho
``MAX_VUELTAS`` veces. El resultado se **verifica** contra la tabla (cubre todos los
unos y ningún cero) y se declara siempre «reducida, no certificada como mínima»: es
una heurística. Para ≤ 12 variables el mínimo certificado está en ``qm``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import BoolExpr, Const, or_, to_text
from academic_core.domain.digital.boolean.qm import CosteQM, Implicante, coste_de
from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, column_mask
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.espresso.verificada_tabla_reducida_no": "✔ Verificada (tabla {v}/{v2}) · ⚠ Reducida, no certificada como "
                                                     "mínima (heurística tipo Espresso)",
    "dd.bool.espresso.espresso_admite_1_variables": "Espresso admite de 1 a {max_variables} variables (el tope de la "
                                                    "tabla)",
    "dd.bool.espresso.hace_falta_nombre_variable": "hace falta un nombre por variable",
    "dd.bool.espresso.indice_fila_fuera_rango": "índice de fila fuera de rango",
    "dd.bool.espresso.indice_no_puede_ser": "un índice no puede ser a la vez 1 e indiferente",
    "dd.bool.espresso.mas_unos_demasiado_grande": "más de {max_unos_iniciales} unos: demasiado grande para empezar por "
                                                  "minitérminos",
    "dd.bool.espresso.vuelta_sin_mejora_fin": "Vuelta {v}: sin mejora; fin",
    "dd.bool.espresso.espresso_cubrio_cero": "Espresso cubrió un cero",
    "dd.bool.espresso.espresso_dejo_unos_sin": "Espresso dejó unos sin cubrir",
    "dd.bool.espresso.verificado_contra_tabla_cubre": "Verificado contra la tabla: cubre todos los unos y ningún cero.",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.espresso.a.partida_miniterminos": "Partida: {n} minitérminos",
    "dd.bool.espresso.a.vuelta_1_expand_irredundant": "Vuelta 1: EXPAND + IRREDUNDANT → {n} cubos, {v} literales",
    "dd.bool.espresso.a.vuelta_reduce_expand_irredundant": "Vuelta {v}: REDUCE + EXPAND + IRREDUNDANT → {n} cubos, "
                                                           "{v2} literales",
}
registrar(TEXTOS)

MAX_VUELTAS = 12
MAX_UNOS_INICIALES = 1 << 16   # cubos de partida (un minitérmino cada uno)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FUNCTION: {msg}"), msg)


class _Mascaras:
    def __init__(self, n: int):
        self.n = n
        self.full = (1 << (1 << n)) - 1
        # columna k: filas donde la variable k (MSB primero) vale 1
        self.col = [column_mask(n, k) for k in range(n)]
        self.ncol = [self.full ^ c for c in self.col]
        self.bits = [1 << (n - 1 - k) for k in range(n)]

    def cubo(self, c: Implicante) -> int:
        m = self.full
        cg = c.guiones
        cv = c.valor
        for bit, ck, nck in zip(self.bits, self.col, self.ncol):
            if cg & bit:
                continue
            m &= ck if cv & bit else nck
        return m


def _indices(mask: int) -> list[int]:
    out = []
    while mask:
        low = mask & -mask
        out.append(low.bit_length() - 1)
        mask ^= low
    return out


def _supercubo(n: int, mask: int) -> Implicante:
    y, o = (1 << n) - 1, 0
    for i in _indices(mask):
        y &= i
        o |= i
    return Implicante(n, y, y ^ o)


@dataclass(frozen=True)
class ResultadoEspresso:
    n: int
    nombres: tuple[str, ...]
    implicantes: tuple[Implicante, ...]
    expr: BoolExpr
    coste: CosteQM
    vueltas: int
    registro: tuple[str, ...]

    @property
    def sello(self) -> str:
        return (_m("dd.bool.espresso.verificada_tabla_reducida_no", v=_v(1 << self.n), v2=_v(1 << self.n)))

    def texto(self) -> str:
        return to_text(self.expr)


def espresso(n: int, unos: Iterable[int], indiferentes: Iterable[int] = (), *,
             nombres: Sequence[str] | None = None) -> ResultadoEspresso:
    """SOP reducida (no certificada) de la función, verificada contra su tabla."""
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MAX_VARIABLES:
        raise _bad(_m("dd.bool.espresso.espresso_admite_1_variables", max_variables=_v(MAX_VARIABLES)))
    nombres = tuple(nombres) if nombres is not None else tuple(
        "ABCDEFGHIJKLMNOPQRST"[:n])
    if len(nombres) != n:
        raise _bad(_m("dd.bool.espresso.hace_falta_nombre_variable"))
    u, d = set(unos), set(indiferentes)
    if any(not isinstance(x, int) or not 0 <= x < 1 << n for x in u | d):
        raise _bad(_m("dd.bool.espresso.indice_fila_fuera_rango"))
    if u & d:
        raise _bad(_m("dd.bool.espresso.indice_no_puede_ser"))
    if len(u) > MAX_UNOS_INICIALES:
        raise _bad(_m("dd.bool.espresso.mas_unos_demasiado_grande", max_unos_iniciales=_v(MAX_UNOS_INICIALES)))
    M = _Mascaras(n)
    on = sum(1 << i for i in u)
    dc = sum(1 << i for i in d)
    off = M.full & ~(on | dc)
    registro: list[str] = [_m("dd.bool.espresso.a.partida_miniterminos", n=_v(len(u)))]
    cover = [Implicante(n, i, 0) for i in sorted(u)]
    if not cover:
        return _resultado(n, nombres, [], 0, registro, M, on, off)

    def coste(c):
        return (sum(x.literales for x in c), len(c))

    def expand(cover, rot):
        """Cada cubo crece quitando, en cada paso, el literal que más unos nuevos cubre
        (desempate: orden de variables rotado ``rot``)."""
        out: list[Implicante] = []
        masks: list[int] = []
        cubierto = 0
        orden = list(range(n))
        orden = orden[rot % n:] + orden[:rot % n]
        orden_bits = tuple(1 << (n - 1 - k) for k in orden)
        for c in sorted(cover, key=lambda x: (x.literales, x.valor, x.guiones)):
            cm = M.cubo(c)
            pendiente = on & ~cubierto
            if (cm & pendiente) == 0 and (cm & ~(cubierto | dc)) == 0:
                continue        # ya lo cubren los cubos expandidos
            cv, cg = c.valor, c.guiones
            while True:
                mejor_gana = -1
                mejor_bit = 0
                mejor_gm = 0
                for bit in orden_bits:
                    if cg & bit:
                        continue
                    gm = cm | ((cm >> bit) if cv & bit else (cm << bit))
                    if gm & off:
                        continue
                    gana = (gm & pendiente).bit_count()
                    if gana > mejor_gana:
                        mejor_gana = gana
                        mejor_bit = bit
                        mejor_gm = gm
                if mejor_bit == 0:
                    break
                cm = mejor_gm
                cv &= ~mejor_bit
                cg |= mejor_bit
            c = Implicante(n, cv, cg)
            if out and (cm & cubierto):
                not_cm = ~cm
                n_out: list[Implicante] = []
                n_masks: list[int] = []
                for x, xm in zip(out, masks):
                    if xm & not_cm:
                        n_out.append(x)
                        n_masks.append(xm)
                out = n_out
                masks = n_masks
            out.append(c)
            masks.append(cm)
            cubierto |= cm
        return out

    def irredundant(cover):
        cs = sorted(cover, key=lambda x: (x.n - x.literales, x.valor, x.guiones))
        m_len = len(cs)
        ms = [M.cubo(c) for c in cs]
        suf = [0] * (m_len + 1)
        for i in range(m_len - 1, -1, -1):
            suf[i] = suf[i + 1] | ms[i]
        vivos: list[Implicante] = []
        pref = 0
        for i, c in enumerate(cs):
            mi = ms[i]
            if mi & on & ~(pref | suf[i + 1]):
                vivos.append(c)
                pref |= mi
        return vivos

    def reduce(cover):
        m_len = len(cover)
        ms = [M.cubo(c) for c in cover]
        suf = [0] * (m_len + 1)
        for i in range(m_len - 1, -1, -1):
            suf[i] = suf[i + 1] | ms[i]
        out: list[Implicante] = []
        pref = 0
        for i, c in enumerate(cover):
            propio = ms[i] & on & ~(pref | suf[i + 1])
            if propio:
                r = _supercubo(n, propio)
                out.append(r)
                pref |= M.cubo(r)
            else:
                out.append(c)
                pref |= ms[i]
        return out

    inicial = cover
    rot = min(n, 4) if len(u) <= 1024 else 1   # con muchos unos, una sola rotación
    best = min((irredundant(expand(inicial, r)) for r in range(rot)), key=coste)
    registro.append(_m("dd.bool.espresso.a.vuelta_1_expand_irredundant", n=_v(len(best)), v=_v(coste(best)[0])))
    vueltas = 1
    for v in range(1, MAX_VUELTAS):
        cand = irredundant(expand(reduce(best), v))
        vueltas += 1
        if coste(cand) < coste(best):
            best = cand
            registro.append(_m("dd.bool.espresso.a.vuelta_reduce_expand_irredundant", v=_v(v + 1), n=_v(len(best)),
                               v2=_v(coste(best)[0])))
        else:
            registro.append(_m("dd.bool.espresso.vuelta_sin_mejora_fin", v=_v(v + 1)))
            break
    return _resultado(n, nombres, best, vueltas, registro, M, on, off)


def _resultado(n, nombres, cover, vueltas, registro, M, on, off) -> ResultadoEspresso:
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    total = 0
    for c in cover:
        cm = M.cubo(c)
        if cm & off:
            raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.espresso.espresso_cubrio_cero"))
        total |= cm
    if on & ~total:
        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.espresso.espresso_dejo_unos_sin"))
    cover = sorted(cover, key=lambda p: (p.valor, p.guiones))
    e = or_(*(c.expr(nombres) for c in cover)) if cover else Const(0)
    if any(c.literales == 0 for c in cover):
        e = Const(1)
    registro.append(_m("dd.bool.espresso.verificado_contra_tabla_cubre"))
    return ResultadoEspresso(n, tuple(nombres), tuple(cover), e, coste_de(cover), vueltas,
                             tuple(registro))

