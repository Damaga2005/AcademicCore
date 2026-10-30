# SPDX-License-Identifier: MIT
"""Instrumentos de medida: intrusismo y lectura de señales (CI-CCE-30, CI-CCE-35).

* ``calc_intrusismo``: el instrumento no es ideal. Se añade su modelo (``R_v`` en
  paralelo, ``R_a`` en serie, ``R_in∥C_in`` del osciloscopio) al equivalente de
  Thevenin del punto de medida y se da el error de método.
* ``calc_senal_osciloscopio``: parámetros de una señal periódica (``V_pp``, periodo,
  media, eficaz, acoplamiento DC/AC, disparo) con comprobación por integración numérica.

Segundo camino: el circuito con el instrumento incorporado se resuelve con el MNA de
producción (``solve_linear_dc`` y ``solve_ac``) y la señal se integra por el método
del punto medio sobre un periodo. Límites declarados: la onda cuadrada tiene ciclo del
50 %; el osciloscopio se modela con ``R_in∥C_in`` (sin inductancia de la sonda).
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calc_dispositivos import _num, _q
from academic_core.domain.engineering.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.engineering.math.trig import (
    decimal_atan2, decimal_pi, decimal_sin, decimal_sqrt, make_context,
)
from academic_core.domain.engineering.units import Quantity, parse_unit

#: modelos habituales del osciloscopio (entrada del canal y sonda); se pueden sustituir
OSCILOSCOPIO = {
    "x1": (Decimal("1e6"), Decimal("100e-12")),     # 1 MΩ ∥ ~100 pF con cable
    "x10": (Decimal("10e6"), Decimal("15e-12")),    # 10 MΩ ∥ ~15 pF
}


def _quantity(v: Decimal, unidad: str) -> Quantity:
    return Quantity(v, parse_unit(unidad))


def _circuito_de_medida(vth: Decimal, rth: Decimal, instrumento: str,
                        valor: Decimal, cin: Decimal | None) -> Circuit:
    c = Circuit("medida")
    c.add(Component("V1", "V", _quantity(vth, "V"), {"+": "a", "-": "0"},
                    parameters={"ac_mag": _quantity(vth, "V"), "ac_phase": Decimal(0)}))
    if instrumento == "amperimetro":
        c.add(Component("R1", "R", _quantity(rth, "ohm"), {"1": "a", "2": "m"}))
        c.add(Component("R2", "R", _quantity(valor, "ohm"), {"1": "m", "2": "0"}))
        return c
    c.add(Component("R1", "R", _quantity(rth, "ohm"), {"1": "a", "2": "m"}))
    c.add(Component("R2", "R", _quantity(valor, "ohm"), {"1": "m", "2": "0"}))
    if cin is not None:
        c.add(Component("C1", "C", _quantity(cin, "F"), {"1": "m", "2": "0"}))
    return c


registra(Calculadora(
    "CI-CALC-intrusismo", "medida", "Error de intrusismo de un instrumento",
    (("instrumento", "txt"), ("Vth", "V"), ("Rth", "ohm"), ("R_instrumento", "ohm"),
     ("f", "Hz"), ("Cin", "F")),
    ("medida", "verdadero", "error_relativo", "consejo"),
    "voltímetro: R_v en paralelo; amperímetro: R_a en serie; osciloscopio: R_in∥C_in",
    "el punto de medida se sustituye por su equivalente de Thevenin",
    "circuito con el instrumento incorporado resuelto con el MNA de producción", "CCE"))


def calc_intrusismo(instrumento: str, vth: str, rth: str, valor: str | None = None,
                    frecuencia: str | None = None, cin: str | None = None,
                    sonda: str = "x1", tolerancia: str = "0.01"):
    """Valor medido frente al verdadero, error ``ε`` y resistencia mínima que lo acota."""
    calc = CALC["CI-CALC-intrusismo"]
    ins = instrumento.strip().lower()
    if ins not in ("voltimetro", "amperimetro", "osciloscopio"):
        raise EntradaInvalida("instrumento: voltimetro, amperimetro u osciloscopio")
    Vth = _q(vth, "V", "Vth")
    Rth = _q(rth, "ohm", "Rth")
    tol = _num(tolerancia, "tolerancia")
    if Rth <= 0 or not (0 < tol < 1):
        raise EntradaInvalida("Rth > 0 y 0 < tolerancia < 1")
    C_in = None
    if ins == "osciloscopio":
        if sonda not in OSCILOSCOPIO:
            raise EntradaInvalida("sonda: x1 o x10")
        r_def, c_def = OSCILOSCOPIO[sonda]
        Rin = _q(valor, "ohm", "Rin") if valor is not None else r_def
        C_in = _q(cin, "F", "Cin") if cin is not None else c_def
        if C_in < 0:
            raise EntradaInvalida("Cin ≥ 0")
    else:
        if valor is None:
            raise EntradaInvalida("falta la resistencia del instrumento")
        Rin = _q(valor, "ohm", "R_instrumento")
    if Rin <= 0:
        raise EntradaInvalida("la resistencia del instrumento debe ser > 0")
    if frecuencia is not None and ins != "osciloscopio":
        raise EntradaInvalida("la frecuencia solo afecta al osciloscopio (por su C_in)")
    f = _q(frecuencia, "Hz", "f") if frecuencia is not None else None
    if f is not None and f <= 0:
        raise EntradaInvalida("f > 0")
    tr = Traza()
    with con_precision():
        if ins == "amperimetro":
            verdadero = Vth / Rth
            medida = Vth / (Rth + Rin)
            eps = -Rin / (Rth + Rin)
            consejo = tol * Rth / (1 - tol)
            tr.anade("modelo", "R_a en serie con la rama",
                     despues=f"I_medida = V_th/(R_th+R_a) = {medida} A",
                     motivo="el amperímetro añade su resistencia al lazo que mide")
            tr.anade("error", "ε = −R_a/(R_th+R_a)", despues=f"ε = {eps}",
                     motivo="el error es negativo: mide menos corriente de la que había")
            texto = f"R_a ≤ {consejo} Ω para |ε| ≤ {tol}"
        else:
            verdadero = Vth
            if ins == "osciloscopio" and f is not None:
                w = 2 * decimal_pi() * f
                # Z_in = R/(1 + jωRC); H = Z_in/(R_th+Z_in) = R/(R_th(1+jωRC) + R)
                re_den = Rth + Rin
                im_den = Rth * w * Rin * C_in
                mod2 = re_den * re_den + im_den * im_den
                h_re = Rin * re_den / mod2
                h_im = -Rin * im_den / mod2
                modulo = decimal_sqrt(h_re * h_re + h_im * h_im)
                fase = decimal_atan2(h_im, h_re)
                medida = Vth * modulo
                eps = modulo - 1
                tr.anade("ac", "H = R_in/(R_th(1+jωR_inC_in)+R_in)",
                         despues=f"|H| = {modulo}, fase = {fase} rad",
                         motivo="a frecuencia alta C_in carga el punto y recorta la señal")
            else:
                modulo, fase = Rin / (Rth + Rin), None
                medida = Vth * modulo
                eps = -Rth / (Rth + Rin)
                tr.anade("modelo", "R_v en paralelo con el punto de medida",
                         despues=f"V_medida = V_th·R_v/(R_th+R_v) = {medida} V",
                         motivo="el voltímetro forma un divisor con la R_th vista desde el punto")
                tr.anade("error", "ε = −R_th/(R_th+R_v)", despues=f"ε = {eps}",
                         motivo="siempre mide menos que el valor sin instrumento")
            consejo = Rth * (1 / tol - 1)
            texto = f"R_v ≥ {consejo} Ω para |ε| ≤ {tol} (en continua)"
    # segundo camino: el circuito con el instrumento incorporado en el MNA de producción
    with con_precision():
        ok, det = _por_mna(ins, Vth, Rth, Rin, C_in, f, medida)
    return _res(calc, "ε = −R_th/(R_th+R_v) | −R_a/(R_th+R_a)",
                {"medida": medida, "verdadero": verdadero, "error_relativo": eps,
                 "error_absoluto": medida - verdadero, "consejo": texto,
                 "resistencia_minima": consejo if ins != "amperimetro" else None,
                 "resistencia_maxima": consejo if ins == "amperimetro" else None},
                f"{ins}: Vth={vth}, Rth={rth}", tr, ok, det, "V/A",
                hipotesis=("equivalente de Thevenin del punto de medida",))


def _por_mna(ins, Vth, Rth, Rin, C_in, f, medida) -> tuple:
    from academic_core.domain.engineering.ac import magnitude, solve_ac
    from academic_core.domain.engineering.mna.solver import solve_linear_dc
    try:
        c = _circuito_de_medida(Vth, Rth, ins, Rin, C_in if (ins == "osciloscopio" and f) else None)
        if ins == "osciloscopio" and f is not None:
            s = solve_ac(c, _quantity(f, "Hz"))
            v = magnitude(s.voltage_of("m"))
            esperado = medida
        else:
            r = solve_linear_dc(c)
            if ins == "amperimetro":
                v = next(b.current.value for b in r.branch_currents if b.ref == "R2")
            else:
                v = next(n.voltage.value for n in r.node_voltages if n.node == "m")
            esperado = medida
        ok = abs(v - esperado) <= Decimal("1e-20") * max(Decimal(1), abs(esperado))
        return ok, ("MNA con el instrumento coincide" if ok else
                    f"DIFIERE: MNA {v} frente a {esperado}")
    except Exception as exc:  # fallo del motor: no se esconde, el sello lo dice
        return False, f"el MNA no resolvió el circuito: {exc}"


# ---------------------------------------------------------------------------
# CI-CCE-35: lectura de señales en el osciloscopio
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-senal-osciloscopio", "medida", "Parámetros de una señal periódica",
    (("forma", "txt"), ("Vp", "V"), ("f", "Hz"), ("offset", "V"), ("acoplamiento", "txt"),
     ("nivel_trigger", "V")),
    ("Vpp", "T", "f", "media", "Vrms", "Vmax", "Vmin", "t_disparo"),
    "V_p es la amplitud de pico alrededor del offset; cuadrada con ciclo del 50 %",
    "señal periódica ideal; sin ruido ni ancho de banda del canal",
    "integración numérica de la forma de onda (punto medio)", "CCE"))

_FORMAS = ("seno", "triangular", "cuadrada")
_N_MUESTRAS = {"seno": 120, "triangular": 2000, "cuadrada": 2000}


def _muestra(forma: str, vp: Decimal, off: Decimal, fase_t: Decimal) -> Decimal:
    """Valor a la fracción de periodo ``fase_t`` en [0, 1)."""
    if forma == "seno":
        return off + vp * decimal_sin(2 * decimal_pi() * fase_t)
    if forma == "cuadrada":
        return off + (vp if fase_t < Decimal("0.5") else -vp)
    # triangular: 0 → +vp en T/4, → −vp en 3T/4, → 0 en T
    if fase_t < Decimal("0.25"):
        return off + vp * 4 * fase_t
    if fase_t < Decimal("0.75"):
        return off + vp * (2 - 4 * fase_t)
    return off + vp * (4 * fase_t - 4)


def calc_senal_osciloscopio(forma: str, vp: str, f: str, offset: str = "0 V",
                            acoplamiento: str = "DC", nivel_trigger: str | None = None):
    """``V_pp``, periodo, media y eficaz de la forma leída en pantalla, con disparo."""
    calc = CALC["CI-CALC-senal-osciloscopio"]
    fm = forma.strip().lower()
    if fm not in _FORMAS:
        raise EntradaInvalida("forma: seno, triangular o cuadrada")
    ac = acoplamiento.strip().upper()
    if ac not in ("DC", "AC"):
        raise EntradaInvalida("acoplamiento: DC o AC")
    Vp = _q(vp, "V", "Vp")
    Fr = _q(f, "Hz", "f")
    Off = _q(offset, "V", "offset")
    if Vp <= 0 or Fr <= 0:
        raise EntradaInvalida("Vp > 0 y f > 0")
    tr = Traza()
    with con_precision():
        T = 1 / Fr
        vpp = 2 * Vp
        media_dc = Off
        v_ac = (Vp / decimal_sqrt(2) if fm == "seno" else
                Vp / decimal_sqrt(3) if fm == "triangular" else Vp)
        media = Decimal(0) if ac == "AC" else Off
        vrms = v_ac if ac == "AC" else decimal_sqrt(Off * Off + v_ac * v_ac)
        vmax = Vp if ac == "AC" else Off + Vp
        vmin = -Vp if ac == "AC" else Off - Vp
        tr.anade("forma", {"seno": "V_rms,ac = V_p/√2", "triangular": "V_rms,ac = V_p/√3",
                           "cuadrada": "V_rms,ac = V_p"}[fm],
                 despues=f"V_rms,ac = {v_ac}",
                 motivo="el valor eficaz es la raíz de la media del cuadrado en un periodo")
        tr.anade("acoplamiento", "con DC se ve el offset; con AC un condensador lo bloquea",
                 despues=f"media = {media} V, V_rms total = {vrms} V",
                 motivo="V_rms² = media² + V_rms,ac²: el offset aporta potencia en DC")
        t_disp = None
        if nivel_trigger is not None:
            L = _q(nivel_trigger, "V", "nivel_trigger")
            ref = Decimal(0) if ac == "AC" else Off
            a = (L - ref) / Vp
            if not (-1 < a < 1):
                tr.anade("disparo", "flanco de subida en el nivel", despues="no dispara",
                         motivo="el nivel está fuera de la excursión de la señal")
            else:
                if fm == "seno":
                    th = decimal_atan2(a, decimal_sqrt(1 - a * a))
                    t_disp = (th if th >= 0 else th + 2 * decimal_pi()) / (2 * decimal_pi()) * T
                elif fm == "triangular":
                    t_disp = ((a + 4) / 4 % 1) * T
                else:
                    t_disp = Decimal(0)
                tr.anade("disparo", "primer flanco de subida en el nivel",
                         despues=f"t = {t_disp} s", motivo="el disparo sincroniza la imagen")
    # segundo camino: integración numérica de la forma de onda sobre un periodo
    with con_precision():
        n = _N_MUESTRAS[fm]
        xs = [_muestra(fm, Vp, Off, (Decimal(2 * k + 1) / (2 * n))) for k in range(n)]
        if ac == "AC":
            m_est = sum(xs) / n
            xs = [x - m_est for x in xs]
        media_n = sum(xs) / n
        rms_n = decimal_sqrt(sum(x * x for x in xs) / n)
        tol = Decimal("1e-5")
        ok = (abs(media_n - media) <= tol * (Vp + abs(Off))
              and abs(rms_n - vrms) <= tol * (Vp + abs(Off))
              and abs((max(xs) - min(xs)) - vpp) <= Decimal("0.01") * vpp)
    det = (f"integración con {n} muestras coincide" if ok else
           f"DIFIERE: media {media_n}, rms {rms_n}")
    return _res(calc, "V_rms² = media² + V_rms,ac²",
                {"Vpp": vpp, "T": T, "f": Fr, "media": media, "Vrms": vrms, "Vrms_ac": v_ac,
                 "Vmax": vmax, "Vmin": vmin, "offset": media_dc, "t_disparo": t_disp,
                 "dispara": t_disp is not None if nivel_trigger is not None else None},
                f"{fm}, Vp={vp}, f={f}, offset={offset}, {ac}", tr, ok, det, "V",
                hipotesis=("ciclo del 50 % en la cuadrada", "señal ideal"))


__all__ = ["calc_intrusismo", "calc_senal_osciloscopio", "OSCILOSCOPIO"]
