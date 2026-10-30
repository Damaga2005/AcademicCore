# SPDX-License-Identifier: MIT
"""CI-9 (olas 24, 27, 29, 30 y 31): el op-amp real en los filtros, más allá de la GBW.

Con el MNA en `s` (`filtros_mna_s`) de cada etapa, con fuentes de prueba en
serie con la entrada `+` de cada op-amp (`componentes_netlist(fuentes=True)`):

- **Excursión y slew rate**: el módulo de la tensión en la salida de cada
  op-amp (también los internos del KHN o del Tow-Thomas) para una entrada
  senoidal de amplitud `Vp`, multiplicado por lo que dan las etapas de
  delante. Los nudos **internos** se muestrean en una rejilla logarítmica
  (evidencia en esos puntos). La **salida de cada etapa** se calcula de
  forma **exacta** en toda la banda cuando la guarda lo certifica:
  `|H(jω)|² = A(ω²)/B(ω²)` es racional, y el máximo de `A/B` (excursión) o
  de `ω²·A/B` (slew) sale de las raíces reales de la derivada, no de una
  rejilla; si la guarda encuentra un máximo que la derivada no vio, se
  conserva el muestreo y se declara (falla cerrado). El OTA registra un
  seguidor por etapa, así que su salida `out` también se muestrea.
  - Con el modelo no ideal del OTA (`ota_ro`/`ota_gbw`) o el macromodelo del
    op-amp real (`gbw`/`ro`/`cmrr`, ola 31) hay **dos** lecturas
    exactas (ola 30): la de la `H(s)` **de diseño** y la del **netlist
    real**, cuya función de red racional se reconstruye del MNA
    (`MnaS.funcion_de_red`) y se contrasta con la resolución directa. La
    cascada real no expande el producto de las etapas: la derivada
    logarítmica se evalúa etapa a etapa.
  - El muestreo de cada etapa usa las funciones de red **reales** de las
    etapas anteriores cuando están disponibles, no las de diseño.
  - El netlist real del op-amp se construye aparte (`mnas_reales`); el
    offset y el ruido siguen resolviendo el netlist con op-amps ideales.
  - Con `ro` finita y varias etapas, la etapa siguiente **carga** la salida
    de la anterior: el producto de etapas aisladas no es la cascada (en un
    Butterworth n = 4 con `ro` = 10 kΩ se equivocaba un 0,9 % en el pico de
    la etapa 2). Entonces la lectura real, exacta y muestreada, sale del
    netlist de la cascada entera (`circuito_cascada`): una función de red
    por salida de etapa, con todas las salidas de una sola eliminación por
    punto (`MnaS.funciones_de_red`).
- **Offset en continua** (`s = 0`): cada `Vos` y cada corriente de
  polarización `Ib` (entrando por las dos entradas) por separado, pasado por
  la ganancia en continua de las etapas siguientes; peor caso = suma de
  valores absolutos. El FDNR lleva una resistencia de polarización (ola 27),
  así que el nudo que antes quedaba flotante tiene camino de continua.
- **Ruido**: densidad a la salida con la tensión de ruido `en` de cada
  op-amp (blanca), la **corriente de ruido `in`** de cada entrada (ola 27,
  fuentes independientes) y el ruido térmico `4kTR` de cada resistencia del
  filtro; el valor eficaz se integra por trapecios en una rejilla
  logarítmica (una aproximación numérica, declarada).

Estos análisis usan op-amps **ideales** salvo por la fuente que se estudia
(el error de mezclar `Vos`, `en` o `in` con la GBW es de segundo orden): no
hay PSRR. El CMRR y la resistencia de salida `ro` sí entran en el netlist
real que resuelve la verificación de la especificación y en la lectura
exacta real (olas 27 y 31).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, getcontext, localcontext

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros_mna_s import (
    MnaS,
    SistemaSingular,
)
from academic_core.domain.engineering.control.errors import ControlStatus
from academic_core.domain.engineering.control.poly import (
    MAX_POLY_DEGREE,
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.engineering.control.tf import make_tf, series
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt

__all__ = ["BOLTZMANN", "AnalisisOpAmp", "analiza_opamps"]

#: Constante de Boltzmann (J/K), valor exacto del SI desde 2019.
BOLTZMANN = Decimal("1.380649e-23")

_CERO = Decimal(0)
_UNO = Decimal(1)


@dataclass(frozen=True)
class AnalisisOpAmp:
    excursion: tuple          # (etapa, nudo, amplitud máx V, frecuencia) muestreado
    sr_necesario: Decimal     # máx de la excursión muestreada y la exacta
    offset: Decimal | None    # V a la salida, peor caso
    offset_detalle: tuple     # (etapa, contribución V)
    offset_motivo: str
    ruido_densidad: tuple     # (f, V/√Hz)
    ruido_rms: Decimal | None
    ruido_motivo: str
    excursion_exacta: tuple = ()      # (etapa, amplitud máx V, frecuencia) exacto de diseño
    sr_exacto: Decimal | None = None  # máximo exacto de la H(s) de diseño
    exacto_motivo: str = ""
    ruido_incluye_corriente: bool = False
    excursion_real: tuple = ()        # (etapa, amplitud máx V, frecuencia) netlist real
    sr_real: Decimal | None = None    # máximo exacto del netlist real (todas las etapas)
    real_motivo: str = ""
    offset_real: Decimal | None = None   # V a la salida con el macromodelo (peor caso)
    ruido_densidad_real: tuple = ()      # (f, V/√Hz) con el macromodelo
    ruido_rms_real: Decimal | None = None
    real_offset_ruido_motivo: str = ""

    @property
    def error_offset_ideal(self) -> Decimal | None:
        """`offset ideal/real − 1`: lo que se equivoca el op-amp ideal."""
        if self.offset in (None, 0) or self.offset_real in (None, 0):
            return None
        return self.offset / self.offset_real - 1

    @property
    def error_ruido_ideal(self) -> Decimal | None:
        if self.ruido_rms in (None, 0) or self.ruido_rms_real in (None, 0):
            return None
        return self.ruido_rms / self.ruido_rms_real - 1


def _jw(f: Decimal) -> DecimalComplex:
    return DecimalComplex(_CERO, Decimal(2) * decimal_pi() * f)


@dataclass(frozen=True)
class _Coefs:
    """Polinomio en `s` de coeficientes descendentes, sin tope de grado."""

    coeffs: tuple

    def evaluate(self, s: DecimalComplex) -> DecimalComplex:
        acc = DecimalComplex(self.coeffs[0], _CERO)
        for c in self.coeffs[1:]:
            acc = acc * s + DecimalComplex(c, _CERO)
        return acc


@dataclass(frozen=True)
class _FuncionRedAlta:
    """`N(s)/D(s)` de grado mayor que el tope de `control.tf` (32).

    La cascada entera con el macromodelo completo pasa de 32 reactivos
    (Chebyshev II y elíptico desde n = 7). La lectura real solo necesita
    evaluar la función y sus coeficientes (`_extremos_cascada_real` usa la
    derivada logarítmica y bisección, no Durand-Kerner), así que el tope de
    grado no aplica. Lo que certifica la función es lo mismo que con
    `make_tf`: el contraste con el MNA directo en la rejilla y sus puntos
    medios (1e-25) y la guarda densa del máximo.
    """

    num: _Coefs
    den: _Coefs

    def evaluate(self, s: DecimalComplex) -> DecimalComplex:
        d = self.den.evaluate(s)
        if d.squared_modulus() == 0:
            raise SistemaSingular(f"polo en s = {s}")
        return self.num.evaluate(s) / d


def _funcion_de_red(num, den):
    """`make_tf` si el grado cabe en `control`; si no, `_FuncionRedAlta`."""
    if max(len(num), len(den)) - 1 <= MAX_POLY_DEGREE:
        return make_tf(num, den)
    num = tuple(Decimal(c) for c in num)
    den = tuple(Decimal(c) for c in den)
    if not all(c.is_finite() for c in num + den):
        raise EntradaInvalida("coeficiente no finito en la función de red")
    if den[0] == 0 or len(den) < 2 or len(num) > len(den):
        raise EntradaInvalida("función de red impropia o sin denominador")
    return _FuncionRedAlta(_Coefs(num), _Coefs(den))


def _producto(etapas, hasta: int, s: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex(_UNO, _CERO)
    for etapa in etapas[:hasta]:
        acc = acc * etapa.tf.evaluate(s)
    return acc


def _despues(etapas, desde: int, s: DecimalComplex) -> DecimalComplex:
    acc = DecimalComplex(_UNO, _CERO)
    for etapa in etapas[desde:]:
        acc = acc * etapa.tf.evaluate(s)
    return acc


def _producto_tfs(tfs: tuple, hasta: int, s: DecimalComplex) -> DecimalComplex:
    """Producto de las `hasta` primeras funciones de red reales."""
    acc = DecimalComplex(_UNO, _CERO)
    for tf in tfs[:hasta]:
        acc = acc * tf.evaluate(s)
    return acc


# ---------------------------------------------------------------------------
# Extremos exactos de |H(jω)| y ω·|H(jω)| en una banda
# ---------------------------------------------------------------------------

def _asc(coeffs) -> list:
    return [Decimal(c) for c in reversed(coeffs)]


def _mul(a: list, b: list) -> list:
    out = [_CERO] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai == 0:
            continue
        for j, bj in enumerate(b):
            out[i + j] += ai * bj
    return out


def _sub(a: list, b: list) -> list:
    n = max(len(a), len(b))
    a = list(a) + [_CERO] * (n - len(a))
    b = list(b) + [_CERO] * (n - len(b))
    return [x - y for x, y in zip(a, b)]


def _mul_abs(a: list, b: list) -> list:
    """`|a|·|b|` coeficiente a coeficiente (cota de cancelación)."""
    out = [_CERO] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai == 0:
            continue
        for j, bj in enumerate(b):
            out[i + j] += abs(ai) * abs(bj)
    return out


def _deriv(a: list) -> list:
    if len(a) <= 1:
        return [_CERO]
    return [a[k] * k for k in range(1, len(a))]


def _eval_asc(p: list, x: Decimal) -> Decimal:
    acc = _CERO
    for c in reversed(p):
        acc = acc * x + c
    return acc


def _abs2_en_x(num_desc, den_desc) -> tuple:
    """`(A, B)` con `|N(jω)/D(jω)|² = A(ω²)/B(ω²)`, coeficientes ascendentes."""
    num = _asc(num_desc)
    den = _asc(den_desc)

    def q(p: list) -> list:
        # P(s)·P(−s) es par en s; solo quedan las potencias pares.
        neg = [c if k % 2 == 0 else -c for k, c in enumerate(p)]
        return _mul(p, neg)

    def to_x(qq: list) -> list:
        # qq(s) = Σ c_{2m} s^{2m}; en s = jω, (jω)^{2m} = (−1)^m ω^{2m}.
        return [qq[k] * (Decimal(-1) ** (k // 2))
                for k in range(0, len(qq), 2)]

    return to_x(q(num)), to_x(q(den))


def _max_en_banda(A: list, B: list, x_lo: Decimal, x_hi: Decimal,
                  peso_x: bool = False):
    """Máximo exacto de `A/B` (o `x·A/B`) en `[x_lo, x_hi]`, `x = ω²`.

    Los candidatos son los extremos y las raíces reales de la derivada. La
    derivada se busca en la variable normalizada `y = x/x_ref` para que el
    polinomio esté bien condicionado, se recortan los coeficientes que son
    cancelación numérica y cada raíz se contrasta con la derivada original.
    Por último, un muestreo denso de guarda comprueba que no se ha escapado
    un máximo: si lo encuentra, se devuelve `None` y el llamador conserva el
    muestreo (falla cerrado, no se declara exacto lo que no se certifica).
    """
    C = ([_CERO] + A) if peso_x else A
    dC = _deriv(C)
    dB = _deriv(B)
    p1 = _mul(dC, B)
    p2 = _mul(C, dB)
    D = _sub(p1, p2)
    # Cota de cancelación por coeficiente: |p1_k| + |p2_k| multiplicado por
    # el épsilon de la precisión local. No se usa un umbral global porque los
    # coeficientes de D abarcan decenas de órdenes (elíptico de orden 4).
    abs1 = _mul_abs(dC, B)
    abs2 = _mul_abs(C, dB)
    eps = Decimal(10) ** (1 - getcontext().prec)
    depurado = []
    for k, c in enumerate(D):
        escala = ((abs1[k] if k < len(abs1) else _CERO)
                  + (abs2[k] if k < len(abs2) else _CERO))
        depurado.append(c if abs(c) > Decimal(100) * eps * escala else _CERO)
    D = depurado
    while len(D) > 1 and D[-1] == 0:
        D.pop()
    candidatos = [x_lo, x_hi]
    if len(D) > 1 and any(c != 0 for c in D):
        x_ref = (x_lo * x_hi).sqrt()
        Dy = [c * (x_ref ** k) for k, c in enumerate(D)]
        mayor_y = max(abs(c) for c in Dy)
        if mayor_y == 0:
            return None
        Dy = [c / mayor_y for c in Dy]
        try:
            poly = make_polynomial(tuple(reversed(Dy)))
            rr = durand_kerner_roots(poly)
        except Exception:  # noqa: BLE001 - se declara y se usa el muestreo
            return None
        if rr.status != ControlStatus.COMPLETED:
            return None
        for z in rr.roots:
            if z.im.copy_abs() > Decimal("1e-18") * (_UNO + z.re.copy_abs()):
                continue
            x = x_ref * z.re
            if not (x_lo <= x <= x_hi):
                continue
            # La raíz tiene que anular la derivada original, no solo la del
            # polinomio reconstruido (que puede tener raíces espurias). La
            # escala es la del propio polinomio en `x` (suma de |c_k|·|x|^k),
            # no |a|+|b|: cuando `dC = 0` (numerador constante) el segundo
            # término es el propio residual y el cociente daría 1 siempre.
            escala = sum(abs(c) * abs(x) ** k for k, c in enumerate(D))
            if escala == 0 or abs(_eval_asc(D, x)) <= Decimal("1e-20") * escala:
                candidatos.append(x)
    mejor = None
    mejor_x = None
    for x in candidatos:
        den = _eval_asc(B, x)
        if den == 0:
            continue
        val = _eval_asc(C, x) / den
        if mejor is None or val > mejor:
            mejor = val
            mejor_x = x
    if mejor is None:
        return None
    # Guarda: muestreo denso en la banda. Si supera a los candidatos, hay un
    # máximo que la derivada no encontró (o el polinomio está mal
    # condicionado): no se declara exacto.
    n = 2048
    razon = x_hi / x_lo
    mejor_guarda = _CERO
    for k in range(n):
        x = x_lo * razon ** (Decimal(k) / Decimal(n - 1))
        den = _eval_asc(B, x)
        if den == 0:
            continue
        val = _eval_asc(C, x) / den
        if val > mejor_guarda:
            mejor_guarda = val
    if mejor_guarda > mejor * (_UNO + Decimal("1e-9")):
        return None
    return mejor, mejor_x


def _extremo_etapa(etapas, i: int, x_lo: Decimal, x_hi: Decimal,
                   vin_pico: Decimal):
    """`(amplitud, f_amp, sr)` de la salida de la etapa `i` (0-based).

    `sr` es `None` si el máximo de `ω·|H|` no se pudo certificar; la
    excursión puede seguir siendo exacta.

    La aritmética se hace con 32 dígitos más que el contexto del llamador:
    `A` y `B` abarcan decenas de órdenes y la derivada de `A/B` cancela casi
    todo, así que el recorte de coeficientes necesita esa precisión para no
    confundir un coeficiente pequeño de verdad con el redondeo.
    """
    with localcontext() as ctx:
        ctx.prec = getcontext().prec + 32
        prod = etapas[0].tf
        for etapa in etapas[1:i + 1]:
            prod = series(prod, etapa.tf)
        A, B = _abs2_en_x(prod.num.coeffs, prod.den.coeffs)
        amp2 = _max_en_banda(A, B, x_lo, x_hi, peso_x=False)
        if amp2 is None:
            return None
        sr2 = _max_en_banda(A, B, x_lo, x_hi, peso_x=True)
        dos_pi = Decimal(2) * decimal_pi()
        amplitud = decimal_sqrt(amp2[0]) * vin_pico
        frecuencia = decimal_sqrt(amp2[1]) / dos_pi
        slew = None if sr2 is None else decimal_sqrt(sr2[0]) * vin_pico
        return amplitud, frecuencia, slew


def _tf_coincide_con_mna(tf, mna: MnaS, frecuencias: tuple,
                         salida: str = "out") -> bool:
    """Contrasta la función reconstruida con `MnaS.resuelve` en la rejilla.

    Se añaden los puntos medios geométricos para que la comprobación no sea
    solo en los mismos 60 puntos que luego se muestrean. El error relativo
    observado en la DFT es ~1e-48; 1e-25 deja margen para el redondeo de las
    50 cifras sin aceptar una reconstrucción mala.
    """
    puntos = list(frecuencias)
    for a, b in zip(frecuencias, frecuencias[1:]):
        if a > 0 and b > 0:
            puntos.append((a * b).sqrt())
    for f in puntos:
        s = _jw(f)
        try:
            h = mna.resuelve(s, {"V1": _UNO})[salida]
            ht = tf.evaluate(s)
        except Exception:  # noqa: BLE001 - se declara y se descarta
            return False
        if (ht - h).modulus() > Decimal("1e-25") * max(h.modulus(), _UNO):
            return False
    return True


def _tf_real_de_mna(mna: MnaS, frecuencias: tuple,
                    salida: str = "out") -> tuple:
    """`(tf, motivo)` de `V(salida)/V(V1)` en el netlist real.

    Prueba varios radios de evaluación para la DFT; si el determinante se
    anula en alguno, pasa al siguiente. La función solo se acepta si coincide
    con el MNA directo en la rejilla y en los puntos medios (si no, `None`).
    """
    f_lo, f_hi = min(frecuencias), max(frecuencias)
    dos_pi = Decimal(2) * decimal_pi()
    base = dos_pi * (f_lo * f_hi).sqrt()
    escalas = (base, dos_pi * f_lo, dos_pi * f_hi,
               base / Decimal(10), base * Decimal(10))
    motivo = "no se pudo reconstruir la función de red"
    for escala in escalas:
        if escala <= 0:
            continue
        try:
            num, den = mna.funcion_de_red(salida, "V1", escala)
            tf = _funcion_de_red(num, den)
        except Exception as exc:  # noqa: BLE001 - se prueba otro radio
            motivo = f"función de red: {exc}"
            continue
        if _tf_coincide_con_mna(tf, mna, frecuencias, salida):
            return tf, ""
        motivo = ("la función de red reconstruida no coincide con el MNA "
                  "directo en la banda")
    return None, motivo


def _tfs_reales_de_cascada(mna: MnaS, salidas: tuple,
                           frecuencias: tuple) -> tuple:
    """`(tfs, motivo)`: `V(salida)/V(V1)` de cada salida de la cascada entera.

    Con `ro` finita la etapa siguiente carga a la anterior, así que la salida
    de la etapa `i` no es el producto de las etapas aisladas: se lee del
    netlist completo. Una eliminación por punto da todas las salidas
    (`MnaS.funciones_de_red`); se aceptan solo si coinciden con la resolución
    directa en la rejilla y en sus puntos medios (si no, `None`: falla
    cerrado y el llamador se queda con el muestreo).
    """
    f_lo, f_hi = min(frecuencias), max(frecuencias)
    dos_pi = Decimal(2) * decimal_pi()
    base = dos_pi * (f_lo * f_hi).sqrt()
    escalas = (base, dos_pi * f_lo, dos_pi * f_hi,
               base / Decimal(10), base * Decimal(10))
    puntos = list(frecuencias)
    for a, b in zip(frecuencias, frecuencias[1:]):
        if a > 0 and b > 0:
            puntos.append((a * b).sqrt())
    directos = []
    for f in puntos:
        try:
            directos.append(mna.resuelve(_jw(f), {"V1": _UNO}))
        except Exception as exc:  # noqa: BLE001 - se declara
            return None, f"cascada real: {exc}"
    motivo = "no se pudo reconstruir la función de red de la cascada"
    # Último intento: cada coeficiente del radio que mejor lo fija (grado ~50).
    for escala in escalas + (tuple(e for e in escalas if e > 0),):
        if not isinstance(escala, tuple) and escala <= 0:
            continue
        try:
            crudas = mna.funciones_de_red(salidas, "V1", escala)
            tfs = {salida: _funcion_de_red(*crudas[salida])
                   for salida in salidas}
        except Exception as exc:  # noqa: BLE001 - se prueba otro radio
            motivo = f"función de red de la cascada: {exc}"
            continue
        bien = True
        for f, x in zip(puntos, directos):
            s = _jw(f)
            for salida in salidas:
                h = x[salida]
                if (tfs[salida].evaluate(s) - h).modulus() > (
                        Decimal("1e-25") * max(h.modulus(), _UNO)):
                    bien = False
                    break
            if not bien:
                break
        if bien:
            return tfs, ""
        motivo = ("la función de red de la cascada no coincide con el MNA "
                  "directo en la banda")
    return None, motivo


def _prod_dlog(ab4: tuple, x: Decimal) -> tuple:
    """`(∏ A_j/B_j, Σ (A_j'/A_j − B_j'/B_j))` en `x = ω²`.

    Devuelve `(None, None)` si algún `A_j` o `B_j` no es positivo: el método
    de la derivada logarítmica no es válido en un cero o un polo.
    """
    valor = _UNO
    derivada = _CERO
    for a, b, da, db in ab4:
        va = _eval_asc(a, x)
        vb = _eval_asc(b, x)
        if va <= 0 or vb <= 0:
            return None, None
        valor = valor * (va / vb)
        derivada = derivada + _eval_asc(da, x) / va - _eval_asc(db, x) / vb
    return valor, derivada


def _max_cascada_real(ab4: tuple, dlog: list, xs: list,
                      x_lo: Decimal, x_hi: Decimal, prod_guarda: list,
                      x_guarda: list, peso_x: bool) -> tuple | None:
    """Máximo de `∏A_j/B_j` (o `x·∏A_j/B_j`) con raíces de la derivada.

    La derivada logarítmica se evalúa por etapas (no se expande el producto,
    que en el netlist real tiene coeficientes de decenas de órdenes y se
    cancela). Las raíces se aíslan por cambio de signo en una rejilla
    logarítmica y bisección; la guarda densa devuelve `None` si encuentra un
    valor mayor (falla cerrado).
    """
    candidatos = [x_lo, x_hi]
    for k in range(len(xs) - 1):
        d0 = dlog[k] + ((_UNO / xs[k]) if peso_x else _CERO)
        d1 = dlog[k + 1] + ((_UNO / xs[k + 1]) if peso_x else _CERO)
        if d0 == 0:
            candidatos.append(xs[k])
            continue
        if (d0 > 0) == (d1 > 0):
            continue
        a, b = xs[k], xs[k + 1]
        da = d0
        for _ in range(200):
            m = (a + b) / 2
            _v, dm = _prod_dlog(ab4, m)
            if dm is None:
                break
            if peso_x:
                dm = dm + _UNO / m
            if dm == 0:
                a = b = m
                break
            if (dm > 0) == (da > 0):
                a, da = m, dm
            else:
                b = m
            if (b - a) <= Decimal("1e-30") * max(abs(a), abs(b)):
                break
        candidatos.append((a + b) / 2)
    mejor = None
    mejor_x = None
    for x in candidatos:
        valor, _d = _prod_dlog(ab4, x)
        if valor is None:
            continue
        if peso_x:
            valor = valor * x
        if mejor is None or valor > mejor:
            mejor = valor
            mejor_x = x
    if mejor is None:
        return None
    guarda = _CERO
    for valor, x in zip(prod_guarda, x_guarda):
        v = valor if not peso_x else valor * x
        if v > guarda:
            guarda = v
    if guarda > mejor * (_UNO + Decimal("1e-9")):
        return None
    return mejor, mejor_x


def _extremos_cascada_real(tfs: tuple, x_lo: Decimal, x_hi: Decimal,
                           vin_pico: Decimal, n: int = 2048,
                           n_guarda: int = 4096) -> list:
    """`[(amplitud, f, sr)]` de la salida de cada etapa con TFs reales.

    `tfs[i]` es la función de red de la etapa `i` (no la cascada). El producto
    de las etapas 1..i es la salida de la etapa i. Se devuelve `None` en la
    posición de una etapa cuyo máximo no se certifica. `sr` es `None` si el
    máximo de `ω·|H|` no se certifica.
    """
    ab4 = tuple((a, b, _deriv(a), _deriv(b))
                for a, b in (_abs2_en_x(tf.num.coeffs, tf.den.coeffs)
                             for tf in tfs))
    razon = x_hi / x_lo
    xs = [x_lo * razon ** (Decimal(k) / Decimal(n - 1)) for k in range(n)]
    xg = [x_lo * razon ** (Decimal(k) / Decimal(n_guarda - 1))
          for k in range(n_guarda)]
    dlogs = []
    for a, b, da, db in ab4:
        d = []
        for x in xs:
            va = _eval_asc(a, x)
            vb = _eval_asc(b, x)
            if va <= 0 or vb <= 0:
                raise EntradaInvalida(
                    "el netlist real tiene un cero o un polo en la banda; "
                    "no se certifica el máximo")
            d.append(_eval_asc(da, x) / va - _eval_asc(db, x) / vb)
        dlogs.append(d)
    ratios_g = []
    for a, b, _da, _db in ab4:
        rg = []
        for x in xg:
            va = _eval_asc(a, x)
            vb = _eval_asc(b, x)
            if va <= 0 or vb <= 0:
                raise EntradaInvalida(
                    "el netlist real tiene un cero o un polo en la banda; "
                    "no se certifica el máximo")
            rg.append(va / vb)
        ratios_g.append(rg)
    prod_g = [_UNO] * n_guarda
    dlog = [_CERO] * n
    dos_pi = Decimal(2) * decimal_pi()
    resultados = []
    for i in range(len(tfs)):
        for k in range(n):
            dlog[k] = dlog[k] + dlogs[i][k]
        for k in range(n_guarda):
            prod_g[k] = prod_g[k] * ratios_g[i][k]
        amp = _max_cascada_real(ab4[:i + 1], dlog, xs, x_lo, x_hi,
                                prod_g, xg, False)
        if amp is None:
            resultados.append(None)
            continue
        sr = _max_cascada_real(ab4[:i + 1], dlog, xs, x_lo, x_hi,
                               prod_g, xg, True)
        amplitud = decimal_sqrt(amp[0]) * vin_pico
        frecuencia = decimal_sqrt(amp[1]) / dos_pi
        slew = None if sr is None else decimal_sqrt(sr[0]) * vin_pico
        resultados.append((amplitud, frecuencia, slew))
    return resultados


def analiza_opamps(etapas: tuple, circuito_etapa, frecuencias: tuple, *,
                   ajuste: Decimal, vin_pico: Decimal, vos: Decimal | None,
                   ib: Decimal | None, en: Decimal | None,
                   in_noise: Decimal | None = None,
                   temperatura: Decimal = Decimal(300),
                   bias: bool = False,
                   ota_model=None, opamp=None,
                   circuito_cascada=None) -> AnalisisOpAmp:
    """`circuito_etapa(etapa, None, fuentes=True, registro=dict)` da el netlist.

    `bias` añade la resistencia de polarización del FDNR, `ota_model` el modelo
    no ideal del OTA (ola 27) y `opamp` el macromodelo del op-amp real
    (`gbw`/`ro`/`cmrr`, ola 31) para la lectura del netlist real. `in_noise`
    es la densidad de corriente de ruido de cada entrada (A/√Hz), tratada como
    independiente en `+` y `−`. Offset y ruido se calculan con op-amps
    ideales salvo por la fuente que se estudia y, con `opamp`, también con el
    macromodelo en todos los op-amps (`offset_real`, `ruido_rms_real`): la
    diferencia es el error de segundo orden del cálculo ideal.

    `circuito_cascada(etapas, opamp, fuentes=True, registro=dict, …)` da el
    netlist de la cascada entera. Con `opamp.ro` y más de una etapa, la etapa
    siguiente carga la salida de la anterior y el producto de etapas aisladas
    deja de ser la cascada: la lectura real (exacta y muestreada) se hace
    sobre ese netlist completo. Sin `circuito_cascada` la lectura real de la
    cascada no se certifica (se declara en `real_motivo`).
    """
    excursion = []
    sr = _CERO
    offset_total = _CERO
    offset_detalle = []
    offset_motivo = ""
    densidades = [_CERO] * len(frecuencias)
    ruido_motivo = ""
    excursion_exacta = []
    sr_exacto = None
    exacto_motivo = ""
    dos_pi = Decimal(2) * decimal_pi()
    opciones = {"bias": bias}
    if ota_model is not None:
        opciones["ota_model"] = ota_model
    x_lo = (dos_pi * min(frecuencias)) ** 2
    x_hi = (dos_pi * max(frecuencias)) ** 2
    mnas = []
    registros = []
    circuitos = []
    for etapa in etapas:
        registro: dict = {}
        circuito = circuito_etapa(etapa, None, fuentes=True, registro=registro,
                                  **opciones)
        mnas.append(MnaS(circuito))
        registros.append(registro)
        circuitos.append(circuito)
    # Netlist con el macromodelo del op-amp (ola 31), solo para la lectura
    # real: el muestreo de la etapa y la función de red salen de aquí; el
    # offset y el ruido siguen usando el netlist con op-amps ideales.
    mnas_reales = mnas
    if opamp is not None:
        mnas_reales = [MnaS(circuito_etapa(etapa, opamp, fuentes=True,
                                          **opciones))
                       for etapa in etapas]
    # Extremos exactos del netlist real (modelo no ideal del OTA o del
    # op-amp). El producto de las etapas se evalúa por la derivada
    # logarítmica, sin expandir el polinomio: con `gbw` el grado sube y los
    # coeficientes expandidos se cancelan.
    excursion_real = []
    sr_real = None
    sr_real_ok = True
    real_motivo = ""
    reales = [None] * len(etapas)
    tfs_reales = ()
    # Con `ro` finita la salida de cada etapa ya no es una fuente ideal: la
    # cascada se lee del netlist completo (`carga`), no del producto.
    carga = (opamp is not None and opamp.ro is not None and len(etapas) > 1)
    xs_cascada = None          # resolución del netlist completo por frecuencia
    nombres_cascada = []       # por etapa: {nudo local: nudo en la cascada}
    if carga and circuito_cascada is None:
        real_motivo = ("con ro finita la etapa siguiente carga a la anterior y "
                       "no se dio el netlist de la cascada: la lectura real no "
                       "se certifica")
        sr_real_ok = False
    elif carga:
        registro_c: dict = {}
        mna_c = MnaS(circuito_cascada(etapas, opamp, fuentes=True,
                                      registro=registro_c, **opciones))
        lista_c = registro_c.get("opamps", [])
        pos = 0
        for i, registro in enumerate(registros):
            locales = registro.get("opamps", [])
            mapa = {}
            for (_f, _m, _n, out), (_fc, _mc, _nc, out_c) in zip(
                    locales, lista_c[pos:pos + len(locales)]):
                mapa[out] = out_c
            # La salida de la etapa es `out` en el netlist aislado.
            mapa["out"] = "out" if i == len(etapas) - 1 else f"s{i + 1}"
            nombres_cascada.append(mapa)
            pos += len(locales)
        salidas_c = tuple(m["out"] for m in nombres_cascada)
        tfs_c, motivo_c = _tfs_reales_de_cascada(mna_c, salidas_c, frecuencias)
        if tfs_c is None:
            real_motivo = f"cascada real: {motivo_c}"
            sr_real_ok = False
        else:
            for i, salida in enumerate(salidas_c):
                try:
                    reales[i] = _extremos_cascada_real(
                        (tfs_c[salida],), x_lo, x_hi, vin_pico)[0]
                except Exception as exc:  # noqa: BLE001 - se declara
                    real_motivo = (f"{real_motivo}; " if real_motivo else "") + (
                        f"etapa {i + 1}: {exc}")
                    reales[i] = None
        for i, real in enumerate(reales):
            if real is None:
                sr_real_ok = False
                if tfs_c is not None:
                    real_motivo = (f"{real_motivo}; " if real_motivo else "") + (
                        f"etapa {i + 1}: el máximo de la cascada real no se "
                        "certificó (se muestrea)")
                continue
            amp_r, f_r, sr_r = real
            excursion_real.append((i + 1, amp_r, f_r))
            if sr_r is None:
                sr_real_ok = False
                real_motivo = (f"{real_motivo}; " if real_motivo else "") + (
                    f"etapa {i + 1}: el máximo de ω·|H| de la cascada real no "
                    "se certificó (se muestrea)")
            else:
                sr_real = sr_r if sr_real is None else max(sr_real, sr_r)
        xs_cascada = [mna_c.resuelve(_jw(f), {"V1": _UNO}) for f in frecuencias]
        if not sr_real_ok:
            sr_real = None
    if (ota_model is not None or opamp is not None) and not carga:
        tfs = []
        for i, mna in enumerate(mnas_reales):
            tf, motivo = _tf_real_de_mna(mna, frecuencias)
            if tf is None:
                real_motivo = f"etapa {i + 1}: {motivo}"
                tfs = []
                break
            tfs.append(tf)
        if tfs:
            tfs_reales = tuple(tfs)
            try:
                reales = _extremos_cascada_real(tuple(tfs), x_lo, x_hi, vin_pico)
            except Exception as exc:  # noqa: BLE001 - se declara
                real_motivo = f"netlist real: {exc}"
                reales = [None] * len(etapas)
            for i, real in enumerate(reales):
                if real is None:
                    sr_real_ok = False
                    real_motivo = (
                        f"{real_motivo}; " if real_motivo else "") + (
                        f"etapa {i + 1}: el máximo del netlist real no se "
                        "certificó (se muestrea)")
                    continue
                amp_r, f_r, sr_r = real
                excursion_real.append((i + 1, amp_r, f_r))
                if sr_r is None:
                    sr_real_ok = False
                    real_motivo = (
                        f"{real_motivo}; " if real_motivo else "") + (
                        f"etapa {i + 1}: el máximo de ω·|H| del netlist real "
                        "no se certificó (se muestrea)")
                else:
                    sr_real = sr_r if sr_real is None else max(sr_real, sr_r)
        if not sr_real_ok:
            sr_real = None
    for i, etapa in enumerate(etapas):
        registro = registros[i]
        circuito = circuitos[i]
        mna = mnas[i]
        mna_real = mnas_reales[i]
        opamps = registro.get("opamps", [])
        # Extremo exacto de la salida de la etapa (si el grado lo permite).
        try:
            exacto = _extremo_etapa(etapas, i, x_lo, x_hi, vin_pico)
        except Exception as exc:  # noqa: BLE001 - se declara
            exacto = None
            exacto_motivo = f"etapa {i + 1}: {exc}"
        if exacto is not None:
            amp_e, f_e, sr_e = exacto
            excursion_exacta.append((i + 1, amp_e, f_e))
            if sr_e is not None:
                sr_exacto = sr_e if sr_exacto is None else max(sr_exacto, sr_e)
                sr = max(sr, sr_e)
            else:
                exacto_motivo = (
                    f"{exacto_motivo}; " if exacto_motivo else "") + (
                    f"etapa {i + 1}: el máximo de ω·|H| no se certificó "
                    "(se muestrea)")
        elif not exacto_motivo:
            exacto_motivo = (f"etapa {i + 1}: la excursión no se certificó "
                             "(se muestrea)")
        # Excursión y slew rate muestreados (nudos internos y contraste).
        # El OTA registra un seguidor por etapa (`_ota_1`/`_ota_biquad`), así
        # que `opamps` no está vacío y su salida es el nudo `out`.
        nudos = [out for _f, _m, _n, out in opamps]
        maximos = {out: (_CERO, _CERO) for out in nudos}
        for k, f in enumerate(frecuencias):
            s = _jw(f)
            if xs_cascada is not None:
                # Cascada con carga: cada nudo se lee del netlist completo.
                x = xs_cascada[k]
                for out in nudos:
                    amplitud = (x[nombres_cascada[i][out]].modulus()
                                * vin_pico)
                    if amplitud > maximos[out][0]:
                        maximos[out] = (amplitud, f)
                    sr = max(sr, dos_pi * f * amplitud)
            else:
                if len(tfs_reales) == len(etapas):
                    delante = (_producto_tfs(tfs_reales, i, s).modulus()
                               * vin_pico)
                else:
                    delante = _producto(etapas, i, s).modulus() * vin_pico
                x = mna_real.resuelve(s, {"V1": _UNO})
                for out in nudos:
                    amplitud = x[out].modulus() * delante
                    if amplitud > maximos[out][0]:
                        maximos[out] = (amplitud, f)
                    sr = max(sr, dos_pi * f * amplitud)
            # Ruido: fuentes de la etapa, por lo que queda detrás.
            if en is not None or in_noise is not None:
                detras = (_despues(etapas, i + 1, s).modulus() * ajuste) ** 2
                if en is not None:
                    for fuente, _mas, _menos, _out in opamps:
                        t = mna.resuelve(s, {fuente: _UNO})["out"].modulus()
                        densidades[k] += en * en * t * t * detras
                if in_noise is not None:
                    for _fuente, mas, menos, _out in opamps:
                        for nudo in (mas, menos):
                            if nudo == "0":
                                continue
                            t = mna.resuelve(
                                s, {}, ((nudo, "0", in_noise),))["out"].modulus()
                            densidades[k] += in_noise * in_noise * t * t * detras
                for comp in circuito.components:
                    if comp.type != "R":
                        continue
                    r = comp.value.to_base()
                    corriente = 4 * BOLTZMANN * temperatura / r   # A²/Hz
                    t = mna.resuelve(s, {}, ((comp.pins["1"], comp.pins["2"],
                                              _UNO),))["out"].modulus()
                    densidades[k] += corriente * t * t * detras
        for out, (amp, f) in maximos.items():
            excursion.append((i + 1, out, amp, f))
        # Offset en continua.
        if vos is not None or ib is not None:
            if offset_motivo:
                continue
            try:
                cero = DecimalComplex(_CERO, _CERO)
                detras = abs(_despues(etapas, i + 1, cero).re) * ajuste
                for fuente, mas, menos, _out in opamps:
                    if vos is not None:
                        v = mna.resuelve(cero, {fuente: vos})["out"].re
                        offset_detalle.append((i + 1, f"Vos {fuente}", v * detras))
                    if ib is not None:
                        for nudo in (mas, menos):
                            if nudo == "0":
                                continue
                            v = mna.resuelve(cero, {}, ((nudo, "0", ib),))["out"].re
                            offset_detalle.append((i + 1, f"Ib en {nudo}", v * detras))
            except SistemaSingular:
                offset_motivo = (f"la etapa {i + 1} ({etapa.topologia}) no tiene "
                                 "camino de continua: el offset no está definido")
    if not offset_motivo and (vos is not None or ib is not None):
        offset_total = sum((abs(c) for _e, _n, c in offset_detalle), _CERO)
    offset = None if offset_motivo or (vos is None and ib is None) else offset_total
    ruido = ()
    rms = None
    if en is not None or in_noise is not None:
        ruido = tuple((f, decimal_sqrt(d)) for f, d in zip(frecuencias, densidades))
        acc = _CERO
        for k in range(1, len(frecuencias)):
            acc += (densidades[k] + densidades[k - 1]) / 2 * (frecuencias[k]
                                                              - frecuencias[k - 1])
        rms = decimal_sqrt(acc)
        ruido_motivo = (f"trapecios en {len(frecuencias)} puntos de "
                        f"{frecuencias[0]:.4g} a {frecuencias[-1]:.4g} Hz")
    if sr_real is not None:
        sr = max(sr, sr_real)
    # Ola 41: offset y ruido con el op-amp **real** (el macromodelo en todos
    # los op-amps a la vez), sobre el netlist entero de la cascada, frente a
    # los de op-amps ideales: la diferencia es el error de segundo orden que
    # la ola 31 dejaba sin medir.
    offset_real = rms_real = None
    ruido_real = ()
    or_motivo = ""
    if opamp is not None and (vos is not None or ib is not None
                              or en is not None or in_noise is not None):
        if circuito_cascada is None and len(etapas) > 1:
            or_motivo = ("sin el netlist de la cascada el offset y el ruido con el "
                         "op-amp real no se calculan")
        else:
            reg_r: dict = {}
            if circuito_cascada is not None:
                circ_r = circuito_cascada(etapas, opamp, fuentes=True, registro=reg_r,
                                          **opciones)
            else:
                circ_r = circuito_etapa(etapas[0], opamp, fuentes=True, registro=reg_r,
                                        **opciones)
            mna_r = MnaS(circ_r)
            internos = set(reg_r.get("internos", ()))
            ops_r = reg_r.get("opamps", [])
            if vos is not None or ib is not None:
                try:
                    cero = DecimalComplex(_CERO, _CERO)
                    total_r = _CERO
                    for fuente, mas, menos, _out in ops_r:
                        if vos is not None:
                            total_r += abs(mna_r.resuelve(cero, {fuente: vos})["out"].re)
                        if ib is not None:
                            for nudo in (mas, menos):
                                if nudo != "0":
                                    total_r += abs(mna_r.resuelve(
                                        cero, {}, ((nudo, "0", ib),))["out"].re)
                    offset_real = total_r * ajuste
                except SistemaSingular:
                    or_motivo = "el netlist real no tiene camino de continua"
            if en is not None or in_noise is not None:
                dens_r = []
                for f in frecuencias:
                    s = _jw(f)
                    d = _CERO
                    for fuente, mas, menos, _out in ops_r:
                        if en is not None:
                            t = mna_r.resuelve(s, {fuente: _UNO})["out"].modulus()
                            d += en * en * t * t
                        if in_noise is not None:
                            for nudo in (mas, menos):
                                if nudo != "0":
                                    t = mna_r.resuelve(s, {}, ((nudo, "0", _UNO),))[
                                        "out"].modulus()
                                    d += in_noise * in_noise * t * t
                    for comp in circ_r.components:
                        if comp.type != "R" or comp.ref in internos:
                            continue
                        corriente = 4 * BOLTZMANN * temperatura / comp.value.to_base()
                        t = mna_r.resuelve(s, {}, ((comp.pins["1"], comp.pins["2"],
                                                    _UNO),))["out"].modulus()
                        d += corriente * t * t
                    dens_r.append(d * ajuste * ajuste)
                ruido_real = tuple((f, decimal_sqrt(d)) for f, d in zip(frecuencias, dens_r))
                acc = _CERO
                for k in range(1, len(frecuencias)):
                    acc += (dens_r[k] + dens_r[k - 1]) / 2 * (frecuencias[k]
                                                              - frecuencias[k - 1])
                rms_real = decimal_sqrt(acc)
    return AnalisisOpAmp(tuple(excursion), sr, offset, tuple(offset_detalle),
                         offset_motivo, ruido, rms, ruido_motivo,
                         tuple(excursion_exacta), sr_exacto, exacto_motivo,
                         in_noise is not None,
                         tuple(excursion_real), sr_real, real_motivo,
                         offset_real, ruido_real, rms_real, or_motivo)


def valida(vin_pico, sr, vsat, vos, ib, en, in_noise=None) -> None:
    for nombre, valor in (("Vp", vin_pico), ("SR", sr), ("Vsat", vsat)):
        if valor is not None and valor <= 0:
            raise EntradaInvalida(f"{nombre} tiene que ser positivo")
    for nombre, valor in (("Vos", vos), ("Ib", ib), ("en", en),
                          ("in", in_noise)):
        if valor is not None and valor < 0:
            raise EntradaInvalida(f"{nombre} no puede ser negativo")
