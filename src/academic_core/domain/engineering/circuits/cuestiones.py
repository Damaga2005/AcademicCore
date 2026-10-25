# SPDX-License-Identifier: MIT
"""Banco de cuestiones cortas con respuesta justificada y verificada (CI-DEV-41).

Cada cuestión se genera a partir de una semilla (parámetros deterministas) y lleva tres
cosas: la **respuesta** que da la regla de aula, su **justificación** y una
**verificación numérica** que recalcula la respuesta con el motor del laboratorio
(`mos_region`, Ebers-Moll, Shockley, calculadoras, MNA…) y la compara. Si la regla y el
motor discrepan, la cuestión sale con ``verificada = False``: la clave de respuestas
nunca se da por buena sin contrastarla.

El banco cubre 12 familias; la corrección y puntuación de los ejercicios de examen es de
la fase CI-13 (sin empezar) y no se pretende aquí.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.math.trig import make_context
from academic_core.domain.engineering.units import parse_quantity as Q

D = Decimal


@dataclass(frozen=True)
class Cuestion:
    id: str
    tema: str
    enunciado: str
    opciones: tuple
    respuesta: str
    justificacion: str
    datos: dict = field(default_factory=dict)
    verificada: bool = False
    detalle: str = ""


class _Lcg:
    """Generador determinista (no depende de ``random``)."""

    def __init__(self, semilla: int):
        self.estado = (semilla * 2654435761 + 12345) % 2 ** 31

    def elige(self, opciones):
        self.estado = (1103515245 * self.estado + 12345) % 2 ** 31
        return opciones[(self.estado >> 8) % len(opciones)]


def _norm(t: str) -> str:
    return " ".join(str(t).strip().casefold().replace("í", "i").replace("ó", "o").replace("é", "e")
                    .replace("á", "a").replace("ú", "u").split())


# ---------------------------------------------------------------------------
# Generadores
# ---------------------------------------------------------------------------

def _q01_region_nmos(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.mna.mosfet import MOSParams, mos_region
    vt = g.elige([D("0.5"), D("0.7"), D(1), D("1.5")])
    vgs = g.elige([D("0.2"), D("1"), D("2"), D("3"), D("4")])
    vds = g.elige([D("0.1"), D("0.5"), D("1"), D("3"), D(5)])
    regla = ("corte" if vgs <= vt else "triodo" if vds < vgs - vt else "saturacion")
    p = MOSParams("NMOS", D("0.002"), vt, D(0), D("0.6"), D(0))
    motor = {"cutoff": "corte", "triode": "triodo", "saturation": "saturacion"}[
        mos_region(vds, vgs, D(0), D(0), p, make_context())]
    just = {"corte": f"V_GS = {vgs} ≤ V_T = {vt}: no hay canal",
            "triodo": f"V_DS = {vds} < V_GS−V_T = {vgs - vt}: el canal llega al drenador",
            "saturacion": f"V_DS = {vds} ≥ V_GS−V_T = {vgs - vt}: canal estrangulado"}[regla]
    return Cuestion("Q01", "MOS", f"NMOS con V_T = {vt} V, V_GS = {vgs} V y V_DS = {vds} V: ¿en qué "
                    f"región trabaja?", ("corte", "triodo", "saturacion"), regla, just,
                    {"vt": vt, "vgs": vgs, "vds": vds}, motor == regla,
                    f"mos_region del motor: {motor}")


def _q02_vt_sube(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.mna.mosfet import MOSParams, mos_terminal_currents
    vt = g.elige([D("0.5"), D("0.7"), D(1)])
    vgs = g.elige([D(3), D(4), D(5)])
    ctx = make_context()
    def idd(v):
        return mos_terminal_currents(D(5), vgs, D(0), D(0), MOSParams("NMOS", D("0.002"), v, D(0),
                                                                    D("0.6"), D(0)), ctx)[0]
    i1, i2 = idd(vt), idd(vt + D("0.5"))
    return Cuestion("Q02", "MOS", f"Un NMOS en saturación (V_GS = {vgs} V) sube su tensión umbral "
                    f"de {vt} a {vt + D('0.5')} V. ¿Qué hace I_D?", ("aumenta", "disminuye", "no cambia"),
                    "disminuye", "I_D = (K/2)(V_GS−V_T)²: con V_GS fijo, más V_T deja menos sobretensión",
                    {"vt": vt, "vgs": vgs}, i2 < i1, f"I_D de {i1} A pasa a {i2} A (motor)")


def _q03_region_bjt(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.mna.bjt import BJTParams, bjt_terminal_currents
    caso = g.elige(["activa", "saturacion", "corte"])
    vbe, vbc = {"activa": (D("0.7"), D(-3)), "saturacion": (D("0.75"), D("0.65")),
                "corte": (D("0.1"), D(-3))}[caso]
    p = BJTParams("NPN", D("1e-14"), D(100), D(1), D(1), D(1), D("0.02585"), D(100) / 101, D(1) / 2)
    ctx = make_context()
    vb = vbe
    ic, ib, _ = bjt_terminal_currents(vb - vbc, vb, D(0), p, ctx)
    if caso == "activa":
        ok = ib != 0 and abs(ic / ib - 100) < 5
    elif caso == "saturacion":
        ok = ib > 0 and ic / ib < 90
    else:
        ok = abs(ic) < D("1e-9") and abs(ib) < D("1e-9")
    just = {"activa": "unión B-E directa y B-C inversa: I_C = β·I_B",
            "saturacion": "las dos uniones directas: I_C < β·I_B",
            "corte": "las dos uniones sin polarizar en directa: sin corrientes"}[caso]
    return Cuestion("Q03", "BJT", f"NPN con V_BE = {vbe} V y V_BC = {vbc} V: ¿qué región?",
                    ("activa", "saturacion", "corte"), caso, just, {"vbe": vbe, "vbc": vbc}, ok,
                    f"Ebers-Moll: I_C = {ic}, I_B = {ib}")


def _q04_diodo(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.mna.diode import DiodeParams, shockley_current
    v = g.elige([D("0.3"), D("0.4"), D("0.55"), D("0.7"), D("0.75"), D("0.8")])
    conduce = v >= D("0.7")
    i = shockley_current(v, DiodeParams(D("1e-14"), D(1), D("0.02585")), make_context())
    return Cuestion("Q04", "Diodo", f"Diodo de silicio con V_AK = {v} V (V_γ = 0,7 V): ¿conduce?",
                    ("si", "no"), "si" if conduce else "no",
                    "conduce de forma apreciable solo cuando la tensión directa alcanza V_γ ≈ 0,7 V",
                    {"vak": v}, (i > D("1e-4")) == conduce, f"Shockley: I = {i} A")


def _q05_is_t(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.semiconductores import calc_diodo_temperatura
    t2 = g.elige(["320 K", "350 K", "380 K"])
    r = calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", t2)
    return Cuestion("Q05", "Diodo", f"Al subir la temperatura de 300 K a {t2}, la corriente inversa de "
                    f"saturación I_S…", ("aumenta", "disminuye", "no cambia"), "aumenta",
                    "I_S ∝ n_i² crece exponencialmente con T (≈ ×2 cada 5–7 K)", {"t2": t2},
                    r.valor["Is2"] > D("1e-14"), f"I_S(T2) = {r.valor['Is2']}")


def _q06_vd_t(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.semiconductores import calc_diodo_temperatura
    t2 = g.elige(["320 K", "350 K", "380 K"])
    r = calc_diodo_temperatura("1 mA", "1e-14 A", "300 K", t2)
    return Cuestion("Q06", "Diodo", f"Con la corriente constante, al subir de 300 K a {t2}, la tensión "
                    f"del diodo V_D…", ("aumenta", "disminuye", "no cambia"), "disminuye",
                    "a I fija, I_S crece más deprisa de lo que crece V_T: V_D baja ≈ 2 mV/K",
                    {"t2": t2}, r.valor["VD2"] < r.valor["VD1"], f"{r.valor['mV_por_K']} mV/K")


def _q07_ec(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.etapas import calc_ec_re_parcial
    re1 = g.elige(["50 ohm", "100 ohm", "220 ohm"])
    con = calc_ec_re_parcial("100", "2 mA", "3300", "10000", re1)
    sin = calc_ec_re_parcial("100", "2 mA", "3300", "10000", "0 ohm")
    return Cuestion("Q07", "Amplificadores", f"En un emisor común, ¿qué ganancia en módulo es mayor: con "
                    f"R_E = {re1} sin desacoplar o con R_E totalmente desacoplada?",
                    ("sin desacoplar", "desacoplada"), "desacoplada",
                    "la R_E sin desacoplar realimenta: la ganancia baja a ≈ −R_C∥R_L/R_E",
                    {"re1": re1}, abs(sin.valor["Gv"]) > abs(con.valor["Gv"]),
                    f"|G_V| desacoplada {abs(sin.valor['Gv'])} frente a {abs(con.valor['Gv'])}")


def _q08_opamp(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits import calc_opamp
    rin = g.elige(["1k", "2k", "5k"])
    rf = g.elige(["10k", "20k", "50k"])
    r = calc_opamp.calc_opamp("inversor", {"Rin": rin, "Rf": rf}, {"Vin": "1 V"})
    from fractions import Fraction
    esperado = -Fraction(_n(rf), _n(rin))
    return Cuestion("Q08", "Op-amp", f"Amplificador inversor ideal con R_in = {rin}Ω y R_f = {rf}Ω: "
                    f"ganancia en tensión.", (), str(esperado), "G = −R_f/R_in",
                    {"rin": rin, "rf": rf}, r.valor["Vout"] == esperado, f"calc_opamp: {r.valor['Vout']}")


def _n(txt: str) -> int:
    return int(txt.replace("k", "000"))


def _q09_voltimetro(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.instrumentos import calc_intrusismo
    rv = g.elige(["10k", "100k", "1M"])
    r = calc_intrusismo("voltimetro", "10 V", "100k", rv)
    return Cuestion("Q09", "Medida", f"Un voltímetro de {rv}Ω mide un punto con R_th = 100 kΩ. ¿La lectura "
                    f"es…?", ("menor que la real", "mayor que la real", "igual"), "menor que la real",
                    "el voltímetro carga el punto: forma un divisor con R_th y siempre mide menos",
                    {"rv": rv}, r.valor["medida"] < r.valor["verdadero"], f"{r.valor['medida']} V")


def _q10_condensador(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.analisis_filtros import h_de_circuito
    r_ = g.elige(["1 kohm", "10 kohm"])
    c = Circuit("rc")
    c.add(Component("V1", "V", Q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", Q(r_), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", Q("1 uF"), {"1": "out", "2": "0"}))
    num, den = h_de_circuito(c, "out")
    def mod(w):
        n = sum(complex(float(a)) * (1j * w) ** (len(num) - 1 - i) for i, a in enumerate(num))
        d = sum(complex(float(a)) * (1j * w) ** (len(den) - 1 - i) for i, a in enumerate(den))
        return abs(n / d)
    bajo, alto = mod(1e-6), mod(1e12)
    return Cuestion("Q10", "Condensadores", "En un divisor R–C a masa, el condensador se comporta como un "
                    "…en continua y como un …en muy alta frecuencia.", ("abierto/cortocircuito",
                    "cortocircuito/abierto"), "abierto/cortocircuito",
                    "Z_C = 1/(jωC): infinita con ω → 0 y nula con ω → ∞", {"r": r_},
                    abs(bajo - 1) < 1e-6 and alto < 1e-6, f"|H| = {bajo} (ω→0) y {alto} (ω→∞)")


def _q11_superposicion(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.teoremas import verifica_superposicion
    v = g.elige(["5 V", "10 V", "12 V"])
    c = Circuit("sup")
    c.add(Component("V1", "V", Q(v), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", Q("1 kohm"), {"1": "a", "2": "m"}))
    c.add(Component("I1", "I", Q("3 mA"), {"+": "0", "-": "m"}))
    c.add(Component("D1", "D", None, {"A": "m", "K": "0"},
                    parameters={"Is": Q("1e-14 A"), "n": Q("1"), "Vt": Q("0.02585 V")}))
    m = verifica_superposicion(c)
    return Cuestion("Q11", "Teoremas", "¿Vale la superposición en un circuito con un diodo?", ("si", "no"),
                    "no", "el diodo no es lineal: la respuesta a dos fuentes no es la suma de las respuestas",
                    {"v": v}, not m["aditiva"], f"desviación {m['desviacion']}")


def _q12_zener(g: _Lcg) -> Cuestion:
    from academic_core.domain.engineering.circuits.calc_dispositivos import calc_zener
    vi = g.elige(["12", "15", "20"])
    r = calc_zener("5.1", vi, "470", "1k")
    return Cuestion("Q12", "Zener", f"Zéner de 5,1 V con R_s = 470 Ω y carga 1 kΩ alimentado a {vi} V: "
                    f"¿regula?", ("si", "no"), "si", "I_Z = (V_i−V_Z)/R_s − V_Z/R_L > 0: sigue en ruptura",
                    {"vi": vi}, r.valor["en_rango"], f"I_Z = {r.valor['Iz']} A")


_GENERADORES = {"Q01": _q01_region_nmos, "Q02": _q02_vt_sube, "Q03": _q03_region_bjt, "Q04": _q04_diodo,
                "Q05": _q05_is_t, "Q06": _q06_vd_t, "Q07": _q07_ec, "Q08": _q08_opamp,
                "Q09": _q09_voltimetro, "Q10": _q10_condensador, "Q11": _q11_superposicion,
                "Q12": _q12_zener}


def banco() -> tuple:
    """Identificadores de las cuestiones del banco."""
    return tuple(sorted(_GENERADORES))


def genera(id_: str, semilla: int = 0) -> Cuestion:
    """La cuestión ``id_`` con los parámetros que fija la semilla (determinista)."""
    if id_ not in _GENERADORES:
        raise EntradaInvalida(f"cuestión {id_!r} desconocida; las hay {', '.join(banco())}")
    if isinstance(semilla, bool) or not isinstance(semilla, int) or semilla < 0:
        raise EntradaInvalida("la semilla es un entero ≥ 0")
    return _GENERADORES[id_](_Lcg(semilla))


def responde(cuestion: Cuestion, respuesta: str) -> tuple:
    """``(correcta, explicación)``; compara sin tildes ni mayúsculas."""
    ok = _norm(respuesta) == _norm(cuestion.respuesta)
    return ok, cuestion.justificacion


def verifica_banco(semillas: int = 6) -> dict:
    """Genera cada cuestión con varias semillas y cuenta cuántas se verifican con el motor."""
    if semillas < 1:
        raise EntradaInvalida("semillas ≥ 1")
    total = ok = 0
    fallos = []
    for id_ in banco():
        for s in range(semillas):
            c = genera(id_, s)
            total += 1
            if c.verificada:
                ok += 1
            else:
                fallos.append((id_, s, c.detalle))
    return {"total": total, "verificadas": ok, "fallos": fallos, "preguntas": len(banco())}


__all__ = ["Cuestion", "banco", "genera", "responde", "verifica_banco"]
