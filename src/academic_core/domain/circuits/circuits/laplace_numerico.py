# SPDX-License-Identifier: MIT
"""CI-2: antitransformada de Laplace **numérica** de alta precisión (límite 3, parte «sin raíces racionales»).

`laplace.fracciones_parciales` es exacta y rehúsa el grado > 2 sin raíces
racionales (y con más de una cuadrática irreducible). Esto cubre ese hueco **sin
fingir exactitud**: las raíces de `D(s)` salen por Aberth–Ehrlich en `Decimal`
(50 cifras), los residuos por `r_k = N(p_k)/D′(p_k)` y la respuesta es

    x(t) = Σ_k r_k·e^{p_k·t}        (parte real; los polos complejos vienen en pares)

El resultado es **aproximado y se rotula así** (`exacto = False`); no
sustituye al camino exacto, que sigue mandando cuando existe.

Alcance (lo demás se rehúsa con motivo):

* `N/D` estrictamente propia (`gr N < gr D`), coeficientes `Fraction`;
* polos **simples**: `mcd(D, D′)` constante, comprobado en exacto. Un polo múltiple
  no racional haría perder precisión a Aberth (convergencia lineal) y no se intenta.

Verificación (falla cerrado, `InvarianteRota`):

1. **Recombinación**: `Σ r_k/(s − p_k)` frente a `N(s)/D(s)` (exacto, Fraction → Decimal) en
   puntos `s` reales fuera de los polos; desvío relativo ≤ 10⁻³⁰;
2. **Valor inicial**: `Σ r_k` = `lím s·X(s)` (cociente de coeficientes líderes si `gr D − gr N = 1`, si no 0);
3. **Polos reales o en pares conjugados**: la parte imaginaria de `x(t)` es ~0 por construcción.

No cubre: polos múltiples no racionales, impropias, ni la comprobación contra el MNA
(eso lo hace `resolver_laplace`, que llama aquí solo con `numerico=True`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.laplace import _deriv, mcd
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin, make_context

__all__ = ["RespuestaNumerica", "antitransformada_numerica"]

_PREC = 60
_TOL = Decimal("1e-30")
_MAX_ITER = 500
_TOPE_GRADO = 24


def _dec(x: Fraction) -> Decimal:
    """Fraction → Decimal con la precisión de trabajo (la ambiente son 28 cifras y daría error ~1e-28)."""
    with localcontext() as ctx:
        ctx.prec = _PREC
        return Decimal(x.numerator) / Decimal(x.denominator)


def _dc(x: Fraction) -> DecimalComplex:
    return DecimalComplex(_dec(x), Decimal(0))


def _horner(p, z: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex.zero()
    for c in p:
        acc = acc * z + _dc(c)
    return acc


@dataclass
class RespuestaNumerica:
    polos: tuple                    # DecimalComplex
    residuos: tuple                 # DecimalComplex
    exacto: bool = False
    comprobaciones: list = field(default_factory=list)

    def evalua(self, t) -> Decimal:
        """x(t), t ≥ 0, Decimal (parte real de Σ r·e^{pt})."""
        if isinstance(t, float):
            raise EntradaInvalida("t como float no entra")
        td = t if isinstance(t, Decimal) else (_dec(t) if isinstance(t, Fraction) else Decimal(t))
        if td < 0:
            return Decimal(0)
        with localcontext() as ctx:
            ctx.prec = _PREC
            mc = make_context()
            total = Decimal(0)
            for p, r in zip(self.polos, self.residuos):
                modulo = (p.re * td).exp()
                ang = p.im * td
                c, s = decimal_cos(ang, mc), decimal_sin(ang, mc)
                total += modulo * (r.re * c - r.im * s)
            return total

    def texto(self) -> str:
        """Descripción corta (no exacta) de la respuesta."""
        partes = []
        for p, r in zip(self.polos, self.residuos):
            if p.im == 0:
                partes.append(f"{_c(r.re)}·e^({_c(p.re)}·t)")
            elif p.im > 0:
                partes.append(f"2·e^({_c(p.re)}·t)·[{_c(r.re)}·cos({_c(p.im)}·t) − {_c(r.im)}·sen({_c(p.im)}·t)]")
        return " + ".join(partes) + "   (numérico, 50 cifras; no exacto)"


def _c(x: Decimal) -> str:
    return f"{x:.10g}"


def _aberth(den) -> list[DecimalComplex]:
    n = len(den) - 1
    dd = _deriv(den)
    with localcontext() as ctx:
        ctx.prec = _PREC
        lead = den[0]
        # Cota de Fujiwara: |z| ≤ 2·max(|a_k/a_0|^(1/k), |a_n/(2·a_0)|^(1/n)).
        # La de Cauchy (1 + max|a_i/a_0|) llegaba a 1e52 con raíces de 1e6 en una
        # escalera RLC de grado 14 y Aberth no bajaba en 500 iteraciones (2026-11-07)
        partes = []
        for k, c in enumerate(den[1:], 1):
            if c == 0:
                continue
            x = abs(c / lead) / (2 if k == n else 1)
            partes.append((_dec(x).ln() / k).exp())
        radio = 2 * max(partes) if partes else Decimal(1)
        mc = make_context()
        zs = []
        for k in range(n):
            # puntos en una circunferencia, con un desfase irracional para no caer en simetrías
            ang = (Decimal(2) * Decimal("3.14159265358979323846264338327950288") * k / n
                   + Decimal("0.4"))
            zs.append(DecimalComplex(radio * decimal_cos(ang, mc) / 2, radio * decimal_sin(ang, mc) / 2))
        for _ in range(_MAX_ITER):
            mayor = Decimal(0)
            nuevos = []
            for k in range(n):
                pz = _horner(den, zs[k])
                dpz = _horner(dd, zs[k])
                if dpz.is_zero_exact():
                    zs[k] = zs[k] + DecimalComplex(Decimal("1e-20"), Decimal("1e-20"))
                    nuevos.append(zs[k])
                    continue
                w = pz / dpz
                suma = DecimalComplex.zero()
                for j in range(n):
                    if j != k:
                        suma = suma + DecimalComplex.one() / (zs[k] - zs[j])
                corr = w / (DecimalComplex.one() - w * suma)
                nuevos.append(zs[k] - corr)
                # relativo al módulo de la raíz: con raíces de 5e5 el ruido de
                # redondeo deja la corrección en ~3e-35 absoluto (6e-41 relativo) y
                # el umbral absoluto de 1e-45 no se alcanzaba nunca; con grado 16 el
                # ruido relativo ya es ~5e-39 y con grado 20 ~1e-33: DecimalComplex
                # trabaja a 50 cifras fijas (2026-11-07)
                escala = max(Decimal(1), zs[k].modulus())
                mayor = max(mayor, corr.modulus() / escala)
            zs = nuevos
            if mayor < Decimal("1e-32"):  # la recombinación posterior (1e-30) es la que decide
                return zs
    raise EntradaInvalida(f"Aberth no converge en {_MAX_ITER} iteraciones (grado {n})")


def antitransformada_numerica(num, den) -> RespuestaNumerica:
    """`N(s)/D(s)` (tuplas de Fraction, mayor grado primero) → `RespuestaNumerica`."""
    num = tuple(Fraction(c) for c in num)
    den = tuple(Fraction(c) for c in den)
    while len(num) > 1 and num[0] == 0:
        num = num[1:]
    if not den or den[0] == 0:
        raise EntradaInvalida("denominador nulo")
    grado = len(den) - 1
    if grado < 1:
        raise EntradaInvalida("denominador constante: no hay polos")
    if grado > _TOPE_GRADO:
        raise EntradaInvalida(f"grado {grado} > {_TOPE_GRADO}: fuera del alcance numérico")
    if len(num) - 1 >= grado:
        raise EntradaInvalida("N/D no es estrictamente propia (gr N ≥ gr D): sin camino numérico")
    g = mcd(den, _deriv(den))
    if len(g) - 1 > 0:
        raise EntradaInvalida(
            "D tiene factores múltiples (mcd(D, D′) no constante): polos múltiples no se resuelven "
            "numéricamente (convergencia lineal de Aberth); factoriza antes por el camino exacto")
    with localcontext() as ctx:
        ctx.prec = _PREC          # toda la aritmética de abajo (incluido `2 * r`) a la precisión de trabajo
        return _resuelve(num, den)


def _resuelve(num, den) -> RespuestaNumerica:
    polos = _aberth(den)
    # reales exactos: la parte imaginaria residual ≲ 1e-40 es ruido (D real ⇒ pares conjugados)
    limpios = []
    for p in polos:
        re = Decimal(0) if abs(p.re) < Decimal("1e-40") else p.re      # un polo en 0 (integrador) sale ~1e-70
        im = Decimal(0) if abs(p.im) < Decimal("1e-35") else p.im
        limpios.append(DecimalComplex(re, im))
    dd = _deriv(den)
    residuos = []
    for p in limpios:
        r = _horner(num, p) / _horner(dd, p)
        residuos.append(r if p.im != 0 else DecimalComplex(r.re, Decimal(0)))
    # se conservan solo los polos reales y los de parte imaginaria > 0 (el conjugado va en el «2·Re»)
    sel_p, sel_r = [], []
    for p, r in zip(limpios, residuos):
        if p.im == 0:
            sel_p.append(p); sel_r.append(r)
        elif p.im > 0:
            sel_p.append(p); sel_r.append(DecimalComplex(2 * r.re, 2 * r.im))
    resp = RespuestaNumerica(tuple(sel_p), tuple(sel_r))
    _verifica(num, den, limpios, residuos, resp)
    return resp


def _verifica(num, den, polos, residuos, resp: RespuestaNumerica) -> None:
    puntos = [Fraction(1, 2), Fraction(3), Fraction(7, 3), Fraction(-5, 4), Fraction(11, 5),
              Fraction(2, 7), Fraction(-9, 2)]
    peor = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = _PREC
        for s in puntos:
            sd = _dc(s)
            exacto_den = sum((c * s ** (len(den) - 1 - i) for i, c in enumerate(den)), Fraction(0))
            if exacto_den == 0:
                continue
            exacto_num = sum((c * s ** (len(num) - 1 - i) for i, c in enumerate(num)), Fraction(0))
            ref = exacto_num / exacto_den
            ref_d = _dec(ref)
            suma = DecimalComplex.zero()
            for p, r in zip(polos, residuos):
                suma = suma + r / (sd - p)
            escala = max(abs(ref_d), Decimal(1))
            desvio = max(abs(suma.re - ref_d), abs(suma.im)) / escala
            peor = max(peor, desvio)
        if peor > _TOL:
            raise InvarianteRota(f"la recombinación se aparta de N/D en {peor} (> {_TOL}): no se muestra")
        x0 = sum((r.re for r in residuos), Decimal(0))
        esperado = (num[0] / den[0]) if len(num) == len(den) - 1 else Fraction(0)
        esp = _dec(esperado)
        if abs(x0 - esp) > _TOL * max(abs(esp), Decimal(1)):
            raise InvarianteRota(f"valor inicial Σ r_k = {x0} ≠ {esp}")
    resp.comprobaciones.append(f"recombinación en {len(puntos)} puntos exactos: desvío relativo {peor:.3g}")
    resp.comprobaciones.append("valor inicial = lím s·X(s)")
