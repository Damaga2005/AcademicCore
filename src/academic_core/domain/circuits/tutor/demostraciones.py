# SPDX-License-Identifier: MIT
"""CI-14 (§16.2, nivel «Demostración»): deducción de las fórmulas que usa una resolución.

Un catálogo **cerrado y pequeño** (10 deducciones). Cada una lleva:

- los pasos de la deducción (texto fijo, sin cifras de la resolución);
- la fórmula final como función y un **oráculo independiente** que la contrasta con otra cosa que
  la deducción (derivada numérica, Runge–Kutta, ``cmath``, un sistema lineal exacto en
  ``Fraction``, la simulación de una conmutación…). ``comprueba()`` ejecuta el oráculo y dice qué
  se comparó; **no** es una demostración formal del paso algebraico: es evidencia numérica de que la
  fórmula final es la correcta. El texto lo declara.
- ``aplica(explicable)``: cuándo es pertinente (por las fórmulas y palabras de la traza). Si
  ninguna aplica, el nivel lo dice; no se inventa una deducción.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.tutor.explicable import Explicable

VT = 0.025852  # solo para los oráculos (kT/q a 300 K)


@dataclass(frozen=True)
class Demostracion:
    id: str
    titulo: str
    pasos: tuple
    formula: object              # callable(*args) -> valor, la fórmula final
    oraculo: object              # callable(formula) -> (ok: bool, detalle: str)
    palabras: tuple              # indicios en la traza
    que_compara: str

    def comprueba(self, candidata=None) -> tuple:
        """(ok, detalle) del oráculo sobre la fórmula (o sobre ``candidata``, para la prueba de
        mutaciones). Una excepción del oráculo es un fallo, no un éxito."""
        try:
            ok, det = self.oraculo(candidata or self.formula)
        except Exception as e:  # noqa: BLE001 - fail closed
            return False, f"el oráculo falló: {e}"
        return bool(ok), det

    def comprobacion_texto(self) -> str:
        ok, det = self.comprueba()
        marca = "✔" if ok else "✘ (NO coincide)"
        return (f"{marca} {self.que_compara}. {det} Es evidencia numérica de que la fórmula final es "
                "correcta, no una demostración formal del paso algebraico.")


def _cerca(a, b, rel=1e-6, abs_=1e-12) -> bool:
    return abs(a - b) <= max(rel * max(abs(a), abs(b)), abs_)


# -- oráculos ------------------------------------------------------------------------------------

def _o_gm(f):
    """gm = dI/dV del diodo Is(e^(V/Vt) − 1): derivada por diferencias centrales de 4.º orden."""
    Is = 1e-14
    peor = 0.0
    for v in (0.55, 0.6, 0.65, 0.7):
        i = lambda x: Is * (math.exp(x / VT) - 1)       # noqa: E731
        h = 1e-4
        d = (-i(v + 2 * h) + 8 * i(v + h) - 8 * i(v - h) + i(v - 2 * h)) / (12 * h)
        claim = f(i(v), Is)
        peor = max(peor, abs(claim - d) / d)
        if not _cerca(claim, d, 1e-6):
            return False, f"en V = {v}: fórmula {claim:.6g}, derivada numérica {d:.6g}"
    return True, f"derivada numérica de 4.º orden en 4 tensiones, error relativo máximo {peor:.1e}."


def _o_divisor(f):
    """Vo = Vs R2/(R1+R2): sistema de KVL/Ohm resuelto con ``Fraction`` (Cramer)."""
    rng = [(Fraction(10), Fraction(1000), Fraction(2000)), (Fraction(5), Fraction(4700), Fraction(330)),
           (Fraction(12), Fraction(10), Fraction(90)), (Fraction(3), Fraction(1), Fraction(1))]
    for vs, r1, r2 in rng:
        # incógnitas (i, vo): i·R1 + vo = vs ; i·R2 − vo = 0
        det = r1 * (-1) - 1 * r2
        i = (vs * (-1) - 1 * 0) / det
        vo = (r1 * 0 - r2 * vs) / det
        if i * r2 != vo:
            return False, "el sistema de referencia no se cumple"
        claim = Fraction(f(float(vs), float(r1), float(r2))).limit_denominator(10**9)
        if not _cerca(float(claim), float(vo)):
            return False, f"Vs={vs}, R1={r1}, R2={r2}: fórmula {float(claim):.9g}, exacto {float(vo):.9g}"
    return True, "sistema KVL + ley de Ohm resuelto en Fraction en 4 casos."


def _o_rc(f):
    """v(t) = Vs(1 − e^(−t/RC)) frente a Runge–Kutta 4 de dv/dt = (Vs − v)/RC."""
    vs, r, c = 5.0, 1000.0, 1e-6
    t_fin, n = 5e-3, 5000
    h = t_fin / n
    v = 0.0
    fn = lambda x: (vs - x) / (r * c)       # noqa: E731
    peor = 0.0
    for k in range(1, n + 1):
        k1 = fn(v); k2 = fn(v + h * k1 / 2); k3 = fn(v + h * k2 / 2); k4 = fn(v + h * k3)
        v += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if k % 500 == 0:
            claim = f(vs, r, c, k * h)
            peor = max(peor, abs(claim - v))
            if abs(claim - v) > 1e-6 * vs:
                return False, f"en t = {k * h:.3g} s: fórmula {claim:.9g}, RK4 {v:.9g}"
    return True, f"Runge–Kutta 4 con {n} pasos en 10 instantes, error máximo {peor:.1e} V."


def _o_fc(f):
    """|H(jωc)| = 1/√2 con ωc = 1/RC, evaluando H = 1/(1 + jωRC) con ``cmath``."""
    for r, c in ((1e3, 1e-6), (4.7e3, 22e-9), (100.0, 1e-9)):
        wc = f(r, c)
        h = abs(1 / (1 + 1j * wc * r * c))
        if not _cerca(h, 1 / math.sqrt(2), 1e-9):
            return False, f"R={r}, C={c}: |H(jωc)| = {h:.9g} y debería ser 0.7071068"
    return True, "|H(jωc)| = 1/√2 con cmath en 3 pares R, C."


def _o_thevenin(f):
    """Rth = Voc/Isc en el divisor, exacto con ``Fraction`` frente a R1 ∥ R2."""
    for vs, r1, r2 in ((10, 1000, 2000), (5, 330, 470), (12, 1, 1)):
        voc = Fraction(vs * r2, r1 + r2)
        isc = Fraction(vs, r1)
        claim = f(float(voc), float(isc))
        if not _cerca(claim, float(Fraction(r1 * r2, r1 + r2))):
            return False, f"R1={r1}, R2={r2}: Voc/Isc = {claim:.9g}, R1∥R2 = {r1 * r2 / (r1 + r2):.9g}"
    return True, "Voc e Isc del divisor en Fraction, comparados con R1∥R2 en 3 casos."


def _o_noinv(f):
    """Av = 1 + Rf/Rg frente al amplificador con ganancia finita A = 10⁹ resuelto linealmente."""
    A = 1e9
    for rf, rg in ((10e3, 1e3), (47e3, 4.7e3), (1e3, 1e3)):
        beta = rg / (rg + rf)
        real = A / (1 + A * beta)               # ganancia con A finita
        claim = f(rf, rg)
        if not _cerca(claim, real, 1e-6):
            return False, f"Rf={rf}, Rg={rg}: fórmula {claim:.9g}, A finita {real:.9g}"
    return True, "ganancia con A = 10⁹ finita en 3 pares, error relativo < 1e-6."


def _o_rpi(f):
    """rπ = β/gm = β·Vt/Ic frente a dVbe/dIb numérico con Ic = Is e^(Vbe/Vt), Ib = Ic/β."""
    Is = 1e-14
    for beta in (50.0, 100.0, 300.0):
        vbe = 0.65
        ic = lambda v: Is * math.exp(v / VT)        # noqa: E731
        ib = lambda v: ic(v) / beta                 # noqa: E731
        h = 1e-5
        d = (2 * h) / (ib(vbe + h) - ib(vbe - h))
        claim = f(beta, ic(vbe) / VT)
        if not _cerca(claim, d, 1e-5):
            return False, f"β={beta}: fórmula {claim:.6g}, dVbe/dIb numérico {d:.6g}"
    return True, "dVbe/dIb numérico (diferencias centrales) en 3 valores de β."


def _o_buck(f):
    """Vo = D·Vin: el valor medio de vL = Vin − Vo (ON) y −Vo (OFF) debe ser 0 en régimen permanente."""
    for vin, d in ((12.0, 0.4), (24.0, 0.25), (5.0, 0.9)):
        vo = f(vin, d)
        n = 10000
        t_on = int(d * n)
        vl = [(vin - vo) if k < t_on else -vo for k in range(n)]
        if abs(sum(vl) / n) > 1e-3 * vin:
            return False, f"Vin={vin}, D={d}: ⟨vL⟩ = {sum(vl) / n:.3g} V ≠ 0"
    return True, "⟨vL⟩ = 0 sobre un periodo discretizado en 3 casos."


def _o_lambda_cuarto(f):
    """Zt = √(Z0·ZL): con Zt, la impedancia de entrada de la línea de λ/4 vale Z0 (cmath)."""
    for z0, zl in ((50.0, 100.0), (75.0, 300.0), (50.0, 12.5)):
        zt = f(z0, zl)
        bl = math.pi / 2
        zin = zt * (zl + 1j * zt * math.tan(bl - 1e-12)) / (zt + 1j * zl * math.tan(bl - 1e-12))
        if not _cerca(abs(zin), z0, 1e-6):
            return False, f"Z0={z0}, ZL={zl}: |Zin| = {abs(zin):.9g}"
    return True, "Zin de la línea de λ/4 con cmath en 3 pares (Z0, ZL)."


def _o_gamma(f):
    """Γ = (ZL − Z0)/(ZL + Z0): en una línea sin pérdidas, la relación V⁻/V⁺ en la carga (cmath)."""
    for z0, zl in ((50.0, 100.0), (50 + 0j, 25 + 25j), (75.0, 75.0)):
        g = f(z0, zl)
        # condición de contorno en la carga: V = V⁺ + V⁻, I = (V⁺ − V⁻)/Z0, V = ZL·I
        v_mas = 1.0
        v_menos = g * v_mas
        if abs((v_mas + v_menos) - zl * (v_mas - v_menos) / z0) > 1e-9:
            return False, f"Z0={z0}, ZL={zl}: la condición V = ZL·I no se cumple con Γ = {g}"
    return True, "condición de contorno V = ZL·I en la carga, 3 cargas (una compleja)."


CATALOGO = (
    Demostracion(
        "gm-diodo", "g_m de un diodo/BJT: deducción desde la ecuación de Shockley",
        ("Partimos de I = Is·(e^(V/Vt) − 1).",
         "Derivamos respecto de V: dI/dV = (Is/Vt)·e^(V/Vt).",
         "Como Is·e^(V/Vt) = I + Is, resulta dI/dV = (I + Is)/Vt.",
         "En polarización directa I ≫ Is, así que g_m = dI/dV ≈ I/Vt."),
        lambda i, Is: (i + Is) / VT, _o_gm, ("gm", "g_m", "transconductancia", "pequeña señal"),
        "la derivada numérica de I(V)"),
    Demostracion(
        "divisor", "Divisor de tensión: deducción por KVL y ley de Ohm",
        ("KVL en la malla: Vs = i·R1 + i·R2.", "Despejamos la corriente: i = Vs/(R1 + R2).",
         "La tensión de salida es la de R2: Vo = i·R2 = Vs·R2/(R1 + R2)."),
        lambda vs, r1, r2: vs * r2 / (r1 + r2), _o_divisor,
        ("divisor", "reparto serie", "reparto"), "el sistema KVL + Ohm resuelto en Fraction"),
    Demostracion(
        "carga-rc", "Carga de un condensador por una resistencia: v(t) = Vs(1 − e^(−t/RC))",
        ("KVL: Vs = R·i + v, con i = C·dv/dt.", "Queda dv/dt = (Vs − v)/(R·C), lineal de primer orden.",
         "Solución general: v(t) = Vs + K·e^(−t/RC).", "Con v(0) = 0: K = −Vs, luego v(t) = Vs(1 − e^(−t/RC))."),
        lambda vs, r, c, t: vs * (1 - math.exp(-t / (r * c))), _o_rc,
        ("transitorio", "constante de tiempo", "tau", "τ", "rc"), "la integración Runge–Kutta 4"),
    Demostracion(
        "fc-rc", "Frecuencia de corte de un RC: ω_c = 1/(R·C)",
        ("H(jω) = 1/(1 + jωRC).", "|H| = 1/√(1 + (ωRC)²).",
         "Corte a −3 dB: |H| = 1/√2 ⇒ ωRC = 1 ⇒ ω_c = 1/(R·C)."),
        lambda r, c: 1 / (r * c), _o_fc, ("frecuencia de corte", "bode", "fc", "ω_c", "filtro"),
        "el módulo de H(jω) con cmath"),
    Demostracion(
        "rth", "Resistencia de Thevenin: R_th = V_oc / I_sc",
        ("El equivalente es una fuente V_th en serie con R_th.", "En circuito abierto: V_oc = V_th.",
         "En cortocircuito: I_sc = V_th/R_th.", "Dividiendo: R_th = V_oc/I_sc."),
        lambda voc, isc: voc / isc, _o_thevenin, ("thevenin", "norton", "equivalente"),
        "Voc e Isc exactos de un divisor frente a R1∥R2"),
    Demostracion(
        "av-noinversor", "Ganancia del amplificador no inversor: A_v = 1 + R_f/R_g",
        ("Con realimentación negativa y A grande: V₊ = V₋ (cortocircuito virtual).",
         "El divisor de realimentación da V₋ = Vo·Rg/(Rg + Rf).", "Igualando V₋ = Vin: Vo/Vin = (Rg + Rf)/Rg = 1 + Rf/Rg."),
        lambda rf, rg: 1 + rf / rg, _o_noinv, ("no inversor", "amplificador operacional", "a.o.", "opamp", "realimentación"),
        "el amplificador con ganancia finita A = 10⁹"),
    Demostracion(
        "rpi", "Resistencia de entrada del BJT: r_π = β/g_m",
        ("v_be = r_π·i_b por definición del modelo de pequeña señal.", "i_c = g_m·v_be y i_c = β·i_b.",
         "Igualando: g_m·r_π·i_b = β·i_b ⇒ r_π = β/g_m."),
        lambda beta, gm: beta / gm, _o_rpi, ("rpi", "r_π", "rπ", "bjt", "pequeña señal"),
        "dVbe/dIb numérico del modelo exponencial"),
    Demostracion(
        "buck", "Convertidor reductor en CCM: V_o = D·V_in (balance voltios-segundo)",
        ("En régimen permanente el valor medio de la tensión del inductor es 0.",
         "ON (DT): vL = Vin − Vo; OFF ((1−D)T): vL = −Vo.", "(Vin − Vo)·D = Vo·(1 − D) ⇒ Vo = D·Vin."),
        lambda vin, d: vin * d, _o_buck, ("buck", "reductor", "convertidor", "voltios-segundo", "ccm"),
        "el valor medio de vL sobre un periodo"),
    Demostracion(
        "lambda-cuarto", "Transformador de λ/4: Z_t = √(Z₀·Z_L)",
        ("Una línea de λ/4 con impedancia Z_t transforma la carga: Z_in = Z_t²/Z_L.",
         "Para adaptar a Z₀ pedimos Z_in = Z₀.", "Z_t² = Z₀·Z_L ⇒ Z_t = √(Z₀·Z_L)."),
        lambda z0, zl: math.sqrt(z0 * zl), _o_lambda_cuarto, ("λ/4", "lambda/4", "adaptación", "línea", "smith"),
        "la impedancia de entrada de la línea con cmath"),
    Demostracion(
        "gamma", "Coeficiente de reflexión: Γ = (Z_L − Z₀)/(Z_L + Z₀)",
        ("En la carga: V = V⁺ + V⁻ e I = (V⁺ − V⁻)/Z₀.", "La carga impone V = Z_L·I.",
         "Con Γ = V⁻/V⁺: 1 + Γ = (Z_L/Z₀)(1 − Γ) ⇒ Γ = (Z_L − Z₀)/(Z_L + Z₀)."),
        lambda z0, zl: (zl - z0) / (zl + z0), _o_gamma, ("reflexión", "gamma", "γ", "roe", "carta de smith"),
        "la condición de contorno V = Z_L·I"),
)

POR_ID = {d.id: d for d in CATALOGO}


def aplicables(e: Explicable) -> tuple:
    """Deducciones pertinentes para ``e``: la traza menciona alguno de sus indicios."""
    texto = " ".join([e.titulo, e.metodo, e.operacion, e.validez] + [
        " ".join((p.regla, p.antes, p.despues, p.sustitucion, p.motivo)) for p in e.pasos]).lower()
    return tuple(d for d in CATALOGO if any(w.lower() in texto for w in d.palabras))
