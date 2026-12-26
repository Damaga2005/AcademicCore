# SPDX-License-Identifier: MIT
"""CI-9.1 (ola 33): lo que faltaba de §9.1 y §9.2 del spec.

* ``calc_portadores``      CI-DEV-01: material, ``n``, ``p``, decisión exacta o
  aproximada justificada, nivel de Fermi y no degeneración.
* ``calc_cristal``         §9.1: índices de Miller, distancia entre planos,
  densidad superficial y de volumen (sc, bcc, fcc y diamante).
* ``calc_union_perfil``    §9.2.1: unión abrupta o gradual lineal, aproximación
  unilateral, ``C_j(V)`` con ``m`` y la extrapolación lineal de SPICE por
  encima de ``FC·V_bi``.
* ``calc_corriente_inversa`` §9.2.2: ``−I_S`` más la generación en la zona de
  carga espacial (SRH simplificado), con su aviso de no ideal.
* ``diagrama_bandas``      §9.2.3: ``E_C``, ``E_V``, ``E_i`` y los
  pseudoniveles de Fermi de la unión, calculados (no dibujados a ojo), y su
  ``svg_bandas``.

Cada cálculo lleva un **segundo camino distinto** del primero:

- portadores: el nivel de Fermi por **bisección** de la neutralidad con la
  estadística de Boltzmann, frente a la raíz cerrada de la cuadrática;
- cristal: el **conteo** de los nodos de la red en una losa alrededor del
  plano, frente a la fórmula `σ = n·d`;
- unión: la integral numérica (Gauss-Legendre) de **Poisson** sobre la
  densidad de carga, frente a la fórmula de ``W``;
- corriente inversa: la tasa SRH general ``(np − n_i²)/(τ(n + p + 2n_i))``
  evaluada en la zona vaciada e integrada en su volumen.

Los datos de los materiales son los de libro (Sze, *Physics of Semiconductor
Devices*, 300 K) y la tabla se puede sustituir; los valores de ``n_i`` de
referencia **no** coinciden con ``√(N_cN_v)·exp(−E_g/2kT)`` de los mismos
``N_c``/``N_v`` (es una inconsistencia conocida de los libros): por eso el
modelo de ``n_i`` se elige y se declara (``practica`` o ``nc_nv``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import gcd

from academic_core.domain.circuits.circuits.calc_dispositivos import (
    EPS0, K_B, Q_C, _num, _q,
)
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.semiconductores import (
    _cerca, _gauss5, _leer, _temperatura,
)
from academic_core.domain.circuits.math.trig import decimal_sqrt
from academic_core.domain.circuits.physics.materiales import CATALOGO_MATERIALES

__all__ = [
    "MATERIALES", "Material", "calc_portadores", "calc_portadores_fd",
    "fermi_dirac_medio", "calc_cristal",
    "calc_union_perfil", "calc_corriente_inversa", "DiagramaBandas",
    "diagrama_bandas", "svg_bandas",
]

_UNO = Decimal(1)
_CERO = Decimal(0)
_CM3 = Decimal("1e6")          # cm⁻³ → m⁻³


@dataclass(frozen=True)
class Material:
    """Datos de un semiconductor a 300 K (unidades de libro: eV y cm⁻³)."""

    nombre: str
    eg: Decimal                 # eV, 300 K
    nc: Decimal                 # cm⁻³, 300 K
    nv: Decimal                 # cm⁻³, 300 K
    ni: Decimal                 # cm⁻³, 300 K (valor de referencia de libro)
    eps_r: Decimal
    varshni: tuple              # (Eg0 eV, α eV/K, β K)


#: Derivado del catálogo canónico de PhysicsLab (PHY-INT-002):
#: fuente única en domain/circuits/physics/materiales.py (Sze, 3rd ed.).
def _material_desde_catalogo() -> dict[str, Material]:
    tabla: dict[str, Material] = {}
    for mid, mat in CATALOGO_MATERIALES.items():
        tabla[mid] = Material(
            mid,
            Decimal(str(mat.eg_300_ev)),
            Decimal(str(mat.nc_cm3_300)),
            Decimal(str(mat.nv_cm3_300)),
            Decimal(str(mat.ni_cm3_300)),
            Decimal(str(mat.eps_r)),
            (
                Decimal(str(mat.varshni[0])),
                Decimal(str(mat.varshni[1])),
                Decimal(str(mat.varshni[2])),
            ),
        )
    return tabla


MATERIALES = _material_desde_catalogo()


def _material(nombre: str, tabla: dict | None) -> Material:
    tabla = tabla or MATERIALES
    if nombre not in tabla:
        raise EntradaInvalida(
            f"material desconocido {nombre!r}; disponibles: {', '.join(sorted(tabla))}")
    return tabla[nombre]


def _eg(mat: Material, t: Decimal, varshni: bool) -> Decimal:
    if not varshni:
        return mat.eg
    e0, a, b = mat.varshni
    return e0 - a * t * t / (t + b)


def _ni_de(mat: Material, t: Decimal, modelo: str, varshni: bool,
           ni_ref: Decimal | None = None) -> Decimal:
    """``n_i(T)`` en m⁻³ con el modelo declarado."""
    kt = K_B * t / Q_C                                  # eV
    if modelo == "nc_nv":
        escala = (t / Decimal(300)) ** Decimal("1.5")
        nc, nv = mat.nc * escala * _CM3, mat.nv * escala * _CM3
        return decimal_sqrt(nc * nv) * (-_eg(mat, t, varshni) / (2 * kt)).exp()
    if modelo != "practica":
        raise EntradaInvalida("modelo de n_i: «practica» o «nc_nv»")
    base = (ni_ref if ni_ref is not None else mat.ni * _CM3)
    kt300 = K_B * Decimal(300) / Q_C
    eg_t, eg_300 = _eg(mat, t, varshni), _eg(mat, Decimal(300), varshni)
    # n_i(T) = n_i(300)(T/300)^{3/2} exp[−E_g(T)/2kT + E_g(300)/2k·300]
    return base * (t / Decimal(300)) ** Decimal("1.5") * (
        -eg_t / (2 * kt) + eg_300 / (2 * kt300)).exp()


# ---------------------------------------------------------------------------
# CI-DEV-01: portadores, decisión exacta o aproximada y nivel de Fermi
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-portadores", "dispositivos",
    "Concentración de portadores y nivel de Fermi (Si, Ge, GaAs)",
    (("material", "Si|Ge|GaAs"), ("T", "K"), ("Nd", "cm-3|m-3"), ("Na", "cm-3|m-3"),
     ("ni", "cm-3|m-3")),
    ("n", "p", "tipo", "EF_Ei", "EC_EF", "EF_EV", "aproximacion", "degenerado"),
    "n = ½[(Nd−Na) + √((Nd−Na)² + 4n_i²)]; E_F − E_i = kT·ln(n/n_i); E_C − E_F = kT·ln(N_c/n)",
    "ionización total, Boltzmann (no degenerado), equilibrio",
    "nivel de Fermi por bisección de la neutralidad con Boltzmann frente a la raíz cerrada",
    "DE"))


def calc_portadores(material: str = "Si", t: str = "300 K", nd: str = "0 cm-3",
                    na: str = "0 cm-3", ni: str | None = None, modelo: str = "practica",
                    varshni: bool = False, tabla: dict | None = None):
    """``n``, ``p``, el tipo, la decisión exacta/aproximada y el nivel de Fermi."""
    calc = CALC["CI-CALC-portadores"]
    mat = _material(material, tabla)
    T = _temperatura(t, "T")
    ND, NA = _leer(nd, "concentracion", "Nd"), _leer(na, "concentracion", "Na")
    if ND < 0 or NA < 0:
        raise EntradaInvalida("Nd y Na no pueden ser negativas")
    ni_ref = _leer(ni, "concentracion", "ni") if ni is not None else None
    if ni_ref is not None and ni_ref <= 0:
        raise EntradaInvalida("n_i tiene que ser positiva")
    tr = Traza()
    avisos = []
    with con_precision():
        kt = K_B * T / Q_C                                   # eV
        if ni_ref is not None:
            # La n_i del usuario es la de 300 K: se escala con T (forma práctica).
            if modelo != "practica":
                raise EntradaInvalida("con n_i dada el modelo es «practica»")
            n_i = _ni_de(mat, T, "practica", varshni, ni_ref)
        else:
            n_i = _ni_de(mat, T, modelo, varshni)
        neto = ND - NA
        exacta_n = (neto + decimal_sqrt(neto * neto + 4 * n_i * n_i)) / 2
        n, p = exacta_n, n_i * n_i / exacta_n
        if neto < 0:
            p = (-neto + decimal_sqrt(neto * neto + 4 * n_i * n_i)) / 2
            n = n_i * n_i / p
        razon = abs(neto) / n_i
        aprox_valida = razon >= 100
        if neto > 0:
            tipo, aprox_mayor, exacto_mayor = "N", neto, n
        elif neto < 0:
            tipo, aprox_mayor, exacto_mayor = "P", -neto, p
        else:
            tipo, aprox_mayor, exacto_mayor = "intrínseco", n_i, n
        error_aprox = abs(aprox_mayor / exacto_mayor - 1)
        if razon <= 1:
            avisos.append("|Nd − Na| ≤ n_i: el material se comporta como intrínseco")
        if T > 450:
            avisos.append("T > 450 K: la hipótesis de dopaje dominante puede fallar")
        if T < 100:
            avisos.append("T < 100 K: congelación de portadores, la ionización total no vale")
        ef_ei = kt * (n / n_i).ln()
        escala = (T / Decimal(300)) ** Decimal("1.5")
        nc, nv = mat.nc * escala * _CM3, mat.nv * escala * _CM3
        ec_ef = kt * (nc / n).ln()
        ef_ev = kt * (nv / p).ln()
        degenerado = ec_ef < 3 * kt or ef_ev < 3 * kt
        if degenerado:
            avisos.append("E_F a menos de 3kT de una banda: degenerado, Boltzmann no vale")
        tr.anade("ni", f"n_i({T} K) con el modelo «{modelo}»" + (" y E_g de Varshni" if varshni else ""),
                 despues=f"n_i = {n_i / _CM3} cm⁻³",
                 motivo=("dato del usuario" if ni_ref is not None else
                         f"tabla de {mat.nombre}: n_i(300 K) = {mat.ni} cm⁻³")
                 if modelo == "practica" else "√(N_cN_v)·exp(−E_g/2kT)")
        tr.anade("decision", f"|Nd − Na|/n_i = {razon}",
                 despues=("n ≈ Nd − Na vale" if aprox_valida else
                          "se usa la fórmula completa de la neutralidad"),
                 motivo=(f"la aproximación se equivoca en {error_aprox}, despreciable"
                         if aprox_valida else
                         f"con una razón < 100 la aproximación se equivoca en {error_aprox}"))
        tr.anade("portadores", "n = ½[(Nd−Na)+√((Nd−Na)²+4n_i²)], p = n_i²/n",
                 despues=f"n = {n / _CM3} cm⁻³, p = {p / _CM3} cm⁻³ (tipo {tipo})",
                 motivo="neutralidad p + Nd = n + Na con ionización total y acción de masas")
        tr.anade("fermi", "E_F − E_i = kT·ln(n/n_i); E_C − E_F = kT·ln(N_c/n)",
                 despues=f"E_F − E_i = {ef_ei} eV, E_C − E_F = {ec_ef} eV, E_F − E_V = {ef_ev} eV",
                 motivo="Boltzmann: la concentración cae exponencialmente con la distancia a la banda")
    # Segundo camino: neutralidad n_i(e^u − e^(−u)) = Nd − Na por bisección
    # sobre u = (E_F − E_i)/kT (no usa la raíz de la cuadrática).
    with con_precision():
        def f(u):
            return n_i * (u.exp() - (-u).exp()) - neto
        lo, hi = Decimal(-200), Decimal(200)
        for _ in range(400):
            mid = (lo + hi) / 2
            if f(mid) < 0:
                lo = mid
            else:
                hi = mid
        u = (lo + hi) / 2
        n2, p2 = n_i * u.exp(), n_i * (-u).exp()
        ok = (_cerca(n2, n, Decimal("1e-30")) and _cerca(p2, p, Decimal("1e-30"))
              and _cerca(u * kt, ef_ei, Decimal("1e-30")))
        # Y la neutralidad cerrada sobre lo calculado.
        ok = ok and abs((p + ND) - (n + NA)) <= Decimal("1e-30") * max(n, p, ND, NA)
    det = ("la bisección del nivel de Fermi reproduce n, p y E_F − E_i" if ok
           else "DIFIERE")
    return _res(calc, "neutralidad + acción de masas + Boltzmann",
                {"ni": n_i, "ni_cm3": n_i / _CM3, "n": n, "p": p, "n_cm3": n / _CM3,
                 "p_cm3": p / _CM3, "tipo": tipo, "razon": razon,
                 "aproximacion_valida": aprox_valida, "error_aproximacion": error_aprox,
                 "EF_Ei": ef_ei, "EC_EF": ec_ef, "EF_EV": ef_ev, "kT": kt,
                 "degenerado": degenerado, "avisos": tuple(avisos),
                 "material": mat.nombre, "modelo_ni": modelo},
                f"{mat.nombre}, T={t}, Nd={nd}, Na={na}", tr, ok, det, "m⁻³ / eV",
                hipotesis=("ionización total", "no degenerado (Boltzmann)", "equilibrio"))


# ---------------------------------------------------------------------------
# Estadística de Fermi-Dirac: F_{1/2}(η) y la neutralidad degenerada
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-portadores-fd", "dispositivos",
    "Portadores con Fermi-Dirac (degenerado) en Si, Ge, GaAs",
    (("material", "Si|Ge|GaAs"), ("T", "K"), ("Nd", "cm-3|m-3"), ("Na", "cm-3|m-3")),
    ("n", "p", "EC_EF", "EF_EV", "EC_EF_boltzmann", "error_boltzmann_eV"),
    "n = N_c·F_{1/2}((E_F − E_C)/kT); p = N_v·F_{1/2}((E_V − E_F)/kT); p + Nd = n + Na",
    "ionización total; bandas parabólicas (N_c, N_v de la tabla con (T/300)^{3/2})",
    "F_{1/2} por dos cuadraturas (doble exponencial o serie, y Gauss-Legendre graduado)",
    "DE"))

def _dos_sobre_raiz_pi() -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_pi
    return 2 / decimal_sqrt(decimal_pi())


def _fd_partes(eta: Decimal):
    """Integrandos lisos de `F_{1/2}` (sin el escalón de Fermi).

    Con `1/(1+e^{x−η}) = 1 − 1/(1+e^{η−x})` en `[0, η]` (η > 0):
    `∫√x/(1+e^{x−η}) = ⅔η^{3/2} − ∫_0^{√η} 2v²/(1+e^{η−v²}) dv
    + ∫_0^∞ √(η+u)/(1+e^u) du` (`x = η − v²` y `x = η + u`). Para η ≤ 0,
    `∫_0^∞ 2t²/(1+e^{t²−η}) dt` (`x = t²`). Todos son lisos y decaen como
    exponenciales.
    """
    def cola(u):
        return decimal_sqrt(eta + u) / (_UNO + u.exp()) if u < 600 else _CERO

    def cabeza(v):
        e = eta - v * v
        return 2 * v * v / (_UNO + e.exp())

    def entero(t):
        e = t * t - eta
        return 2 * t * t / (_UNO + e.exp()) if e < 600 else _CERO
    return cola, cabeza, entero


def _gl_graduado(f, a: Decimal, b: Decimal, escala: Decimal) -> Decimal:
    """Gauss-Legendre compuesto con tramos que doblan su ancho desde `a`.

    El primer tramo mide `escala` (la anchura de la zona difícil junto a
    `a`); cada tramo se parte en 24 paneles de 5 puntos.
    """
    from academic_core.domain.circuits.circuits.semiconductores import _gauss5
    total, x, ancho = _CERO, a, escala
    while x < b:
        y = min(x + ancho, b)
        total += _gauss5(f, x, y, 24)
        x, ancho = y, ancho * 2
    return total


def _fd_gauss(eta: Decimal) -> Decimal:
    """`F_{1/2}(η)` (normalización de Blakemore) con Gauss-Legendre graduado."""
    cola, cabeza, entero = _fd_partes(eta)
    if eta > 0:
        r = decimal_sqrt(eta)
        # Cabeza en y = √η − v: el integrando cae con escala 1/(2√η) desde y = 0.
        def cabeza_y(y):
            return cabeza(r - y)
        # Cola en u = w²: √(η + w²) cambia con escala √η cerca de w = 0.
        def cola_w(w):
            return 2 * w * cola(w * w)
        total = (Decimal(2) / 3 * eta * r
                 - _gl_graduado(cabeza_y, _CERO, r, _UNO / (8 * r + 8))
                 + _gl_graduado(cola_w, _CERO, decimal_sqrt(Decimal(140)),
                                min(r, _UNO) / 8))
    else:
        total = _gl_graduado(entero, _CERO, decimal_sqrt(Decimal(140)), Decimal("0.125"))
    return _dos_sobre_raiz_pi() * total


def _de_finito(f, b: Decimal) -> Decimal:
    """tanh-sinh en `[0, b]`."""
    from academic_core.domain.circuits.math.trig import decimal_pi
    mitad_pi = decimal_pi() / 2
    h = Decimal(1) / Decimal(32)
    total = _CERO
    for k in range(-160, 161):
        tau = Decimal(k) * h
        et, emt = tau.exp(), (-tau).exp()
        sh, ch = (et - emt) / 2, (et + emt) / 2
        a = mitad_pi * sh
        ea, ema = a.exp(), (-a).exp()
        th = (ea - ema) / (ea + ema)
        peso = mitad_pi * ch / (((ea + ema) / 2) ** 2)
        x = b * (_UNO + th) / 2
        if x <= 0 or x >= b:
            continue
        total += f(x) * peso
    return total * h * b / 2


def _de_infinito(f) -> Decimal:
    """exp-sinh en `[0, ∞)`: `x = exp(π/2·sinh τ)`."""
    from academic_core.domain.circuits.math.trig import decimal_pi
    mitad_pi = decimal_pi() / 2
    h = Decimal(1) / Decimal(32)
    total = _CERO
    for k in range(-200, 120):
        tau = Decimal(k) * h
        et, emt = tau.exp(), (-tau).exp()
        arg = mitad_pi * (et - emt) / 2
        if arg < -300:
            continue
        x = arg.exp()
        if x > 700:
            break
        total += f(x) * mitad_pi * (et + emt) / 2 * x
    return total * h


def _fd_doble_exponencial(eta: Decimal) -> Decimal:
    """`F_{1/2}(η)` con cuadraturas doble exponencial (tanh-sinh y exp-sinh)."""
    cola, cabeza, entero = _fd_partes(eta)
    if eta > 0:
        total = (Decimal(2) / 3 * eta * decimal_sqrt(eta)
                 - _de_finito(cabeza, decimal_sqrt(eta)) + _de_infinito(cola))
    else:
        total = _de_infinito(lambda x: decimal_sqrt(x) / 2 / (_UNO + (x - eta).exp())
                             if x - eta < 600 else _CERO) * 2
    return _dos_sobre_raiz_pi() * total


def _fd_serie(eta: Decimal) -> Decimal:
    """Serie `Σ (−1)^{k+1} e^{kη}/k^{3/2}` (solo η ≤ −1)."""
    z = eta.exp()
    total, potencia, k = _CERO, _UNO, 0
    while True:
        k += 1
        potencia *= z
        termino = potencia / (Decimal(k) * decimal_sqrt(Decimal(k)))
        total += termino if k % 2 else -termino
        if termino <= Decimal("1e-60") * abs(total):
            return total


def fermi_dirac_medio(eta) -> tuple:
    """``(F_{1/2}(η), segundo camino)``.

    Principal: la serie (η ≤ −1) o la doble exponencial; segundo: Gauss-
    Legendre graduado (≈ 1e-19 relativo).
    """
    with con_precision():
        e = Decimal(str(eta)) if not isinstance(eta, Decimal) else eta
        if not e.is_finite() or abs(e) > 200:
            raise EntradaInvalida("η fuera de [−200, 200]")
        principal = _fd_serie(e) if e <= -1 else _fd_doble_exponencial(e)
        return principal, _fd_gauss(e)


def calc_portadores_fd(material: str = "GaAs", t: str = "300 K", nd: str = "0 cm-3",
                       na: str = "0 cm-3", tabla: dict | None = None):
    """``n``, ``p`` y ``E_F`` con Fermi-Dirac; el error de Boltzmann."""
    calc = CALC["CI-CALC-portadores-fd"]
    mat = _material(material, tabla)
    T = _temperatura(t, "T")
    ND, NA = _leer(nd, "concentracion", "Nd"), _leer(na, "concentracion", "Na")
    if ND < 0 or NA < 0:
        raise EntradaInvalida("Nd y Na no pueden ser negativas")
    tr = Traza()
    with con_precision():
        kt = K_B * T / Q_C
        escala = (T / Decimal(300)) ** Decimal("1.5")
        nc, nv = mat.nc * escala * _CM3, mat.nv * escala * _CM3
        eg = mat.eg

        def carga(ef, fd):
            # E_V = 0, E_C = E_g. Positiva si sobran huecos y donadores.
            n = nc * fd((ef - eg) / kt)
            p = nv * fd((-ef) / kt)
            return p + ND - n - NA, n, p

        def biseccion(fd):
            # Illinois (regula falsi con media del extremo estancado) sobre la
            # carga, que decrece con E_F: converge en pocas decenas de pasos.
            # Primero bisección hasta ~kT/1e6 (la carga cambia en decenas de
            # órdenes de magnitud en la horquilla) y luego Illinois.
            lo, hi = -10 * eg - 40 * kt, 11 * eg + 40 * kt
            while hi - lo > kt * Decimal("1e-6"):
                mid = (lo + hi) / 2
                if carga(mid, fd)[0] > 0:
                    lo = mid
                else:
                    hi = mid
            flo, fhi = carga(lo, fd)[0], carga(hi, fd)[0]
            lado = 0
            for _ in range(300):
                mid = hi - fhi * (hi - lo) / (fhi - flo)
                fm = carga(mid, fd)[0]
                if fm == 0 or hi - lo <= Decimal("1e-40"):
                    return mid
                if (fm > 0) == (flo > 0):
                    lo, flo = mid, fm
                    if lado == -1:
                        fhi /= 2
                    lado = -1
                else:
                    hi, fhi = mid, fm
                    if lado == 1:
                        flo /= 2
                    lado = 1
                if abs(fm) <= Decimal("1e-40") * max(nc, nv, ND, NA):
                    return mid
            raise EntradaInvalida("la neutralidad no converge")

        def f1(x):
            return _fd_serie(x) if x <= -1 else _fd_doble_exponencial(x)
        ef = biseccion(f1)
        _q0, n, p = carga(ef, f1)
        # Boltzmann con las mismas N_c, N_v: la referencia que se corrige.
        ef_b = biseccion(lambda x: x.exp())
        _q1, n_b, p_b = carga(ef_b, lambda x: x.exp())
        ec_ef = eg - ef
        ef_ev = ef
        # Con ionización total n y p los fija la neutralidad: lo que Boltzmann
        # yerra es la posición del nivel de Fermi.
        error_b = (eg - ef_b) - (eg - ef)
        degenerado = ec_ef < 3 * kt or ef_ev < 3 * kt
        tr.anade("fd", "F_{1/2}(η) = (2/√π)∫√x/(1+e^{x−η})dx",
                 despues=f"E_C − E_F = {ec_ef} eV, n = {n / _CM3} cm⁻³, p = {p / _CM3} cm⁻³",
                 motivo="Fermi-Dirac: sin la aproximación de Boltzmann, válida también degenerado")
        tr.anade("boltzmann", "E_F con exp(η)",
                 despues=f"E_C − E_F (Boltzmann) = {eg - ef_b} eV; error {error_b} eV",
                 motivo="lo que daría Boltzmann con la misma neutralidad")
    # Segundo camino: la neutralidad en el E_F hallado, con la otra cuadratura.
    with con_precision():
        residuo, n2, p2 = carga(ef, _fd_gauss)
        escala_q = max(n, p, ND, NA)
        ok = (abs(residuo) <= Decimal("1e-15") * escala_q
              and _cerca(n2, n, Decimal("1e-17")) and _cerca(p2, p, Decimal("1e-17")))
    det = ("la otra cuadratura de F_{1/2} cumple la neutralidad en el mismo E_F" if ok
           else "DIFIERE")
    return _res(calc, "p + Nd = n + Na con Fermi-Dirac",
                {"n": n, "p": p, "n_cm3": n / _CM3, "p_cm3": p / _CM3, "EF_EV": ef_ev,
                 "EC_EF": ec_ef, "EC_EF_boltzmann": eg - ef_b,
                 "n_boltzmann": n_b, "p_boltzmann": p_b,
                 "error_boltzmann_eV": error_b, "degenerado": degenerado, "kT": kt,
                 "material": mat.nombre},
                f"{mat.nombre}, T={t}, Nd={nd}, Na={na}", tr, ok, det, "m⁻³ / eV",
                hipotesis=("ionización total", "bandas parabólicas", "equilibrio"))


# ---------------------------------------------------------------------------
# §9.1: estructura cristalina (índices de Miller y densidades)
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-cristal", "dispositivos", "Cristal cúbico: Miller, d_hkl y densidades",
    (("red", "sc|bcc|fcc|diamante"), ("h", "1"), ("k", "1"), ("l", "1"), ("a", "length")),
    ("d_hkl", "densidad_superficial", "densidad_volumen", "atomos_celda"),
    "d = a/√(h²+k²+l²); σ = n·d_real (d_real = d/2 si la red centrada lo exige)",
    "red cúbica ideal; en el diamante, los átomos del plano de la familia que pasa por el origen",
    "conteo de los nodos de la red dentro de una losa alrededor del plano", "DE"))

#: Base de cada red en coordenadas de la celda cúbica.
_BASES = {
    "sc": ((0, 0, 0),),
    "bcc": ((0, 0, 0), (Decimal("0.5"), Decimal("0.5"), Decimal("0.5"))),
    "fcc": ((0, 0, 0), (Decimal("0.5"), Decimal("0.5"), 0),
            (Decimal("0.5"), 0, Decimal("0.5")), (0, Decimal("0.5"), Decimal("0.5"))),
}
_BASES["diamante"] = _BASES["fcc"] + tuple(
    tuple(Decimal(c) + Decimal("0.25") for c in p) for p in _BASES["fcc"])


def _espaciado_real(red: str, h: int, k: int, l: int) -> Decimal:
    """Factor de `d_hkl` real de la familia en sc, bcc y fcc.

    Es la regla del factor de estructura: en bcc, los planos con `h+k+l`
    impar tienen otro plano de átomos a `d/2`; en fcc, los de índices de
    paridad mezclada.
    """
    if red == "sc":
        return _UNO
    if red == "bcc":
        return _UNO if (h + k + l) % 2 == 0 else Decimal("0.5")
    todos_impares = all(x % 2 for x in (h, k, l))
    todos_pares = all(x % 2 == 0 for x in (h, k, l))
    return _UNO if (todos_impares or todos_pares) else Decimal("0.5")


#: Diamante: densidad de una capa atómica en las familias de bajo índice
#: (átomos por a²). En {110} los dos átomos de la base caen en el mismo
#: plano; en {111} la «capa doble» se cuenta como dos capas.
def _diamante(familia: tuple) -> Decimal | None:
    # Se calcula dentro del contexto del llamador (50 cifras), no al importar.
    if familia == (1, 0, 0):
        return Decimal(2)
    if familia == (1, 1, 0):
        return 2 * decimal_sqrt(Decimal(2))
    if familia == (1, 1, 1):
        return Decimal(4) / decimal_sqrt(Decimal(3))
    return None


def _diamante_general(h: int, k: int, l: int) -> Decimal:
    """Átomos por a² en el plano de la familia (hkl) que pasa por el origen.

    El diamante es la fcc más la misma fcc desplazada (¼, ¼, ¼). La subred
    fcc da `σ_fcc·a² = 4·d_fcc/a` (densidad de volumen 4/a³ por el espaciado
    real entre sus planos). Los planos de la fcc toman los valores de
    `h·x + k·y + l·z` en pasos de 1 (índices todos impares) o de ½ (paridad
    mezclada); la otra subred cae en `(h + k + l)/4` más esos pasos, así que
    está en el plano del origen exactamente cuando `(h + k + l)/4` es un
    múltiplo del paso: entonces la densidad se duplica.
    """
    n2 = Decimal(h * h + k * k + l * l)
    d_fcc = _espaciado_real("fcc", abs(h), abs(k), abs(l)) / decimal_sqrt(n2)
    paso = 1 if all(x % 2 for x in (h, k, l)) else Fraction(1, 2)
    desplazamiento = Fraction(h + k + l, 4)
    coplanar = (desplazamiento / paso).denominator == 1
    return 4 * d_fcc * (2 if coplanar else 1)


def _cuenta_en_plano(red: str, h: int, k: int, l: int, a: Decimal,
                     radio: int = 6) -> Decimal:
    """Densidad superficial contando nodos en el plano `hx+ky+lz = c`.

    Se busca el plano de átomos más poblado de la familia que pasa por el
    origen y se cuentan los átomos de la base con `h·x + k·y + l·z = 0`
    exacto (aritmética racional) dentro de un paralelogramo grande; el área
    sale del producto vectorial de dos vectores de la red en el plano.
    """
    from fractions import Fraction
    def en_plano(base_red):
        base = [tuple(Fraction(str(c)) for c in p) for p in base_red]
        # Los desplazamientos de la base son múltiplos de una fracción fija (1/4 en
        # el diamante): se comprueba la ecuación del plano con enteros y solo se
        # construyen las Fraction de los nodos que caen en él. Antes se creaban
        # ~26 000 Fraction dentro de los bucles (137 ms por llamada).
        esc = 1
        for p in base:
            for c in p:
                esc = esc * c.denominator // gcd(esc, c.denominator)
        enteros = [tuple(int(c * esc) for c in p) for p in base]
        salida = set()
        for i in range(-radio, radio + 1):
            for j in range(-radio, radio + 1):
                for m in range(-radio, radio + 1):
                    for bx, by, bz in enteros:
                        x, y, z = bx + i * esc, by + j * esc, bz + m * esc
                        if h * x + k * y + l * z == 0:
                            salida.add((Fraction(x, esc), Fraction(y, esc), Fraction(z, esc)))
        return salida
    puntos = en_plano(_BASES[red])
    # Los vectores de la celda del plano son traslaciones de la red de Bravais
    # (en el diamante, la fcc; un vector entre los dos átomos de la base no
    # es una traslación): los dos más cortos no colineales.
    bravais = en_plano(_BASES["fcc"] if red == "diamante" else _BASES[red])
    ordenados = sorted((p for p in bravais if p != (0, 0, 0)),
                       key=lambda p: p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
    u = ordenados[0]
    v = None
    for q in ordenados[1:]:
        cruz = (u[1] * q[2] - u[2] * q[1], u[2] * q[0] - u[0] * q[2],
                u[0] * q[1] - u[1] * q[0])
        if cruz != (0, 0, 0):
            v = q
            break
    cruz = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0])
    area2 = sum(c * c for c in cruz)
    area_uv = decimal_sqrt(Decimal(area2.numerator) / Decimal(area2.denominator))
    # Átomos por celda del plano: cuántos nodos caen en el paralelogramo
    # semiabierto [0,1)·u + [0,1)·v.
    det_par = None
    cuenta = 0
    for p in puntos:
        # Resolver p = α·u + β·v en el plano (dos ecuaciones independientes).
        for (a1, a2) in ((0, 1), (0, 2), (1, 2)):
            det_par = u[a1] * v[a2] - u[a2] * v[a1]
            if det_par != 0:
                break
        alfa = (p[a1] * v[a2] - p[a2] * v[a1]) / det_par
        beta = (u[a1] * p[a2] - u[a2] * p[a1]) / det_par
        if 0 <= alfa < 1 and 0 <= beta < 1:
            cuenta += 1
    return Decimal(cuenta) / (area_uv * a * a)


def calc_cristal(red: str = "diamante", h: int = 1, k: int = 0, l: int = 0,
                 a: str = "5.431 Å"):
    """``d_hkl``, la densidad de átomos en el plano y en el volumen."""
    calc = CALC["CI-CALC-cristal"]
    red = red.strip().lower()
    if red not in _BASES:
        raise EntradaInvalida(f"red desconocida {red!r}: sc, bcc, fcc o diamante")
    try:
        hh, kk, ll = int(h), int(k), int(l)
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida("los índices de Miller son enteros") from exc
    if (hh, kk, ll) == (0, 0, 0):
        raise EntradaInvalida("(000) no es un plano")
    g = gcd(gcd(abs(hh), abs(kk)), abs(ll))
    if g != 1:
        raise EntradaInvalida(
            f"({hh}{kk}{ll}) no está reducido: es la familia ({hh // g}{kk // g}{ll // g})")
    A = _leer(a, "longitud", "a")
    if A <= 0:
        raise EntradaInvalida("a tiene que ser positiva")
    tr = Traza()
    with con_precision():
        n2 = Decimal(hh * hh + kk * kk + ll * ll)
        d = A / decimal_sqrt(n2)
        atomos = Decimal(len(_BASES[red]))
        n_vol = atomos / (A * A * A)
        if red == "diamante":
            sigma = _diamante_general(hh, kk, ll) / (A * A)
        else:
            sigma = n_vol * d * _espaciado_real(red, abs(hh), abs(kk), abs(ll))
        tr.anade("miller", f"({hh}{kk}{ll}): d = a/√{n2}", despues=f"d = {d} m",
                 motivo="la distancia entre planos de la familia en la celda cúbica")
        tr.anade("volumen", f"n = {atomos}/a³", despues=f"n = {n_vol / _CM3} cm⁻³",
                 motivo=f"la celda {red} contiene {atomos} átomos")
        tr.anade("plano", "σ = átomos del plano / área", despues=f"σ = {sigma / Decimal('1e4')} cm⁻²",
                 motivo="una capa atómica del plano; en las redes centradas el plano real "
                        "puede estar a d/2")
    with con_precision():
        contado = _cuenta_en_plano(red, hh, kk, ll, A)
        ok = _cerca(contado, sigma, Decimal("1e-30"))
    det = ("el conteo de nodos de la red en el plano reproduce σ" if ok else
           f"DIFIERE: conteo {contado} frente a {sigma}")
    return _res(calc, "σ = átomos/área del plano; n = átomos/a³",
                {"d_hkl": d, "densidad_superficial": sigma,
                 "densidad_superficial_cm2": sigma / Decimal("1e4"),
                 "densidad_volumen": n_vol, "densidad_volumen_cm3": n_vol / _CM3,
                 "atomos_celda": atomos, "contado": contado},
                f"{red}, ({hh}{kk}{ll}), a={a}", tr, ok, det, "m⁻² / m⁻³",
                hipotesis=("red cúbica ideal", "una capa atómica del plano"))


# ---------------------------------------------------------------------------
# §9.2.1: unión abrupta o gradual, unilateral, C_j(V) con FC
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-union-perfil", "dispositivos",
    "Unión PN abrupta o gradual lineal: W, unilateral y C_j(V) con FC",
    (("perfil", "abrupta|gradual"), ("Na", "cm-3"), ("Nd", "cm-3"), ("a", "cm-4"),
     ("V", "V"), ("A", "cm2"), ("FC", "1"), ("m", "1")),
    ("Vbi", "W", "W_unilateral", "Emax", "Cj", "Cj0", "extrapolado"),
    "abrupta: W = √(2ε(V_bi−V)(1/Na+1/Nd)/q); gradual: W = [12ε(V_bi−V)/(qa)]^(1/3); "
    "C_j = C_j0/(1 − V/V_bi)^m y, si V ≥ FC·V_bi, la recta de SPICE",
    "aproximación de vaciamiento, sin ruptura",
    "Poisson integrado numéricamente (Gauss-Legendre) sobre la densidad de carga", "DE"))


def _vbi_gradual(a_grad: Decimal, eps: Decimal, n_i: Decimal, vt: Decimal) -> Decimal:
    """``V_bi = 2V_T·ln(a·W₀/(2n_i))`` con ``W₀ = (12εV_bi/(qa))^(1/3)`` (bisección)."""
    def g(v):
        w0 = (12 * eps * v / (Q_C * a_grad)) ** (_UNO / 3)
        return v - 2 * vt * (a_grad * w0 / (2 * n_i)).ln()
    lo, hi = Decimal("1e-6"), Decimal(10)
    if g(lo) > 0 or g(hi) < 0:
        raise EntradaInvalida("no hay V_bi de la unión gradual entre 1 µV y 10 V")
    for _ in range(300):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            # Intervalo ya al límite de la precisión (50 dígitos): a partir de aquí
            # mid cae siempre en un extremo y lo/hi no cambian. Salir antes devuelve
            # el mismo (lo + hi) / 2 y evita ~113 evaluaciones inútiles de g.
            break
        if g(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _caida_poisson(rho, x_ini: Decimal, x_fin: Decimal, eps: Decimal) -> Decimal:
    """``∫ E dx`` con ``E(x) = (1/ε)∫ρ`` desde el borde (Gauss-Legendre doble)."""
    def campo(x):
        if x == x_ini:
            return _CERO
        return _gauss5(rho, x_ini, x, 8) / eps
    return _gauss5(campo, x_ini, x_fin, 16)


def _ni_desde_cuadrado(txt: str) -> str:
    """«6e26 cm-6» → n_i en m⁻³ como texto con unidad (raíz exacta en Decimal)."""
    import re
    m_ = re.fullmatch(r"\s*([-+0-9.eE]+)\s*(cm\^?-6|m\^?-6)\s*", str(txt))
    if not m_:
        raise EntradaInvalida("n_i²: número con unidad cm-6 (o cm^-6, m-6)")
    try:
        x = Decimal(m_.group(1))
    except Exception as e:  # noqa: BLE001
        raise EntradaInvalida(f"n_i²: número no válido ({e})") from e
    if x <= 0:
        raise EntradaInvalida("n_i² > 0")
    if m_.group(2).startswith("cm"):
        x = x * Decimal("1e12")             # cm⁻⁶ → m⁻⁶
    with con_precision():
        return f"{x.sqrt()} m-3"


def calc_union_perfil(perfil: str = "abrupta", na: str | None = "1e17 cm-3",
                      nd: str | None = "1e16 cm-3", a: str | None = None,
                      v: str = "0 V", area: str = "1e-4 cm2", ni: str = "1e10 cm-3",
                      eps_r: str = "11.7", t: str = "300 K", fc: str = "0.5",
                      m: str | None = None, *, ni2: str | None = None):
    """La unión en un punto: anchura, unilateral, campo y ``C_j`` con su ``m``.

    ``ni2`` (2026-12-10): el dato como lo dan algunos enunciados, ``n_i²`` («6e26 cm-6»,
    también ``cm^-6`` o ``m-6``); sustituye a ``ni``, que entonces no se puede dar distinto
    del valor por defecto."""
    calc = CALC["CI-CALC-union-perfil"]
    if ni2 is not None:
        if ni != "1e10 cm-3":
            raise EntradaInvalida("da n_i o n_i², no los dos")
        ni = _ni_desde_cuadrado(ni2)
    perfil = perfil.strip().lower()
    if perfil not in ("abrupta", "gradual"):
        raise EntradaInvalida("perfil: «abrupta» o «gradual»")
    V = _q(v, "V", "V")
    A = _leer(area, "area", "A")
    NI = _leer(ni, "concentracion", "ni")
    er = _num(eps_r, "ε_r")
    T = _temperatura(t, "T")
    FC = _num(fc, "FC")
    if min(A, NI, er) <= 0:
        raise EntradaInvalida("A, n_i y ε_r tienen que ser positivos")
    if not (0 < FC < 1):
        raise EntradaInvalida("FC tiene que estar entre 0 y 1")
    m_perfil = Decimal("0.5") if perfil == "abrupta" else _UNO / 3
    M = _num(m, "m") if m is not None else m_perfil
    if not (0 < M < 1):
        raise EntradaInvalida("m tiene que estar entre 0 y 1")
    avisos = []
    if m is not None and abs(M - m_perfil) > Decimal("1e-9"):
        avisos.append(f"m = {M} no es el del perfil {perfil} (m = {m_perfil}): "
                      "la hipótesis de perfil no se cumple (E-DEV-11)")
    tr = Traza()
    with con_precision():
        vt = K_B * T / Q_C
        eps = er * EPS0
        if perfil == "abrupta":
            if na is None or nd is None:
                raise EntradaInvalida("la unión abrupta necesita Na y Nd")
            NA, ND = _leer(na, "concentracion", "Na"), _leer(nd, "concentracion", "Nd")
            if min(NA, ND) <= 0:
                raise EntradaInvalida("Na y Nd tienen que ser positivas")
            vbi = vt * (NA * ND / (NI * NI)).ln()

            def w_de(vv):
                return decimal_sqrt(2 * eps * (vbi - vv) * (1 / NA + 1 / ND) / Q_C)
            razon = max(NA, ND) / min(NA, ND)
        else:
            if a is None:
                raise EntradaInvalida("la unión gradual necesita el gradiente a (cm⁻⁴)")
            AG = _leer(a, "gradiente", "a")
            if AG <= 0:
                raise EntradaInvalida("el gradiente tiene que ser positivo")
            vbi = _vbi_gradual(AG, eps, NI, vt)

            def w_de(vv):
                return (12 * eps * (vbi - vv) / (Q_C * AG)) ** (_UNO / 3)
            razon = None
        w0 = w_de(_CERO)
        cj0 = eps * A / w0
        extrapolado = V >= FC * vbi
        if extrapolado:
            # SPICE: por encima de FC·V_bi, la recta tangente a C_j(V) en FC·V_bi.
            f1 = (1 - FC) ** (1 + M)
            cj = cj0 / f1 * (1 - FC * (1 + M) + M * V / vbi)
            w = None
            emax = None
            avisos.append(f"V = {V} V ≥ FC·V_bi = {FC * vbi} V: el vaciamiento no vale; "
                          "C_j por la extrapolación lineal de SPICE")
        else:
            w = w_de(V)
            cj = eps * A / w
            emax = (2 * (vbi - V) / w if perfil == "abrupta"
                    else Q_C * AG * w * w / (8 * eps))
        w_uni = None
        error_uni = None
        if perfil == "abrupta" and razon is not None and w is not None:
            if razon > 10:
                debil = min(NA, ND)
                w_uni = decimal_sqrt(2 * eps * (vbi - V) / (Q_C * debil))
                error_uni = abs(w_uni / w - 1)
            else:
                avisos.append(f"razón de dopajes {razon} ≤ 10: no es unilateral")
        tr.anade("vbi", "V_bi = V_T·ln(NaNd/n_i²)" if perfil == "abrupta"
                 else "V_bi = 2V_T·ln(aW₀/2n_i) (implícita, bisección)",
                 despues=f"V_bi = {vbi} V",
                 motivo="el potencial que equilibra difusión y arrastre")
        if w is not None:
            tr.anade("ancho", "W(V)", despues=f"W = {w} m",
                     motivo=("Poisson con carga constante a cada lado" if perfil == "abrupta"
                             else "Poisson con carga lineal q·a·x"))
        if w_uni is not None:
            tr.anade("unilateral", "W ≈ √(2ε(V_bi−V)/(qN_débil))",
                     despues=f"W_unilateral = {w_uni} m (error {error_uni})",
                     motivo=f"razón de dopajes {razon} > 10: la zona entra en el lado débil")
        tr.anade("cj", f"C_j = C_j0/(1 − V/V_bi)^{M}" + (" (recta de SPICE)" if extrapolado else ""),
                 despues=f"C_j = {cj} F (C_j0 = {cj0} F)",
                 motivo=f"m = {M} es el del perfil {perfil}" if not avisos else avisos[-1])
    # Segundo camino: Poisson numérico sobre la densidad de carga.
    with con_precision():
        if w is None:
            # En la zona extrapolada la recta es continua con C_j(FC·V_bi).
            v_fc = FC * vbi
            cj_fc = cj0 / (1 - FC) ** M
            cj_recta = cj0 / (1 - FC) ** (1 + M) * (1 - FC * (1 + M) + M * v_fc / vbi)
            ok = _cerca(cj_fc, cj_recta, Decimal("1e-30"))
            caida = None
        else:
            if perfil == "abrupta":
                xn, xp = w * NA / (NA + ND), w * ND / (NA + ND)
                # E(x) = (1/ε)∫ρ desde −x_p, por tramos lisos (Gauss no cruza
                # el salto de ρ en x = 0): ρ = −qNa en el lado p, +qNd en el n.
                e_0 = _gauss5(lambda x: -Q_C * NA, -xp, _CERO, 4) / eps

                def campo_p(x):
                    return _gauss5(lambda y: -Q_C * NA, -xp, x, 4) / eps

                def campo_n(x):
                    return e_0 + _gauss5(lambda y: Q_C * ND, _CERO, x, 4) / eps
                caida = (_gauss5(campo_p, -xp, _CERO, 8)
                         + _gauss5(campo_n, _CERO, xn, 8))
            else:
                def rho(x):
                    return Q_C * AG * x
                caida = _caida_poisson(rho, -w / 2, w / 2, eps)
            # La caída es −(V_bi − V) con el convenio E = (1/ε)∫ρ desde el lado p.
            ok = _cerca(abs(caida), vbi - V, Decimal("1e-20"))
            if perfil == "gradual":
                # w0 es w_de(0), la misma expresion (12*eps*vbi/(q*a))^(1/3): se reutiliza.
                ok = ok and _cerca(vbi, 2 * vt * (AG * w0 / (2 * NI)).ln(), Decimal("1e-30"))
    det = ("Poisson integrado reproduce V_bi − V" if ok and w is not None else
           "la recta de SPICE es continua con C_j(FC·V_bi)" if ok else "DIFIERE")
    return _res(calc, "Poisson en vaciamiento",
                {"Vbi": vbi, "W": w, "W0": w0, "W_unilateral": w_uni,
                 "error_unilateral": error_uni, "Emax": emax, "Cj": cj, "Cj0": cj0,
                 "m": M, "extrapolado": extrapolado, "caida_poisson": caida,
                 "avisos": tuple(avisos), "perfil": perfil},
                f"{perfil}, V={v}", tr, ok, det, "V / m / F",
                hipotesis=("aproximación de vaciamiento", f"perfil {perfil}"))


# ---------------------------------------------------------------------------
# §9.2.2: corriente inversa con generación en la zona de carga espacial
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-corriente-inversa", "dispositivos",
    "Corriente inversa: −I_S más la generación SRH en la zona de carga",
    (("IS", "A"), ("Na", "cm-3"), ("Nd", "cm-3"), ("VR", "V"), ("A", "cm2"),
     ("tau0", "s"), ("ni", "cm-3")),
    ("I_difusion", "I_generacion", "I_R", "W", "domina"),
    "I_R = I_S + q·A·n_i·W(V_R)/(2τ₀)",
    "SRH con trampas en el centro del gap y τ_n = τ_p = τ₀; sin fugas superficiales (fuera de alcance)",
    "tasa SRH general (np − n_i²)/(τ(n + p + 2n_i)) integrada en el volumen vaciado", "DE"))


def calc_corriente_inversa(i_s: str, na: str, nd: str, vr: str, area: str,
                           tau0: str, ni: str = "1e10 cm-3", eps_r: str = "11.7",
                           t: str = "300 K"):
    """La corriente inversa real: difusión (``I_S``) más generación en ``W``."""
    calc = CALC["CI-CALC-corriente-inversa"]
    IS = _q(i_s, "A", "IS")
    NA, ND = _leer(na, "concentracion", "Na"), _leer(nd, "concentracion", "Nd")
    VR = _q(vr, "V", "VR")
    A = _leer(area, "area", "A")
    TAU = _q(tau0, "s", "τ0")
    NI = _leer(ni, "concentracion", "ni")
    er = _num(eps_r, "ε_r")
    T = _temperatura(t, "T")
    if IS < 0 or min(NA, ND, A, TAU, NI, er) <= 0 or VR < 0:
        raise EntradaInvalida("I_S ≥ 0, V_R ≥ 0 y el resto positivo")
    tr = Traza()
    with con_precision():
        vt = K_B * T / Q_C
        eps = er * EPS0
        vbi = vt * (NA * ND / (NI * NI)).ln()
        w = decimal_sqrt(2 * eps * (vbi + VR) * (1 / NA + 1 / ND) / Q_C)
        i_gen = Q_C * A * NI * w / (2 * TAU)
        i_r = IS + i_gen
        domina = "generación" if i_gen > IS else "difusión"
        tr.anade("w", "W(V_R) = √(2ε(V_bi+V_R)(1/Na+1/Nd)/q)", despues=f"W = {w} m",
                 motivo="la zona vaciada crece con la tensión inversa")
        tr.anade("gen", "I_gen = q·A·n_i·W/(2τ₀)", despues=f"I_gen = {i_gen} A",
                 motivo="en la zona vaciada n, p ≪ n_i y SRH genera n_i/(2τ₀) pares por volumen")
        tr.anade("total", "I_R = I_S + I_gen", despues=f"I_R = {i_r} A (domina la {domina})",
                 motivo="no ideal: la corriente inversa crece con √V_R, no se satura en I_S")
    with con_precision():
        def u_srh(nn, pp):
            return (nn * pp - NI * NI) / (TAU * (nn + pp + 2 * NI))
        # n = p = 0 en la zona vaciada: U = −n_i/(2τ₀); su integral en W.
        integral = _gauss5(lambda x: -u_srh(_CERO, _CERO), _CERO, w, 4)
        ok = _cerca(Q_C * A * integral, i_gen, Decimal("1e-30"))
    det = ("la tasa SRH general integrada en el volumen vaciado da I_gen" if ok else "DIFIERE")
    return _res(calc, "I_R = I_S + q·A·n_i·W/(2τ₀)",
                {"I_difusion": IS, "I_generacion": i_gen, "I_R": i_r, "W": w,
                 "Vbi": vbi, "domina": domina,
                 "aviso": "no ideal: generación SRH; las fugas superficiales quedan fuera"},
                f"IS={i_s}, VR={vr}, τ0={tau0}", tr, ok, det, "A",
                hipotesis=("SRH simplificado (trampas en el centro, τ_n = τ_p)",
                           "sin fugas superficiales"))


# ---------------------------------------------------------------------------
# §9.2.3: diagrama de bandas calculado
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DiagramaBandas:
    """Bandas de una unión abrupta: ``x`` (m) y energías (eV, E_F,p = 0)."""

    x: tuple
    ec: tuple
    ev: tuple
    ei: tuple
    efn: tuple
    efp: tuple
    xp: Decimal
    xn: Decimal
    vbi: Decimal
    v: Decimal
    eg: Decimal
    verificacion: tuple
    convencion: str


def diagrama_bandas(na: str = "1e17 cm-3", nd: str = "1e16 cm-3", v: str = "0 V",
                    material: str = "Si", ni: str | None = None, t: str = "300 K",
                    puntos: int = 201, tabla: dict | None = None) -> DiagramaBandas:
    """Bandas de la unión abrupta con el potencial de la aproximación de vaciamiento.

    Las energías se miden en eV con el pseudonivel de los huecos del lado p
    como cero. El potencial es el de Poisson por tramos (parábolas) y los
    pseudoniveles son planos en cada zona neutra y se separan ``qV`` dentro
    de la zona vaciada (aproximación de Shockley). Es una **ilustración
    calculada**: las alturas salen de ``V_bi`` y de ``V``.
    """
    mat = _material(material, tabla)
    NA, ND = _leer(na, "concentracion", "Na"), _leer(nd, "concentracion", "Nd")
    V = _q(v, "V", "V")
    T = _temperatura(t, "T")
    # sin n_i dada, la del material a esa temperatura (antes, la de 300 K a cualquiera)
    NI = _leer(ni, "concentracion", "ni") if ni is not None else _ni_de(mat, T, "practica", False)
    if min(NA, ND, NI) <= 0:
        raise EntradaInvalida("Na, Nd y n_i tienen que ser positivas")
    if puntos < 11:
        raise EntradaInvalida("hacen falta al menos 11 puntos")
    with con_precision():
        vt = K_B * T / Q_C
        eps = mat.eps_r * EPS0
        vbi = vt * (NA * ND / (NI * NI)).ln()
        if V >= vbi:
            raise EntradaInvalida(f"V = {V} V ≥ V_bi = {vbi} V: no hay zona vaciada")
        w = decimal_sqrt(2 * eps * (vbi - V) * (1 / NA + 1 / ND) / Q_C)
        xn, xp = w * NA / (NA + ND), w * ND / (NA + ND)
        margen = w
        x0, x1 = -xp - margen, xn + margen
        eg = mat.eg
        # Lado p neutro: E_F,p − E_i = −kT·ln(Na/n_i) ⇒ E_i = kT·ln(Na/n_i).
        ei_p = vt * (NA / NI).ln()
        xs, ec, ev, ei, efn, efp = [], [], [], [], [], []
        for k in range(puntos):
            x = x0 + (x1 - x0) * Decimal(k) / Decimal(puntos - 1)
            if x <= -xp:
                psi = _CERO
            elif x <= 0:
                psi = Q_C * NA * (x + xp) ** 2 / (2 * eps)
            elif x < xn:
                psi = (vbi - V) - Q_C * ND * (xn - x) ** 2 / (2 * eps)
            else:
                psi = vbi - V
            e_i = ei_p - psi
            xs.append(x)
            ei.append(e_i)
            ec.append(e_i + eg / 2)
            ev.append(e_i - eg / 2)
            # en directa los electrones del lado n suben qV: E_F,n − E_F,p = qV
            efp.append(_CERO if x <= xn else V)
            efn.append(V if x >= -xp else _CERO)
        verificacion = _verifica_bandas(xs, ec, ev, efn, efp, xp, xn, NA, ND,
                                        eps, vbi, V, eg, vt * (ND / NI).ln())
    return DiagramaBandas(tuple(xs), tuple(ec), tuple(ev), tuple(ei), tuple(efn),
                          tuple(efp), xp, xn, vbi, V, eg, verificacion,
                          "energías en eV con E_F,p = 0; V > 0 en directa; "
                          "aproximación de vaciamiento y de Shockley")


def _verifica_bandas(xs, ec, ev, efn, efp, xp, xn, NA, ND, eps, vbi, V, eg, ei_n) -> tuple:
    return (
        ("E_C − E_V = E_g en todo punto",
         all(_cerca(c - vv, eg, Decimal("1e-30")) for c, vv in zip(ec, ev)),
         f"E_g = {eg} eV"),
        ("la curvatura total de las bandas es q(V_bi − V)",
         _cerca(ec[0] - ec[-1], vbi - V, Decimal("1e-30")),
         f"E_C(p) − E_C(n) = {ec[0] - ec[-1]} eV; V_bi − V = {vbi - V} V"),
        ("los pseudoniveles se separan qV en la zona vaciada",
         all(_cerca(n - p, V, Decimal("1e-30")) for x, n, p in zip(xs, efn, efp)
             if -xp <= x <= xn),
         f"V = {V} V"),
        ("en la zona n neutra, E_F,n queda donde pide N_d",
         _cerca(efn[-1] - (ec[-1] - eg / 2), ei_n, Decimal("1e-30")),
         f"E_F,n − E_i = kT·ln(N_d/n_i) = {ei_n} eV"),
        ("el potencial es continuo en x = 0",
         _cerca(Q_C * NA * xp * xp / (2 * eps), (vbi - V) - Q_C * ND * xn * xn / (2 * eps),
                Decimal("1e-30")),
         "las dos parábolas se unen en la unión metalúrgica"),
    )


def svg_bandas(d: DiagramaBandas, ancho: int = 640, alto: int = 360) -> str:
    """SVG del diagrama con leyenda; los colores son de la capa «bandas» (§6.9)."""
    xs = d.x
    todas = d.ec + d.ev + d.efn + d.efp
    e_min, e_max = min(todas), max(todas)
    margen = 40

    def px(x):
        return margen + (ancho - 2 * margen) * (x - xs[0]) / (xs[-1] - xs[0])

    def py(e):
        return alto - margen - (alto - 2 * margen) * (e - e_min) / (e_max - e_min)

    def linea(valores, clase, etiqueta):
        puntos = " ".join(f"{px(x):.2f},{py(e):.2f}" for x, e in zip(xs, valores))
        return (f'<polyline class="{clase}" fill="none" points="{puntos}">'
                f"<title>{etiqueta}</title></polyline>")

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" '
        f'role="img" aria-label="Diagrama de bandas de la unión PN">',
        "<style>.ec,.ev{stroke:currentColor;stroke-width:2}"
        ".ei{stroke:currentColor;stroke-dasharray:2 3}"
        ".efn{stroke:#1f77b4;stroke-dasharray:6 3}.efp{stroke:#d62728;stroke-dasharray:6 3}"
        ".zona{fill:currentColor;fill-opacity:0.08}</style>",
        f'<rect class="zona" x="{px(-d.xp):.2f}" y="{margen}" '
        f'width="{px(d.xn) - px(-d.xp):.2f}" height="{alto - 2 * margen}">'
        "<title>zona de carga espacial</title></rect>",
        linea(d.ec, "ec", "E_C"), linea(d.ev, "ev", "E_V"),
        linea(d.ei, "ei", "E_i"), linea(d.efn, "efn", "E_F,n"),
        linea(d.efp, "efp", "E_F,p"),
        f'<text x="{margen}" y="20">q(V_bi − V) = {d.vbi - d.v:.4f} eV; V = {d.v} V</text>',
        "</svg>",
    ]
    return "".join(partes)

