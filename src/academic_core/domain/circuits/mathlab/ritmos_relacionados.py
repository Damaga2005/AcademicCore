# SPDX-License-Identifier: MIT
"""Dos cantidades que cambian a la vez: el volumen de un globo y su radio, el pie y lo alto de una escalera.

Todas se escriben con una misma letra; de lo que se sabe sale lo deprisa que cambia esa letra, y de ella, lo que se pide.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import derive_mv, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.derive_mv import derivada_directa
from academic_core.domain.circuits.mathlab.fraccion_de_pi import una_vez
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.valores_exactos import exactos

_p = mvexpr_presentacion.pretty


def _lee(texto: object, que: str) -> A.Expr:
    if not isinstance(texto, (str, int, float, Fraction)) or isinstance(texto, bool) or not str(texto).strip():
        raise C.error("BAD_INPUT", f"falta {que}")
    return mvexpr_parser.parse(str(texto))


def _vale(e: A.Expr, letra: str, x: float) -> float:
    v = mvexpr_evaluacion_especiales.valor_real(e, {letra: x})
    if v is None or not math.isfinite(v):
        raise C.error("DOMAIN", f"con {letra} = {x:.6g} no hay valor: «{_p(e)}» no existe ahí")
    return float(v)


def _hecho(e: A.Expr) -> A.Expr:
    return una_vez(exactos(una_vez(limpio(e))))


def _letra_ahora(f: A.Expr, letra: str, valor: A.Expr, trace: Trace) -> A.Expr:
    """El valor positivo de la letra cuando f(letra) = valor, si f es k·letraⁿ."""
    if f == A.Sym(letra):
        return valor
    k = _vale(f, letra, 1.0)
    n = math.log2(_vale(f, letra, 2.0) / k) if k > 0 and _vale(f, letra, 2.0) > 0 else 0
    if round(n) not in (1, 2, 3) or any(abs(_vale(f, letra, x) - k * x ** round(n)) > 1e-9 * (1 + k * x ** round(n)) for x in (0.5, 2.0, 3.0)):
        raise C.unsupported(f"de «{_p(f)}» no sé sacar cuánto vale {letra} en ese momento: escribe directamente el valor de {letra}")
    dentro = _hecho(A.Div(valor, limpio(mvexpr_walk.substitute(f, letra, A.Num(Fraction(1))))))
    sale = dentro if round(n) == 1 else _hecho(A.Root(round(n), dentro))
    trace.regla("ritmos.letra", f"{_p(f)} = {_p(valor)}, así que {letra} = {_p(sale)}")
    return sale


def calcula(entrada: dict, trace: Trace) -> dict[str, str]:
    """``{"var": "r", "magnitudes": {"V": "4/3*pi*r^3"}, "sabe": "V", "ritmo": "-2", "ahora": {"r": "5"}, "pide": "r"}``."""
    letra, sabe, pide = (str(entrada.get(k) or "") for k in ("var", "sabe", "pide"))
    escritas = entrada.get("magnitudes")
    if not isinstance(escritas, dict) or not letra:
        raise C.error("BAD_INPUT", "faltan las cantidades escritas con una misma letra")
    f = {str(k): _lee(v, str(k)) for k, v in escritas.items()} | {letra: A.Sym(letra)}
    for nombre in (sabe, pide):
        if nombre not in f:
            raise C.error("BAD_INPUT", f"no se ha escrito «{nombre}» con la letra {letra}")
    if sobra := set().union(*(mvexpr_walk.variables(e) for e in f.values())) - {letra}:
        raise C.error("BAD_INPUT", f"todo tiene que ir con la letra {letra}; sobra {', '.join(sorted(sobra))}")
    from academic_core.domain.circuits.mathlab import calculadoras_base

    ritmo = _lee(entrada.get("ritmo"), "lo deprisa que cambia lo que se sabe")
    d = {k: _hecho(derivada_directa(e, letra)) for k, e in f.items()}
    trace.metodo("ritmos.cadena", f"Todo se escribe con {letra}, y se deriva respecto del tiempo", why="si dos cantidades dependen de la misma letra, la regla de la cadena une lo deprisa que cambian")
    for k in dict.fromkeys((sabe, pide)):
        if k != letra:
            vista = exactos(calculadoras_base._presentable(derive_mv.differentiate(f[k], letra), Trace())) if "√" in _p(d[k]) else d[k]        # −x/√(25 − x²), sin la raíz arriba
            trace.regla("ritmos.derivada", f"{k} = {_p(f[k])}, así que {k}′ = ({_p(vista)})·{letra}′")
    ahora = entrada.get("ahora")
    fijas = not (mvexpr_walk.variables(d[sabe]) | mvexpr_walk.variables(d[pide]))
    if isinstance(ahora, dict) and len(ahora) == 1:
        (cual, texto), = ahora.items()
        if cual not in f:
            raise C.error("BAD_INPUT", f"no se ha escrito «{cual}» con la letra {letra}")
        vale = _lee(texto, f"el valor de {cual}")
        if mvexpr_walk.variables(vale) or _vale(vale, letra, 1.0) <= 0:
            raise C.error("BAD_INPUT", f"el valor de {cual} tiene que ser un número mayor que 0")
        donde = _letra_ahora(f[cual], letra, vale, trace)
    elif fijas:
        donde = A.Num(Fraction(1))
    else:
        raise C.error("BAD_INPUT", "falta el momento: cuánto vale entonces alguna de las cantidades")
    x = _vale(donde, letra, 1.0)
    for k in dict.fromkeys((sabe, pide)):
        _vale(f[k], letra, x)
    ds, dp = (_hecho(mvexpr_walk.substitute(d[k], letra, donde)) for k in (sabe, pide))
    if abs(_vale(ds, letra, x)) < 1e-14:
        raise C.error("DOMAIN", f"en ese momento {sabe} no cambia al mover {letra}: no se puede saber su velocidad")
    v = _hecho(A.Div(ritmo, ds))
    if sabe != letra:
        trace.regla("ritmos.letra_velocidad", f"{_p(ritmo)} = ({_p(ds)})·{letra}′, así que {letra}′ = {_p(v)}")
    sale = v if pide == letra else ritmo if pide == sabe else _hecho(A.Mul(dp, v))
    if pide not in (letra, sabe):
        trace.regla("ritmos.pedida", f"{pide}′ = ({_p(dp)})·({_p(v)}) = {_p(sale)}")
    # con números, sin derivar: se mueve la letra un poco a cada lado y se mira cuánto cambia cada cantidad
    h = 1e-5 * x
    sube = {k: _vale(f[k], letra, x + h) - _vale(f[k], letra, x - h) for k in (sabe, pide)}
    n, r = _vale(sale, letra, x), _vale(ritmo, letra, x)
    if abs(n * sube[sabe] - r * sube[pide]) > 1e-6 * (abs(r * sube[pide]) + 1e-300):
        raise C.error("DISCREPANT", "al mover la letra un poco, las cantidades no cambian así de deprisa")
    trace.verificacion("ritmos.numeros", f"moviendo {letra} un poco a cada lado se ve lo mismo: los cambios de {sabe} y de {pide} guardan esa proporción")
    unidad = str(entrada.get("unidad") or "")
    q = mvexpr_valor_exacto.exact_value(sale)
    corto = f"{n:.6g}".replace(".", ",").replace("-", "−")
    exacto = q is not None and (q.denominator == 1 or Fraction(f"{n:.6g}") == q)
    texto = _p(sale)
    fila = f"Velocidad de {entrada['nombre']}, {pide}′".replace(" de el ", " del ") if entrada.get("nombre") else f"{pide}′"
    fuera = {fila: (corto if exacto else f"≈ {corto}" if "raiz(" in texto else f"{texto} ≈ {corto}") + (f" {unidad}" if unidad else "")}
    fuera["Qué hace"] = "crece" if n > 0 else "disminuye" if n < 0 else "no cambia"
    if not fijas:
        fuera[f"En ese momento, {letra}"] = _p(donde) if "raiz(" not in _p(donde) else f"≈ {x:.6g}".replace(".", ",")
    return fuera


__all__ = ["calcula"]
