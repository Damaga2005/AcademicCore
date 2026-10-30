# SPDX-License-Identifier: MIT
"""CI-9 (ola 37): osciladores de RF con el transistor real.

La ola 32 verificó Colpitts, Hartley y Pierce con el modelo ideal del temario
(`gm` sola). Aquí se añade lo que aquel modelo dejaba fuera:

1. **Condición de arranque con el híbrido-π** (`rπ`, `ro`, `Cπ`, `Cμ`):
   `arranque_real` da la `gm` crítica y la frecuencia de oscilación por dos
   caminos. (a) Eliminación: `det(G + s·C)` es afín en `gm` (la fuente
   controlada es un cambio de rango uno), así que `P(s) = P0(s) + gm·P1(s)`;
   en `s = jω` las partes real e imaginaria se anulan a la vez, y al
   eliminar `gm` queda un polinomio real en `ω` cuyas raíces positivas dan
   los cruces del eje. (b) Bisección sobre el signo de la parte real del par
   dominante (Durand-Kerner). Opcionalmente, (c) el transitorio de F8-L en
   la `gm` crítica, con la amplitud constante.
2. **Polarización**: `punto_q` resuelve el Colpitts real en continua con el
   Newton de producción (Ebers-Moll) y `hibrido_pi` pasa del punto Q a
   `gm = IC/VT`, `rπ = β/gm` y `ro = (VA + VCE)/IC`.
3. **Amplitud estabilizada** (`amplitud_estabilizada`): función descriptiva
   de un BJT con el emisor desacoplado y la corriente media fijada por una
   fuente (Clarke-Hess): con `vbe = V1·cos θ` y `x = V1/VT`, la componente
   fundamental de la corriente de colector es `2·I·I1(x)/I0(x)`, luego la
   transconductancia efectiva es `G(x) = gm0·2·I1(x)/(x·I0(x))`. En régimen
   `G(x)` es la `gm` crítica (con `rπ = β/G` si se da `β`: la corriente de
   base fundamental es la de colector entre `β`). Las funciones de Bessel
   modificadas salen por dos caminos: la serie de potencias y la cuadratura
   trapezoidal de `exp(x·cos θ)·cos(nθ)` (exponencialmente exacta en una
   función periódica).
4. **Pierce en transitorio**: con `Q ~ 10⁵` no se llega al régimen, pero sí
   se mide la **tasa de crecimiento** de la envolvente por encima de la
   `gm` crítica. `crecimiento_pierce` la compara con la del polo dominante
   transformada por la trapezoidal (`z = (1 + p·h/2)/(1 − p·h/2)`).

Supuestos declarados: la amplitud es de primer armónico, y se **comprueba**:
los armónicos de la corriente de colector inyectados en la red pasiva dan
los de la base; si pasan del 5 % de `V1` la fila es falsa (el Hartley, donde
`C` lleva los armónicos del colector a la base, cae aquí; ngspice confirma
que ese circuito no llega al régimen y se bloquea);
`β` y `VA` constantes; sin saturación ni corte del colector (se comprueba
con `VCE` si se da); el emisor está a masa de señal. Lo que **no** se
calcula: el arranque desde el ruido; cuando la función descriptiva vale
(armónicos pequeños) la amplitud se ha contrastado con ngspice, y cuando no,
se declara.

5. **Estabilidad de la amplitud** («squegging», cierre de CI-9):
   `estabilidad_amplitud` linealiza el sistema promediado de la envolvente y
   la red de polarización en banda base del Colpitts real (colector por `R`,
   base acoplada por `CB`, emisor `I_pol ∥ CE`) y decide por Routh-Hurwitz.
   No es un criterio universal: vale para ese montaje, con los supuestos de
   la función descriptiva y envolvente lenta, que se comprueban (si no, no
   da veredicto). La base acoplada por `CB` sigue a la tensión continua del
   colector: ignorarlo (base fija) predice squegging donde ngspice ve una
   amplitud estable. También el Hartley (base y colector a la toma en banda
   base: dos estados).
6. **Balance armónico** (`amplitud_balance_armonico`, gates CI9-47 a 49):
   Colpitts, Hartley y Pierce con BJT, con CB y CE en la red; y el squegging
   con `modelo="balance"`, con la portadora del balance para el CE de cada
   punto.
7. **Exponentes de Floquet** (`modelo="floquet"`, gate CI9-50): la órbita
   del balance linealizada sin promediar la envolvente (`_Floquet`); también
   el squegging del Pierce.
8. **Espectro completo de Floquet** (gate CI9-51): `_Floquet.espectro` da
   todos los ceros de `det` de la matriz de Hill truncada (Aberth sobre su
   derivada logarítmica, en coma flotante) y comprueba que están todos (el
   cociente por `Π(λ − zᵢ)` es constante). Con él, `modelo="floquet"`
   comprueba que en la banda central no hay exponentes inestables que no se
   sigan; si los hay, los confirma con el Newton en Decimal.
9. **Resistencia de base** (`r_bb`, gate CI9-52): en el balance y en
   Floquet, el transistor (exponencial, corriente de base, Cπ y Cμ) ve la
   base interna detrás de `rbb`. Desde el CI9-53 también la descriptiva y el
   promediado («descriptiva», «balance»): en banda base rbb lleva δI/β.
"""

from __future__ import annotations

import cmath
import math

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.engineering.math.trig import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
)
from academic_core.domain.engineering.units import Quantity, parse_unit

from .contrato import EntradaInvalida, con_precision
from .filtros_mna_s import MnaS
from .osciladores import Oscilador
from .osciladores_rf import (
    Transistor,
    _circuito_pierce,
    _par_dominante,
    _pierce,
    _valores,
    circuito_colpitts,
    circuito_hartley,
)

__all__ = [
    "Amplitud", "AmplitudBalance", "ArranqueReal", "Crecimiento", "EstabilidadAmplitud",
    "PuntoQ", "Transistor", "amplitud_balance_armonico", "amplitud_estabilizada",
    "arranque_real", "bessel_i",
    "estabilidad_amplitud",
    "crecimiento_pierce", "hibrido_pi", "punto_q",
]

_UNO = Decimal(1)
_CERO = Decimal(0)
_DOS = Decimal(2)
K_B = Decimal("1.380649e-23")
Q_E = Decimal("1.602176634e-19")
#: Acuerdo exigido entre eliminación y bisección (relativo).
_TOL_CAMINOS = Decimal("1e-20")
#: Distorsión máxima de la base para dar por buena la función descriptiva.
_UMBRAL_ARMONICOS = Decimal("0.05")
#: Acuerdo entre la serie y la cuadratura de las funciones de Bessel.
_TOL_BESSEL = Decimal("1e-35")


def _d(valor, nombre: str) -> Decimal:
    try:
        d = Decimal(str(valor)) if not isinstance(valor, Decimal) else valor
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{nombre} no es un número: {valor!r}") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{nombre} no es finito")
    return d


def _positivo(valor, nombre: str) -> Decimal:
    d = _d(valor, nombre)
    if d <= 0:
        raise EntradaInvalida(f"{nombre} tiene que ser positivo")
    return d


def tension_termica(temperatura) -> Decimal:
    return K_B * _positivo(temperatura, "T") / Q_E


# ---------------------------------------------------------------------------
# Polarización e híbrido-π
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PuntoQ:
    ic: Decimal
    ib: Decimal
    vce: Decimal
    vbe: Decimal
    gm: Decimal
    rpi: Decimal
    pasos: tuple = ()


def hibrido_pi(ic, beta, *, va=None, vce="0", temperatura="300.15",
               cpi=None, cmu=None, r_base=None) -> tuple:
    """`(gm, Transistor)` del punto Q: `gm = IC/VT`, `rπ = β/gm` (∥ `r_base`)."""
    with con_precision():
        icd = _positivo(ic, "IC")
        bd = _positivo(beta, "β")
        vt = tension_termica(temperatura)
        gm = icd / vt
        rpi = bd / gm
        if r_base not in (None, ""):
            rb = _positivo(r_base, "R base")
            rpi = rpi * rb / (rpi + rb)
        ro = None
        if va not in (None, ""):
            ro = (_positivo(va, "VA") + _d(vce, "VCE")) / icd
            if ro <= 0:
                raise EntradaInvalida("VA + VCE tiene que ser positivo")
        return gm, Transistor(
            rpi=rpi, ro=ro,
            cpi=None if cpi in (None, "") else _positivo(cpi, "Cπ"),
            cmu=None if cmu in (None, "") else _positivo(cmu, "Cμ"))


def punto_q(vcc, r, i_polarizacion, r_base, *, beta, is_="1e-15",
            temperatura="300.15") -> PuntoQ:
    """Punto Q del Colpitts real en continua (Newton de producción).

    Esquema: `R` de `Vcc` al colector, `R_base` de la base a masa, el emisor
    tirado por una fuente de corriente `I` (con su condensador de desacoplo,
    abierto en continua) y la `L` del tanque aislada por un condensador de
    bloqueo (abierta en continua). No se supone región.
    """
    from academic_core.domain.engineering.mna.nonlinear import (
        NonlinearStatus, solve_nonlinear_dc,
    )
    with con_precision():
        vccd = _positivo(vcc, "Vcc")
        rd = _positivo(r, "R")
        ie = _positivo(i_polarizacion, "I")
        rb = _positivo(r_base, "R base")
        bd = _positivo(beta, "β")
        vt = tension_termica(temperatura)
        q = lambda v, u: Quantity(v, parse_unit(u))  # noqa: E731
        c = Circuit("colpitts-dc")
        c.add(Component("V1", "V", q(vccd, "V"), {"+": "vcc", "-": "0"}))
        c.add(Component("R1", "R", q(rd, "ohm"), {"1": "vcc", "2": "c"}))
        c.add(Component("R2", "R", q(rb, "ohm"), {"1": "b", "2": "0"}))
        # El motor inyecta la corriente de I en su pin «+»: sale del emisor.
        c.add(Component("I1", "I", q(ie, "A"), {"+": "0", "-": "e"}))
        c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                        {"polarity": "NPN", "Is": q(_positivo(is_, "IS"), "A"),
                         "Bf": q(bd, "1"), "Br": q(_UNO, "1"),
                         "Nf": q(_UNO, "1"), "Nr": q(_UNO, "1"),
                         "Vt": q(vt, "V")}))
        # Con el emisor colgado solo de la fuente de corriente, el arranque
        # desde cero tiene el jacobiano singular (la unión cortada no
        # conduce): se parte de la estimación de activa, y el Newton de
        # producción decide (no se supone región en el resultado).
        from academic_core.domain.engineering.mna.problem import (
            build_mna_problem, unknown_labels,
        )
        etiquetas = unknown_labels(build_mna_problem(c, allow_bjts=True))
        vbe0 = vt * (ie / _positivo(is_, "IS")).ln()
        guia = {"V(vcc)": vccd, "V(c)": vccd - ie * rd, "V(b)": _CERO,
                "V(e)": -vbe0, "I(V1)": -ie}
        res = solve_nonlinear_dc(c, x_init=tuple(guia.get(e, _CERO)
                                                 for e in etiquetas))
        if res.status != NonlinearStatus.CONVERGED:
            raise EntradaInvalida(f"el punto Q no converge: {res.status.value}")
        v = {n.node: n.voltage.value for n in res.node_voltages}
        ic = (vccd - v["c"]) / rd
        ib = -v["b"] / rb
        gm = ic / vt
        return PuntoQ(ic=ic, ib=ib, vce=v["c"] - v["e"], vbe=v["b"] - v["e"],
                      gm=gm, rpi=bd / gm, pasos=(
                          ("SOLVE", "punto Q", "Newton de producción (Ebers-Moll)",
                           f"IC = {ic} A, VCE = {v['c'] - v['e']} V",
                           "sin suponer región"),))


# ---------------------------------------------------------------------------
# Condición de arranque con el transistor real
# ---------------------------------------------------------------------------

def _evalua(coefs: list, y: Decimal) -> Decimal:
    acc = _CERO
    for c in reversed(coefs):
        acc = acc * y + c
    return acc


def _producto(a: list, b: list) -> list:
    out = [_CERO] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x == 0:
            continue
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _resta(a: list, b: list) -> list:
    n = max(len(a), len(b))
    a = a + [_CERO] * (n - len(a))
    b = b + [_CERO] * (n - len(b))
    return [x - y for x, y in zip(a, b)]


def _partes_en_jy(coefs: list) -> tuple:
    """`(A, B)`: `P(j·y) = A(y) + j·B(y)` con coeficientes ascendentes."""
    signo_a = (_UNO, _CERO, -_UNO, _CERO)
    signo_b = (_CERO, _UNO, _CERO, -_UNO)
    return ([c * signo_a[k % 4] for k, c in enumerate(coefs)],
            [c * signo_b[k % 4] for k, c in enumerate(coefs)])


def _cruces_por_eliminacion(construye, escala: Decimal) -> list:
    """`[(gm, ω)]` con `gm > 0` en los que hay raíces sobre el eje jω."""
    c0 = MnaS(construye(_CERO)).coeficientes_det(escala)
    c1 = _resta(MnaS(construye(_UNO)).coeficientes_det(escala), c0)
    a0, b0 = _partes_en_jy(c0)
    a1, b1 = _partes_en_jy(c1)
    q = _resta(_producto(a0, b1), _producto(b0, a1))
    mayor = max((abs(x) for x in q), default=_CERO)
    if mayor == 0:
        raise EntradaInvalida("el polinomio de cruce es idénticamente nulo")
    q = [x if abs(x) > Decimal("1e-30") * mayor else _CERO for x in q]
    while q and q[-1] == 0:
        q.pop()
    while q and q[0] == 0:
        q.pop(0)                       # los factores y (raíz en ω = 0)
    if len(q) < 2:
        return []
    dq = [Decimal(k) * c for k, c in enumerate(q)][1:]
    raices = durand_kerner_roots(make_polynomial(tuple(reversed(q))))
    if raices.status == "completed":
        raices = raices.roots
    else:
        # Raíces de módulos muy separados (rbb pequeña): Aberth (gate CI9-53).
        from .filtros_mna_s import _aberth_poligono
        raices = _aberth_poligono(q)
        if raices is None:
            raise EntradaInvalida("Durand-Kerner no convergió en el polinomio de cruce "
                                  "(ni Aberth desde el polígono de Newton)")
    cruces = []
    for r in raices:
        if r.re <= 0 or abs(r.im) > Decimal("1e-12") * abs(r.re):
            continue
        y = r.re
        for _ in range(8):             # pulido real (Newton)
            d = _evalua(dq, y)
            if d == 0:
                break
            y = y - _evalua(q, y) / d
        den_a, den_b = _evalua(a1, y), _evalua(b1, y)
        if abs(den_a) >= abs(den_b):
            gm = -_evalua(a0, y) / den_a
        else:
            gm = -_evalua(b0, y) / den_b
        if gm > 0:
            cruces.append((gm, y * escala))
    return sorted(cruces)


def _gm_por_biseccion(construye, escala: Decimal, gm_escala: Decimal) -> Decimal:
    def re_max(gm):
        p, _ = _par_dominante(construye(gm), escala)
        return p.re
    bajo = gm_escala / Decimal(1000)
    if re_max(bajo) >= 0:
        raise EntradaInvalida("ya arranca con gm/1000 de la ideal: sin bracket")
    alto = gm_escala
    vueltas = 0
    while re_max(alto) < 0:
        alto *= 2
        vueltas += 1
        if vueltas > 60:
            raise EntradaInvalida("no arranca con ninguna gm razonable")
    for _ in range(300):
        medio = (bajo + alto) / 2
        if re_max(medio) < 0:
            bajo = medio
        else:
            alto = medio
        if alto - bajo <= Decimal("1e-32") * alto:
            break
    return (bajo + alto) / 2


@dataclass(frozen=True)
class ArranqueReal:
    tipo: str
    gm_ideal: Decimal
    gm_critica: Decimal                 # eliminación
    gm_biseccion: Decimal
    f_critica: Decimal
    f_ideal: Decimal
    otros_cruces: tuple = ()
    margen: Decimal | None = None       # gm dada / gm crítica
    deriva_transitorio: Decimal | None = None
    f_transitorio: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()


def _constructor(osc: Oscilador, r: Decimal, transistor):
    if osc.tipo == "colpitts":
        return lambda gm, ic=None: circuito_colpitts(osc, gm, r, ic, transistor)
    if osc.tipo == "hartley":
        return lambda gm, ic=None: circuito_hartley(osc, gm, r, ic, transistor)
    raise EntradaInvalida("el arranque real es para Colpitts o Hartley")


def arranque_real(osc: Oscilador, r, transistor: Transistor | None, *,
                  gm=None, transitorio: bool = False, ciclos: int = 12,
                  por_ciclo: int = 400) -> ArranqueReal:
    """La `gm` crítica y la frecuencia con los parásitos del transistor."""
    from .osciladores_rf import _transitorio
    if not isinstance(osc, Oscilador):
        raise EntradaInvalida("se esperaba un Oscilador del dominio")
    with con_precision():
        rd = _positivo(r, "R")
        construye = _constructor(osc, rd, transistor)
        w0 = _DOS * decimal_pi() * osc.f0
        gm_ideal = osc.ganancia_minima / rd
        cruces = _cruces_por_eliminacion(construye, w0)
        if not cruces:
            raise EntradaInvalida("ningún par cruza el eje jω con gm > 0: "
                                  "no oscila con estos parásitos")
        gm_c, w_c = cruces[0]
        gm_b = _gm_por_biseccion(construye, w0, gm_ideal)
        f_c = w_c / (_DOS * decimal_pi())
        p, _ = _par_dominante(construye(gm_c), w0)
        verificacion = [
            ("la gm crítica por eliminación coincide con la bisección de los polos",
             abs(gm_b / gm_c - _UNO) <= _TOL_CAMINOS,
             f"eliminación: {gm_c} S; bisección: {gm_b} S"),
            ("en esa gm el par dominante está sobre jω a la frecuencia de cruce",
             abs(p.re) <= Decimal("1e-18") * p.modulus()
             and abs(p.im / w_c - _UNO) <= _TOL_CAMINOS,
             f"p = {p.re} ± j{p.im} rad/s; ω de cruce = {w_c} rad/s"),
        ]
        pasos = [("SOLVE", "eliminación de gm", "Re P(jω) = Im P(jω) = 0",
                  f"gm = {gm_c} S, f = {f_c} Hz",
                  "P = P0 + gm·P1 (cambio de rango uno)")]
        margen = None
        if gm not in (None, ""):
            gmd = _positivo(gm, "gm")
            margen = gmd / gm_c
            pd, _ = _par_dominante(construye(gmd), w0)
            verificacion.append((
                "el arranque que da el margen es el que dan los polos",
                (pd.re > 0) == (margen > 1),
                f"gm/gm crítica = {margen}; Re(p) = {pd.re} rad/s"))
        f_tr = deriva = None
        if transitorio:
            f_tr, deriva = _transitorio(construye(gm_c, Decimal("1e-6")), "b",
                                        f_c, ciclos, por_ciclo)
            h = _UNO / (f_c * Decimal(por_ciclo))
            # La trapezoidal mapea ω en (2/h)·atan(ω·h/2): la frecuencia
            # discreta esperada, no la continua.
            from academic_core.domain.engineering.math.trig import decimal_atan
            f_tr_esperada = _DOS / h * decimal_atan(w_c * h / _DOS) / (
                _DOS * decimal_pi())
            verificacion.append((
                "el transitorio en la gm crítica oscila a la frecuencia de cruce",
                abs(f_tr / f_tr_esperada - _UNO) <= Decimal("1e-5"),
                f"cruces: {f_tr} Hz; esperada por la trapezoidal: {f_tr_esperada} Hz"))
            verificacion.append((
                "en la gm crítica la amplitud se mantiene",
                deriva is not None and abs(deriva) <= Decimal("0.01"),
                f"pico final / pico inicial − 1 = {deriva}"))
        return ArranqueReal(
            tipo=osc.tipo, gm_ideal=gm_ideal, gm_critica=gm_c, gm_biseccion=gm_b,
            f_critica=f_c, f_ideal=osc.f0, otros_cruces=tuple(cruces[1:]),
            margen=margen, deriva_transitorio=deriva, f_transitorio=f_tr,
            verificacion=tuple(verificacion), pasos=tuple(pasos))


# ---------------------------------------------------------------------------
# Amplitud por la función descriptiva
# ---------------------------------------------------------------------------

def _bessel_serie(n: int, x: Decimal) -> Decimal:
    mitad = x / _DOS
    termino = _UNO
    for k in range(1, n + 1):
        termino = termino * mitad / Decimal(k)
    acc = termino
    k = 0
    cuadrado = mitad * mitad
    while True:
        k += 1
        termino = termino * cuadrado / (Decimal(k) * Decimal(k + n))
        acc += termino
        if termino <= acc * Decimal("1e-60"):
            return acc


def _bessel_cuadratura(n: int, x: Decimal) -> Decimal:
    # Trapezoidal sobre un periodo: el error es ~I_{N-n}(x)/I_n(x), que con
    # N = 4x + 80 está muy por debajo de la precisión de trabajo.
    pts = int(4 * x) + 80
    dos_pi = _DOS * decimal_pi()
    acc = _CERO
    for k in range(pts):
        th = dos_pi * Decimal(k) / Decimal(pts)
        acc += (x * decimal_cos(th)).exp() * decimal_cos(Decimal(n) * th)
    return acc / Decimal(pts)


def bessel_i(n: int, x) -> tuple:
    """`(serie, cuadratura)` de la Bessel modificada `I_n(x)`, `n ∈ {0, 1}`."""
    if n not in (0, 1):
        raise EntradaInvalida("solo I0 e I1")
    with con_precision():
        xd = _d(x, "x")
        if xd < 0:
            raise EntradaInvalida("x tiene que ser ≥ 0")
        return _bessel_serie(n, xd), _bessel_cuadratura(n, xd)


def _g_relativa(x: Decimal) -> Decimal:
    """`2·I1(x)/(x·I0(x))`, que baja de 1 (x → 0) a 0."""
    if x == 0:
        return _UNO
    return _DOS * _bessel_serie(1, x) / (x * _bessel_serie(0, x))


@dataclass(frozen=True)
class Amplitud:
    tipo: str
    gm0: Decimal
    g_efectiva: Decimal
    x: Decimal
    v_base: Decimal                 # amplitud de vbe (V)
    v_colector: Decimal | None      # amplitud en el colector (Colpitts)
    f: Decimal
    gm_critica: Decimal
    armonicos: tuple = ()           # (n, |v_n|/V1) en la base
    distorsion: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    supuestos: tuple = ()


def amplitud_estabilizada(osc: Oscilador, r, i_polarizacion, *, beta=None,
                          r_base=None, ro=None, cpi=None, cmu=None,
                          temperatura="300.15", vce=None, r_bb=None) -> Amplitud:
    """Amplitud de régimen por la función descriptiva (Clarke-Hess).

    `r_bb` (gate CI9-53): resistencia de base hasta la base interna, la que
    ve la exponencial (la `vbe` sinusoidal de la descriptiva es la interna).
    La red lineal es entonces la de `_circuito_hb` (rπ = β/G en la base
    interna, RB en la exterior), en la que `det` es afín en `gm` (la fuente
    y rπ son un único cambio de rango uno controlado por `vbe`): el primer
    cruce de la eliminación ya es el punto fijo `G = gm_crít(rπ(G))`; el
    segundo camino es la bisección sobre el par dominante."""
    if not isinstance(osc, Oscilador):
        raise EntradaInvalida("se esperaba un Oscilador del dominio")
    if r_bb not in (None, ""):
        if osc.tipo not in ("colpitts", "hartley"):
            raise EntradaInvalida("la descriptiva con rbb es para Colpitts o Hartley")
        return _amplitud_estabilizada_rbb(osc, r, i_polarizacion, beta=beta, r_base=r_base,
                                          ro=ro, cpi=cpi, cmu=cmu, temperatura=temperatura,
                                          vce=vce, r_bb=r_bb)
    with con_precision():
        rd = _positivo(r, "R")
        ie = _positivo(i_polarizacion, "I")
        vt = tension_termica(temperatura)
        gm0 = ie / vt
        bd = None if beta in (None, "") else _positivo(beta, "β")
        rbd = None if r_base in (None, "") else _positivo(r_base, "R base")
        fijos = dict(
            ro=None if ro in (None, "") else _positivo(ro, "ro"),
            cpi=None if cpi in (None, "") else _positivo(cpi, "Cπ"),
            cmu=None if cmu in (None, "") else _positivo(cmu, "Cμ"))
        w0 = _DOS * decimal_pi() * osc.f0

        def transistor_para(g: Decimal) -> Transistor:
            conductancia = _CERO
            if bd is not None:
                conductancia += g / bd
            if rbd is not None:
                conductancia += _UNO / rbd
            rpi = None if conductancia == 0 else _UNO / conductancia
            return Transistor(rpi=rpi, **fijos)

        def critica(g: Decimal) -> tuple:
            cruces = _cruces_por_eliminacion(
                _constructor(osc, rd, transistor_para(g)), w0)
            if not cruces:
                raise EntradaInvalida("no oscila con estos parásitos")
            return cruces[0]

        # G = gm_crítica(rπ(G)): bisección en (0, gm0].
        gc0, _w = critica(gm0)
        if gc0 >= gm0:
            raise EntradaInvalida(
                f"no arranca: gm del punto Q = {gm0} S ≤ gm crítica = {gc0} S")
        bajo, alto = _CERO, gm0
        for _ in range(200):
            medio = (bajo + alto) / 2
            if medio - critica(medio)[0] < 0:
                bajo = medio
            else:
                alto = medio
            if alto - bajo <= Decimal("1e-30") * alto:
                break
        g = (bajo + alto) / 2
        gm_c, w_c = critica(g)
        # x de G(x)/gm0 = gm_c/gm0 (decreciente en x).
        objetivo = gm_c / gm0
        xb, xa = _CERO, Decimal(1)
        while _g_relativa(xa) > objetivo:
            xa *= 2
            if xa > Decimal(4000):
                raise EntradaInvalida("la amplitud no queda acotada")
        for _ in range(250):
            xm = (xb + xa) / 2
            if _g_relativa(xm) > objetivo:
                xb = xm
            else:
                xa = xm
            if xa - xb <= Decimal("1e-40") * xa:
                break
        x = (xb + xa) / 2
        s0, q0 = _bessel_serie(0, x), _bessel_cuadratura(0, x)
        s1, q1 = _bessel_serie(1, x), _bessel_cuadratura(1, x)
        v_base = x * vt
        v_col = None
        if osc.tipo == "colpitts":
            # KCL en la base: Y_b0·vb + Y_bc·(vb − vc) = 0 en s = jω.
            from academic_core.domain.engineering.math.decimal_complex import (
                DecimalComplex,
            )
            v = _valores(osc)
            tr = transistor_para(g)
            s = DecimalComplex(_CERO, w_c)
            yb0 = s * DecimalComplex(v["C2"] + (tr.cpi or _CERO), _CERO)
            if tr.rpi is not None:
                yb0 = yb0 + DecimalComplex(_UNO / tr.rpi, _CERO)
            ybc = DecimalComplex(_UNO, _CERO) / (s * DecimalComplex(v["L"], _CERO))
            if tr.cmu is not None:
                ybc = ybc + s * DecimalComplex(tr.cmu, _CERO)
            v_col = v_base * (DecimalComplex(_UNO, _CERO) + yb0 / ybc).modulus()
        # Validez del primer armónico: los armónicos de la corriente de
        # colector, I_n = 2·I·I_n(x)/I0(x), inyectados en la red pasiva (gm =
        # 0, con los parásitos) dan en la base v_n = Z_bc(jnω)·I_n. La
        # distorsión de la base frente a V1 tiene que ser pequeña; si no, la
        # función descriptiva no vale (falla cerrado).
        from academic_core.domain.engineering.math.decimal_complex import (
            DecimalComplex as _DC,
        )
        red = MnaS(_constructor(osc, rd, transistor_para(g))(_CERO))
        armonicos = []
        for n in range(2, 7):
            i_n = _DOS * ie * _bessel_serie(n, x) / s0
            z_n = red.resuelve(_DC(_CERO, Decimal(n) * w_c),
                               corrientes=(("c", "0", _UNO),))["b"]
            armonicos.append((n, z_n.modulus() * i_n / v_base))
        distorsion = sum((a * a for _n, a in armonicos), _CERO).sqrt()
        verificacion = [
            ("I0 e I1 por la serie y por la cuadratura coinciden",
             abs(s0 / q0 - _UNO) <= _TOL_BESSEL and abs(s1 / q1 - _UNO) <= _TOL_BESSEL,
             f"I0: {s0} / {q0}; I1: {s1} / {q1}"),
            ("arranca: la gm del punto Q supera la crítica",
             gm0 > gm_c, f"gm0 = {gm0} S; crítica = {gm_c} S"),
            ("en régimen G(x) es la gm crítica",
             abs(gm0 * _DOS * s1 / (x * s0) / gm_c - _UNO) <= Decimal("1e-30"),
             f"G(x) = {gm0 * _DOS * s1 / (x * s0)} S con x = {x}"),
        ]
        verificacion.append((
            "la aproximación de primer armónico vale (armónicos en la base ≤ 5 %)",
            distorsion <= _UMBRAL_ARMONICOS,
            "v_n/V1 en la base: " + ", ".join(
                f"n={n}: {a:.3E}" for n, a in armonicos)
            + f"; total {distorsion:.3E}"))
        supuestos = [
            "primer armónico: el tanque filtra los armónicos de la corriente",
            "emisor a masa de señal y corriente media fijada por la fuente",
            "β y VA constantes; sin saturación ni corte del colector",
        ]
        if vce not in (None, "") and v_col is not None:
            vced = _d(vce, "VCE")
            verificacion.append((
                "el colector no satura en el pico (VCE − vc > 0,3 V)",
                vced - v_col > Decimal("0.3"),
                f"VCE = {vced} V; amplitud en el colector = {v_col} V"))
        pasos = (
            ("SOLVE", "función descriptiva", "G(x) = gm0·2·I1(x)/(x·I0(x))",
             f"x = {x}, V1 = {v_base} V", "Clarke-Hess"),
        )
        return Amplitud(
            tipo=osc.tipo, gm0=gm0, g_efectiva=g, x=x, v_base=v_base,
            v_colector=v_col, f=w_c / (_DOS * decimal_pi()), gm_critica=gm_c,
            armonicos=tuple(armonicos), distorsion=distorsion,
            verificacion=tuple(verificacion), pasos=pasos,
            supuestos=tuple(supuestos))


def _x_de_g(objetivo: Decimal) -> Decimal:
    """x de g(x) = 2·I1(x)/(x·I0(x)) = objetivo (decreciente en x)."""
    xb, xa = _CERO, Decimal(1)
    while _g_relativa(xa) > objetivo:
        xa *= 2
        if xa > Decimal(4000):
            raise EntradaInvalida("la amplitud no queda acotada")
    for _ in range(250):
        xm = (xb + xa) / 2
        if _g_relativa(xm) > objetivo:
            xb = xm
        else:
            xa = xm
        if xa - xb <= Decimal("1e-40") * xa:
            break
    return (xb + xa) / 2


def _amplitud_estabilizada_rbb(osc, r, i_polarizacion, *, beta, r_base, ro, cpi, cmu,
                               temperatura, vce, r_bb) -> Amplitud:
    """`amplitud_estabilizada` con resistencia de base (gate CI9-53)."""
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    with con_precision():
        rd = _positivo(r, "R")
        ie = _positivo(i_polarizacion, "I")
        vt = tension_termica(temperatura)
        gm0 = ie / vt
        bd = None if beta in (None, "") else _positivo(beta, "β")
        rbd = None if r_base in (None, "") else _positivo(r_base, "R base")
        rbbd = _positivo(r_bb, "rbb")
        tr = Transistor(ro=None if ro in (None, "") else _positivo(ro, "ro"),
                        cpi=None if cpi in (None, "") else _positivo(cpi, "Cπ"),
                        cmu=None if cmu in (None, "") else _positivo(cmu, "Cμ"))
        w0 = _DOS * decimal_pi() * osc.f0

        def construye(gm, _ic=None):
            return _circuito_hb(osc, rd, tr, rbd, None, None, gm=None if gm == 0 else gm,
                                bd=bd, rbb=rbbd)[0]
        cruces = _cruces_por_eliminacion(construye, w0)
        if not cruces:
            raise EntradaInvalida("no oscila con estos parásitos")
        gm_c, w_c = cruces[0]
        if gm_c >= gm0:
            raise EntradaInvalida(
                f"no arranca: gm del punto Q = {gm0} S ≤ gm crítica = {gm_c} S")
        gm_b = _gm_por_biseccion(construye, w0, gm_c)
        x = _x_de_g(gm_c / gm0)
        s0, q0 = _bessel_serie(0, x), _bessel_cuadratura(0, x)
        s1, q1 = _bessel_serie(1, x), _bessel_cuadratura(1, x)
        v_base = x * vt
        pasiva = MnaS(construye(_CERO))
        inv_b = _CERO if bd is None else _UNO / bd

        def respuesta(s_):
            # Colector ic (de c a masa) y base ic/β (de bi a masa): la red pasiva.
            return pasiva.resuelve(s_, corrientes=(("c", "0", _UNO), ("bi", "0", inv_b)))
        v_col = None
        if osc.tipo == "colpitts":
            uno = respuesta(DC(_CERO, w_c))
            v_col = v_base * (uno["c"] / uno["bi"]).modulus()
        armonicos = []
        for n in range(2, 7):
            i_n = _DOS * ie * _bessel_serie(n, x) / s0
            z_n = respuesta(DC(_CERO, Decimal(n) * w_c))["bi"]
            armonicos.append((n, z_n.modulus() * i_n / v_base))
        distorsion = sum((a * a for _n, a in armonicos), _CERO).sqrt()
        p, _ = _par_dominante(construye(gm_c), w0)
        verificacion = [
            ("I0 e I1 por la serie y por la cuadratura coinciden",
             abs(s0 / q0 - _UNO) <= _TOL_BESSEL and abs(s1 / q1 - _UNO) <= _TOL_BESSEL,
             f"I0: {s0} / {q0}; I1: {s1} / {q1}"),
            ("arranca: la gm del punto Q supera la crítica",
             gm0 > gm_c, f"gm0 = {gm0} S; crítica = {gm_c} S"),
            ("con rbb: la gm crítica por eliminación coincide con la bisección de los polos",
             abs(gm_b / gm_c - _UNO) <= _TOL_CAMINOS,
             f"eliminación: {gm_c} S; bisección: {gm_b} S"),
            ("con rbb: en la gm crítica el par dominante está sobre jω a la frecuencia de cruce",
             abs(p.re) <= Decimal("1e-18") * p.modulus()
             and abs(p.im / w_c - _UNO) <= _TOL_CAMINOS,
             f"p = {p.re} ± j{p.im} rad/s; ω de cruce = {w_c} rad/s"),
            ("en régimen G(x) es la gm crítica",
             abs(gm0 * _DOS * s1 / (x * s0) / gm_c - _UNO) <= Decimal("1e-30"),
             f"G(x) = {gm0 * _DOS * s1 / (x * s0)} S con x = {x}"),
            ("la aproximación de primer armónico vale (armónicos en la base ≤ 5 %)",
             distorsion <= _UMBRAL_ARMONICOS,
             "v_n/V1 en la base interna: " + ", ".join(
                 f"n={n}: {a:.3E}" for n, a in armonicos) + f"; total {distorsion:.3E}"),
        ]
        supuestos = [
            "primer armónico: el tanque filtra los armónicos de la corriente",
            "emisor a masa de señal y corriente media fijada por la fuente",
            "β y VA constantes; sin saturación ni corte del colector",
            f"rbb = {rbbd} Ω hasta la base interna: la vbe sinusoidal es la interna; "
            "rπ = β/G, Cπ y Cμ en la base interna, RB en la exterior",
        ]
        if vce not in (None, "") and v_col is not None:
            vced = _d(vce, "VCE")
            verificacion.append((
                "el colector no satura en el pico (VCE − vc > 0,3 V)",
                vced - v_col > Decimal("0.3"),
                f"VCE = {vced} V; amplitud en el colector = {v_col} V"))
        pasos = (
            ("SOLVE", "función descriptiva con rbb", "G(x) = gm0·2·I1(x)/(x·I0(x))",
             f"x = {x}, V1 = {v_base} V", "Clarke-Hess; red de _circuito_hb con rbb"),
        )
        return Amplitud(
            tipo=osc.tipo, gm0=gm0, g_efectiva=gm_c, x=x, v_base=v_base,
            v_colector=v_col, f=w_c / (_DOS * decimal_pi()), gm_critica=gm_c,
            armonicos=tuple(armonicos), distorsion=distorsion,
            verificacion=tuple(verificacion), pasos=pasos,
            supuestos=tuple(supuestos))


# ---------------------------------------------------------------------------
# Estabilidad de la amplitud («squegging») con la RC del emisor
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EstabilidadAmplitud:
    tipo: str
    ce: Decimal
    estable: bool | None            # None: no se cumplen los supuestos
    polos: tuple                    # raíces del polinomio característico (1/s)
    coeficientes: tuple             # det(sI − N), ascendentes
    ce_critica: Decimal | None      # cambio de estabilidad en [CE_mín, CE_máx]
    sigma_prima: Decimal            # dRe(p)/dG en el régimen (1/(s·S))
    x: Decimal
    verificacion: tuple = ()
    pasos: tuple = ()
    supuestos: tuple = ()
    modelo: str = "descriptiva"      # «descriptiva» | «balance»
    sensibilidad: tuple = ()         # (Re, Im) de S = dp/dG en el régimen (balance)
    ce_critica_promediado: Decimal | None = None   # floquet: el umbral del promediado del balance
    polos_promediado: tuple = ()     # floquet: los polos del promediado del balance (semillas)
    espectro: tuple = ()             # floquet: ceros de det(Hill) de la banda central (complex)
    cotas: object = None             # floquet con cotas_rigurosas: CotasEspectro (CI9-53)


def _dg_relativa(x: Decimal) -> Decimal:
    """`g'(x)` de `g = 2·I1/(x·I0)`, con `I0' = I1` e `I1' = I0 − I1/x`."""
    i0, i1 = _bessel_serie(0, x), _bessel_serie(1, x)
    return _DOS * (x * i0 * i0 - _DOS * i1 * i0 - x * i1 * i1) / (x * x * i0 * i0)


def _caracteristico(n: list) -> list:
    """`det(sI − N)` por Faddeev-LeVerrier, coeficientes ascendentes."""
    m = len(n)
    coef = [_CERO] * (m + 1)
    coef[m] = _UNO
    prev = [[_CERO] * m for _ in range(m)]
    for k in range(1, m + 1):
        mk = [[sum((n[i][t] * prev[t][j] for t in range(m)), _CERO)
               + (coef[m - k + 1] if i == j else _CERO) for j in range(m)]
              for i in range(m)]
        nm = [[sum((n[i][t] * mk[t][j] for t in range(m)), _CERO) for j in range(m)]
              for i in range(m)]
        coef[m - k] = -sum((nm[i][i] for i in range(m)), _CERO) / Decimal(k)
        prev = mk
    return coef


def _hurwitz(coef: list) -> bool | None:
    """Routh sobre `Σ c_k s^k` (ascendentes, `c_n > 0`); `None` si un pivote es 0."""
    desc = list(reversed(coef))
    filas = [desc[0::2], desc[1::2]]
    while len(filas[-1]) < len(filas[-2]):
        filas[-1].append(_CERO)
    for _ in range(len(desc) - 2):
        a, b = filas[-2], filas[-1]
        if b[0] == 0:
            return None
        nueva = [(b[0] * a[k + 1] - a[0] * b[k + 1]) / b[0]
                 for k in range(len(a) - 1)] + [_CERO]
        filas.append(nueva)
    primera = [f[0] for f in filas[:len(desc)]]
    if any(c == 0 for c in primera):
        return None
    return all(c > 0 for c in primera)


def estabilidad_amplitud(osc: Oscilador, r, i_polarizacion, ce, *, cb=None,
                         r_base=None, beta=None, ro=None, cpi=None, cmu=None,
                         r_emisor=None, temperatura="300.15",
                         barrido_ce=("1e-12", "1e-3"), modelo: str = "descriptiva",
                         armonicos: int = 6, puntos: int = 128, cristal: tuple | None = None,
                         _portadora_simple: bool = False,
                         _solo_polos: bool = False, r_bb=None,
                         cotas_rigurosas: bool = False) -> EstabilidadAmplitud:
    """Criterio de estabilidad de la amplitud («squegging») del Colpitts real.

    Montaje (el del contraste con ngspice): colector a `VCC` por `R` con `C1`
    a masa, `L` del colector a la base a través de `CB`, `C2` y `RB` de la
    base a masa, emisor con fuente `I_pol` y `CE` a masa. Sin `cb`, la base
    está a tensión continua fija (polarización rígida aparte). Con
    `r_emisor`, el emisor va a una tensión fija por `RE ∥ CE` en vez de la
    fuente (polarización por divisor: `RB` es su Thévenin) e `I_pol` es la
    corriente media de colector en régimen.

    Promediado (envolvente lenta frente a la portadora), linealizado en el
    régimen de `amplitud_estabilizada`. Estados: la tensión de banda base del
    colector `vc`, de la base `vb` y del emisor `ve` (con `L` en corto: a
    esas frecuencias `ωL` es despreciable) y `x = V1/VT`:

    * corriente media de colector `I = Is·e^{(vb − ve)/VT}·I0(x)`:
      `δI = I·(I1/I0)·δx + (I/VT)·(δvb − δve)`;
    * `(C1 + CB)·vc' − CB·vb' = −vc/R − δI`;
      `(C2 + CB)·vb' − CB·vc' = −vb/RB − δI/β`; `CE·ve' = δI/α − ve/RE`
      (sin el último término con la fuente);
    * `δx' = σ'·x·δG`, con `G = (I/VT)·g(x)`, `g = 2I1/(xI0)` y `σ' = dRe(p)/dG`
      del par dominante de la red lineal (diferencias centradas de los polos).

    Squegging = algún polo del sistema promediado con parte real positiva
    (la envolvente crece u oscila alrededor del régimen). La decisión es de
    Routh-Hurwitz sobre el polinomio característico (Faddeev-LeVerrier); el
    segundo camino son sus raíces (Durand-Kerner). Sin `cb` el sistema es de
    dos estados y además hay forma cerrada (traza y determinante de 2×2):
    `CE_crít = (1/α + re/RE)/(σ'·x·(g·I1/I0 + g'))`, `re = VT/I`, sin el
    término `re/RE` con la fuente; con `RE` el determinante es positivo solo
    si `−g'/α > re·(g·I1/I0 + g')/RE` (si no, inestable con cualquier `CE`).

    Supuestos que se comprueban (si alguno falla, `estable = None`): los de
    `amplitud_estabilizada` (primer armónico, arranque); emisor a masa de
    señal (`1/(ωCE) ≤ re/10`); `CB` corto en la portadora (`1/(ωCB) ≤ ωL/10`);
    todos los polos lentos frente a la portadora (`|λ| ≤ ω/10`).

    Pierce con BJT (`osc.tipo == "cristal"`, `cristal = (C1, C2, Rs)` como
    en `amplitud_balance_armonico`; solo `modelo` «balance» o «floquet»):
    en banda base `Ls` es un corto y `Rs` despreciable, así que el cristal
    es `C0 + Cs` de la base al colector y el sistema es el del Colpitts con
    CB (cuatro estados) con `C1` en la base y `C2` en el colector.

    `modelo="floquet"` (gate CI9-50): los exponentes de Floquet de la órbita
    periódica del balance armónico, sin promediado: `det(I − D(λ)·T) = 0`
    con `D = diag H(λ + jkω)` y `T` la Toeplitz de los coeficientes de
    Fourier de `ic(t)/VT` (`|k| ≤ armónicos`). Newton desde los polos del
    promediado del balance; el umbral, por secante sobre la parte real.
    """
    if not isinstance(osc, Oscilador):
        raise EntradaInvalida("se esperaba un Oscilador del dominio")
    if osc.tipo not in ("colpitts", "hartley", "cristal"):
        raise EntradaInvalida("el criterio de squegging es para el Colpitts, el Hartley o el Pierce")
    if (osc.tipo == "cristal") != (cristal is not None):
        raise EntradaInvalida("cristal = (C1, C2, Rs) va con un cristal del dominio, y solo con él")
    if osc.tipo == "hartley" and cb not in (None, ""):
        raise EntradaInvalida("en el Hartley la base va a la toma por L2: no hay CB")
    if osc.tipo == "cristal" and cb not in (None, ""):
        raise EntradaInvalida("en el Pierce el cristal no deja pasar continua: no hay CB")
    if modelo not in ("descriptiva", "balance", "floquet"):
        raise EntradaInvalida("modelo: «descriptiva», «balance» o «floquet»")
    if osc.tipo == "cristal" and modelo == "descriptiva":
        raise EntradaInvalida("el squegging del Pierce es con modelo «balance» o «floquet»")
    if modelo == "floquet":
        return _estabilidad_floquet(
            osc, r, i_polarizacion, ce, cb=cb, r_base=r_base, beta=beta, ro=ro, cpi=cpi,
            cmu=cmu, r_emisor=r_emisor, temperatura=temperatura, barrido_ce=barrido_ce,
            armonicos=armonicos, puntos=puntos, cristal=cristal, r_bb=r_bb,
            cotas_rigurosas=cotas_rigurosas)
    a = None if cristal is not None else amplitud_estabilizada(
        osc, r, i_polarizacion, beta=beta, r_base=r_base, ro=ro, cpi=cpi, cmu=cmu,
        temperatura=temperatura, r_bb=r_bb)
    with con_precision():
        rd = _positivo(r, "R")
        ie = _positivo(i_polarizacion, "I")
        ced = _positivo(ce, "CE")
        rbbd = None if r_bb in (None, "") else _positivo(r_bb, "rbb")
        cbd = None if cb in (None, "") else _positivo(cb, "CB")
        red = None if r_emisor in (None, "") else _positivo(r_emisor, "RE")
        vt = tension_termica(temperatura)
        bd = None if beta in (None, "") else _positivo(beta, "β")
        rbd = None if r_base in (None, "") else _positivo(r_base, "R base")
        alfa = _UNO if bd is None else bd / (bd + _UNO)
        fijos = dict(
            ro=None if ro in (None, "") else _positivo(ro, "ro"),
            cpi=None if cpi in (None, "") else _positivo(cpi, "Cπ"),
            cmu=None if cmu in (None, "") else _positivo(cmu, "Cμ"))
        v = _valores(osc)
        crd = _cristal_dominio(cristal)
        if a is not None:
            x_sem, f_sem = a.x, a.f
        else:
            x_sem, f_sem = _descriptiva_cristal(osc, rd, Transistor(**fijos), rbd, bd, ie, crd,
                                                temperatura, rbb=rbbd)
        w = _DOS * decimal_pi() * f_sem
        # Banda base: condensadores del colector, de la base y entre ambos.
        if osc.tipo == "cristal":
            c_col, c_base, c_bc = crd[1], crd[0], v["C0"] + v["Cs"]
        elif osc.tipo == "colpitts":
            c_col, c_base, c_bc = v["C1"], v["C2"], cbd
        else:
            c_col = c_base = c_bc = None

        def sigma(g_: Decimal) -> Decimal:
            if rbbd is not None:
                # Con rbb, la red de _circuito_hb: rπ = β/G en la base interna.
                lin, _e = _circuito_hb(osc, rd, Transistor(**fijos), rbd, None, None, gm=g_,
                                       bd=bd, rbb=rbbd)
                return _par_dominante(lin, w)[0].re
            conductancia = _CERO
            if bd is not None:
                conductancia += g_ / bd
            if rbd is not None:
                conductancia += _UNO / rbd
            tr = Transistor(rpi=None if conductancia == 0 else _UNO / conductancia,
                            **fijos)
            p, _ = _par_dominante(_constructor(osc, rd, tr)(g_), w)
            return p.re

        def sigma_prima(delta: Decimal) -> Decimal:
            h = a.g_efectiva * delta
            return (sigma(a.g_efectiva + h) - sigma(a.g_efectiva - h)) / (_DOS * h)

        x = x_sem
        sp = sp2 = sp_df = coef_df = None
        if a is not None:
            sp = sigma_prima(Decimal("1e-10"))
            sp2 = sigma_prima(Decimal("1e-12"))
            i0, i1 = _bessel_serie(0, x), _bessel_serie(1, x)
            g = _g_relativa(x)
            dg = _dg_relativa(x)
            da = ie * i1 / i0                   # ∂I/∂x
            db = ie / vt                        # ∂I/∂vbe
            kx = sp * x                         # δx' = kx·δG
            sp_df = sp
            # Coeficientes del promediado: δI = c_v·(δvb − δve) + c_x·δx y
            # δx' = a_x·δI + b_x·δx. Con la descriptiva: c_v = I/VT, c_x = I·I1/I0,
            # a_x = σ'·x·g/VT, b_x = σ'·x·(I/VT)·g'.
            coef_df = dict(c_v=db, c_x=da, a_x=kx * g / vt, b_x=kx * ie / vt * dg)
        s_compleja = ()
        extra_verif = []
        portadoras: dict = {}
        ce_en_portadora = modelo == "balance" and not _portadora_simple
        if modelo == "balance":
            from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC

            def coeficientes(c_e: Decimal) -> dict:
                """Piezas del promediado con la portadora del balance: CB y el
                emisor con CE (∥ RE) del punto `c_e` (en la comprobación de un
                armónico, la portadora sin CB ni CE)."""
                clave = c_e if ce_en_portadora else None
                if clave in portadoras:
                    return portadoras[clave]
                nb = _NucleoBalance(osc, rd, ie, vt, bd, rbd, Transistor(**fijos),
                                    None if _portadora_simple else cbd, clave,
                                    None if clave is None else red, armonicos, puntos,
                                    cristal=crd, rbb=rbbd)
                u = nb.resuelve(x_sem, w, ie)
                x_, w_ = u[0], u[1]
                ua0 = u[2:]

                def gk(xx, ii):
                    _ua, vv, icc, media = nb.armonicos_fijos(xx, w_, ii, ua0)
                    return icc[1] * DC(vt / ii, _CERO) / vv[1], media

                gam, _k0 = gk(x_, ie)
                hx, hi = x_ * Decimal("1e-9"), ie * Decimal("1e-9")
                gxp, kxp = gk(x_ + hx, ie)
                gxm, kxm = gk(x_ - hx, ie)
                gip, kip = gk(x_, ie + hi)
                gim, kim = gk(x_, ie - hi)
                dgam_dx = (gxp - gxm) * DC(_UNO / (_DOS * hx), _CERO)
                dgam_di = (gip - gim) * DC(_UNO / (_DOS * hi), _CERO)
                dlnk_dx = (kxp.ln() - kxm.ln()) / (_DOS * hx)
                dlnk_di = (kip.ln() - kim.ln()) / (_DOS * hi)
                # rectificación: I = Is·e^{vdc/VT}·K(x, I)
                den = _UNO - ie * dlnk_di
                gc = gam * DC(ie / vt, _CERO)
                hh = nb.h(1, w_)

                def sens(d):
                    # S = dp/dG en el cruce: 1 − G·H(p) = 0 ⇒ S = −H/(G·H')
                    dw_ = w_ * d
                    hprima = (nb.h(1, w_ + dw_) - nb.h(1, w_ - dw_)) / DC(_CERO, _DOS * dw_)
                    return -hh / (gc * hprima)
                s_c = sens(Decimal("1e-10"))
                a_c = gam * DC(_UNO / vt, _CERO) + dgam_di * DC(ie / vt, _CERO)
                c_v_, c_x_ = ie / vt / den, ie * dlnk_dx / den

                def piezas_vdc():
                    """Error relativo máximo de (c_v, c_x, ∂G/∂vdc, ∂G/∂x) frente a
                    la formulación con la continua fija (`armonicos_vdc`)."""
                    escala = ie / _k0
                    hv, hx2 = vt * Decimal("1e-9"), x_ * Decimal("1e-9")
                    ivp, gvp = nb.armonicos_vdc(x_, w_, escala, hv, ua0)
                    ivm, gvm = nb.armonicos_vdc(x_, w_, escala, -hv, ua0)
                    ixp, gxp_ = nb.armonicos_vdc(x_ + hx2, w_, escala, _CERO, ua0)
                    ixm, gxm_ = nb.armonicos_vdc(x_ - hx2, w_, escala, _CERO, ua0)
                    v1p, v1m = DC(vt * (x_ + hx2), _CERO), DC(vt * (x_ - hx2), _CERO)
                    v1 = DC(vt * x_, _CERO)
                    di_dv = (ivp - ivm) / (_DOS * hv)
                    di_dx = (ixp - ixm) / (_DOS * hx2)
                    dg_dv = (gvp - gvm) / v1 * DC(_UNO / (_DOS * hv), _CERO)
                    dg_dx = (gxp_ / v1p - gxm_ / v1m) * DC(_UNO / (_DOS * hx2), _CERO)
                    esperado_dv = a_c * DC(c_v_, _CERO)
                    esperado_dx = a_c * DC(c_x_, _CERO) + dgam_dx * DC(ie / vt, _CERO)
                    return max(abs(di_dv / c_v_ - _UNO), abs(di_dx / c_x_ - _UNO),
                               (dg_dv - esperado_dv).modulus() / esperado_dv.modulus(),
                               (dg_dx - esperado_dx).modulus() / esperado_dx.modulus())
                portadoras[clave] = dict(
                    c_v=c_v_, c_x=c_x_,
                    a_x=x_ * (s_c * a_c).re, b_x=x_ * (s_c * dgam_dx * DC(ie / vt, _CERO)).re,
                    x=x_, w=w_, s=s_c, s2=sens(Decimal("1e-12")),
                    cierre=(gc * hh - DC(_UNO, _CERO)).modulus(), piezas_vdc=piezas_vdc,
                    rect_i=ie * dlnk_di)
                return portadoras[clave]

            cf = coeficientes(ced)
            x, w = cf["x"], cf["w"]
            s_compleja = (cf["s"].re, cf["s"].im)
            sp = cf["s"].re
            err_piezas = _CERO if _solo_polos else cf["piezas_vdc"]()
            extra_verif = [
                ("balance: el régimen cierra (G·H(jω) = 1)", cf["cierre"] <= Decimal("1e-25"),
                 f"|G·H − 1| = {cf['cierre']}"),
                ("balance: c_v, c_x y ∂G son los de la continua fija (otra formulación)",
                 err_piezas <= Decimal("1e-8"),
                 f"error relativo máximo {err_piezas:.3E}; I·∂lnK/∂I = {cf['rect_i']:.3E}"),
                ("balance: S = dp/dG no depende del paso",
                 abs((cf["s2"] / cf["s"] - DC(_UNO, _CERO)).modulus()) <= Decimal("1e-6"),
                 f"{cf['s']} / {cf['s2']}"),
            ]
            if armonicos > 1 and not _portadora_simple and not _solo_polos:
                # La amplitud del balance con la portadora de este CE, con su
                # truncación y su corrida de un armónico (sustituye a la
                # validez del primer armónico de la descriptiva).
                amp = amplitud_balance_armonico(
                    osc, r, i_polarizacion, beta=beta, r_base=r_base, ro=ro, cpi=cpi, cmu=cmu,
                    cb=cb, ce=ce, r_emisor=r_emisor, temperatura=temperatura,
                    armonicos=armonicos, puntos=puntos, cristal=cristal, r_bb=r_bb)
                extra_verif += [("balance (amplitud): " + t, ok, d) for t, ok, d in amp.verificacion]
                extra_verif.append((
                    "balance: la x del promediado es la de amplitud_balance_armonico",
                    abs(amp.x / x - _UNO) <= Decimal("1e-20"), f"{x} / {amp.x}"))
            if armonicos > 1 and not _portadora_simple and a is not None and not _solo_polos:
                # Sin descriptiva del squegging del cristal no hay este segundo camino.
                uno = estabilidad_amplitud(
                    osc, r, i_polarizacion, ce, cb=cb, r_base=r_base, beta=beta, ro=ro, cpi=cpi,
                    cmu=cmu, r_emisor=r_emisor, temperatura=temperatura, barrido_ce=barrido_ce,
                    modelo="balance", armonicos=1, puntos=64, _portadora_simple=True, r_bb=r_bb)
                desc = estabilidad_amplitud(
                    osc, r, i_polarizacion, ce, cb=cb, r_base=r_base, beta=beta, ro=ro, cpi=cpi,
                    cmu=cmu, r_emisor=r_emisor, temperatura=temperatura, barrido_ce=barrido_ce,
                    r_bb=r_bb)
                igual = ((uno.ce_critica is None) == (desc.ce_critica is None)) and (
                    uno.ce_critica is None
                    or abs(uno.ce_critica / desc.ce_critica - _UNO) <= Decimal("1e-6"))
                extra_verif.append((
                    "balance con un armónico y la portadora sin CB ni CE = descriptiva",
                    igual, f"CE_crít: {uno.ce_critica} / {desc.ce_critica} F"))
        else:
            def coeficientes(_c_e: Decimal) -> dict:
                return coef_df
        cf = coeficientes(ced)

        def efectivos(k: dict) -> tuple:
            """(c_v, c_x) de δI con rbb (gate CI9-53): la corriente de base δI/β
            pasa por rbb, δv_bi = δvb − rbb·δI/β, así que
            δI = (c_v·(δvb − δve) + c_x·δx)/(1 + c_v·rbb/β)."""
            if rbbd is None or bd is None:
                return k["c_v"], k["c_x"]
            fac = _UNO + k["c_v"] * rbbd / bd
            return k["c_v"] / fac, k["c_x"] / fac

        def matriz(c_e: Decimal, k: dict) -> list:
            # Filas de N = M⁻¹·A. Con `cb` los estados son (vc, vb, ve, x);
            # sin `cb` (o en el Hartley: base y colector a la toma por L2 y L1)
            # la base es fija y quedan (ve, x).
            # δI = c_v·(δvb − δve) + c_x·δx y δx' = a_x·δI + b_x·δx. Con la
            # descriptiva: c_v = I/VT, c_x = I·I1/I0, a_x = σ'·x·g/VT,
            # b_x = σ'·x·(I/VT)·g'.
            c_v, c_x = efectivos(k)
            a_x, b_x = k["a_x"], k["b_x"]
            if c_bc is None:
                d_i = [-c_v, c_x]                       # δI sobre (ve, x)
                fila_e = [c / (alfa * c_e) for c in d_i]
                if red is not None:
                    fila_e[0] -= _UNO / (red * c_e)
                fila_x = [a_x * c for c in d_i]
                fila_x[1] += b_x
                return [fila_e, fila_x]
            d_i = [_CERO, c_v, -c_v, c_x]               # δI sobre (vc, vb, ve, x)
            fc = [-c for c in d_i]
            fc[0] -= _UNO / rd
            fb = [-(c / bd if bd is not None else _CERO) for c in d_i]
            if rbd is not None:
                fb[1] -= _UNO / rbd
            m11, m12, m22 = c_col + c_bc, -c_bc, c_base + c_bc
            det_m = m11 * m22 - m12 * m12
            f_c = [(m22 * p - m12 * q) / det_m for p, q in zip(fc, fb)]
            f_b = [(-m12 * p + m11 * q) / det_m for p, q in zip(fc, fb)]
            fila_e = [c / (alfa * c_e) for c in d_i]
            if red is not None:
                fila_e[2] -= _UNO / (red * c_e)
            fila_x = [a_x * c for c in d_i]
            fila_x[3] += b_x
            return [f_c, f_b, fila_e, fila_x]

        def decide(c_e: Decimal, k: dict) -> bool | None:
            return _hurwitz(_caracteristico(matriz(c_e, k)))

        def max_re(c_e: Decimal, k: dict) -> Decimal:
            coef_ = _caracteristico(matriz(c_e, k))
            return max(p.re for p in durand_kerner_roots(
                make_polynomial(tuple(reversed(coef_)))).roots)

        coef = _caracteristico(matriz(ced, cf))
        hurwitz = _hurwitz(coef)
        poli = make_polynomial(tuple(reversed(coef)))
        rr = durand_kerner_roots(poli)
        polos = tuple(rr.roots)
        if _solo_polos:
            return EstabilidadAmplitud(
                tipo=osc.tipo, ce=ced, estable=None, polos=polos, coeficientes=tuple(coef),
                ce_critica=None, sigma_prima=sp, x=x, modelo=modelo, sensibilidad=s_compleja)
        max_re_ced = max(p.re for p in polos)
        max_mod = max(p.modulus() for p in polos)

        # Cambio de estabilidad en CE: rejilla logarítmica y bisección con las
        # piezas de la portadora de la llamada (fijas).
        lo_ce, hi_ce = (_positivo(c, "CE del barrido") for c in barrido_ce)
        rejilla = [lo_ce * (hi_ce / lo_ce) ** (Decimal(k) / Decimal(60))
                   for k in range(61)]
        decisiones = [decide(c, cf) for c in rejilla]
        ce_crit = None
        for k in range(60):
            d0, d1 = decisiones[k], decisiones[k + 1]
            if d0 is None or d1 is None or d0 == d1:
                continue
            bajo, alto = rejilla[k], rejilla[k + 1]
            for _ in range(200):
                medio = (bajo * alto).sqrt()
                if decide(medio, cf) == d0:
                    bajo = medio
                else:
                    alto = medio
                if alto / bajo - _UNO <= Decimal("1e-25"):
                    break
            ce_crit = (bajo * alto).sqrt()
            break
        refino = []
        if ce_en_portadora and ce_crit is not None:
            # Con CE en la portadora las piezas dependen del CE: secante sobre
            # máx Re(λ)(CE), con la portadora de cada punto, desde la bisección.
            c0, c1 = ce_crit, ce_crit * Decimal("1.001")
            f0_, f1_ = max_re(c0, coeficientes(c0)), max_re(c1, coeficientes(c1))
            convergio = False
            for _ in range(30):
                if f1_ == f0_:
                    break
                c2 = c1 - f1_ * (c1 - c0) / (f1_ - f0_)
                if not lo_ce <= c2 <= hi_ce:
                    break
                c0, f0_ = c1, f1_
                c1 = c2
                if abs(c1 / c0 - _UNO) <= Decimal("1e-12"):
                    convergio = True
                    break
                f1_ = max_re(c1, coeficientes(c1))
            ce_fijo, ce_crit = ce_crit, c1 if convergio else None
            if ce_crit is not None:
                d_bajo = decide(ce_crit * (_UNO - Decimal("1e-6")),
                                coeficientes(ce_crit * (_UNO - Decimal("1e-6"))))
                d_alto = decide(ce_crit * (_UNO + Decimal("1e-6")),
                                coeficientes(ce_crit * (_UNO + Decimal("1e-6"))))
                refino.append((
                    "con la portadora de cada CE, la estabilidad cambia en CE_crít (±1e-6)",
                    d_bajo is not None and d_alto is not None and d_bajo != d_alto,
                    f"CE_crít = {ce_crit} F (con las piezas fijas de la llamada: {ce_fijo} F)"))
            else:
                refino.append(("la secante del umbral con CE en la portadora converge", False,
                               f"desde {ce_fijo} F"))
        re = vt / ie
        z_ce = _UNO / (w * ced)
        tol = Decimal("1e-6")
        con_amplitud_balance = ce_en_portadora and armonicos > 1
        base = [] if a is None else [
            fila for fila in a.verificacion
            if not (con_amplitud_balance and fila[0].startswith("la aproximación de primer armónico"))]
        verificacion = base + extra_verif + refino + ([] if sp_df is None else [
            ("dσ/dG no depende del paso de la diferencia centrada",
             abs(sp2 / sp_df - _UNO) <= tol, f"{sp_df} / {sp2} 1/(s·S)")]) + [
            ("Routh-Hurwitz y las raíces dicen lo mismo",
             hurwitz is not None and hurwitz == (max_re_ced < 0),
             f"Hurwitz: {hurwitz}; máx Re(λ) = {max_re_ced} 1/s"),
            ("los polos del promediado son lentos frente a la portadora (|λ| ≤ ω/10)",
             max_mod <= w / 10, f"máx |λ| = {max_mod} 1/s; ω = {w} rad/s"),
        ]
        if not ce_en_portadora:
            # Con el balance, CE y CB están en la red de la portadora.
            verificacion.append((
                "el emisor está a masa de señal (1/(ωCE) ≤ re/10)",
                z_ce <= re / 10, f"1/(ωCE) = {z_ce} Ω; re = {re} Ω"))
            if cbd is not None:
                verificacion.append((
                    "CB es un corto en la portadora (1/(ωCB) ≤ ωL/10)",
                    _UNO / (w * cbd) <= w * v["L"] / 10,
                    f"1/(ωCB) = {_UNO / (w * cbd)} Ω; ωL = {w * v['L']} Ω"))
        if rbbd is not None:
            # En banda base rbb solo lleva δI/β; Cπ y Cμ detrás de rbb son rápidos.
            c_rb = (fijos["cpi"] or _CERO) + (fijos["cmu"] or _CERO)
            verificacion.append((
                "banda base: rbb·(Cπ + Cμ) rápido frente a los polos (|λ|·rbb·(Cπ + Cμ) ≤ 1e-2)",
                max_mod * rbbd * c_rb <= Decimal("1e-2"),
                f"|λ|·rbb·(Cπ + Cμ) = {max_mod * rbbd * c_rb:.3E}"))
        if osc.tipo == "cristal":
            # En banda base la rama Ls–Rs–Cs es Cs: |λ|·Rs·Cs y |λ|²·Ls·Cs pequeños.
            q_rs, q_ls = max_mod * crd[2] * v["Cs"], max_mod * max_mod * v["Ls"] * v["Cs"]
            verificacion.append((
                "banda base: la rama del cristal es Cs (|λ|·Rs·Cs y |λ|²·Ls·Cs ≤ 1e-3)",
                q_rs <= Decimal("1e-3") and q_ls <= Decimal("1e-3"),
                f"|λ|·Rs·Cs = {q_rs:.3E}; |λ|²·Ls·Cs = {q_ls:.3E}"))
        if c_bc is None:
            # traza = 0: CE = (c_v/α + 1/RE)/(a_x·c_x + b_x); hace falta det > 0:
            # −c_v·b_x/α > (a_x·c_x + b_x)/RE (con la descriptiva: la forma de CI9-43).
            # Con CE en la portadora, con las piezas de la portadora de CE_crít.
            k_ = cf if ce_crit is None else coeficientes(ce_crit)
            cv_, cx_ = efectivos(k_)
            k_g = k_["a_x"] * cx_ + k_["b_x"]
            cerrado = (cv_ / alfa + (_CERO if red is None else _UNO / red)) / k_g \
                if k_g > 0 else None
            if red is not None and cerrado is not None:
                det_ok = -cv_ * k_["b_x"] / alfa > k_g / red
                cerrado = cerrado if det_ok else None
            verificacion.append((
                "sin CB, el umbral de la bisección es el de la forma cerrada",
                (cerrado is None and ce_crit is None) or (
                    cerrado is not None and ce_crit is not None
                    and abs(ce_crit / cerrado - _UNO) <= tol),
                f"bisección: {ce_crit} F; cerrada: {cerrado} F"))
        validos = all(ok for _t, ok, _d in verificacion)
        estable = hurwitz if validos else None
        supuestos = (() if a is None else tuple(a.supuestos)) + (
            "envolvente promediada: δx' = σ'·x·δG, σ del par dominante lineal",
            ("banda base con L en corto; CB, C1, C2, RB, R y CE como en el montaje"
             if osc.tipo == "colpitts" else
             "banda base con L1 y L2 en corto: base y colector fijos; solo CE"
             if osc.tipo == "hartley" else
             "banda base del Pierce: Ls en corto y Rs despreciable (el cristal es C0 + Cs "
             "de la base al colector); C1, C2, RB, R y CE como en el montaje"),
            "I es la corriente media de colector del régimen; I_E = I/α",
        ) + (() if red is None else (
            "emisor por RE ∥ CE a tensión fija (sin fuente de corriente)",)) + (
            () if rbbd is None else (
                f"rbb = {rbbd} Ω hasta la base interna; en banda base lleva la corriente "
                "de base δI/β: δI = (c_v·(δvb − δve) + c_x·δx)/(1 + c_v·rbb/β)",))
        pasos = (
            ("SOLVE", "sistema promediado", "M·y' = A·y, y = (vc, vb, ve, x)",
             "det(sI − N) = " + " + ".join(f"{c}·s^{k}" for k, c in enumerate(coef)),
             "Faddeev-LeVerrier"),
            ("CHECK", "Routh-Hurwitz", "primera columna > 0",
             "estable" if hurwitz else "squegging" if hurwitz is False else "indeciso",
             "segundo camino: raíces"),
        )
        if modelo == "balance":
            supuestos = supuestos + (
                f"balance armónico ({armonicos} armónicos): x, γ(x, I) = Ic1·VT/(I·V1) y "
                "K(x, I) = ⟨e^{vbe_ac/VT}⟩ de la forma de onda resuelta; δx'/x = Re(S·δG)",)
        return EstabilidadAmplitud(
            tipo=osc.tipo, ce=ced, estable=estable, polos=polos,
            coeficientes=tuple(coef), ce_critica=ce_crit, sigma_prima=sp, x=x,
            verificacion=tuple(verificacion), pasos=pasos, supuestos=supuestos,
            modelo=modelo, sensibilidad=s_compleja)


# ---------------------------------------------------------------------------
# Pierce: tasa de crecimiento en transitorio
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Crecimiento:
    gm: Decimal
    gm_critica: Decimal
    sigma_polo: Decimal
    sigma_trapezoidal: Decimal
    sigma_medida: Decimal
    f_polo: Decimal
    f_trapezoidal: Decimal
    f_medida: Decimal
    verificacion: tuple = ()


def _picos(t: tuple, v: tuple) -> list:
    """Máximos locales con interpolación parabólica: `[(t, v)]`."""
    out = []
    for k in range(1, len(v) - 1):
        if v[k] > v[k - 1] and v[k] >= v[k + 1] and v[k] > 0:
            h = t[k + 1] - t[k]
            den = v[k - 1] - _DOS * v[k] + v[k + 1]
            if den == 0:
                out.append((t[k], v[k]))
                continue
            d = (v[k - 1] - v[k + 1]) / (_DOS * den)
            out.append((t[k] + d * h,
                        v[k] - (v[k - 1] - v[k + 1]) * d / Decimal(4)))
    return out


def _ajuste_lineal(xs: list, ys: list) -> Decimal:
    n = Decimal(len(xs))
    mx = sum(xs, _CERO) / n
    my = sum(ys, _CERO) / n
    sxx = sum(((x - mx) ** 2 for x in xs), _CERO)
    sxy = sum(((x - mx) * (y - my) for x, y in zip(xs, ys)), _CERO)
    return sxy / sxx


def crecimiento_pierce(osc: Oscilador, pierce: tuple, rs, *, factor="2",
                       ciclos: int = 150, por_ciclo: int = 200,
                       descarte: int = 30) -> Crecimiento:
    """Tasa de crecimiento del Pierce: transitorio F8-L frente al polo."""
    from academic_core.domain.engineering.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    if not isinstance(osc, Oscilador) or osc.tipo != "cristal":
        raise EntradaInvalida("se esperaba un cristal del dominio")
    with con_precision():
        w0 = _DOS * decimal_pi() * osc.f0
        gm_c, _f, _ppm, motivo = _pierce(osc, pierce, rs, w0)
        if gm_c is None:
            raise EntradaInvalida(motivo)
        c1, c2, rr = (Decimal(str(x)) for x in pierce)
        rsd = _positivo(rs, "Rs")
        gm = gm_c * _positivo(factor, "factor")
        p, _ = _par_dominante(_circuito_pierce(osc, c1, c2, rr, rsd, gm), w0)
        f_p = p.im / (_DOS * decimal_pi())
        h = _UNO / (f_p * Decimal(por_ciclo))
        # Polo discreto de la trapezoidal: z = (1 + p·h/2)/(1 − p·h/2).
        a, b = p.re * h / _DOS, p.im * h / _DOS
        modulo2 = ((_UNO + a) ** 2 + b ** 2) / ((_UNO - a) ** 2 + b ** 2)
        sigma_tr = modulo2.ln() / (_DOS * h)
        from academic_core.domain.engineering.math.trig import decimal_atan2
        f_tr = (decimal_atan2(b, _UNO + a) + decimal_atan2(b, _UNO - a)) / (
            h * _DOS * decimal_pi())
        circ = _circuito_pierce(osc, c1, c2, rr, rsd, gm)
        # Condición inicial: corriente en la rama motional y condensadores
        # descargados, salvo C0 (C3), que cierra el lazo C1-C0-C2 y queda
        # determinado por los otros dos (fijarlo también sobredetermina).
        for comp in circ.components:
            t = comp.type.upper()
            if t == "L":
                comp.parameters["ic"] = Quantity(Decimal("1e-6"), parse_unit("A"))
            elif t == "C" and comp.ref.upper() != "C3":
                comp.parameters["ic"] = Quantity(_CERO, parse_unit("V"))
        res = solve_transient(circ, TransientConfig(
            "TR", h * Decimal(ciclos * por_ciclo), h, h, h,
            Decimal("1e-6"), Decimal("1e-12"), False))
        if res.status != TransientStatus.COMPLETED:
            raise EntradaInvalida(f"el transitorio no terminó: {res.status.value}")
        picos = _picos(res.times, res.node_trajectory("a"))[descarte:]
        if len(picos) < 20:
            raise EntradaInvalida("pocos picos para medir el crecimiento")
        sigma = _ajuste_lineal([t for t, _v in picos], [v.ln() for _t, v in picos])
        f_med = Decimal(len(picos) - 1) / (picos[-1][0] - picos[0][0])
        verificacion = (
            ("la tasa de crecimiento medida es la del polo (trapezoidal)",
             abs(sigma / sigma_tr - _UNO) <= Decimal("1e-3"),
             f"medida: {sigma} 1/s; polo: {p.re} 1/s; trapezoidal: {sigma_tr} 1/s"),
            ("la frecuencia medida es la del polo (trapezoidal)",
             abs(f_med / f_tr - _UNO) <= Decimal("1e-5"),
             f"medida: {f_med} Hz; polo: {f_p} Hz; trapezoidal: {f_tr} Hz"),
        )
        return Crecimiento(gm=gm, gm_critica=gm_c, sigma_polo=p.re,
                           sigma_trapezoidal=sigma_tr, sigma_medida=sigma,
                           f_polo=f_p, f_trapezoidal=f_tr, f_medida=f_med,
                           verificacion=verificacion)


# ---------------------------------------------------------------------------
# Balance armónico del Colpitts (gate CI9-47 §2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AmplitudBalance:
    x: Decimal                      # V1/VT de la fundamental de vbe
    v_base: Decimal                 # V1 (V)
    f: Decimal                      # Hz
    armonicos: tuple                # (n, V_n complejo (V), |V_n|/V1)
    g_compleja: tuple               # (Re, Im) de Ic1/V1 (S)
    x_descriptiva: Decimal          # la de `amplitud_estabilizada` (red sin CB ni CE)
    f_descriptiva: Decimal
    residuo: Decimal                # máx_n |V_n − H_n·Ic_n| / V1
    rectificacion: Decimal          # ⟨e^{vbe_ac/VT}⟩ con la forma de onda resuelta
    verificacion: tuple = ()
    supuestos: tuple = ()


def _circuito_hb(osc: Oscilador, rd: Decimal, tr: Transistor, rbd, cb, ce,
                 gm: Decimal | None = None, bd: Decimal | None = None,
                 re_: Decimal | None = None, cristal: tuple | None = None,
                 rbb: Decimal | None = None) -> tuple:
    """Red lineal del balance armónico y el nudo de emisor.

    Colpitts: L del colector a la base (en serie con `cb` si la hay), C1, C2,
    R y `r_base` de la base a masa. Hartley: L2 de la base a la toma, L1 del
    colector a la toma (con M en T), C de base a colector, R; la toma es masa.
    Cristal (Pierce con BJT): el resonador (C0 ∥ Ls–Rs–Cs) de la base al
    colector, `cristal = (C1, C2, Rs)` con C1 en la base (entrada) y C2 en el
    colector (salida), y R en el colector.
    Con `ce` el emisor es un nudo con CE a masa. Los parásitos van referidos
    al emisor. Con `gm`, la transconductancia lineal gm·vbe y la corriente de
    base gm·vbe/β (para la comprobación de polos).
    Con `rbb` (resistencia de base, gate CI9-52) el transistor ve la base
    interna `bi` (`_base(rbb)`), unida a la base exterior `b` por `rbb`: la
    exponencial, la inyección de base, Cπ y Cμ van a `bi`."""
    from .osciladores_rf import _comp
    v = _valores(osc)
    e = "0" if ce is None else "e"
    bi = _base(rbb)
    c = Circuit("hb")
    if osc.tipo == "colpitts":
        if cb is None:
            _comp(c, "L1", "L", v["L"], "H", {"1": "b", "2": "c"})
        else:
            _comp(c, "L1", "L", v["L"], "H", {"1": "m", "2": "c"})
            _comp(c, "C3", "C", cb, "F", {"1": "m", "2": "b"})
        _comp(c, "C2", "C", v["C2"], "F", {"1": "b", "2": "0"})
        _comp(c, "C1", "C", v["C1"], "F", {"1": "c", "2": "0"})
    elif osc.tipo == "cristal":
        if cb is not None:
            raise EntradaInvalida("en el Pierce el cristal no deja pasar continua: no hay CB")
        c_ent, c_sal, rs_ = cristal
        _comp(c, "C3", "C", v["C0"], "F", {"1": "b", "2": "c"})
        _comp(c, "L1", "L", v["Ls"], "H", {"1": "b", "2": "x"})
        _comp(c, "R4", "R", rs_, "Ω", {"1": "x", "2": "y"})
        _comp(c, "C5", "C", v["Cs"], "F", {"1": "y", "2": "c"})
        _comp(c, "C2", "C", c_ent, "F", {"1": "b", "2": "0"})
        _comp(c, "C1", "C", c_sal, "F", {"1": "c", "2": "0"})
    else:
        if cb is not None:
            raise EntradaInvalida("en el Hartley la base va a la toma por L2: no hay CB")
        m = v.get("M", _CERO)
        toma = "x" if m != 0 else "0"
        _comp(c, "L2", "L", v["L2"] + m, "H", {"1": "b", "2": toma})
        _comp(c, "L1", "L", v["L1"] + m, "H", {"1": "c", "2": toma})
        if m != 0:
            _comp(c, "L3", "L", -m, "H", {"1": "x", "2": "0"})
        _comp(c, "C1", "C", v["C"], "F", {"1": "b", "2": "c"})
    _comp(c, "R1", "R", rd, "Ω", {"1": "c", "2": "0"})
    if rbd is not None:
        _comp(c, "R2", "R", rbd, "Ω", {"1": "b", "2": "0"})
    if ce is not None:
        _comp(c, "C4", "C", ce, "F", {"1": "e", "2": "0"})
        if re_ is not None:
            _comp(c, "R3", "R", re_, "Ω", {"1": "e", "2": "0"})
    if tr.ro is not None:
        _comp(c, "R8", "R", tr.ro, "Ω", {"1": "c", "2": e})
    if rbb is not None:
        _comp(c, "R9", "R", rbb, "Ω", {"1": "b", "2": bi})
    if tr.cpi is not None:
        _comp(c, "C7", "C", tr.cpi, "F", {"1": bi, "2": e})
    if tr.cmu is not None:
        _comp(c, "C8", "C", tr.cmu, "F", {"1": bi, "2": "c"})
    if gm is not None:
        c.add(Component("G1", "G", Quantity(gm, parse_unit("S")), {"+": e, "-": "c"},
                        {"cp": bi, "cn": e}))
        if bd is not None:
            _comp(c, "R7", "R", bd / gm, "Ω", {"1": bi, "2": e})
    return c, e


def _base(rbb) -> str:
    """Nudo de la base que ve el transistor: `bi` con resistencia de base."""
    return "b" if rbb is None else "bi"


class _NucleoBalance:
    """Red, H(jnω), corrientes de la exponencial y los dos solucionadores
    (armónicos a x y ω fijos; todo junto) del balance armónico."""

    def __init__(self, osc, rd, ie, vt, bd, rbd, tr, cbd, ced, red_, armonicos, puntos,
                 cristal=None, rbb=None):
        from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
        self.DC = DC
        self.osc, self.rd, self.ie, self.vt, self.bd, self.rbd, self.tr = osc, rd, ie, vt, bd, rbd, tr
        self.cbd, self.ced, self.red_ = cbd, ced, red_
        self.n, self.m = armonicos, puntos
        circuito, self.emisor = _circuito_hb(osc, rd, tr, rbd, cbd, ced, re_=red_,
                                             cristal=cristal, rbb=rbb)
        self.base, self.rbb = _base(rbb), rbb
        self.red = MnaS(circuito)
        self.inv_b = _CERO if bd is None else _UNO / bd
        self.pi2 = _DOS * decimal_pi()
        self.cache: dict = {}
        self.tablas: dict = {}

    def h(self, n, w):
        """H(s) con s = j·n·ω, o con `n` complejo: s = n (para dH/ds)."""
        DC = self.DC
        s_ = n if isinstance(n, DC) else DC(_CERO, Decimal(n) * w)
        clave = (s_.re, s_.im)
        if clave not in self.cache:
            b_ = self.base
            rc = self.red.resuelve(s_, corrientes=(("c", self.emisor, _UNO),))
            rb = self.red.resuelve(s_, corrientes=((b_, self.emisor, _UNO),))
            hc, hb = rc[b_] - rc[self.emisor], rb[b_] - rb[self.emisor]
            self.cache[clave] = hc + hb * DC(self.inv_b, _CERO)
        return self.cache[clave]

    def _rejilla(self, m):
        if m not in self.tablas:
            ang = [self.pi2 * k / m for k in range(m)]
            self.tablas[m] = [[(decimal_cos(n * t), decimal_sin(n * t)) for t in ang]
                              for n in range(self.n + 1)]
        return self.tablas[m]

    def exponencial(self, v, m=None):
        m = m or self.m
        cs = self._rejilla(m)
        e = []
        for k in range(m):
            vb = sum((vn.re * cs[n][k][0] - vn.im * cs[n][k][1]
                      for n, vn in enumerate(v) if n >= 1), _CERO)
            e.append((vb / self.vt).exp())
        return e, cs

    def corrientes(self, v, ie, m=None):
        """(Ic_n para n = 1..N, ⟨e^{vbe_ac/VT}⟩) con la corriente media `ie`."""
        m = m or self.m
        e, cs = self.exponencial(v, m)
        media = sum(e, _CERO) / m
        salida = [None]
        for n in range(1, self.n + 1):
            re_ = sum((e[k] * cs[n][k][0] for k in range(m)), _CERO)
            im_ = -sum((e[k] * cs[n][k][1] for k in range(m)), _CERO)
            salida.append(self.DC(_DOS * ie * re_ / (m * media), _DOS * ie * im_ / (m * media)))
        return salida, media

    def _v(self, x, u_arm):
        DC = self.DC
        return [None, DC(x * self.vt, _CERO)] + [DC(u_arm[2 * k], u_arm[2 * k + 1])
                                                 for k in range(self.n - 1)]

    @staticmethod
    def _lineal(a_, b_):
        n_ = len(b_)
        mtx = [fila[:] + [b_[i]] for i, fila in enumerate(a_)]
        for col in range(n_):
            piv = max(range(col, n_), key=lambda i: abs(mtx[i][col]))
            if mtx[piv][col] == 0:
                raise EntradaInvalida("el jacobiano del balance armónico es singular")
            mtx[col], mtx[piv] = mtx[piv], mtx[col]
            for i in range(col + 1, n_):
                fct = mtx[i][col] / mtx[col][col]
                for k in range(col, n_ + 1):
                    mtx[i][k] -= fct * mtx[col][k]
        sol = [_CERO] * n_
        for i in range(n_ - 1, -1, -1):
            sol[i] = (mtx[i][n_] - sum((mtx[i][k] * sol[k] for k in range(i + 1, n_)), _CERO)) \
                / mtx[i][i]
        return sol

    def _newton(self, u, residuo, escala, pasos=80):
        norma = lambda r_: max((abs(z) for z in r_), default=_CERO)  # noqa: E731
        r_u = residuo(u)
        for _ in range(pasos):
            if norma(r_u) <= Decimal("1e-38"):
                return u
            cols = []
            for k in range(len(u)):
                paso = escala(u, k) * Decimal("1e-15")
                up = u[:]
                up[k] += paso
                cols.append([(rp - r0) / paso for rp, r0 in zip(residuo(up), r_u)])
            jac = [[cols[k][i] for k in range(len(u))] for i in range(len(u))]
            du = self._lineal(jac, [-z for z in r_u])
            lam = _UNO
            for _k in range(40):
                cand = [ui + lam * di for ui, di in zip(u, du)]
                if cand[0] > 0 or len(u) != 2 * self.n:
                    r_c = residuo(cand)
                    if norma(r_c) < norma(r_u):
                        break
                lam /= 2
            else:
                raise EntradaInvalida("el balance armónico no mejora el residuo")
            u, r_u = cand, r_c
        if norma(r_u) <= Decimal("1e-38"):
            return u
        raise EntradaInvalida(f"el balance armónico no converge en {pasos} pasos de Newton")

    def armonicos_fijos(self, x, w, ie, u_arm):
        """V2…VN (y Ic, K) con x, ω e I fijos: Newton sobre los armónicos."""
        if self.n == 1:
            v = self._v(x, [])
            ic, media = self.corrientes(v, ie)
            return [], v, ic, media

        def residuo(ua):
            v = self._v(x, ua)
            ic, _m = self.corrientes(v, ie)
            out = []
            for n in range(2, self.n + 1):
                f_n = v[n] - self.h(n, w) * ic[n]
                out += [f_n.re / self.vt, f_n.im / self.vt]
            return out
        ua = self._newton(list(u_arm), residuo, lambda _u, _k: self.vt * x)
        v = self._v(x, ua)
        ic, media = self.corrientes(v, ie)
        return ua, v, ic, media

    def armonicos_vdc(self, x, w, escala, dv, u_arm):
        """(I media, Ic1) con x, ω y la continua de vbe fijas (no la corriente).

        ic(θ) = escala·e^{(dv + vbe_ac)/VT}, sin normalizar la media: otra
        formulación que la de `armonicos_fijos` (que fija I y deja libre la
        continua), para comprobar las piezas del promediado."""
        factor = escala * (dv / self.vt).exp()

        def ics(ua):
            v = self._v(x, ua)
            ic, media = self.corrientes(v, _UNO)
            k = factor * media                      # ⟨ic⟩
            return v, [None] + [z * self.DC(k, _CERO) for z in ic[1:]], k

        def residuo(ua):
            v, ic, _k = ics(ua)
            out = []
            for n in range(2, self.n + 1):
                f_n = v[n] - self.h(n, w) * ic[n]
                out += [f_n.re / self.vt, f_n.im / self.vt]
            return out
        ua = list(u_arm) if self.n == 1 else self._newton(
            list(u_arm), residuo, lambda _u, _k: self.vt * x)
        _v, ic, k = ics(ua)
        return k, ic[1]

    def resuelve(self, x0, w0, ie):
        """(x, ω, V2…VN) con todo libre: Newton global."""
        def residuo(u):
            v = self._v(u[0], u[2:])
            ic, _m = self.corrientes(v, ie)
            out = []
            for n in range(1, self.n + 1):
                f_n = v[n] - self.h(n, u[1]) * ic[n]
                out += [f_n.re / self.vt, f_n.im / self.vt]
            return out
        u = [x0, w0] + [_CERO] * (2 * (self.n - 1))
        return self._newton(u, residuo, lambda u_, k: abs(u_[k]) if k < 2 else self.vt * u_[0])


def _cristal_dominio(cristal) -> tuple | None:
    """`(C1, C2, Rs)` del Pierce validado, o `None`."""
    if cristal is None:
        return None
    if not (isinstance(cristal, (tuple, list)) and len(cristal) == 3):
        raise EntradaInvalida("cristal = (C1, C2, Rs)")
    with con_precision():
        return (_positivo(cristal[0], "C1"), _positivo(cristal[1], "C2"),
                _positivo(cristal[2], "Rs"))


def _descriptiva_cristal(osc: Oscilador, rd: Decimal, tr: Transistor, rbd, bd, ie: Decimal,
                        cristal: tuple, temperatura="300.15", rbb=None) -> tuple:
    """(x, f) del primer armónico del Pierce con BJT, emisor a masa de señal.

    G = gm crítica de la red lineal con rπ = β/G: bisección sobre la parte
    real del par dominante (otro camino que el Newton del balance); luego
    x de g(x) = G/gm0."""
    vt = tension_termica(temperatura)
    gm0 = ie / vt
    w0 = _DOS * decimal_pi() * osc.f0

    def polo(g_):
        lin, _e = _circuito_hb(osc, rd, tr, rbd, None, None, gm=g_, bd=bd, cristal=cristal,
                               rbb=rbb)
        return _par_dominante(lin, w0)[0]
    if polo(gm0).re <= 0:
        raise EntradaInvalida(f"no arranca: con gm del punto Q = {gm0} S el par dominante "
                              "no cruza a Re > 0")
    bajo, alto = _CERO, gm0
    for _ in range(200):
        medio = (bajo + alto) / 2
        if polo(medio).re < 0:
            bajo = medio
        else:
            alto = medio
        if alto - bajo <= Decimal("1e-30") * alto:
            break
    g = (bajo + alto) / 2
    w_c = polo(g).im
    objetivo = g / gm0
    xb, xa = _CERO, Decimal(1)
    while _g_relativa(xa) > objetivo:
        xa *= 2
        if xa > Decimal(4000):
            raise EntradaInvalida("la amplitud no queda acotada")
    for _ in range(250):
        xm = (xb + xa) / 2
        if _g_relativa(xm) > objetivo:
            xb = xm
        else:
            xa = xm
        if xa - xb <= Decimal("1e-40") * xa:
            break
    return (xb + xa) / 2, w_c / (_DOS * decimal_pi())


def amplitud_balance_armonico(osc: Oscilador, r, i_polarizacion, *, beta=None,
                              r_base=None, ro=None, cpi=None, cmu=None, cb=None, ce=None,
                              r_emisor=None, temperatura="300.15", armonicos: int = 6,
                              puntos: int = 128, cristal: tuple | None = None,
                              verifica_truncacion: bool = True, r_bb=None) -> AmplitudBalance:
    """Amplitud y frecuencia del Colpitts, del Hartley o del Pierce por balance armónico.

    La función descriptiva (`amplitud_estabilizada`) supone vbe sinusoidal.
    Aquí vbe(θ) = Re Σ_{n=1..N} V_n·e^{jnθ} (V_1 real: referencia de fase) e
    ic(θ) = I·e^{vbe/VT}/⟨e^{vbe/VT}⟩ (corriente media fijada por la
    polarización), con la corriente de base ic/β. La red lineal
    (`_circuito_hb`: la del dominio, más CB en serie con L en el Colpitts y
    CE (∥ RE) en el emisor si se dan) da V_n = H(jnω)·Ic_n, con
    H = H_c + H_b/β (inyecciones de colector y de base hacia el emisor,
    vbe = vb − ve). Newton global sobre (x, ω, V2…VN) desde la descriptiva,
    con paso amortiguado (en el Hartley los armónicos son fuertes).

    Ve la componente en cuadratura que los armónicos dan a Ic1 (efecto
    Groszkowski), que la función descriptiva no ve (gate CI9-46 §1).

    Cristal (`osc.tipo == "cristal"`): Pierce con BJT, el resonador de la base
    al colector y `cristal = (C1, C2, Rs)` (C1 en la base, C2 en el colector,
    Rs del resonador). La descriptiva de partida es la del primer armónico
    con la red lineal del Pierce: G = gm crítica con rπ = β/G (bisección
    sobre la parte real del par dominante) y G(x) = G (emisor a masa de
    señal).

    `r_bb` (gate CI9-52): resistencia de base del transistor, entre la base
    exterior y la interna (la de la exponencial, Cπ y Cμ). Desde el CI9-53 la
    descriptiva de partida también la tiene, y con un armónico sin CB ni CE
    se vuelve a exigir que el balance sea la descriptiva."""
    if not isinstance(osc, Oscilador) or osc.tipo not in ("colpitts", "hartley", "cristal"):
        raise EntradaInvalida("el balance armónico es para el Colpitts, el Hartley o el cristal")
    if (osc.tipo == "cristal") != (cristal is not None):
        raise EntradaInvalida("cristal = (C1, C2, Rs) va con un cristal del dominio, y solo con él")
    if not (isinstance(armonicos, int) and 1 <= armonicos <= 20):
        raise EntradaInvalida("armónicos: entero de 1 a 20")
    if not (isinstance(puntos, int) and puntos >= 4 * armonicos + 8 and puntos % 2 == 0):
        raise EntradaInvalida("puntos: par y ≥ 4·armónicos + 8")
    a = None if cristal is not None else amplitud_estabilizada(
        osc, r, i_polarizacion, beta=beta, r_base=r_base, ro=ro, cpi=cpi, cmu=cmu,
        temperatura=temperatura, r_bb=r_bb)
    with con_precision():
        rd = _positivo(r, "R")
        ie = _positivo(i_polarizacion, "I")
        vt = tension_termica(temperatura)
        crd = _cristal_dominio(cristal)
        bd = None if beta in (None, "") else _positivo(beta, "β")
        rbd = None if r_base in (None, "") else _positivo(r_base, "R base")
        cbd = None if cb in (None, "") else _positivo(cb, "CB")
        ced = None if ce in (None, "") else _positivo(ce, "CE")
        red_ = None if r_emisor in (None, "") else _positivo(r_emisor, "RE")
        if red_ is not None and ced is None:
            raise EntradaInvalida("RE va en paralelo con CE: falta CE")
        rbbd = None if r_bb in (None, "") else _positivo(r_bb, "rbb")
        tr = Transistor(ro=None if ro in (None, "") else _positivo(ro, "ro"),
                        cpi=None if cpi in (None, "") else _positivo(cpi, "Cπ"),
                        cmu=None if cmu in (None, "") else _positivo(cmu, "Cμ"))
        nb = _NucleoBalance(osc, rd, ie, vt, bd, rbd, tr, cbd, ced, red_, armonicos, puntos,
                            cristal=crd, rbb=rbbd)
        pi2 = nb.pi2
        if a is not None:
            x_d, f_d = a.x, a.f
        else:
            x_d, f_d = _descriptiva_cristal(osc, rd, tr, rbd, bd, ie, crd, temperatura,
                                            rbb=rbbd)
        u = nb.resuelve(x_d, pi2 * f_d, ie)
        x, w = u[0], u[1]
        v = nb._v(x, u[2:])
        ic, rect = nb.corrientes(v, ie)
        h = nb.h
        v1 = v[1].re
        f1 = v[1] - h(1, w) * ic[1]
        residuo = max([f1.modulus()] + [(v[n] - h(n, w) * ic[n]).modulus()
                                        for n in range(2, armonicos + 1)]) / v1
        # Segundo camino 1: con el doble de puntos el residuo sigue en el suelo (sin aliasing).
        ic2, _m2 = nb.corrientes(v, ie, 2 * puntos)
        residuo2 = max([(v[n] - h(n, w) * ic2[n]).modulus()
                        for n in range(1, armonicos + 1)]) / v1
        g = ic[1] / v[1]
        verificacion = [
            ("el balance cierra (|V_n − H_n·Ic_n| / V1)", residuo <= Decimal("1e-25"),
             f"{residuo}"),
            ("con el doble de puntos de cuadratura el residuo no crece (sin aliasing)",
             residuo2 <= Decimal("1e-20"), f"{residuo2}"),
        ]
        if armonicos == 1:
            # Segundo camino 2: con gm = G el par dominante de la red está sobre jω.
            lin, _e = _circuito_hb(osc, rd, tr, rbd, cbd, ced, gm=g.re, bd=bd, re_=red_,
                                   cristal=crd, rbb=rbbd)
            p, _ = _par_dominante(lin, w)
            verificacion.append((
                "un armónico: con gm = G el par dominante de la red está sobre jω",
                abs(p.re) <= Decimal("1e-18") * p.modulus() and abs(p.im / w - _UNO) <= Decimal("1e-18")
                and abs(g.im) <= Decimal("1e-30") * g.re,
                f"p = {p.re} + j{p.im}; ω = {w}"))
            if cbd is None and ced is None:
                verificacion.append((
                    "un armónico sin CB ni CE: es la función descriptiva",
                    abs(x / x_d - _UNO) <= Decimal("1e-20") and abs(w / (pi2 * f_d) - _UNO) <= Decimal("1e-20"),
                    f"x = {x} (descriptiva {x_d}); f = {w / pi2} (descriptiva {f_d})"))
        else:
            if verifica_truncacion:
                mas = amplitud_balance_armonico(
                    osc, r, i_polarizacion, beta=beta, r_base=r_base, ro=ro, cpi=cpi, cmu=cmu,
                    cb=cb, ce=ce, r_emisor=r_emisor, temperatura=temperatura,
                    armonicos=armonicos + 4, puntos=max(puntos, 8 * (armonicos + 4)),
                    cristal=cristal, verifica_truncacion=False, r_bb=r_bb)
                dx_t, df_t = abs(mas.x / x - _UNO), abs(mas.f * pi2 / w - _UNO)
                verificacion.append((
                    "truncación: con 4 armónicos más, x y f cambian < 1e-4",
                    dx_t < Decimal("1e-4") and df_t < Decimal("1e-4"),
                    f"Δx/x = {dx_t:.3E}, Δf/f = {df_t:.3E} (N = {armonicos + 4})"))
            uno = amplitud_balance_armonico(osc, r, i_polarizacion, beta=beta, r_base=r_base,
                                            ro=ro, cpi=cpi, cmu=cmu, cb=cb, ce=ce,
                                            r_emisor=r_emisor, temperatura=temperatura,
                                            armonicos=1, puntos=max(64, puntos // 2),
                                            cristal=cristal, verifica_truncacion=False,
                                            r_bb=r_bb)
            verificacion.append(("la corrida de un armónico se comprueba (polos y descriptiva)",
                                 all(ok for _t, ok, _d in uno.verificacion),
                                 "; ".join(f"{t}: {ok}" for t, ok, _d in uno.verificacion)))
        arm = tuple((n, v[n], v[n].modulus() / v1) for n in range(2, armonicos + 1))
        return AmplitudBalance(
            x=x, v_base=v1, f=w / pi2, armonicos=arm, g_compleja=(g.re, g.im),
            x_descriptiva=x_d, f_descriptiva=f_d, residuo=residuo, rectificacion=rect,
            verificacion=tuple(verificacion),
            supuestos=(f"{osc.tipo}; " + ("emisor a masa de señal" if ced is None
                                          else f"emisor con CE = {ced} F"
                                          + ("" if red_ is None else f" ∥ RE = {red_} Ω"))
                       + ("" if cbd is None else f"; CB = {cbd} F en serie con L")
                       + ("" if crd is None else
                          f"; Pierce: C1 = {crd[0]} F (base), C2 = {crd[1]} F (colector), "
                          f"Rs = {crd[2]} Ω"),
                       "BJT exponencial sin memoria"
                       + ("" if rbbd is None else f"; rbb = {rbbd} Ω hasta la base interna")
                       + ("" if tr.cpi is None and tr.cmu is None else
                          "; Cπ y Cμ constantes (no de unión: no dependen de la tensión)")
                       + ("" if rbbd is not None or tr.cpi is not None or tr.cmu is not None
                          else " (sin capacidades ni rb)"),
                       f"{armonicos} armónicos y {puntos} puntos de cuadratura"))


# ---------------------------------------------------------------------------
# Exponentes de Floquet de la órbita del balance (gate CI9-50)
# ---------------------------------------------------------------------------


class _Floquet:
    """`f(λ) = det(I − D(λ)·T)` de la órbita periódica del balance armónico.

    La perturbación `δvbe = Σ_k δv_k·e^{(λ + jkω)t}` (`|k| ≤ K`) da
    `δic = g(t)·δvbe` con `g = ic/VT` (exponencial sin memoria) y la red
    `δv_k = H(λ + jkω)·δi_k` (la misma `H` del balance, en banda base
    incluida). Sin promediado: las raíces de `f` son los exponentes de
    Floquet (truncados a `K` armónicos). `T` es la Toeplitz de los
    coeficientes de Fourier `g_n` de la forma de onda resuelta."""

    def __init__(self, nb: _NucleoBalance, x: Decimal, w: Decimal, ua: list, ie: Decimal,
                 k: int):
        DC = nb.DC
        self.nb, self.w, self.k, self.DC = nb, w, k, DC
        m = nb.m
        if m < 4 * k + 8:
            raise EntradaInvalida("Floquet: hacen falta ≥ 4·K + 8 puntos de cuadratura")
        e, _cs = nb.exponencial(nb._v(x, ua))
        media = sum(e, _CERO) / m
        gt = [ie * ek / (media * nb.vt) for ek in e]
        tabla = [(decimal_cos(nb.pi2 * j / m), decimal_sin(nb.pi2 * j / m)) for j in range(m)]
        self.g = {}
        for n in range(2 * k + 1):
            re_ = sum((gt[j] * tabla[(n * j) % m][0] for j in range(m)), _CERO) / m
            im_ = -sum((gt[j] * tabla[(n * j) % m][1] for j in range(m)), _CERO) / m
            self.g[n], self.g[-n] = DC(re_, im_), DC(re_, -im_)

    def _hs(self, lam):
        DC = self.DC
        return [self.nb.h(DC(lam.re, lam.im + Decimal(k) * self.w), self.w)
                for k in range(-self.k, self.k + 1)]

    def f(self, lam):
        """`det(I − D(λ)·T)`."""
        DC = self.DC
        hs = self._hs(lam)
        n = 2 * self.k + 1
        a = [[(DC(_UNO, _CERO) if i == j else DC(_CERO, _CERO)) - hs[i] * self.g[i - j]
              for j in range(n)] for i in range(n)]
        return MnaS._elimina(a, None)[0]

    def f_admitancia(self, lam):
        """`det(diag(1/H) − T)`: se anula en el modo de fase (λ = 0)."""
        DC = self.DC
        hs = self._hs(lam)
        n = 2 * self.k + 1
        a = [[(DC(_UNO, _CERO) / hs[i] if i == j else DC(_CERO, _CERO)) - self.g[i - j]
              for j in range(n)] for i in range(n)]
        return MnaS._elimina(a, None)[0]

    def raiz(self, lam0, pasos: int = 60):
        """Newton amortiguado desde `lam0`; `None` si no converge."""
        DC = self.DC
        lam = lam0
        f0 = self.f(lam)
        for _ in range(pasos):
            d = lam.modulus() * Decimal("1e-20")
            fp = (self.f(lam + DC(d, _CERO)) - self.f(lam - DC(d, _CERO))) / DC(_DOS * d, _CERO)
            if fp.modulus() == 0:
                return None
            paso = -(f0 / fp)
            t = _UNO
            for _k in range(40):
                cand = lam + paso * DC(t, _CERO)
                fc = self.f(cand)
                if fc.modulus() < f0.modulus():
                    break
                t /= 2
            else:
                return lam if paso.modulus() <= Decimal("1e-22") * lam.modulus() else None
            lam, f0 = cand, fc
            if paso.modulus() * t <= Decimal("1e-24") * lam.modulus():
                return lam
        return None


    # -- espectro completo (gate CI9-51) ---------------------------------------
    def _mna_flotante(self):
        """(G, C, q, r) del MNA en coma flotante: `(G + sC)·X = −q·δic`, `δvbe = rᵀ·X`."""
        nb = self.nb
        red = nb.red
        n = red.n
        gd = [fila[:] for fila in red.g]
        cd = [fila[:] for fila in red.cap]
        q, r = [_CERO] * n, [_CERO] * n
        i_c, i_b, i_e = red._i("c"), red._i(nb.base), red._i(nb.emisor)
        for nudo, peso in ((i_c, _UNO), (i_e, -_UNO), (i_b, nb.inv_b), (i_e, -nb.inv_b)):
            if nudo is not None:
                q[nudo] += peso
        for nudo, peso in ((i_b, _UNO), (i_e, -_UNO)):
            if nudo is not None:
                r[nudo] += peso
        if nb.rbb is not None:
            # Supernudo (CI9-53): fila b ← fila b + fila bi y vbi = vb + d, en
            # Decimal y antes de pasar a coma flotante. Es una congruencia
            # Tᵀ·A·T con det T = 1 (no cambia det A ni H = rᵀA⁻¹q), y deja
            # 1/rbb solo en la diagonal (bi, d): con rbb pequeña la LU en coma
            # flotante ya no mezcla 1/rbb con el resto de la fila y columna b.
            j_b, j_i = red._i("b"), red._i("bi")
            for m_ in (gd, cd):
                m_[j_b] = [x + y for x, y in zip(m_[j_b], m_[j_i])]
                for fila in m_:
                    fila[j_b] += fila[j_i]
            q[j_b] += q[j_i]
            r[j_b] += r[j_i]
        g = [[float(z) for z in fila] for fila in gd]
        c = [[float(z) for z in fila] for fila in cd]
        return g, c, [float(z) for z in q], [float(z) for z in r]

    def _polos_red(self) -> list:
        """Ceros de `det(G + s·C)` (coma flotante), de los coeficientes del MNA."""
        w = self.w
        with con_precision():
            coefs = self.nb.red.coeficientes_det(w)
        mayor = max(abs(z) for z in coefs)
        coefs = [float(z / mayor) if abs(z) > Decimal("1e-30") * mayor else 0.0 for z in coefs]
        while coefs and coefs[-1] == 0:
            coefs.pop()
        bajo = 0
        while bajo < len(coefs) and coefs[bajo] == 0:
            bajo += 1
        return [0j] * bajo + [u * float(w) for u in _aberth_polinomio(coefs[bajo:])]

    def espectro(self) -> "_Espectro":
        """Todos los ceros de `P(λ) = det(Hill) = Π_k det A(λ + jkω) · det(I − D(λ)·T)`.

        `P` es un polinomio de grado `N = (2K + 1)·d` (`d`, el grado de
        `det(G + sC)`): Aberth con su derivada logarítmica
        `Σ_k Σ_i 1/(λ + jkω − p_i) + tr(M⁻¹·M')` (`M = I − D·T`,
        `D' = diag H'`), en coma flotante. Completitud: si están los `N` ceros,
        `P(λ)/Π(λ − zᵢ)` es una constante; se compara en seis puntos con `P`
        evaluado por las LU (sin los polos de la red)."""
        g, c, q, r = self._mna_flotante()
        n = len(g)
        k_ = self.k
        w = float(self.w)
        gn = {m: complex(float(z.re), float(z.im)) for m, z in self.g.items()}
        polos = self._polos_red()
        ks = range(-k_, k_ + 1)
        m = 2 * k_ + 1
        grado = m * len(polos)

        def bloques(lam):
            hs, hp, log_a = [], [], 0j
            for k in ks:
                s_ = lam + 1j * k * w
                fac = _lu_flotante([[g[i][j] + s_ * c[i][j] for j in range(n)] for i in range(n)])
                x = _sol_flotante(fac, [-v for v in q])
                xp = _sol_flotante(fac, [-sum(c[i][j] * x[j] for j in range(n)) for i in range(n)])
                hs.append(sum(r[i] * x[i] for i in range(n)))
                hp.append(sum(r[i] * xp[i] for i in range(n)))
                log_a += fac[2]
            fm = _lu_flotante([[(1.0 if i == j else 0.0) - hs[i] * gn[i - j] for j in range(m)]
                               for i in range(m)])
            return hs, hp, log_a, fm

        def derivada_log(lam):
            _hs, hp, _la, fm = bloques(lam)
            traza = sum(_sol_flotante(fm, [-hp[i] * gn[i - j] for i in range(m)])[j]
                        for j in range(m))
            return traza + sum(1 / (lam + 1j * k * w - p) for k in ks for p in polos)

        z = [p + 1j * k * w + (1 + 0.7j) * 1e-3 * w for k in ks for p in polos]
        hecho = [False] * grado
        iteraciones = 0
        for iteraciones in range(1, 401):
            for i in range(grado):
                if hecho[i]:
                    continue
                try:
                    paso = 1 / (derivada_log(z[i])
                                - sum(1 / (z[i] - z[j]) for j in range(grado) if j != i))
                except ZeroDivisionError:
                    paso = (0.37 + 0.11j) * 1e-6 * w
                z[i] -= paso
                hecho[i] = abs(paso) <= 1e-11 * max(abs(z[i]), w)
            if all(hecho):
                break
        convergio = all(hecho)
        cociente = None
        if convergio:
            logs = []
            for radio in (0.31 * w, (k_ + 1.7) * w):
                for ang in (0.3, 2.2, 4.1):
                    lam = radio * cmath.exp(1j * ang)
                    _hs, _hp, log_a, fm = bloques(lam)
                    logs.append(log_a + fm[2] - sum(cmath.log(lam - zi) for zi in z))
            cociente = max(abs(cmath.exp(lg - logs[0]) - 1) for lg in logs[1:])
        return _Espectro(raices=tuple(z), grado=grado, d=len(polos), convergio=convergio,
                         cociente=cociente, iteraciones=iteraciones, w=w)


@dataclass(frozen=True)
class _Espectro:
    raices: tuple            # los N ceros de det(Hill) (complex)
    grado: int               # N = (2K + 1)·d
    d: int                   # grado de det(G + sC)
    convergio: bool
    cociente: float | None   # máx |q(λ)/q(λ₀) − 1|, q = P/Π(λ − zᵢ)
    iteraciones: int
    w: float

    def central(self) -> tuple:
        """Los de la banda central `|Im λ| ≤ ω/2` (incluido el borde)."""
        return tuple(z for z in self.raices if abs(z.imag) <= self.w / 2 * (1 + 1e-9))


def _lu_flotante(a: list) -> tuple:
    """LU con pivote parcial en coma flotante: `(lu, permutación, log det)`."""
    n = len(a)
    a = [fila[:] for fila in a]
    perm = list(range(n))
    log_det = 0j
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(a[i][k]))
        if a[piv][k] == 0:
            raise ZeroDivisionError("matriz singular")
        if piv != k:
            a[k], a[piv] = a[piv], a[k]
            perm[k], perm[piv] = perm[piv], perm[k]
            log_det += 1j * math.pi
        log_det += cmath.log(a[k][k])
        fila_k = a[k]
        for i in range(k + 1, n):
            f = a[i][k] / fila_k[k]
            a[i][k] = f
            if f:
                fila_i = a[i]
                for j in range(k + 1, n):
                    fila_i[j] -= f * fila_k[j]
    return a, perm, log_det


def _sol_flotante(fac: tuple, b: list) -> list:
    a, perm, _ld = fac
    n = len(a)
    y = [b[i] for i in perm]
    for i in range(n):
        y[i] -= sum(a[i][j] * y[j] for j in range(i))
    for i in range(n - 1, -1, -1):
        y[i] = (y[i] - sum(a[i][j] * y[j] for j in range(i + 1, n))) / a[i][i]
    return y


def _aberth_polinomio(coefs: list) -> list:
    """Ceros de `Σ coefs[i]·u^i` (coma flotante; grado pequeño)."""
    grado = len(coefs) - 1
    if grado < 1:
        return []
    deriv = [i * coefs[i] for i in range(1, grado + 1)]

    def valor(cs, u):
        acc = 0j
        for a_ in reversed(cs):
            acc = acc * u + a_
        return acc
    z = [cmath.exp(1j * (2 * math.pi * i / grado + 0.4)) for i in range(grado)]
    for _ in range(500):
        maximo = 0.0
        for i in range(grado):
            p = valor(coefs, z[i])
            if p == 0:
                continue
            paso = 1 / (valor(deriv, z[i]) / p - sum(1 / (z[i] - z[j])
                                                     for j in range(grado) if j != i))
            z[i] -= paso
            maximo = max(maximo, abs(paso) / max(abs(z[i]), 1e-300))
        if maximo < 1e-15:
            break
    return z


def _estabilidad_floquet(osc, r, i_polarizacion, ce, *, cb, r_base, beta, ro, cpi, cmu,
                         r_emisor, temperatura, barrido_ce, armonicos, puntos,
                         cristal, r_bb=None, cotas_rigurosas=False) -> EstabilidadAmplitud:
    """`estabilidad_amplitud(..., modelo="floquet")`: exponentes de Floquet de
    la órbita del balance, desde los polos del promediado del balance.

    Con `r_bb` (CI9-53) el promediado del balance también la tiene: las
    semillas, la semilla del umbral y las filas de la portadora son con rbb."""
    kw = dict(cb=cb, r_base=r_base, beta=beta, ro=ro, cpi=cpi, cmu=cmu, r_emisor=r_emisor,
              temperatura=temperatura, barrido_ce=barrido_ce, cristal=cristal, r_bb=r_bb)
    bal = estabilidad_amplitud(osc, r, i_polarizacion, ce, modelo="balance",
                               armonicos=armonicos, puntos=puntos, **kw)
    with con_precision():
        from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
        rd = _positivo(r, "R")
        ie = _positivo(i_polarizacion, "I")
        ced = _positivo(ce, "CE")
        cbd = None if cb in (None, "") else _positivo(cb, "CB")
        red = None if r_emisor in (None, "") else _positivo(r_emisor, "RE")
        vt = tension_termica(temperatura)
        bd = None if beta in (None, "") else _positivo(beta, "β")
        rbd = None if r_base in (None, "") else _positivo(r_base, "R base")
        rbbd = None if r_bb in (None, "") else _positivo(r_bb, "rbb")
        tr = Transistor(ro=None if ro in (None, "") else _positivo(ro, "ro"),
                        cpi=None if cpi in (None, "") else _positivo(cpi, "Cπ"),
                        cmu=None if cmu in (None, "") else _positivo(cmu, "Cμ"))
        crd = _cristal_dominio(cristal)
        lo_ce, hi_ce = (_positivo(c, "CE del barrido") for c in barrido_ce)
        if crd is not None:
            x_s, f_s = _descriptiva_cristal(osc, rd, tr, rbd, bd, ie, crd, temperatura,
                                            rbb=rbbd)
        else:
            a = amplitud_estabilizada(osc, r, i_polarizacion, beta=beta, r_base=r_base, ro=ro,
                                      cpi=cpi, cmu=cmu, temperatura=temperatura, r_bb=r_bb)
            x_s, f_s = a.x, a.f
        semilla = [x_s, _DOS * decimal_pi() * f_s]

        def floquet(c_e: Decimal, n_arm: int = armonicos, n_pts: int = puntos):
            nb = _NucleoBalance(osc, rd, ie, vt, bd, rbd, tr, cbd, c_e, red, n_arm, n_pts,
                                cristal=crd, rbb=rbbd)
            u = nb.resuelve(semilla[0], semilla[1], ie)
            return _Floquet(nb, u[0], u[1], u[2:], ie, n_arm), u

        def representantes(polos):
            """Un polo por par conjugado (Im > 0) y los reales (Im = 0)."""
            esc = max(p.modulus() for p in polos)
            out = []
            for p in polos:
                if abs(p.im) <= Decimal("1e-20") * esc:
                    out.append(DC(p.re, _CERO))
                elif p.im > 0:
                    out.append(p)
            return out

        def real_si_lo_es(z):
            return None if z is None else (
                DC(z.re, _CERO) if abs(z.im) <= Decimal("1e-30") * z.modulus() else z)

        semillas = representantes(bal.polos)
        escala = max(p.modulus() for p in semillas)
        fl, u = floquet(ced)
        w = u[1]
        raices = [real_si_lo_es(fl.raiz(s_)) for s_ in semillas]
        # De la llamada del balance cuentan las filas de la portadora (la órbita
        # que se linealiza); las del promediado solo dan las semillas.
        portadora = ("balance (amplitud): ", "balance: el régimen cierra")
        verificacion = [("portadora del balance: " + t, ok, d)
                        for t, ok, d in bal.verificacion if t.startswith(portadora)]
        if rbbd is not None:
            verificacion.append((
                "portadora del balance: la órbita de Floquet es la del balance con rbb",
                abs(bal.x / u[0] - _UNO) <= Decimal("1e-20"), f"{u[0]} / {bal.x}"))
        informativas = tuple(f"promediado del balance (semilla, no decide): {t}: {ok}"
                             for t, ok, _d in bal.verificacion if not t.startswith(portadora))
        convergen = all(z is not None for z in raices)
        verificacion.append(("Floquet: el Newton converge desde cada polo del promediado",
                             convergen, f"{len(semillas)} semillas"))
        if not convergen:
            return EstabilidadAmplitud(
                tipo=osc.tipo, ce=ced, estable=None, polos=(), coeficientes=(),
                ce_critica=None, sigma_prima=bal.sigma_prima, x=u[0],
                verificacion=tuple(verificacion), modelo="floquet",
                supuestos=bal.supuestos + informativas, sensibilidad=bal.sensibilidad)
        cerca = max((z - s_).modulus() / s_.modulus() for z, s_ in zip(raices, semillas))
        propio = all(min(range(len(semillas)), key=lambda j: (z - semillas[j]).modulus()) == i
                     for i, z in enumerate(raices))
        distintas = all((raices[i] - raices[j]).modulus() > Decimal("1e-6") * escala
                        for i in range(len(raices)) for j in range(i))
        verificacion += [
            ("Floquet: cada exponente está más cerca de su polo del promediado que de los otros",
             propio, f"máx |Δλ|/|λ| = {cerca:.3E}"),
            ("Floquet: los exponentes son distintos", distintas, f"{raices}"),
            ("Floquet: los exponentes están en la banda central (|Im λ| < ω/2)",
             all(abs(z.im) < w / _DOS for z in raices), f"ω = {w} rad/s"),
        ]
        # Modo de fase: det(diag(1/H) − T) es lineal en λ cerca de 0.
        d0 = min(z.modulus() for z in raices) * Decimal("1e-6")
        cociente = (fl.f_admitancia(DC(d0, _CERO)) / fl.f_admitancia(DC(d0 * 10, _CERO))).modulus()
        verificacion.append((
            "Floquet: el modo de fase es raíz (det(diag(1/H) − T) ∝ λ cerca de 0)",
            abs(cociente * 10 - _UNO) <= Decimal("1e-3"),
            f"det(δ)/det(10δ) = {cociente} (lineal: 0,1)"))
        # Truncación y aliasing: 4 armónicos más y el doble de puntos.
        fl2, _u2 = floquet(ced, armonicos + 4, max(2 * puntos, 8 * (armonicos + 4)))
        raices2 = [fl2.raiz(z) for z in raices]
        trunc = None if any(z is None for z in raices2) else max(
            (z2 - z).modulus() / z.modulus() for z, z2 in zip(raices, raices2))
        verificacion.append((
            "Floquet: con 4 armónicos más y el doble de puntos, |Δλ|/|λ| ≤ 1e-4",
            trunc is not None and trunc <= Decimal("1e-4"),
            f"|Δλ|/|λ| = {trunc if trunc is None else f'{trunc:.3E}'}"))

        # Espectro completo (CI9-51): en la banda central, ¿hay exponentes con
        # Re λ ≥ −1e-9·ω que no se siguen? Si los hay, Newton en Decimal.
        esp = fl.espectro()
        tol = Decimal("1e-9") * w
        verificacion.append((
            "Floquet (espectro completo): Aberth converge en los N = (2K + 1)·d ceros de det(Hill)",
            esp.convergio, f"N = {esp.grado} (d = {esp.d}), {esp.iteraciones} iteraciones"))
        verificacion.append((
            "Floquet (espectro completo): P(λ)/Π(λ − zᵢ) es constante (están todos los ceros)",
            esp.cociente is not None and esp.cociente <= 1e-6,
            f"máx |q/q₀ − 1| = {esp.cociente if esp.cociente is None else f'{esp.cociente:.3E}'}"))
        central = esp.central()
        seguidos = [complex(float(z.re), float(z.im)) for z in raices]
        seguidos += [z.conjugate() for z in seguidos if z.imag != 0]

        def es_seguido(zc):
            return any(abs(zc - s_) <= 1e-6 * abs(s_) for s_ in seguidos)
        en_espectro = all(any(abs(zc - s_) <= 1e-6 * abs(s_) for zc in central)
                          for s_ in seguidos)
        verificacion.append((
            "Floquet (espectro completo): cada exponente seguido está en el espectro "
            "(|Δλ| ≤ 1e-6·|λ|)", en_espectro, f"{len(central)} ceros en la banda central"))
        fase = [zc for zc in central if abs(zc) <= float(tol)]
        verificacion.append((
            "Floquet (espectro completo): un solo cero en |λ| ≤ 1e-9·ω (el modo de fase)",
            len(fase) == 1, f"{[f'{zc:.3e}' for zc in fase]}"))
        extra = [zc for zc in central if abs(zc) > float(tol) and not es_seguido(zc)
                 and zc.imag >= -1e-6 * abs(zc) and zc.real >= -float(tol)]
        confirmados = []
        for zc in extra:
            semilla_ = DC(Decimal(repr(zc.real)), Decimal(repr(zc.imag)))
            z_ = real_si_lo_es(fl.raiz(semilla_))
            if z_ is not None and abs(complex(float(z_.re), float(z_.im)) - zc) <= 1e-6 * abs(zc) \
                    and abs(z_.re) > tol:
                confirmados.append(z_)
        verificacion.append((
            "Floquet (espectro completo): en la banda central, todo exponente con Re λ ≥ −1e-9·ω "
            "es seguido o se confirma con el Newton en Decimal",
            len(confirmados) == len(extra),
            f"no seguidos: {[f'{zc:.6e}' for zc in extra]}; confirmados: {confirmados}; "
            f"fuera de la banda central con Re > 0: "
            f"{sum(1 for zc in esp.raices if zc.real > float(tol) and zc not in central)}"))
        raices = raices + confirmados
        cot = None
        if cotas_rigurosas:
            cot, filas_cotas = _filas_cotas(fl, esp, raices)
            verificacion += filas_cotas

        def re_lento(c_e: Decimal, lam0):
            fl_, _ = floquet(c_e)
            z = real_si_lo_es(fl_.raiz(lam0))
            return (None, None) if z is None else (z.re, z)

        ce_crit = None
        if bal.ce_critica is not None:
            # Semilla del umbral: el polo del promediado que manda en su umbral.
            c_act = bal.ce_critica
            prom = estabilidad_amplitud(osc, r, i_polarizacion, c_act, modelo="balance",
                                        armonicos=armonicos, puntos=puntos, _solo_polos=True,
                                        **kw)
            sem = max(representantes(prom.polos), key=lambda z: z.re)
            _r, z_act = re_lento(c_act, sem)
            pasos_ok = z_act is not None
            if pasos_ok:
                c0, c1 = c_act, c_act * Decimal("1.001")
                f0_, z0 = z_act.re, z_act
                f1_, z1 = re_lento(c1, z0)
                convergio = False
                for _ in range(30):
                    if f1_ is None or f1_ == f0_:
                        break
                    c2 = c1 - f1_ * (c1 - c0) / (f1_ - f0_)
                    if not lo_ce <= c2 <= hi_ce:
                        break
                    c0, f0_, z0 = c1, f1_, z1
                    c1 = c2
                    f1_, z1 = re_lento(c1, z0)
                    if abs(c1 / c0 - _UNO) <= Decimal("1e-10"):
                        convergio = f1_ is not None
                        break
                if convergio:
                    ce_crit = c1
                    pendiente = (f1_ - f0_) / (c1 - c0)
                    s_bajo, _z = re_lento(c1 * (_UNO - Decimal("1e-6")), z1)
                    s_alto, _z = re_lento(c1 * (_UNO + Decimal("1e-6")), z1)
                    verificacion.append((
                        "Floquet: la parte real del modo cambia de signo en CE_crít (±1e-6)",
                        s_bajo is not None and s_alto is not None and (s_bajo < 0) != (s_alto < 0),
                        f"CE_crít = {c1} F; Re λ: {s_bajo} / {s_alto} 1/s"))
                    fl3, _u3 = floquet(c1, armonicos + 4, max(2 * puntos, 8 * (armonicos + 4)))
                    z3 = fl3.raiz(z1)
                    dce = None if z3 is None else abs(z3.re / pendiente) / c1
                    verificacion.append((
                        "Floquet: la truncación mueve el umbral ≤ 1e-3",
                        dce is not None and dce <= Decimal("1e-3"),
                        f"|ΔCE|/CE ≈ {dce if dce is None else f'{dce:.3E}'}"))
                else:
                    verificacion.append(("Floquet: la secante del umbral converge", False,
                                         f"desde {c_act} F"))
            else:
                verificacion.append(("Floquet: el Newton converge en el umbral del promediado",
                                     False, f"{c_act} F"))
        validos = all(ok for _t, ok, _d in verificacion)
        max_re = max(z.re for z in raices)
        estable = (max_re < 0) if validos else None
        polos = tuple(sorted(
            [z for z in raices] + [z.conjugate() for z in raices if z.im != 0],
            key=lambda z: (z.re, z.im)))
        supuestos = bal.supuestos + informativas + (
            f"Floquet ({armonicos} armónicos): det(I − D(λ)·T) = 0 sobre la órbita del balance; "
            "sin promediado de la envolvente",
            "se siguen los exponentes que continúan a los polos del promediado; el espectro "
            "completo de la matriz de Hill truncada (Aberth en coma flotante, CI9-51) comprueba "
            "que en la banda central no hay otros con Re λ ≥ −1e-9·ω (o los confirma en "
            "Decimal); los ceros fuera de la banda central (bordes de la truncación) no deciden",
        ) + (() if rbbd is None else (
            f"rbb = {rbbd} Ω hasta la base interna (exponencial, Cπ y Cμ en ella) en la órbita, "
            "en Floquet y en el promediado que da las semillas (CI9-53)",))
        return EstabilidadAmplitud(
            tipo=osc.tipo, ce=ced, estable=estable, polos=polos, coeficientes=(),
            ce_critica=ce_crit, sigma_prima=bal.sigma_prima, x=u[0],
            verificacion=tuple(verificacion), pasos=bal.pasos, supuestos=supuestos,
            modelo="floquet", sensibilidad=bal.sensibilidad,
            ce_critica_promediado=bal.ce_critica, polos_promediado=bal.polos,
            espectro=tuple(sorted(central, key=lambda z: (z.real, z.imag))), cotas=cot)


def _filas_cotas(fl, esp, raices, calcula=None) -> tuple:
    """Filas de las cotas rigurosas del espectro (gate CI9-53, `cotas_espectro`; con
    `calcula`, otro cálculo de las cotas: el del motor de Gummel–Poon, gate CI9-54)."""
    if calcula is None:
        from .cotas_espectro import cotas_espectro as calcula
    cot = calcula(fl, esp.raices)
    filas = [(
        "cotas rigurosas (bolas en Decimal): grado certificado y discos de "
        "Gerschgorin–Weierstrass que encierran todos los ceros de det(Hill)",
        cot.valido, cot.motivo or f"N = {cot.grado}")]
    if not cot.valido:
        return cot, filas
    central = cot.central()
    # El modo de fase: la componente del disco de centro más cercano a 0.
    cerca = min(range(len(cot.discos)),
                key=lambda i: abs(cot.discos[i][0][0]) + abs(cot.discos[i][0][1]))
    fase = next(c for c in central if cerca in c[0]) if any(cerca in c[0] for c in central) \
        else None
    otras = [c for c in central if c is not fase]
    filas.append((
        "cotas rigurosas: en la banda central el modo de fase es una componente de un solo "
        "cero y las demás quedan enteras en Re < 0 o en Re > 0",
        fase is not None and fase[1] == 1 and all(c[2] != "indeciso" for c in otras),
        f"modo de fase: radio {cot.discos[cerca][1]:.3E}; componentes: "
        f"{sum(1 for c in otras if c[2] == 'estable')} estables, "
        f"{sum(1 for c in otras if c[2] == 'inestable')} inestables, "
        f"{sum(1 for c in otras if c[2] == 'indeciso')} indecisas"))
    inestables = sum(c[1] for c in otras if c[2] == "inestable")
    seguidos = sum(2 if z.im != 0 else 1 for z in raices if z.re > 0)
    filas.append((
        "cotas rigurosas: los ceros con Re > 0 de la banda central son tantos como los "
        "exponentes inestables de la decisión", inestables == seguidos,
        f"encerrados: {inestables}; de la decisión: {seguidos}"))
    return cot, filas
