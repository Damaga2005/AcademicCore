# SPDX-License-Identifier: MIT
"""CI-9 (ola 39): lo que `analiza_opamp_real` (ola 34) dejaba fuera.

1. **Deriva térmica** (`deriva_termica`): `Vos(T) = Vos + TCVos·(T − 25 °C)`
   (peor caso: la deriva suma en el sentido de `Vos`) e `IB(T)`: en entrada
   JFET se dobla cada `ib_dobla_c` °C (dato de la tabla); en entrada
   bipolar, `IB + tcib·ΔT` si hay `tcib`, y si no, se declara que `IB(T)` no
   está modelada y se usa la de 25 °C. Segundo camino: la superposición
   resuelta por el MNA de continua de producción con `Vos` e `IB` como
   fuentes.
2. **CMRR y PSRR en frecuencia** (`rechazo_en_frecuencia`): un polo,
   `CMRR(jf) = CMRR0/(1 + jf/f_cm)` (igual para el PSRR). Sin `f_cmrr` ni
   `f_psrr` en los datos se toma el polo dominante `fa = GBW/A0` (supuesto
   declarado: es la forma típica de las curvas de hoja). La entrada
   equivalente `vc/CMRR(jf)` pasa a la salida por la ganancia no inversora
   del lazo `A(jf)/(1 + A(jf)/G_ruido)`. Segundo camino: el MNA de alterna
   con la fuente de error construida con `E` (término `1/CMRR0`) y `H` sobre
   la corriente de un condensador (término `jf/(f_cm·CMRR0)`).
3. **Op-amp de dos polos** (`respuesta_dos_polos`): `A = A0/((1 + s/ωa)(1 +
   s/ω2))`; corte de −3 dB exacto del lazo cerrado (bisección sobre la
   fórmula), margen de fase y pico. Segundo camino: MNA de alterna del
   macromodelo con dos etapas RC.
4. **Carga capacitiva** (`carga_capacitiva`): el polo `fp = 1/(2π·Ro·CL)` en
   el lazo, con la carga de la red de realimentación; margen de fase por la
   fórmula y por el MNA con el lazo abierto en la fuente interna del op-amp.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_atan2, decimal_pi

from . import _mnaut as m
from .contrato import EntradaInvalida, con_precision
from .opamp_lab import OPAMPS

__all__ = [
    "Deriva", "Rechazo", "DosPolos", "CargaC",
    "deriva_termica", "rechazo_en_frecuencia", "respuesta_dos_polos",
    "carga_capacitiva",
]

_UNO = Decimal(1)
_CERO = Decimal(0)


def _c(re, im=_CERO) -> DecimalComplex:
    return DecimalComplex(Decimal(re), Decimal(im))


def _num(x, nombre: str) -> Decimal:
    try:
        d = Decimal(str(x))
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{nombre} no es un número: {x!r}") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{nombre} no es finito")
    return d


def _datos(opamp) -> tuple:
    if isinstance(opamp, str):
        if opamp not in OPAMPS:
            raise EntradaInvalida(f"op-amp desconocido {opamp!r}")
        d = dict(OPAMPS[opamp])
        return d, f"{opamp} ({d.get('_fuente', '')})"
    return dict(opamp), "datos del usuario"


def _dato(d: dict, k: str, defecto=None) -> Decimal:
    if d.get(k) in (None, ""):
        if defecto is not None:
            return Decimal(defecto)
        raise EntradaInvalida(f"falta el dato {k}")
    return _num(d[k], k)


def _montaje(montaje: str) -> str:
    mm = montaje.strip().lower().replace("-", "_")
    if mm not in ("inversor", "no_inversor"):
        raise EntradaInvalida("montaje: «inversor» o «no_inversor»")
    return mm


def _fase_grados(z: DecimalComplex) -> Decimal:
    return decimal_atan2(z.im, z.re) * 180 / decimal_pi()


# ---------------------------------------------------------------------------
# 1. Deriva térmica
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Deriva:
    temperatura: Decimal
    vos_t: Decimal
    ib_t: Decimal
    ios_t: Decimal
    error_salida: Decimal              # peor caso con signo de Vos
    error_mna: Decimal
    ib_modelada: bool
    filas: tuple
    verificacion: tuple
    supuestos: tuple


def deriva_termica(opamp="741", montaje: str = "no_inversor", r1="1000", rf="99000",
                   r_mas="0", temperatura="85") -> Deriva:
    """Error de continua a la salida a `temperatura` °C (peor caso)."""
    mm = _montaje(montaje)
    d, origen = _datos(opamp)
    with con_precision():
        R1, RF, RM = _num(r1, "R1"), _num(rf, "Rf"), _num(r_mas, "R+")
        if R1 <= 0 or RF <= 0 or RM < 0:
            raise EntradaInvalida("R1, Rf > 0 y R+ ≥ 0")
        T = _num(temperatura, "T")
        if not Decimal(-55) <= T <= Decimal(150):
            raise EntradaInvalida("T fuera de −55…150 °C")
        dT = T - 25
        vos, ib, ios = _dato(d, "vos"), _dato(d, "ib"), _dato(d, "ios")
        tc = _dato(d, "tcvos", "0")
        vos_t = vos + tc * abs(dT)              # peor caso: la deriva suma
        supuestos = ["la deriva de Vos suma en el sentido de Vos (peor caso)"]
        ib_modelada = True
        if d.get("ib_dobla_c") not in (None, ""):
            factor = Decimal(2) ** (dT / _dato(d, "ib_dobla_c"))
            ib_t, ios_t = ib * factor, ios * factor
            supuestos.append(f"entrada JFET: IB e Ios se doblan cada {d['ib_dobla_c']} °C")
        elif d.get("tcib") not in (None, ""):
            ib_t = ib + _dato(d, "tcib") * dT
            ios_t = ios
            supuestos.append("IB lineal con tcib")
        else:
            ib_t, ios_t = ib, ios
            ib_modelada = False
            supuestos.append("IB(T) sin dato: se usa la de 25 °C (no modelada)")
        gr = 1 + RF / R1
        ib_mas, ib_menos = ib_t + ios_t / 2, ib_t - ios_t / 2
        error = vos_t * gr + ib_menos * RF - ib_mas * RM * gr
        # Segundo camino: MNA de continua con Vos e IB± como fuentes.
        # Con la señal a cero los dos montajes son el mismo circuito.
        c = Circuit("deriva")
        m.add(c, "R", "r1", R1, {"1": "n", "2": "0"})
        m.add(c, "R", "rf", RF, {"1": "n", "2": "o"})
        if RM > 0:
            m.add(c, "R", "rm", RM, {"1": "p", "2": "0"})
        else:
            m.add(c, "V", "vp0", 0, {"+": "p", "-": "0"})
        # Vos en serie con la entrada no inversora; op-amp ideal (O).
        m.add(c, "V", "vos", vos_t, {"+": "q", "-": "p"})
        m.add(c, "I", "ibm", ib_menos, {"+": "0", "-": "n"})   # IB− sale de n
        m.add(c, "I", "ibp", ib_mas, {"+": "0", "-": "p"})     # IB+ sale de p
        m.add(c, "O", "op", None, {"+": "q", "-": "n", "o": "o"})
        error_mna = Decimal(m.dc(c)[0]["o"])
        verificacion = (
            # El MNA de continua de producción devuelve 28 cifras.
            ("el MNA de continua con Vos(T) e IB±(T) como fuentes da el mismo error",
             abs(error_mna - error) <= Decimal("1e-25") * max(abs(error), _UNO),
             f"fórmula: {error} V; MNA: {error_mna} V"),
        )
        filas = (("Datos", origen, "", ""),
                 ("Vos(T)", vos_t, "V", f"Vos + TCVos·|T − 25| con T = {T} °C"),
                 ("IB(T)", ib_t, "A", supuestos[-1]),
                 ("Ios(T)", ios_t, "A", ""),
                 ("Error a la salida", error, "V", "Vos·G + IB−·Rf − IB+·R+·G"))
        return Deriva(temperatura=T, vos_t=vos_t, ib_t=ib_t, ios_t=ios_t,
                      error_salida=error, error_mna=error_mna,
                      ib_modelada=ib_modelada, filas=filas,
                      verificacion=verificacion, supuestos=tuple(supuestos))


# ---------------------------------------------------------------------------
# 2. CMRR y PSRR en frecuencia
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Rechazo:
    f: Decimal
    cmrr_db_f: Decimal
    psrr_db_f: Decimal
    error_vc: Decimal                 # |V| a la salida por vc
    error_rizado: Decimal             # |V| a la salida por el rizado
    error_vc_mna: Decimal
    error_rizado_mna: Decimal
    verificacion: tuple
    supuestos: tuple


def _a_de_f(a0, fa, f2, f) -> DecimalComplex:
    a = _c(a0) / _c(_UNO, f / fa)
    if f2 is not None:
        a = a / _c(_UNO, f / f2)
    return a


def _rechazo_mna(a0, fa, gr_r1, r0db, f_rec, f, amplitud) -> Decimal:
    """|vo| por el MNA de alterna con la fuente de error de un polo.

    Seguidor no inversor (ganancia de ruido 1 + Rf/R1) con el op-amp de un
    polo; la entrada no inversora a masa salvo el error en serie
    `e = amplitud·(1 + jf/f_rec)/R0`: `E` da `amplitud/R0` y `H` da
    `(amplitud/(R0·ω_rec·Cx))·i(Cx)` con `i(Cx) = jω·Cx·1 V`.
    """
    c = Circuit("rechazo")
    cx = Decimal("1e-9")
    two_pi = 2 * decimal_pi()
    m.add(c, "V", "vs", amplitud, {"+": "s", "-": "0"})
    m.add(c, "E", "e0", _UNO / r0db, {"+": "u", "-": "0"}, cp="s", cn="0")
    m.add(c, "V", "vm", 0, {"+": "s", "-": "w"})               # sensa i(Cx)
    m.add(c, "C", "cx", cx, {"1": "w", "2": "0"})
    m.add(c, "H", "h", _UNO / (r0db * two_pi * f_rec * cx), {"+": "p", "-": "u"},
          control_ref="vm")
    r1, rf_ = gr_r1
    m.add(c, "R", "r1", r1, {"1": "n", "2": "0"})
    m.add(c, "R", "rf", rf_, {"1": "n", "2": "o"})
    m.add(c, "E", "a", a0, {"+": "x", "-": "0"}, cp="p", cn="n")
    m.add(c, "R", "rp", Decimal(1000), {"1": "x", "2": "y"})
    m.add(c, "C", "cp", _UNO / (two_pi * fa * 1000), {"1": "y", "2": "0"})
    m.add(c, "E", "b", _UNO, {"+": "o", "-": "0"}, cp="y", cn="0")
    return m.ac_mag(c, f, "o")


def rechazo_en_frecuencia(opamp="741", r1="1000", rf="99000", *, f="1000",
                          vc="1", rizado="0.1") -> Rechazo:
    """Error a la salida por `vc` (modo común) y por el rizado de alimentación a `f`."""
    d, _origen = _datos(opamp)
    with con_precision():
        R1, RF, F = _num(r1, "R1"), _num(rf, "Rf"), _num(f, "f")
        VC, RZ = _num(vc, "vc"), _num(rizado, "rizado")
        if min(R1, RF, F) <= 0 or VC < 0 or RZ < 0:
            raise EntradaInvalida("R1, Rf, f > 0; vc, rizado ≥ 0")
        a0, gbw = _dato(d, "a0"), _dato(d, "gbw")
        fa = gbw / a0
        supuestos = []
        f_cm = _dato(d, "f_cmrr", str(fa))
        f_ps = _dato(d, "f_psrr", str(fa))
        if d.get("f_cmrr") in (None, ""):
            supuestos.append(f"sin f_cmrr: el CMRR cae desde fa = GBW/A0 = {fa} Hz")
        if d.get("f_psrr") in (None, ""):
            supuestos.append(f"sin f_psrr: el PSRR cae desde fa = {fa} Hz")
        cm0 = Decimal(10) ** (_dato(d, "cmrr_db") / 20)
        ps0 = Decimal(10) ** (_dato(d, "psrr_db") / 20)
        gr = 1 + RF / R1
        a = _a_de_f(a0, fa, None, F)
        g_ni = a / (_c(_UNO) + a / _c(gr))
        e_cm = _c(VC) * _c(_UNO, F / f_cm) / _c(cm0)
        e_ps = _c(RZ) * _c(_UNO, F / f_ps) / _c(ps0)
        err_vc = (e_cm * g_ni).modulus()
        err_rz = (e_ps * g_ni).modulus()
        cm_f = cm0 / _c(_UNO, F / f_cm).modulus()
        ps_f = ps0 / _c(_UNO, F / f_ps).modulus()
        mna_vc = _rechazo_mna(a0, fa, (R1, RF), cm0, f_cm, F, VC) if VC > 0 else _CERO
        mna_rz = _rechazo_mna(a0, fa, (R1, RF), ps0, f_ps, F, RZ) if RZ > 0 else _CERO
        tol = Decimal("1e-20")
        verificacion = (
            ("el MNA de alterna con la fuente de error de un polo da el error por vc",
             abs(mna_vc - err_vc) <= tol * max(err_vc, Decimal("1e-60")),
             f"fórmula: {err_vc} V; MNA: {mna_vc} V"),
            ("ídem para el rizado de alimentación",
             abs(mna_rz - err_rz) <= tol * max(err_rz, Decimal("1e-60")),
             f"fórmula: {err_rz} V; MNA: {mna_rz} V"),
        )
        veinte = Decimal(20)
        return Rechazo(f=F, cmrr_db_f=veinte * cm_f.log10(), psrr_db_f=veinte * ps_f.log10(),
                       error_vc=err_vc, error_rizado=err_rz, error_vc_mna=mna_vc,
                       error_rizado_mna=mna_rz, verificacion=verificacion,
                       supuestos=tuple(supuestos))


# ---------------------------------------------------------------------------
# 3. Op-amp de dos polos
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DosPolos:
    fh: Decimal
    fh_un_polo: Decimal
    margen_fase: Decimal
    f_cruce: Decimal
    pico_db: Decimal
    fh_mna: Decimal
    pico_mna_db: Decimal
    verificacion: tuple


def _h_cerrado(montaje, a0, fa, f2, gr, g_ideal, f) -> DecimalComplex:
    a = _a_de_f(a0, fa, f2, f)
    b = _c(_UNO / gr)
    h = a / (_c(_UNO) + a * b)
    if montaje == "inversor":
        # −(Rf/R1)·T/(1 + T) = −(Rf/R1)/G_ruido · A/(1 + Aβ).
        h = h * _c(-(gr - 1)) / _c(gr)
    return h


def _biseccion_log(fun, lo, hi, iters=200):
    for _ in range(iters):
        mid = (lo * hi).sqrt()
        if fun(mid):
            lo = mid
        else:
            hi = mid
    return (lo * hi).sqrt()


def _barrido_pico(fun_mag, f_lo, f_hi, puntos=400):
    """Máximo de |H| por barrido logarítmico y refinamiento por sección áurea."""
    paso = (f_hi / f_lo) ** (_UNO / puntos)
    mejor_f, mejor = f_lo, fun_mag(f_lo)
    f = f_lo
    for _ in range(puntos):
        f *= paso
        v = fun_mag(f)
        if v > mejor:
            mejor_f, mejor = f, v
    lo, hi = mejor_f / paso, mejor_f * paso
    phi = (Decimal(5).sqrt() - 1) / 2
    for _ in range(120):
        a = hi - phi * (hi - lo)
        b = lo + phi * (hi - lo)
        if fun_mag(a) > fun_mag(b):
            hi = b
        else:
            lo = a
    return (lo + hi) / 2, fun_mag((lo + hi) / 2)


def _macromodelo(c, a0, fa, f2, mas, menos, salida, ro=_CERO):
    two_pi = 2 * decimal_pi()
    m.add(c, "E", "a", a0, {"+": "x", "-": "0"}, cp=mas, cn=menos)
    m.add(c, "R", "rp", Decimal(1000), {"1": "x", "2": "y"})
    m.add(c, "C", "cp", _UNO / (two_pi * fa * 1000), {"1": "y", "2": "0"})
    if f2 is not None:
        m.add(c, "E", "b2", _UNO, {"+": "x2", "-": "0"}, cp="y", cn="0")
        m.add(c, "R", "rp2", Decimal(1000), {"1": "x2", "2": "y2"})
        m.add(c, "C", "cp2", _UNO / (two_pi * f2 * 1000), {"1": "y2", "2": "0"})
        ultimo = "y2"
    else:
        ultimo = "y"
    if ro > 0:
        m.add(c, "E", "b", _UNO, {"+": "z", "-": "0"}, cp=ultimo, cn="0")
        m.add(c, "R", "ro", ro, {"1": "z", "2": salida})
    else:
        m.add(c, "E", "b", _UNO, {"+": salida, "-": "0"}, cp=ultimo, cn="0")


def respuesta_dos_polos(opamp="741", r1="1000", rf="9000", *, f2=None,
                        montaje: str = "no_inversor") -> DosPolos:
    """Lazo cerrado con un op-amp de dos polos: fH exacta, margen de fase y pico."""
    mm = _montaje(montaje)
    d, _o = _datos(opamp)
    with con_precision():
        R1, RF = _num(r1, "R1"), _num(rf, "Rf")
        if R1 <= 0 or RF <= 0:
            raise EntradaInvalida("R1 y Rf > 0")
        a0, gbw = _dato(d, "a0"), _dato(d, "gbw")
        F2 = _num(f2, "f2") if f2 not in (None, "") else _dato(d, "f2")
        if F2 <= 0:
            raise EntradaInvalida("f2 > 0")
        fa = gbw / a0
        gr = 1 + RF / R1
        g_ideal = gr if mm == "no_inversor" else -(RF / R1)

        def mag(f):
            return _h_cerrado(mm, a0, fa, F2, gr, g_ideal, f).modulus()
        h0 = a0 / (1 + a0 / gr) * (1 if mm == "no_inversor" else (gr - 1) / gr)
        objetivo = h0 / Decimal(2).sqrt()
        # Cruce de |Aβ| = 1.
        f_c = _biseccion_log(lambda f: (_a_de_f(a0, fa, F2, f) / _c(gr)).modulus() > 1,
                             fa, gbw * 1000)
        t_c = _a_de_f(a0, fa, F2, f_c) / _c(gr)
        pm = 180 + _fase_grados(t_c)
        f_pico, h_pico = _barrido_pico(mag, fa / 10, gbw * 100)
        pico = 20 * (max(h_pico, h0) / h0).log10()
        # −3 dB: la última frecuencia en la que |H| ≥ |H0|/√2.
        fh = _biseccion_log(lambda f: mag(f) >= objetivo, max(f_pico, fa / 10), gbw * 1000)
        # Segundo camino: MNA de alterna del macromodelo de dos polos.
        c = Circuit("dos-polos")
        m.add(c, "V", "vin", 1, {"+": "i", "-": "0"})
        if mm == "inversor":
            m.add(c, "R", "r1", R1, {"1": "i", "2": "n"})
            mas = "0"
        else:
            m.add(c, "R", "r1", R1, {"1": "n", "2": "0"})
            mas = "i"
        m.add(c, "R", "rf", RF, {"1": "n", "2": "o"})
        _macromodelo(c, a0, fa, F2, mas, "n", "o")
        # |H(0)| del MNA en alterna muy por debajo de fa (error ~(f/fa)² = 1e-24).
        h0_mna = m.ac_mag(c, fa / Decimal("1e12"), "o")
        f_pk_mna, h_pk_mna = _barrido_pico(lambda f: m.ac_mag(c, f, "o"), fa / 10, gbw * 100,
                                           puntos=120)
        pico_mna = 20 * (max(h_pk_mna, h0_mna) / h0_mna).log10()
        fh_mna = _biseccion_log(lambda f: m.ac_mag(c, f, "o") >= h0_mna / Decimal(2).sqrt(),
                                max(f_pk_mna, fa / 10), gbw * 1000, iters=90)
        verificacion = (
            ("el corte de −3 dB del MNA de dos polos es el de la fórmula",
             abs(fh_mna / fh - 1) <= Decimal("1e-20"),
             f"fórmula: {fh} Hz; MNA: {fh_mna} Hz"),
            ("el pico del MNA es el de la fórmula",
             abs(pico_mna - pico) <= Decimal("1e-15"),
             f"fórmula: {pico} dB; MNA: {pico_mna} dB"),
        )
        return DosPolos(fh=fh, fh_un_polo=gbw / gr, margen_fase=pm, f_cruce=f_c,
                        pico_db=pico, fh_mna=fh_mna, pico_mna_db=pico_mna,
                        verificacion=verificacion)


# ---------------------------------------------------------------------------
# 4. Carga capacitiva
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CargaC:
    fp: Decimal                       # 1/(2π·Ro·CL), sin la red
    margen_fase: Decimal
    margen_fase_sin_cl: Decimal
    f_cruce: Decimal
    margen_fase_mna: Decimal
    verificacion: tuple


def _lazo(a0, fa, f2, ro, cl, r1, rf, f) -> DecimalComplex:
    """T(jf) con la carga de Ro sobre CL ∥ (Rf + R1) y β = R1/(R1 + Rf)."""
    a = _a_de_f(a0, fa, f2, f)
    s = _c(_CERO, 2 * decimal_pi() * f)
    if cl is not None and cl > 0:
        y = s * _c(cl) + _c(_UNO / (r1 + rf))
    else:
        y = _c(_UNO / (r1 + rf))
    z = _c(_UNO) / y
    divisor = z / (z + _c(ro))
    return a * divisor * _c(r1 / (r1 + rf))


def carga_capacitiva(opamp="741", r1="1000", rf="0", *, cl="1e-9", f2=None) -> CargaC:
    """Margen de fase con la carga capacitiva (por defecto, seguidor: Rf = 0)."""
    d, _o = _datos(opamp)
    with con_precision():
        R1, RF, CL = _num(r1, "R1"), _num(rf, "Rf"), _num(cl, "CL")
        if R1 <= 0 or RF < 0 or CL <= 0:
            raise EntradaInvalida("R1 > 0, Rf ≥ 0, CL > 0")
        a0, gbw, ro = _dato(d, "a0"), _dato(d, "gbw"), _dato(d, "ro")
        if ro <= 0:
            raise EntradaInvalida("sin Ro no hay polo de carga")
        F2 = None if f2 in (None, "") and d.get("f2") in (None, "") else (
            _num(f2, "f2") if f2 not in (None, "") else _dato(d, "f2"))
        fa = gbw / a0
        rf_ef = RF if RF > 0 else Decimal("1e-3")   # seguidor: hilo de 1 mΩ
        fp = _UNO / (2 * decimal_pi() * ro * CL)

        def cruce_y_margen(cl_):
            fc = _biseccion_log(
                lambda f: _lazo(a0, fa, F2, ro, cl_, R1, rf_ef, f).modulus() > 1,
                fa, gbw * 1000)
            return fc, 180 + _fase_grados(_lazo(a0, fa, F2, ro, cl_, R1, rf_ef, fc))
        f_c, pm = cruce_y_margen(CL)
        _f0, pm0 = cruce_y_margen(None)
        # Segundo camino: el lazo abierto en la fuente interna en el MNA de
        # alterna: la E del op-amp controlada por una fuente de prueba de 1 V;
        # T = v(n) (con la realimentación negativa, 1 + T en el denominador).
        c = Circuit("lazo-cl")
        m.add(c, "V", "vt", 1, {"+": "t", "-": "0"})
        m.add(c, "R", "r1", R1, {"1": "n", "2": "0"})
        m.add(c, "R", "rf", rf_ef, {"1": "n", "2": "o"})
        m.add(c, "C", "cl", CL, {"1": "o", "2": "0"})
        _macromodelo(c, a0, fa, F2, "t", "0", "o", ro=ro)
        from academic_core.domain.engineering.ac import solve_ac
        t_mna = solve_ac(c, m.q(f_c, "Hz")).voltage_of("n")
        pm_mna = 180 + _fase_grados(DecimalComplex(t_mna.re, t_mna.im))
        verificacion = (
            ("el margen de fase con CL del MNA (lazo abierto) es el de la fórmula",
             abs(pm_mna - pm) <= Decimal("1e-15"),
             f"fórmula: {pm}°; MNA: {pm_mna}°"),
            ("|T| = 1 en el cruce también en el MNA",
             abs(DecimalComplex(t_mna.re, t_mna.im).modulus() - 1) <= Decimal("1e-15"),
             f"|T_MNA(fc)| = {DecimalComplex(t_mna.re, t_mna.im).modulus()}"),
        )
        return CargaC(fp=fp, margen_fase=pm, margen_fase_sin_cl=pm0, f_cruce=f_c,
                      margen_fase_mna=pm_mna, verificacion=verificacion)
