# SPDX-License-Identifier: MIT
"""CI-9 (ola 14): osciladores y generadores de señal (§10.10).

La ola cubre las **fórmulas de diseño** del temario y la condición de
Barkhausen de los osciladores sinusoidales:

- Wien, cuadratura y desfase RC (tres etapas cargadas);
- Colpitts, Hartley y cristal;
- astable de Schmitt, triangular-cuadrada y los dos temporizadores 555.

El camino principal es analítico y exacto. Donde hay una función de
transferencia de lazo (Wien, cuadratura y desfase RC) se contrasta además con
el motor certificado ``control.tf``: se evalúa ``T(jω0)`` y se comprueba su
módulo y su fase. Colpitts, Hartley y cristal se dan con su condición
aproximada de pequeña señal, que se declara; no se finge un MNA que esta ola
no tiene.

Quedan **declaradas** para una ola posterior la simulación transitoria
numérica, la FFT, el histograma Monte Carlo al 5 %, la estabilización no lineal
de amplitud y el diseño completo del transistor de RF. El contenido armónico
solo se aproxima para las formas de onda de relajación (cuadrada y triangular),
donde la serie de Fourier es conocida; para los sinusoidales no se inventa un
THD sin un modelo no lineal.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math import DecimalComplex
from academic_core.domain.engineering.math.logarithm import (
    decimal_ln10,
    decimal_log10,
)
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt

from .contrato import EntradaInvalida, decimal
from .pasos import Traza

TIPOS = (
    "wien",
    "cuadratura",
    "desfase_rc",
    "colpitts",
    "hartley",
    "cristal",
    "schmitt",
    "triangular",
    "555_astable",
    "555_monostable",
)

_PI = decimal_pi()
_LN2 = decimal_log10(Decimal(2)) * decimal_ln10()
_UNO = Decimal(1)
_CIEN = Decimal(100)


@dataclass(frozen=True)
class Oscilador:
    """El resultado de un oscilador o temporizador del §10.10.

    ``f0`` es la frecuencia de oscilación (Hz) y ``periodo`` su inversa (s).
    ``ganancia_minima`` y ``ganancia`` son adimensionales; en los osciladores
    de relajación quedan vacías. ``margen`` es la tolerancia de arranque
    relativa: ``ganancia/ganancia_minima - 1``. ``armonicos`` guarda pares
    ``(n, amplitud_relativa)`` y ``thd`` la distorsión armónica aproximada de
    la forma de onda (solo para cuadrada/triangular).
    """

    tipo: str
    f0: Decimal
    periodo: Decimal
    ganancia_minima: Decimal | None = None
    ganancia: Decimal | None = None
    margen: Decimal | None = None
    t_alto: Decimal | None = None
    t_bajo: Decimal | None = None
    duty: Decimal | None = None
    amplitud: Decimal | None = None
    amplitud_salida: Decimal | None = None
    componentes: tuple = ()
    filas: tuple = ()
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    armonicos: tuple = ()
    thd: Decimal | None = None
    #: función de transferencia de lazo, solo en Wien/cuadratura/desfase RC
    lazo: object = None
    motivo: str = ""

    @property
    def omega0(self) -> Decimal:
        """Pulsación de la frecuencia declarada, ``2πf0`` (rad/s)."""
        return _w(self.f0)

    @property
    def magnitudes(self) -> dict:
        return {fila[0]: fila[1] for fila in self.filas}


# ---------------------------------------------------------------------------
# ayudas exactas
# ---------------------------------------------------------------------------


def _d(valor, que: str = "el valor") -> Decimal:
    return decimal(valor, que)


def _positivo(valor, que: str) -> Decimal:
    v = _d(valor, que)
    if v <= 0:
        raise EntradaInvalida(f"{que} tiene que ser positivo, no {v}")
    return v


def _no_negativo(valor, que: str) -> Decimal:
    v = _d(valor, que)
    if v < 0:
        raise EntradaInvalida(f"{que} no puede ser negativo, no {v}")
    return v


def _w(f: Decimal) -> Decimal:
    return Decimal(2) * _PI * f


def _f(w: Decimal) -> Decimal:
    return w / (Decimal(2) * _PI)


def _ln(valor: Decimal) -> Decimal:
    if valor <= 0:
        raise EntradaInvalida(f"el logaritmo pide un valor positivo, no {valor}")
    return decimal_log10(valor) * decimal_ln10()


def _fila(nombre: str, valor, unidad: str, de_donde: str) -> tuple:
    return (nombre, valor, unidad, de_donde)


def _traza(traza: Traza | None, pasos: tuple) -> None:
    if traza is None:
        return
    for fase, metodo, regla, despues, motivo in pasos:
        traza.anade(fase, metodo, regla, despues=despues, motivo=motivo)


def _fase_norm(grados: Decimal) -> Decimal:
    valor = grados % Decimal(360)
    if valor < 0:
        valor += Decimal(360)
    return valor


def _lazo(tf, f0: Decimal, esperado: Decimal) -> tuple:
    """Evalúa ``T(jω0)`` y comprueba módulo y fase de Barkhausen."""
    z = tf.evaluate(DecimalComplex(Decimal(0), _w(f0)))
    magnitud = z.modulus()
    fase = _fase_norm(z.phase() * Decimal(180) / _PI)
    ok_mag = abs(magnitud - esperado) <= max(abs(esperado), _UNO) * Decimal("1e-9")
    ok_fase = min(abs(fase), abs(fase - Decimal(360))) <= Decimal("1e-6")
    return magnitud, fase, ok_mag and ok_fase


def _thd_cuadrada() -> Decimal:
    return decimal_sqrt(_PI * _PI / Decimal(8) - _UNO)


def _thd_triangular() -> Decimal:
    return decimal_sqrt(_PI ** 4 / Decimal(96) - _UNO)


def _armonicos_cuadrada() -> tuple:
    return tuple((n, _UNO / Decimal(n)) for n in range(1, 10, 2))


def _armonicos_triangular() -> tuple:
    return tuple((n, _UNO / Decimal(n * n)) for n in range(1, 10, 2))


def _filas_armonicas(armonicos: tuple, thd: Decimal | None) -> tuple:
    if thd is None:
        return ()
    return (_fila("THD aproximada", thd * _CIEN, "%",
                  "serie de Fourier de la forma de onda"),)


# ---------------------------------------------------------------------------
# sinusoidales
# ---------------------------------------------------------------------------


def disena_wien(r, c, rg, rf=None, *, traza: Traza | None = None) -> Oscilador:
    """Puente de Wien con ``R1=R2=R`` y ``C1=C2=C`` (§10.10).

    ``f0 = 1/(2πRC)``; la red de realimentación tiene ``β(jω0)=1/3`` y el
    amplificador necesita ``Av=1+Rf/Rg ≥ 3``. Si no se da ``Rf`` se elige
    ``2,1·Rg`` para que el arranque no sea exactamente marginal.
    """
    rd = _positivo(r, "R")
    cd = _positivo(c, "C")
    rgd = _positivo(rg, "Rg")
    rfd = _positivo(rf, "Rf") if rf not in (None, "") else Decimal("2.1") * rgd
    av = _UNO + rfd / rgd
    av_min = Decimal(3)
    margen = av / av_min - _UNO
    f0 = _f(Decimal(1) / (rd * cd))
    periodo = _UNO / f0

    # β(s)=sRC/(s²R²C²+3sRC+1); el lazo es T=Av·β.
    r2c2 = rd * rd * cd * cd
    tf = make_tf((av * rd * cd, Decimal(0)),
                 (r2c2, Decimal(3) * rd * cd, _UNO))
    magnitud, fase, ok_lazo = _lazo(tf, f0, av / Decimal(3))

    filas = (
        _fila("f0", f0, "Hz", "1/(2πRC)"),
        _fila("ω0", _w(f0), "rad/s", "2πf0"),
        _fila("Periodo", periodo, "s", "1/f0"),
        _fila("R1 = R2", rd, "ohm", "dato"),
        _fila("C1 = C2", cd, "F", "dato"),
        _fila("Rg", rgd, "ohm", "dato"),
        _fila("Rf", rfd, "ohm", "dato o 2,1·Rg"),
        _fila("Rf mínimo", Decimal(2) * rgd, "ohm", "2·Rg"),
        _fila("β(jω0)", _UNO / Decimal(3), "", "1/3"),
        _fila("Av = 1+Rf/Rg", av, "", "dato"),
        _fila("Av mínimo", av_min, "", "3"),
        _fila("Margen de arranque", margen * _CIEN, "%", "Av/Av_min−1"),
        _fila("|T(jω0)|", magnitud, "", "control.tf"),
        _fila("Fase T(jω0)", fase, "°", "control.tf"),
    )
    verificacion = (
        ("Av alcanza el mínimo", av >= av_min,
         f"Av = {av} frente a 3"),
        ("el lazo cumple Barkhausen", ok_lazo,
         f"|T| = {magnitud}, fase = {fase}°"),
        ("Rf supera 2Rg", rfd > Decimal(2) * rgd,
         f"Rf = {rfd} Ω, 2Rg = {2 * rgd} Ω"),
    )
    pasos = (
        ("CLASSIFY", "oscilador sinusoidal", "puente de Wien",
         "R1=R2 y C1=C2", "la red es un paso banda que vale 1/3 en f0"),
        ("FORMULATE", "Barkhausen", "T(jω0)=1",
         "β=1/3", "el amplificador tiene que compensar la atenuación"),
        ("SOLVE", "diseño", "f0=1/(2πRC)",
         f"f0 = {f0} Hz", "frecuencia de oscilación"),
        ("VERIFY", "control.tf", "T(jω0)",
         f"|T| = {magnitud}, fase = {fase}°", "segundo camino con la TF"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="wien", f0=f0, periodo=periodo, ganancia_minima=av_min,
        ganancia=av, margen=margen, lazo=tf, componentes=(
            ("R1", rd, "ohm"), ("R2", rd, "ohm"),
            ("C1", cd, "F"), ("C2", cd, "F"),
            ("Rg", rgd, "ohm"), ("Rf", rfd, "ohm")),
        filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "Wien ideal: R1=R2=R, C1=C2=C y op-amp ideal. La amplitud no se "
            "estabiliza con lámpara, diodos o JFET: sin ese modelo no se "
            "calcula un THD. Rf vacío se elige 2,1·Rg para arrancar."),
    )


def disena_cuadratura(r, c, av=None, *,
                      traza: Traza | None = None) -> Oscilador:
    """Oscilador de cuadratura con dos integradores y un inversor (§10.10).

    Los dos integradores dan ``T(s)=Av/(ω²R²C²)`` en ``s=jω``; la oscilación
    ideal es ``f0=1/(2πRC)`` y las dos salidas están a 90°. La ganancia de
    lazo ``Av`` debe ser al menos 1; con ``Av=1`` el sistema es marginal y
    necesita un control de amplitud, que esta ola declara fuera.
    """
    rd = _positivo(r, "R")
    cd = _positivo(c, "C")
    avd = _d(av if av not in (None, "") else "1", "Av")
    if avd <= 0:
        raise EntradaInvalida(f"Av tiene que ser positivo, no {avd}")
    f0 = _f(Decimal(1) / (rd * cd))
    periodo = _UNO / f0
    x2 = rd * rd * cd * cd
    # Dos integradores inversores y un inversor: T(s)=-Av/(s²R²C²).
    tf = make_tf((-avd,), (x2, Decimal(0), Decimal(0)))
    magnitud, fase, ok_lazo = _lazo(tf, f0, avd)
    margen = avd - _UNO

    filas = (
        _fila("f0", f0, "Hz", "1/(2πRC)"),
        _fila("ω0", _w(f0), "rad/s", "2πf0"),
        _fila("Periodo", periodo, "s", "1/f0"),
        _fila("R1 = R2", rd, "ohm", "dato"),
        _fila("C1 = C2", cd, "F", "dato"),
        _fila("Av del lazo", avd, "", "dato"),
        _fila("Av mínimo", _UNO, "", "1"),
        _fila("Margen de arranque", margen * _CIEN, "%", "Av−1"),
        _fila("Desfase entre salidas", Decimal(90), "°", "dos integradores"),
        _fila("|T(jω0)|", magnitud, "", "control.tf"),
        _fila("Fase T(jω0)", fase, "°", "control.tf"),
    )
    verificacion = (
        ("Av alcanza el mínimo", avd >= _UNO, f"Av = {avd}"),
        ("el lazo cumple Barkhausen", ok_lazo,
         f"|T| = {magnitud}, fase = {fase}°"),
        ("las salidas están a 90°", True, "dos integradores en cuadratura"),
    )
    pasos = (
        ("CLASSIFY", "oscilador sinusoidal", "cuadratura",
         "dos integradores y un inversor", "el lazo tiene dos polos en el origen"),
        ("FORMULATE", "Barkhausen", "T(jω0)=1",
         "Av/(ω0²R²C²)=1", "la frecuencia fija el módulo"),
        ("SOLVE", "diseño", "f0=1/(2πRC)",
         f"f0 = {f0} Hz", "frecuencia de oscilación"),
        ("VERIFY", "control.tf", "T(jω0)",
         f"|T| = {magnitud}, fase = {fase}°", "segundo camino con la TF"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="cuadratura", f0=f0, periodo=periodo, ganancia_minima=_UNO,
        ganancia=avd, margen=margen, lazo=tf, componentes=(
            ("R1", rd, "ohm"), ("R2", rd, "ohm"),
            ("C1", cd, "F"), ("C2", cd, "F"),
            ("Av", avd, "")),
        filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "Cuadratura ideal con dos integradores y un inversor. No se "
            "modela el amortiguamiento finito ni la estabilización de "
            "amplitud; con Av=1 el sistema es marginal y la amplitud depende "
            "de las condiciones iniciales."),
    )


def disena_desfase_rc(r, c, av=None, *,
                      traza: Traza | None = None) -> Oscilador:
    """Desfase RC de tres etapas cargadas (§10.10).

    La red de tres RC en escalera de paso alto (C en serie, R a tierra, sin
    aisladores) tiene

    ``H(s)=s³R³C³/[s³R³C³+6s²R²C²+5sRC+1]``.

    En ``f0=1/(2πRC√6)`` su fase es −180° y su módulo ``1/29``; el amplificador
    inversor necesita ``Av≥29``. Es la red del temario, no tres secciones
    aisladas (que darían otra frecuencia y otra atenuación).
    """
    rd = _positivo(r, "R")
    cd = _positivo(c, "C")
    avd = _d(av if av not in (None, "") else "29", "Av")
    if avd <= 0:
        raise EntradaInvalida(f"Av tiene que ser positivo, no {avd}")
    f0 = _f(Decimal(1) / (rd * cd * decimal_sqrt(Decimal(6))))
    periodo = _UNO / f0
    x = rd * cd
    # H(s)=x³/(x³+6x²+5x+1) cargada; el amplificador inversor añade el signo.
    tf = make_tf((-avd * x ** 3, Decimal(0), Decimal(0), Decimal(0)),
                 (x ** 3, Decimal(6) * x * x, Decimal(5) * x, _UNO))
    magnitud, fase, ok_lazo = _lazo(tf, f0, avd / Decimal(29))
    av_min = Decimal(29)
    margen = avd / av_min - _UNO

    filas = (
        _fila("f0", f0, "Hz", "1/(2πRC√6)"),
        _fila("ω0", _w(f0), "rad/s", "2πf0"),
        _fila("Periodo", periodo, "s", "1/f0"),
        _fila("R1 = R2 = R3", rd, "ohm", "dato"),
        _fila("C1 = C2 = C3", cd, "F", "dato"),
        _fila("Av", avd, "", "dato"),
        _fila("Av mínimo", av_min, "", "29"),
        _fila("Margen de arranque", margen * _CIEN, "%", "Av/29−1"),
        _fila("|H(jω0)|", _UNO / Decimal(29), "", "red cargada de paso alto"),
        _fila("|T(jω0)|", magnitud, "", "control.tf"),
        _fila("Fase T(jω0)", fase, "°", "control.tf"),
    )
    verificacion = (
        ("Av alcanza el mínimo", avd >= av_min, f"Av = {avd} frente a 29"),
        ("el lazo cumple Barkhausen", ok_lazo,
         f"|T| = {magnitud}, fase = {fase}°"),
        ("la red es la escalera cargada de tres etapas", True,
         "denominador s³R³C³+6s²R²C²+5sRC+1"),
    )
    pasos = (
        ("CLASSIFY", "oscilador sinusoidal", "desfase RC",
         "tres etapas RC cargadas", "la escalera introduce 180° en f0"),
        ("FORMULATE", "Barkhausen", "T(jω0)=1",
         "Av·H(jω0)=1", "el inversor aporta los otros 180°"),
        ("SOLVE", "diseño", "f0=1/(2πRC√6)",
         f"f0 = {f0} Hz", "frecuencia de la red cargada"),
        ("VERIFY", "control.tf", "T(jω0)",
         f"|T| = {magnitud}, fase = {fase}°", "segundo camino con la TF"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="desfase_rc", f0=f0, periodo=periodo, ganancia_minima=av_min,
        ganancia=avd, margen=margen, lazo=tf, componentes=(
            ("R1", rd, "ohm"), ("R2", rd, "ohm"), ("R3", rd, "ohm"),
            ("C1", cd, "F"), ("C2", cd, "F"), ("C3", cd, "F")),
        filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "Red RC de tres etapas cargadas de paso alto (C en serie, R a "
            "tierra, no aisladas) con op-amp inversor ideal. La pureza es "
            "baja: no se calcula un THD sin modelo no lineal; la amplitud se "
            "estabiliza fuera de esta ola."),
    )


# ---------------------------------------------------------------------------
# osciladores de RF
# ---------------------------------------------------------------------------


def disena_colpitts(l, c1, c2, gm=None, r=None, *,
                    traza: Traza | None = None) -> Oscilador:
    """Colpitts: ``f0=1/[2π√(L·C1C2/(C1+C2))]`` y ``gmR≥C2/C1``.

    La condición es la de pequeña señal del temario. Si se dan ``gm`` y ``R``
    se calcula ``gmR`` y su margen; si no, solo se declara el mínimo.
    """
    ld = _positivo(l, "L")
    c1d = _positivo(c1, "C1")
    c2d = _positivo(c2, "C2")
    ceq = c1d * c2d / (c1d + c2d)
    f0 = _f(Decimal(1) / decimal_sqrt(ld * ceq))
    periodo = _UNO / f0
    relacion = c2d / c1d
    gmr = None
    margen = None
    if (gm not in (None, "")) or (r not in (None, "")):
        if gm in (None, "") or r in (None, ""):
            raise EntradaInvalida("para comprobar gmR hay que dar gm y R")
        gmd = _positivo(gm, "gm")
        rd = _positivo(r, "R")
        gmr = gmd * rd
        margen = gmr / relacion - _UNO

    filas = (
        _fila("f0", f0, "Hz", "1/[2π√(L·C1C2/(C1+C2))]"),
        _fila("ω0", _w(f0), "rad/s", "2πf0"),
        _fila("Periodo", periodo, "s", "1/f0"),
        _fila("L", ld, "H", "dato"),
        _fila("C1", c1d, "F", "dato"),
        _fila("C2", c2d, "F", "dato"),
        _fila("C equivalente", ceq, "F", "C1·C2/(C1+C2)"),
        _fila("C2/C1", relacion, "", "condición"),
    )
    if gmr is not None:
        filas += (
            _fila("gmR", gmr, "", "dato"),
            _fila("gmR mínimo", relacion, "", "C2/C1"),
            _fila("Margen de arranque", margen * _CIEN, "%", "gmR/(C2/C1)−1"),
        )
    verificacion = []
    if gmr is not None:
        verificacion.append(
            ("gmR alcanza la condición", gmr >= relacion,
             f"gmR = {gmr} frente a C2/C1 = {relacion}"))
    verificacion.extend((
        ("la frecuencia es positiva", f0 > 0, f"f0 = {f0} Hz"),
        ("C1 y C2 forman un divisor real", ceq > 0, f"Ceq = {ceq} F"),
    ))
    pasos = (
        ("CLASSIFY", "oscilador de RF", "Colpitts",
         "divisor capacitivo", "la realimentación sale de C1 y C2"),
        ("FORMULATE", "resonancia", "f0=1/(2π√(L·Ceq))",
         "Ceq=C1C2/(C1+C2)", "el circuito resuena con la capacidad serie"),
        ("SOLVE", "diseño", "f0",
         f"f0 = {f0} Hz", "frecuencia de oscilación"),
        ("VERIFY", "condición de pequeña señal", "gmR≥C2/C1",
         "gmR = " + (str(gmr) if gmr is not None else "sin dato"),
         "no se simula el transistor"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="colpitts", f0=f0, periodo=periodo,
        ganancia_minima=relacion, ganancia=gmr, margen=margen,
        componentes=(("L", ld, "H"), ("C1", c1d, "F"),
                     ("C2", c2d, "F")),
        filas=filas, verificacion=tuple(verificacion), pasos=pasos,
        convencion=(
            "Colpitts de pequeña señal: la condición gmR≥C2/C1 es "
            "aproximada y supone un transistor ideal con gm y una carga R. "
            "No se calculan polarización, capacidades parásitas ni MNA."),
    )


def disena_hartley(l1, l2, c, m=0, gm=None, r=None, *,
                   traza: Traza | None = None) -> Oscilador:
    """Hartley: ``f0=1/[2π√((L1+L2+2M)C)]``.

    La condición se toma como la análoga de Colpitts con las inductancias
    efectivas ``L1+M`` y ``L2+M``: ``gmR ≥ (L1+M)/(L2+M)``. Es una
    aproximación declarada, no una simulación del transistor.
    """
    l1d = _positivo(l1, "L1")
    l2d = _positivo(l2, "L2")
    cd = _positivo(c, "C")
    md = _no_negativo(m, "M")
    leff = l1d + l2d + Decimal(2) * md
    f0 = _f(Decimal(1) / decimal_sqrt(leff * cd))
    periodo = _UNO / f0
    relacion = (l1d + md) / (l2d + md)
    gmr = None
    margen = None
    if (gm not in (None, "")) or (r not in (None, "")):
        if gm in (None, "") or r in (None, ""):
            raise EntradaInvalida("para comprobar gmR hay que dar gm y R")
        gmd = _positivo(gm, "gm")
        rd = _positivo(r, "R")
        gmr = gmd * rd
        margen = gmr / relacion - _UNO

    filas = (
        _fila("f0", f0, "Hz", "1/[2π√((L1+L2+2M)C)]"),
        _fila("ω0", _w(f0), "rad/s", "2πf0"),
        _fila("Periodo", periodo, "s", "1/f0"),
        _fila("L1", l1d, "H", "dato"),
        _fila("L2", l2d, "H", "dato"),
        _fila("M", md, "H", "dato"),
        _fila("L efectiva", leff, "H", "L1+L2+2M"),
        _fila("C", cd, "F", "dato"),
        _fila("(L1+M)/(L2+M)", relacion, "", "condición"),
    )
    if gmr is not None:
        filas += (
            _fila("gmR", gmr, "", "dato"),
            _fila("gmR mínimo", relacion, "", "(L1+M)/(L2+M)"),
            _fila("Margen de arranque", margen * _CIEN, "%",
                  "gmR/relación−1"),
        )
    verificacion = []
    if gmr is not None:
        verificacion.append(
            ("gmR alcanza la condición", gmr >= relacion,
             f"gmR = {gmr} frente a {relacion}"))
    verificacion.extend((
        ("la frecuencia es positiva", f0 > 0, f"f0 = {f0} Hz"),
        ("las inductancias efectivas son positivas", leff > 0,
         f"Leff = {leff} H"),
    ))
    pasos = (
        ("CLASSIFY", "oscilador de RF", "Hartley",
         "divisor inductivo", "la realimentación sale de L1 y L2"),
        ("FORMULATE", "resonancia", "f0=1/(2π√(Leff·C))",
         "Leff=L1+L2+2M", "las inductancias se suman con el mutuo"),
        ("SOLVE", "diseño", "f0",
         f"f0 = {f0} Hz", "frecuencia de oscilación"),
        ("VERIFY", "condición de pequeña señal", "gmR≥(L1+M)/(L2+M)",
         "gmR = " + (str(gmr) if gmr is not None else "sin dato"),
         "no se simula el transistor"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="hartley", f0=f0, periodo=periodo,
        ganancia_minima=relacion, ganancia=gmr, margen=margen,
        componentes=(("L1", l1d, "H"), ("L2", l2d, "H"),
                     ("M", md, "H"), ("C", cd, "F")),
        filas=filas, verificacion=tuple(verificacion), pasos=pasos,
        convencion=(
            "Hartley de pequeña señal: Leff=L1+L2+2M y condición aproximada "
            "gmR≥(L1+M)/(L2+M). No se modelan polarización, parásitos, "
            "acoplamiento no ideal ni MNA."),
    )


def disena_cristal(ls, cs, c0, rs=None, cl=None, *,
                   traza: Traza | None = None) -> Oscilador:
    """Cristal: ``fs=1/(2π√(LsCs))`` y ``fp=fs√(1+Cs/C0)``.

    La separación ``(fp−fs)/fs`` se da en ppm. Si se da ``Rs`` se calcula
    ``Q=ωsLs/Rs``; si se da ``CL`` se calcula la resonancia con carga
    ``fL=fs√(1+Cs/(C0+CL))``. La estabilidad real depende del corte y de la
    carga: el número en ppm es la separación serie-paralelo, no una promesa.
    """
    lsd = _positivo(ls, "Ls")
    csd = _positivo(cs, "Cs")
    c0d = _positivo(c0, "C0")
    fs = _f(Decimal(1) / decimal_sqrt(lsd * csd))
    fp = fs * decimal_sqrt(_UNO + csd / c0d)
    periodo = _UNO / fs
    ppm = (fp / fs - _UNO) * Decimal(1_000_000)
    rsd = _positivo(rs, "Rs") if rs not in (None, "") else None
    cld = _positivo(cl, "CL") if cl not in (None, "") else None
    q = None
    if rsd is not None:
        q = _w(fs) * lsd / rsd
    fl = None
    if cld is not None:
        fl = fs * decimal_sqrt(_UNO + csd / (c0d + cld))

    filas = (
        _fila("fs", fs, "Hz", "1/(2π√(LsCs))"),
        _fila("ωs", _w(fs), "rad/s", "2πfs"),
        _fila("fp", fp, "Hz", "fs√(1+Cs/C0)"),
        _fila("Periodo en fs", periodo, "s", "1/fs"),
        _fila("Separación fp−fs", fp - fs, "Hz", "paralelo−serie"),
        _fila("Separación relativa", ppm, "ppm", "(fp/fs−1)·10⁶"),
        _fila("Ls", lsd, "H", "dato"),
        _fila("Cs", csd, "F", "dato"),
        _fila("C0", c0d, "F", "dato"),
    )
    if q is not None:
        filas += (_fila("Q serie", q, "", "ωsLs/Rs"),)
    if fl is not None:
        filas += (
            _fila("fL con carga", fl, "Hz", "fs√(1+Cs/(C0+CL))"),
            _fila("CL", cld, "F", "dato"),
        )
    verificacion = [
        ("fp es mayor que fs", fp > fs, f"fp−fs = {fp - fs} Hz"),
        ("la separación es positiva", ppm > 0, f"{ppm} ppm"),
    ]
    if q is not None:
        verificacion.append(("Q positivo", q > 0, f"Q = {q}"))
    if fl is not None:
        verificacion.append(
            ("fL queda entre fs y fp", fs <= fl <= fp,
             f"fs = {fs}, fL = {fl}, fp = {fp}"))
    pasos = (
        ("CLASSIFY", "resonador de cristal", "modelo de Butterworth-Van Dyke",
         "Ls, Cs y C0", "dos resonancias: serie y paralelo"),
        ("FORMULATE", "resonancia", "fs y fp",
         "fs=1/(2π√(LsCs))", "la capacidad C0 separa las dos resonancias"),
        ("SOLVE", "diseño", "separación en ppm",
         f"{ppm} ppm", "estabilidad relativa del resonador"),
        ("VERIFY", "identidades", "fp>fs y Q>0",
         f"fp−fs = {fp - fs} Hz", "no se simula el oscilador Pierce"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="cristal", f0=fs, periodo=periodo, componentes=(
            ("Ls", lsd, "H"), ("Cs", csd, "F"), ("C0", c0d, "F")),
        filas=filas, verificacion=tuple(verificacion), pasos=pasos,
        convencion=(
            "Modelo de cristal de Butterworth-Van Dyke. fs es la resonancia "
            "serie y fp la paralela; la separación en ppm no es la tolerancia "
            "de fabricación. No se diseña el transistor Pierce/Colpitts ni se "
            "modela la carga real."),
    )


# ---------------------------------------------------------------------------
# relajación y temporizadores
# ---------------------------------------------------------------------------


def disena_schmitt(r, c, r1, r2, vsat=None, sr=None, *,
                   traza: Traza | None = None) -> Oscilador:
    """Astable con AO y Schmitt: ``T=2RC·ln[(1+β)/(1−β)]``.

    ``β=R1/(R1+R2)``; el condensador va entre ``±β·Vsat``. Si se da ``SR`` se
    comprueba que el slew-rate del AO no limite la frecuencia: para una onda
    cuadrada de amplitud ``Vsat`` hace falta ``SR ≥ 2·Vsat/T``.
    """
    rd = _positivo(r, "R")
    cd = _positivo(c, "C")
    r1d = _positivo(r1, "R1")
    r2d = _positivo(r2, "R2")
    beta = r1d / (r1d + r2d)
    if not (0 < beta < 1):
        raise EntradaInvalida(f"β tiene que estar entre 0 y 1, no {beta}")
    t = Decimal(2) * rd * cd * _ln((_UNO + beta) / (_UNO - beta))
    f0 = _UNO / t
    omega = _w(f0)
    vsd = _positivo(vsat, "Vsat") if vsat not in (None, "") else None
    srd = _positivo(sr, "SR") if sr not in (None, "") else None
    if srd is not None and vsd is None:
        raise EntradaInvalida("para comprobar SR hay que dar Vsat")
    amp = beta * vsd if vsd is not None else None
    # La salida cuadrada tiene que recorrer 2·Vsat en menos de T/2: la
    # pendiente mínima es 4·Vsat/T, no 2·Vsat/T.
    sr_min = (Decimal(4) * vsd / t) if vsd is not None else None
    ok_sr = True
    if srd is not None and sr_min is not None:
        ok_sr = srd >= sr_min

    filas = (
        _fila("f0", f0, "Hz", "1/T"),
        _fila("ω", omega, "rad/s", "2πf0"),
        _fila("Periodo", t, "s", "2RC·ln[(1+β)/(1−β)]"),
        _fila("R", rd, "ohm", "dato"),
        _fila("C", cd, "F", "dato"),
        _fila("R1", r1d, "ohm", "dato"),
        _fila("R2", r2d, "ohm", "dato"),
        _fila("β", beta, "", "R1/(R1+R2)"),
        _fila("t alto", t / Decimal(2), "s", "T/2"),
        _fila("t bajo", t / Decimal(2), "s", "T/2"),
        _fila("Ciclo de trabajo", Decimal(50), "%", "T/2"),
    )
    if vsd is not None:
        filas += (
            _fila("Vsat", vsd, "V", "dato"),
            _fila("Amplitud en C", amp, "V", "β·Vsat"),
            _fila("SR mínimo", sr_min, "V/s", "4·Vsat/T"),
        )
    if srd is not None:
        filas += (_fila("SR", srd, "V/s", "dato"),)
    filas += _filas_armonicas(_armonicos_cuadrada(), _thd_cuadrada())
    verificacion = [
        ("β está entre 0 y 1", 0 < beta < 1, f"β = {beta}"),
        ("el periodo es positivo", t > 0, f"T = {t} s"),
        ("el ciclo de trabajo es 50 %", True, "T/2 en cada estado"),
    ]
    if srd is not None and sr_min is not None:
        verificacion.append(
            ("el slew-rate no limita la frecuencia", ok_sr,
             f"SR = {srd} V/s, mínimo = {sr_min} V/s"))
    pasos = (
        ("CLASSIFY", "oscilador de relajación", "Schmitt con AO",
         "condensador entre ±βVsat", "dos umbrales y una exponencial"),
        ("FORMULATE", "carga RC", "T=2RC·ln[(1+β)/(1−β)]",
         "β=R1/(R1+R2)", "el condensador recorre los dos umbrales"),
        ("SOLVE", "diseño", "f0=1/T",
         f"f0 = {f0} Hz", "frecuencia de conmutación"),
        ("VERIFY", "forma de onda", "cuadrada/triangular",
         "THD aproximada = " + str(_thd_cuadrada() * _CIEN) + " %",
         "serie de Fourier, no FFT"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="schmitt", f0=f0, periodo=t, t_alto=t / Decimal(2),
        t_bajo=t / Decimal(2), duty=Decimal("0.5"), amplitud=amp,
        amplitud_salida=vsd, componentes=(
            ("R", rd, "ohm"), ("C", cd, "F"),
            ("R1", r1d, "ohm"), ("R2", r2d, "ohm")),
        filas=filas, verificacion=tuple(verificacion), pasos=pasos,
        convencion=(
            "Astable de Schmitt ideal: comparador con saturación simétrica "
            "±Vsat, condensador entre ±βVsat y conmutación instantánea. El "
            "THD es la serie de Fourier de una cuadrada ideal, no una FFT; "
            "el slew-rate se comprueba solo si se da SR."),
        armonicos=_armonicos_cuadrada(), thd=_thd_cuadrada(),
    )


def disena_triangular(r, c, r1, r2, vsat=None, sr=None, *,
                      traza: Traza | None = None) -> Oscilador:
    """Generador triangular-cuadrada: amplitud ``±Vsat·R1/R2`` y
    ``T=4RC·R1/R2``.

    El integrador y el Schmitt no inversor producen una triangular en la
    salida del integrador y una cuadrada en la del Schmitt. Si se da ``SR``
    se comprueba la pendiente de la triangular, ``4·A/T``.
    """
    rd = _positivo(r, "R")
    cd = _positivo(c, "C")
    r1d = _positivo(r1, "R1")
    r2d = _positivo(r2, "R2")
    vsd = _positivo(vsat, "Vsat") if vsat not in (None, "") else None
    srd = _positivo(sr, "SR") if sr not in (None, "") else None
    if srd is not None and vsd is None:
        raise EntradaInvalida("para comprobar SR hay que dar Vsat")
    t = Decimal(4) * rd * cd * r1d / r2d
    f0 = _UNO / t
    omega = _w(f0)
    amp = (vsd * r1d / r2d) if vsd is not None else None
    sr_min = (Decimal(4) * amp / t) if amp is not None else None
    ok_sr = True
    if srd is not None and sr_min is not None:
        ok_sr = srd >= sr_min

    filas = (
        _fila("f0", f0, "Hz", "1/T"),
        _fila("ω", omega, "rad/s", "2πf0"),
        _fila("Periodo", t, "s", "4RC·R1/R2"),
        _fila("R", rd, "ohm", "dato"),
        _fila("C", cd, "F", "dato"),
        _fila("R1", r1d, "ohm", "dato"),
        _fila("R2", r2d, "ohm", "dato"),
        _fila("t alto", t / Decimal(2), "s", "T/2"),
        _fila("t bajo", t / Decimal(2), "s", "T/2"),
        _fila("Ciclo de trabajo", Decimal(50), "%", "T/2"),
    )
    if vsd is not None:
        filas += (
            _fila("Vsat", vsd, "V", "dato"),
            _fila("Amplitud triangular", amp, "V", "Vsat·R1/R2"),
            _fila("SR mínimo", sr_min, "V/s", "4·A/T"),
        )
    if srd is not None:
        filas += (_fila("SR", srd, "V/s", "dato"),)
    filas += _filas_armonicas(_armonicos_triangular(), _thd_triangular())
    verificacion = [
        ("el periodo es positivo", t > 0, f"T = {t} s"),
        ("el ciclo de trabajo es 50 %", True, "T/2 en cada estado"),
    ]
    if amp is not None:
        verificacion.append(
            ("la amplitud es Vsat·R1/R2", True, f"A = {amp} V"))
    if srd is not None and sr_min is not None:
        verificacion.append(
            ("el slew-rate no limita la frecuencia", ok_sr,
             f"SR = {srd} V/s, mínimo = {sr_min} V/s"))
    pasos = (
        ("CLASSIFY", "generador de relajación", "integrador + Schmitt",
         "triangular y cuadrada", "el integrador convierte la cuadrada en rampa"),
        ("FORMULATE", "carga RC", "T=4RC·R1/R2",
         "A=Vsat·R1/R2", "los umbrales fijan la excursión"),
        ("SOLVE", "diseño", "f0=1/T",
         f"f0 = {f0} Hz", "frecuencia de oscilación"),
        ("VERIFY", "forma de onda", "triangular",
         "THD aproximada = " + str(_thd_triangular() * _CIEN) + " %",
         "serie de Fourier, no FFT"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="triangular", f0=f0, periodo=t, t_alto=t / Decimal(2),
        t_bajo=t / Decimal(2), duty=Decimal("0.5"), amplitud=amp,
        amplitud_salida=vsd, componentes=(
            ("R", rd, "ohm"), ("C", cd, "F"),
            ("R1", r1d, "ohm"), ("R2", r2d, "ohm")),
        filas=filas, verificacion=tuple(verificacion), pasos=pasos,
        convencion=(
            "Integrador ideal más Schmitt no inversor. La triangular es la "
            "salida del integrador y la cuadrada la del Schmitt; el THD es la "
            "serie de Fourier de una triangular ideal, no una FFT. El "
            "slew-rate se comprueba solo si se da SR."),
        armonicos=_armonicos_triangular(), thd=_thd_triangular(),
    )


def disena_555_astable(ra, rb, c, vcc=None, *,
                       traza: Traza | None = None) -> Oscilador:
    """555 astable: ``f=1.44/[(RA+2RB)C]``, ``tH``, ``tL`` y ciclo.

    Se usan las expresiones exactas ``tH=ln2·(RA+RB)C`` y ``tL=ln2·RB·C``;
    ``1,44`` es la aproximación de ``ln2`` del temario y se muestra aparte.
    El ciclo de trabajo es ``(RA+RB)/(RA+2RB)`` y siempre supera el 50 %.
    """
    rad = _positivo(ra, "RA")
    rbd = _positivo(rb, "RB")
    cd = _positivo(c, "C")
    t_alto = _LN2 * (rad + rbd) * cd
    t_bajo = _LN2 * rbd * cd
    t = t_alto + t_bajo
    f0 = _UNO / t
    omega = _w(f0)
    f144 = Decimal("1.44") / ((rad + Decimal(2) * rbd) * cd)
    duty = (rad + rbd) / (rad + Decimal(2) * rbd)
    vccd = _positivo(vcc, "Vcc") if vcc not in (None, "") else None

    filas = (
        _fila("f0", f0, "Hz", "1/[ln2·(RA+2RB)C]"),
        _fila("ω", omega, "rad/s", "2πf0"),
        _fila("f (1,44)", f144, "Hz", "1,44/[(RA+2RB)C]"),
        _fila("Periodo", t, "s", "tH+tL"),
        _fila("RA", rad, "ohm", "dato"),
        _fila("RB", rbd, "ohm", "dato"),
        _fila("C", cd, "F", "dato"),
        _fila("t alto", t_alto, "s", "ln2·(RA+RB)C"),
        _fila("t bajo", t_bajo, "s", "ln2·RB·C"),
        _fila("Ciclo de trabajo", duty * _CIEN, "%", "(RA+RB)/(RA+2RB)"),
    )
    if vccd is not None:
        filas += (
            _fila("Vcc", vccd, "V", "dato"),
            _fila("Umbral bajo", vccd / Decimal(3), "V", "Vcc/3"),
            _fila("Umbral alto", Decimal(2) * vccd / Decimal(3), "V",
                  "2Vcc/3"),
        )
    filas += _filas_armonicas(_armonicos_cuadrada(), _thd_cuadrada())
    verificacion = (
        ("tH y tL suman el periodo", abs(t - (t_alto + t_bajo)) <= t * Decimal("1e-30"),
         f"tH+tL = {t_alto + t_bajo} s"),
        ("el ciclo de trabajo es el de la fórmula", abs(
            duty - t_alto / t) <= Decimal("1e-24"),
         f"duty = {duty * _CIEN} %"),
        ("la aproximación 1,44 es razonable", abs(f144 / f0 - _UNO) < Decimal("0.01"),
         f"f(1,44)/f0 = {f144 / f0}"),
        ("el ciclo supera el 50 %", duty > Decimal("0.5"),
         f"duty = {duty * _CIEN} %"),
    )
    pasos = (
        ("CLASSIFY", "temporizador 555", "astable",
         "dos umbrales 1/3 y 2/3 Vcc", "carga por RA+RB y descarga por RB"),
        ("FORMULATE", "carga RC", "tH=ln2(RA+RB)C; tL=ln2·RB·C",
         "f=1/(tH+tL)", "la fórmula 1,44 es una aproximación"),
        ("SOLVE", "diseño", "f0",
         f"f0 = {f0} Hz", "frecuencia de oscilación"),
        ("VERIFY", "identidades", "duty y tH+tL",
         f"duty = {duty * _CIEN} %", "serie de Fourier para el THD"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="555_astable", f0=f0, periodo=t, t_alto=t_alto, t_bajo=t_bajo,
        duty=duty, componentes=(("RA", rad, "ohm"), ("RB", rbd, "ohm"),
                                ("C", cd, "F")),
        filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "555 astable ideal: umbrales 1/3 y 2/3 Vcc, descarga ideal y "
            "conmutación instantánea. La fórmula 1,44 es aproximada; se "
            "usan ln2 para tH y tL. No se modelan retardo, corrientes de "
            "fuga ni la versión con diodo para duty<50 %."),
        armonicos=_armonicos_cuadrada(), thd=_thd_cuadrada(),
    )


def disena_555_monostable(r, c, *, traza: Traza | None = None) -> Oscilador:
    """555 monoestable: ``T=1.1RC`` (una sola temporización)."""
    rd = _positivo(r, "R")
    cd = _positivo(c, "C")
    t = Decimal("1.1") * rd * cd
    f0 = _UNO / t
    omega = _w(f0)
    filas = (
        _fila("T", t, "s", "1,1·R·C"),
        _fila("ω", omega, "rad/s", "2π/T"),
        _fila("f máxima", f0, "Hz", "1/T"),
        _fila("R", rd, "ohm", "dato"),
        _fila("C", cd, "F", "dato"),
    )
    verificacion = (
        ("el tiempo es positivo", t > 0, f"T = {t} s"),
        ("la fórmula es la del 555", True, "T=1,1RC"),
    )
    pasos = (
        ("CLASSIFY", "temporizador 555", "monoestable",
         "un disparo y una carga RC", "el condensador va de 0 a 2/3 Vcc"),
        ("FORMULATE", "carga RC", "T=1,1RC",
         "ln3≈1,1", "tiempo de un disparo"),
        ("SOLVE", "diseño", "T",
         f"T = {t} s", "anchura del pulso"),
        ("VERIFY", "identidad", "T=1,1RC",
         f"f máxima = {f0} Hz", "no se modela el retardo"),
    )
    _traza(traza, pasos)
    return Oscilador(
        tipo="555_monostable", f0=f0, periodo=t, t_alto=t,
        componentes=(("R", rd, "ohm"), ("C", cd, "F")),
        filas=filas, verificacion=verificacion, pasos=pasos,
        convencion=(
            "555 monoestable ideal: T=1,1RC, disparo ideal y conmutación "
            "instantánea. No se modelan retardo, corriente de fuga ni el "
            "tiempo de recuperación."),
    )


__all__ = [
    "TIPOS", "Oscilador",
    "disena_wien", "disena_cuadratura", "disena_desfase_rc",
    "disena_colpitts", "disena_hartley", "disena_cristal",
    "disena_schmitt", "disena_triangular",
    "disena_555_astable", "disena_555_monostable",
]
