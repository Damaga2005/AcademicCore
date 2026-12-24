"""Cuántas soluciones tiene f = 0, demostrado como se pide en un examen: Bolzano y monotonía.

El dominio se parte donde f′ se anula o no existe. En cada trozo f solo sube o solo baja, así que tiene una solución o ninguna, y lo
decide el signo en los dos extremos: el valor si el extremo es del trozo, y el límite si no lo es o si es ±∞. No depende de haber
encontrado la solución buscando; al revés, se busca donde se sabe que está. Si un signo no se puede decidir, no se da por completo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.estudio_base import _limpio, _texto_punto, _valor
from academic_core.domain.circuits.mathlab.estudio_dominio import _ceros_exactos, _exactifica, _tabla, dominio
from academic_core.domain.circuits.mathlab.trace import Trace

CERO = 1e-12
MUCHOS = 12                                                  # tramos que se explican uno a uno


@dataclass(frozen=True)
class Soluciones:
    numero: int
    raices: tuple[RZ.Raiz, ...]
    justificacion: tuple[str, ...]
    completo: bool

    def texto(self) -> str:
        return (f"{self.numero} " + ("solución" if self.numero == 1 else "soluciones") + ": "
                + (", ".join(_texto_punto(r) for r in self.raices) or "—"))


def _real(e: expresiones_ast.Expr | None, si_no: float) -> float:
    return si_no if e is None else float(mvexpr_evaluacion_especiales.valor_real(e, {}))


def _signo_en(e: expresiones_ast.Expr, var: str, x: float) -> int | None:
    v = _valor(e, var, x)
    return None if v is None else 0 if abs(v) < CERO else 1 if v > 0 else -1


def _signo_junto(e: expresiones_ast.Expr, var: str, punto: RZ.Raiz | None, lado: int, sube: bool) -> int | None:
    """El signo de f justo dentro del tramo, en su extremo izquierdo (``lado`` −1) o derecho (+1). None si no se sabe."""
    from academic_core.domain.circuits.mathlab import limites_motor, mvexpr_presentacion

    if punto is not None and not punto.exacta:               # dónde está se sabe con quince cifras: vale si ahí f no roza el 0
        v = _valor(e, var, punto.x)
        cerca = [_valor(e, var, punto.x + d * max(1.0, abs(punto.x))) for d in (-1e-7, 1e-7)]
        return None if v is None or any(w is None or w * v <= 0 for w in cerca) or abs(v) < 1e-6 else 1 if v > 0 else -1
    donde = ("oo" if lado > 0 else "-oo") if punto is None else mvexpr_presentacion.text(punto.valor)
    try:
        r = limites_motor.limite(e, var, donde, "" if punto is None else "-" if lado > 0 else "+")
    except Exception:  # noqa: BLE001 - un límite que no sale no decide nada
        return None
    if r.valor in ("+∞", "−∞"):
        return 1 if r.valor == "+∞" else -1
    v = None if r.expr is None else mvexpr_evaluacion_especiales.valor_real(r.expr, {})
    if v is None:
        return None
    if abs(v) < CERO:                                        # tiende a 0 sin llegar: si sube hacia él, viene de abajo
        return -lado if sube else lado
    return 1 if v > 0 else -1


def _dentro(e: expresiones_ast.Expr, var: str, a: float, b: float, sa: int) -> float | None:
    """La solución que hay entre ``a`` y ``b``, alguno quizá infinito; ``sa`` es el signo junto a ``a``."""
    medio = (a + b) / 2 if math.isfinite(a) and math.isfinite(b) else a + 1 if math.isfinite(a) else b - 1 if math.isfinite(b) else 0.0

    def hacia(borde: float, signo: int) -> float | None:
        x = medio
        for k in range(1100):
            s = _signo_en(e, var, x)
            if s == signo or s == 0:
                return x
            x = medio + math.copysign(2.0 ** k, borde) if not math.isfinite(borde) else (x + borde) / 2
            if x == borde:
                return None
        return None

    lo, hi = hacia(a, sa), hacia(b, -sa)
    if lo is None or hi is None:
        return None
    for _ in range(300):
        m = (lo + hi) / 2
        if m in (lo, hi):
            break
        v = _valor(e, var, m)
        if v is None:
            return None
        if v == 0:
            return m
        lo, hi = (m, hi) if (v > 0) == (sa > 0) else (lo, m)
    return lo


def numero_de_soluciones(e: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr | None = None,
                         b: expresiones_ast.Expr | None = None, trace: Trace | None = None) -> Soluciones:
    """Cuántas soluciones tiene f = 0 en [a, b], o en todo el dominio, y por qué."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    trace = trace if trace is not None else Trace()
    xa, xb = _real(a, -math.inf), _real(b, math.inf)
    dom = dominio(e, var, trace)
    tabla, _, completo, _ = _tabla(_limpio(DM.differentiate(e, var)), var, dom)
    halladas = RZ.ceros(e, var, (xa, xb)) if a is not None and b is not None else _ceros_exactos(e, var)
    raices = [r for r in halladas.raices if xa <= r.x <= xb and dom.contiene(r.x)]
    completo = completo and dom.completo or halladas.completo
    if not halladas.completo:                                # donde da la vuelta puede tocar el 0 sin cruzarlo
        for c in {p.x: p for ts in tabla for p in (ts.tramo.a, ts.tramo.b) if p is not None}.values():
            if xa <= c.x <= xb and dom.contiene(c.x) and _signo_en(e, var, c.x) == 0 and all(abs(r.x - c.x) > 1e-9 * max(1.0, abs(c.x)) for r in raices):
                raices.append(c)
                completo = completo and c.exacta
    justificacion = []
    for ts in tabla:
        t = ts.tramo
        ta, tb = t.a.x if t.a else -math.inf, t.b.x if t.b else math.inf
        lo, hi = max(xa, ta), min(xb, tb)
        if lo >= hi or ts.signo == 0:
            continue
        sube = ts.signo > 0
        mono = "estrictamente creciente" if sube else "estrictamente decreciente"
        borde = [r for r in raices if any(math.isfinite(z) and abs(r.x - z) <= 1e-9 * max(1.0, abs(z)) for z in (lo, hi))]
        dentro = [r for r in raices if lo < r.x < hi and r not in borde]
        if not dentro and not borde and not halladas.completo:
            sl = _signo_en(e, var, lo) if lo > ta or t.cerrado_a else _signo_junto(e, var, t.a, -1, sube)
            sh = _signo_en(e, var, hi) if hi < tb or t.cerrado_b else _signo_junto(e, var, t.b, 1, sube)
            if sl is None or sh is None:
                completo = False
                justificacion.append(f"en {t.texto()} f es {mono}: a lo sumo un cero, y no se ha encontrado")
                continue
            if sl * sh < 0:
                x = _dentro(e, var, lo, hi, sl)
                if x is None:
                    completo = False
                    justificacion.append(f"en {t.texto()} f es {mono} y cambia de signo: hay un cero, que no se ha podido calcular")
                    continue
                dentro = [_exactifica(e, var, RZ.Raiz(expresiones_ast.Num(Fraction(x)), x, 1, False))]
                raices += dentro
        if dentro:
            justificacion.append(
                f"en {t.texto()} f es {mono} (f′ {'>' if sube else '<'} 0): a lo sumo un "
                f"cero; hay cambio de signo, y por Bolzano exactamente uno, en "
                f"{_texto_punto(dentro[0])}")
        elif borde:
            justificacion.append(f"en {t.texto()} f es {mono} y vale 0 en su extremo, {_texto_punto(borde[0])}: dentro no hay otro")
        else:
            justificacion.append(f"en {t.texto()} f es {mono} y no cambia de signo: ningún cero")
    raices.sort(key=lambda r: r.x)
    for linea in justificacion[:MUCHOS]:
        trace.regla("bolzano.tramo", linea, why="Bolzano da existencia; la monotonía estricta, "
                                                "unicidad")
    if len(justificacion) > MUCHOS:
        trace.regla("bolzano.tramo", f"y así en los otros {len(justificacion) - MUCHOS} tramos")
        justificacion = [*justificacion[:MUCHOS], "…"]
    return Soluciones(len(raices), tuple(raices), tuple(justificacion), completo)


__all__ = ["Soluciones", "numero_de_soluciones"]
