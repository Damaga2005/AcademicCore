# SPDX-License-Identifier: MIT
"""CI-9.11 (ola 36): los rangos del generador de ejercicios de §10.23.

El generador (plantillas, corrección, banco) es de CI-13; esta capa fija lo
que el spec pide al bloque de dispositivos y analógico: **qué parámetros,
en qué rangos y con qué restricciones de validez**, y un muestreo
reproducible que las cumple.

* ``FAMILIAS``: las nueve familias de la tabla de §10.23 con sus rangos y
  la versión de la plantilla.
* ``muestrea(familia, semilla, ...)``: una instancia. Los valores se sacan
  con `random.Random(semilla)` (log-uniforme en las magnitudes que abarcan
  décadas, uniforme en el resto), las resistencias y condensadores se
  redondean a la serie E pedida y la instancia se **rechaza y se vuelve a
  muestrear** si no cumple su restricción, que se evalúa con el solver del
  dominio (no con la fórmula de la plantilla). Cada instancia guarda la
  semilla, la versión y el número de intentos (§15).

Las restricciones (§10.23): unión PN `V < Vbi` (unilateral etiquetada si la
razón supera 10); diodo `0,1 mA ≤ I_D ≤ 20 mA`; BJT en activa (o saturación
si se pide); MOS en saturación o tríodo según la plantilla, con la raíz
espuria presente si se pide; etapa con excursión ≥ 1 V; op-amp con ganancia
≤ A0/100; filtro con `GBW ≥ 20·f0·Q`; oscilador con un 5 % de margen de
arranque; convertidores sin restricción.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.filtros import normaliza_serie

__all__ = ["FAMILIAS", "Instancia", "muestrea"]

VERSION = 1
_MAX_INTENTOS = 500
_VT = Decimal("0.025852")          # kT/q a 300 K (V)

FAMILIAS = {
    "union_pn": {"Na": ("log", "1e15", "1e18", "cm-3"), "Nd": ("log", "1e15", "1e18", "cm-3"),
                 "V": ("lin", "-10", "0.6", "V")},
    "diodo": {"Vs": ("lin", "2", "15", "V"), "R": ("log", "100", "10000", "Ω")},
    "bjt": {"VCC": ("lin", "5", "20", "V"), "beta": ("lin", "80", "300", ""),
            "R1": ("log", "10000", "100000", "Ω"), "R2": ("log", "2000", "47000", "Ω"),
            "RC": ("log", "1000", "10000", "Ω"), "RE": ("log", "100", "2200", "Ω")},
    "mos": {"K": ("log", "1e-4", "2e-3", "A/V²"), "Vt": ("lin", "0.5", "2", "V"),
            "VDD": ("lin", "5", "15", "V"), "RG1": ("log", "100000", "1000000", "Ω"),
            "RG2": ("log", "100000", "1000000", "Ω"), "RD": ("log", "1000", "10000", "Ω"),
            "RS": ("log", "100", "4700", "Ω")},
    "etapa": {"VCC": ("lin", "9", "20", "V"), "beta": ("lin", "80", "300", ""),
              "RC": ("log", "1000", "10000", "Ω"), "RL": ("log", "1000", "100000", "Ω"),
              "RE": ("log", "100", "2200", "Ω"), "R1": ("log", "10000", "100000", "Ω"),
              "R2": ("log", "2000", "47000", "Ω")},
    "opamp": {"G": ("log", "1", "1000", ""), "GBW": ("log", "5e5", "1e7", "Hz"),
              "A0": ("log", "1e4", "1e6", "")},
    "filtro": {"f0": ("log", "100", "100000", "Hz"), "Q": ("log", "0.5", "10", ""),
               "GBW": ("log", "5e5", "1e7", "Hz")},
    "oscilador": {"f": ("log", "100", "1000000", "Hz"), "C": ("log", "1e-10", "1e-6", "F"),
                  "Rg": ("log", "1000", "100000", "Ω")},
    "convertidor": {"N": ("ent", "4", "16", "bits"), "Vref": ("lin", "1", "10", "V")},
}
#: Lo que se redondea a la serie E (resistencias y condensadores).
_SERIE = {"R", "R1", "R2", "RC", "RE", "RL", "RG1", "RG2", "RD", "RS", "C", "Rg"}


@dataclass(frozen=True)
class Instancia:
    familia: str
    version: int
    semilla: int
    serie: str
    parametros: dict
    derivados: dict = field(default_factory=dict)
    etiquetas: tuple = ()
    intentos: int = 1


def _muestra(rng: random.Random, tipo: str, lo: str, hi: str) -> Decimal:
    a, b = Decimal(lo), Decimal(hi)
    if tipo == "ent":
        return Decimal(rng.randint(int(a), int(b)))
    # En [0, 1) con 53 bits enteros: sin pasar por float (P1), como el resto
    # de muestreos del laboratorio.
    u = Decimal(rng.getrandbits(53)) / Decimal(2 ** 53)
    if tipo == "log":
        return a * (b / a) ** u
    return a + (b - a) * u


def _candidato(familia: str, rng: random.Random, serie: str) -> dict:
    valores = {}
    for nombre, (tipo, lo, hi, _u) in FAMILIAS[familia].items():
        v = _muestra(rng, tipo, lo, hi)
        if nombre in _SERIE:
            v = normaliza_serie(v, serie)
        elif tipo != "ent":
            v = v.quantize(Decimal("0.001")) if abs(v) >= 1 else Decimal(f"{v:.4g}")
        valores[nombre] = v
    return valores


# -- restricciones, con los solvers del dominio ----------------------------

def _union_pn(p: dict, _opc: dict):
    from academic_core.domain.engineering.circuits.fisica_semiconductores import calc_union_perfil
    r = calc_union_perfil("abrupta", f"{p['Na']} cm-3", f"{p['Nd']} cm-3", v=f"{p['V']} V",
                          ni="1e10 cm-3")
    if r.valor["extrapolado"] or not r.sello.ok:
        return None
    razon = max(p["Na"], p["Nd"]) / min(p["Na"], p["Nd"])
    return ({"Vbi": r.valor["Vbi"], "W": r.valor["W"]},
            ("unilateral",) if razon > 10 else ())


def _diodo(p: dict, _opc: dict):
    from academic_core.domain.engineering.mna.diode import DiodeParams, shockley_current
    from academic_core.domain.engineering.math.trig import make_context
    ctx = make_context()
    params = DiodeParams(Decimal("1e-14"), Decimal(1), _VT)
    lo, hi = Decimal(0), p["Vs"]
    for _ in range(200):                      # Vs = R·I(V) + V, bisección en V
        m = (lo + hi) / 2
        if p["R"] * shockley_current(m, params, ctx) + m > p["Vs"]:
            hi = m
        else:
            lo = m
    vd = (lo + hi) / 2
    i_d = (p["Vs"] - vd) / p["R"]
    if not (Decimal("1e-4") <= i_d <= Decimal("0.02")):
        return None
    return {"ID": i_d, "VD": vd}, ()


def _bjt_q(p: dict) -> tuple | None:
    """`(IC, VCE)` del Newton de producción con Ebers-Moll (no supone región)."""
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    from academic_core.domain.engineering.units import Quantity, parse_unit
    q = lambda v, u: Quantity(v, parse_unit(u))
    c = Circuit("bjt")
    c.add(Component("V1", "V", q(p["VCC"], "V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q(p["R1"], "ohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", q(p["R2"], "ohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", q(p["RC"], "ohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", q(p["RE"], "ohm"), {"1": "e", "2": "0"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                    {"polarity": "NPN", "Is": q(Decimal("1e-14"), "A"),
                     "Bf": q(p["beta"], "1"), "Br": q(Decimal(1), "1"),
                     "Nf": q(Decimal(1), "1"), "Nr": q(Decimal(1), "1"),
                     "Vt": q(_VT, "V")}))
    r = solve_nonlinear_dc(c)
    if r.status != NonlinearStatus.CONVERGED:
        return None
    v = {n.node: n.voltage.value for n in r.node_voltages}
    ic = (p["VCC"] - v["c"]) / p["RC"]
    return ic, v["c"] - v["e"]


def _bjt(p: dict, opc: dict):
    q = _bjt_q(p)
    if q is None:
        return None
    ic, vce = q
    if ic <= Decimal("1e-6"):
        return None                                   # cortado
    activa = vce > Decimal("0.3")
    if opc.get("saturacion", False) == activa:
        return None
    return {"IC": ic, "VCE": vce}, ("saturación intencionada",) if not activa else ()


def _mos_newton(p: dict) -> tuple | None:
    """`(ID, VGS, VDS)` del Newton de producción (nivel 1, sin suponer región)."""
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    from academic_core.domain.engineering.units import Quantity, Unit, parse_unit
    kp_dim, lam_dim, adim = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7
    V = lambda x: Quantity(x, parse_unit("V"))
    R = lambda x: Quantity(x, parse_unit("ohm"))
    c = Circuit("mos")
    c.add(Component("V1", "V", V(p["VDD"]), {"+": "vdd", "-": "0"}))
    c.add(Component("R1", "R", R(p["RG1"]), {"1": "vdd", "2": "g"}))
    c.add(Component("R2", "R", R(p["RG2"]), {"1": "g", "2": "0"}))
    c.add(Component("R3", "R", R(p["RD"]), {"1": "vdd", "2": "d"}))
    c.add(Component("R4", "R", R(p["RS"]), {"1": "s", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "0"}, parameters={
        "polarity": "NMOS", "Kp": Quantity(2 * p["K"], Unit("A/V2", "A", "", kp_dim, Decimal(1))),
        "Vto": V(p["Vt"]), "Lambda": Quantity(Decimal(0), Unit("1/V", "V", "", lam_dim, Decimal(1))),
        "Phi": V(Decimal("0.6")), "Gamma": Quantity(Decimal(0), Unit("1", "1", "", adim, Decimal(1)))}))
    r = solve_nonlinear_dc(c)
    if r.status != NonlinearStatus.CONVERGED:
        return None
    v = {n.node: n.voltage.value for n in r.node_voltages}
    return v["s"] / p["RS"], v["g"] - v["s"], v["d"] - v["s"]


def _mos(p: dict, opc: dict):
    """Saturación (con la raíz espuria si se pide) o tríodo, por el Newton."""
    quiere = opc.get("region", "saturación")
    if quiere not in ("saturación", "triodo", "tríodo"):
        raise EntradaInvalida("region: «saturación» o «triodo»")
    q = _mos_newton(p)
    if q is None:
        return None
    i_d, vgs, vds = q
    if vgs <= p["Vt"] or i_d <= 0:
        return None                                    # cortado
    region = "saturación" if vds >= vgs - p["Vt"] else "tríodo"
    if region.replace("í", "i") != quiere.replace("í", "i"):
        return None
    etiquetas = (region,)
    if region == "saturación":
        from academic_core.domain.engineering.circuits.dispositivos_ext import calc_mos_q_rs
        r = calc_mos_q_rs(f"{p['VDD']} V", f"{p['RG1']} ohm", f"{p['RG2']} ohm",
                          f"{p['RD']} ohm", f"{p['RS']} ohm", f"{p['K']}", f"{p['Vt']} V")
        if not r.sello.ok:
            return None
        espurias = [x for x in r.valor["descartada"] if x["ID"] > 0]
        if opc.get("espuria", False) and not espurias:
            return None
        if espurias:
            etiquetas += ("raíz espuria",)
    elif opc.get("espuria", False):
        return None
    return {"ID": i_d, "VGS": vgs, "VDS": vds}, etiquetas


def _etapa(p: dict, _opc: dict):
    q = _bjt_q(p)
    if q is None:
        return None
    ic, vce = q
    if ic <= Decimal("1e-6") or vce <= Decimal("0.3"):
        return None
    rl_ac = p["RC"] * p["RL"] / (p["RC"] + p["RL"])
    excursion = min(ic * rl_ac, vce - Decimal("0.2"))
    if excursion < 1:
        return None
    return {"IC": ic, "VCE": vce, "excursion": excursion}, ()


def _opamp(p: dict, _opc: dict):
    if p["G"] > p["A0"] / 100:
        return None
    return {"fH": p["GBW"] / p["G"]}, ()


def _filtro(p: dict, _opc: dict):
    if p["GBW"] < 20 * p["f0"] * p["Q"]:
        return None
    return {"margen_GBW": p["GBW"] / (20 * p["f0"] * p["Q"])}, ()


def _oscilador(p: dict, _opc: dict):
    """Wien: R de la f pedida, a la serie; Rf con un 5 % sobre Av = 3."""
    from academic_core.domain.engineering.circuits.osciladores import disena_wien
    from academic_core.domain.engineering.math.trig import decimal_pi
    r = normaliza_serie(1 / (2 * decimal_pi() * p["f"] * p["C"]), "E24")
    rf = normaliza_serie(p["Rg"] * Decimal("2.1"), "E24")
    if rf / p["Rg"] < Decimal("2.1"):
        rf = normaliza_serie(p["Rg"] * Decimal("2.2"), "E24")
    osc = disena_wien(str(r), str(p["C"]), str(p["Rg"]), str(rf))
    if osc.margen is None or osc.margen < Decimal("0.05"):
        return None
    return {"R": r, "Rf": rf, "f0": osc.f0, "margen": osc.margen}, ()


def _convertidor(p: dict, _opc: dict):
    return {"LSB": p["Vref"] / Decimal(2) ** int(p["N"])}, ()


_RESTRICCION = {"union_pn": _union_pn, "diodo": _diodo, "bjt": _bjt, "mos": _mos,
                "etapa": _etapa, "opamp": _opamp, "filtro": _filtro,
                "oscilador": _oscilador, "convertidor": _convertidor}


def muestrea(familia: str, semilla: int, *, serie: str = "E12", **opciones) -> Instancia:
    """Una instancia válida de `familia`, reproducible con `semilla`.

    `opciones`: `saturacion=True` (BJT), `region="triodo"` y `espuria=True`
    (MOS). Si en 500 intentos no sale ninguna válida se dice (no se relaja la
    restricción).
    """
    if familia not in FAMILIAS:
        raise EntradaInvalida(f"familia desconocida {familia!r}: {', '.join(FAMILIAS)}")
    if not isinstance(semilla, int) or isinstance(semilla, bool):
        raise EntradaInvalida("la semilla tiene que ser un entero")
    rng = random.Random(f"{familia}:{semilla}:{serie}:{sorted(opciones.items())}")
    with con_precision():
        for intento in range(1, _MAX_INTENTOS + 1):
            p = _candidato(familia, rng, serie)
            resultado = _RESTRICCION[familia](p, opciones)
            if resultado is not None:
                derivados, etiquetas = resultado
                return Instancia(familia, VERSION, semilla, serie, p, derivados,
                                 etiquetas, intento)
    raise EntradaInvalida(
        f"{familia}: ninguna de {_MAX_INTENTOS} muestras cumple las restricciones "
        f"con {opciones}; revisa la plantilla")

