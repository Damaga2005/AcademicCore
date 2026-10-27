# SPDX-License-Identifier: MIT
"""CI-9.6 (ola 34): los solvers del op-amp ideal y real (§10.4 y §10.5).

* ``resuelve_opamp`` — el solver **CI-AN-OA** del spec, con sus cinco pasos:
  (1) se **comprueba** la realimentación negativa (que haya camino de la
  salida a la entrada inversora y que el lazo con un op-amp de un polo sea
  estable: la realimentación positiva da un polo en el semiplano derecho);
  (2) cortocircuito virtual ``V+ = V−``; (3) KCL en el nudo inversor;
  (4) la ganancia; (5) la hipótesis ``|Vo| < Vsat`` (si no, ``Vo = ±Vsat`` y
  se dice). El **segundo camino** es el MNA de producción (`mna.solver`,
  que resuelve en racionales y entrega `Decimal` de 28 cifras) con el
  op-amp como fuente controlada de ganancia
  10⁶ y, si se da, con su `A0`: el error de ganancia frente al ideal se
  compara con la predicción ``G/(A0·β)``.
* ``analiza_opamp_real`` — el solver **CI-AN-OPREAL**: tabla de op-amps
  típicos (marcada «típicos; verificar la hoja del fabricante»), balance de
  errores de continua con contribuciones (peor caso y RSS), compensación de
  ``IB``, CMRR y PSRR como error en la entrada, ganancia de ruido, ``fH``,
  error de ganancia, ``SR`` y ancho de banda a plena potencia con la
  comprobación de distorsión, ``tr = 0,35/fH``, ``Ri(f)``, ``Ro(f)`` y el polo
  de la carga capacitiva. El segundo camino es el MNA de alterna de
  producción (`ac`) del montaje con el macromodelo de un polo, del que se
  mide la ganancia en continua, el corte de −3 dB por bisección y la
  impedancia de salida.

Montajes del §10.4: inversor, no inversor, seguidor, sumador, diferencial,
instrumentación (tres op-amps), convertidor I-V, Howland (V-I) y
amplificador de corriente. El integrador y el derivador (§10.4) ya tienen
solver propio con transitorio (`calc_integrador`, CI-AN-17).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calculadoras import _base, _mag
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt
from academic_core.domain.engineering.units import Quantity, parse_unit

__all__ = [
    "MONTAJES", "OPAMPS", "SolucionOpAmp", "AnalisisOpAmpReal",
    "resuelve_opamp", "analiza_opamp_real", "realimentacion_estable",
]

_UNO = Decimal(1)
_CERO = Decimal(0)
#: Ganancia del op-amp «ideal» en el segundo camino (el spec pide 10⁶).
_A_IDEAL = Fraction(10 ** 6)

MONTAJES = ("inversor", "no_inversor", "seguidor", "sumador", "diferencial",
            "instrumentacion", "conversor_iv", "howland", "amplificador_corriente")

#: Datos **típicos** de hoja (25 °C, ±15 V salvo el LM358 a 5 V). Ola 38:
#: contrastados con las hojas del fabricante a través de los fragmentos de
#: búsqueda (ti.com no es accesible desde el entorno de pruebas); cada fila
#: dice su fuente y qué campos quedaron confirmados (`_contrastado`). Cierre
#: de CI-9: los campos que la hoja **no especifica** van en `_no_en_hoja` (su
#: valor es de libro y así se informa); `_condicion` dice la carga o la
#: variante a la que corresponde un valor contrastado. Ningún campo queda sin
#: clasificar.
OPAMPS = {
    "741": {"a0": "2e5", "gbw": "1e6", "sr": "0.5e6", "vos": "1e-3", "ib": "80e-9",
            "ios": "20e-9", "cmrr_db": "90", "psrr_db": "96", "ri": "2e6", "ro": "75",
            "vsat": "13", "tcvos": "15e-6",
            "_fuente": ("TI LM741 (SNOSC25), columna LM741, RS ≤ 10 kΩ; SR, Ri y Ro de "
                        "TI µA741 (SLOS094 rev. E/G)"),
            "_contrastado": ("a0", "gbw", "sr", "vos", "ib", "ios", "cmrr_db", "psrr_db",
                             "ri", "ro", "vsat"),
            # TCVos: la hoja solo da 15 µV/°C como máximo del LM741A, no un
            # típico del LM741; se usa ese valor como dato de libro.
            "_no_en_hoja": ("tcvos",),
            "_condicion": {"vsat": "típico con RL = 2 kΩ (±14 V con RL ≥ 10 kΩ)",
                           "ro": "µA741 rev. E/G con VO = 0; la rev. H da 575 Ω a 1 MHz"}},
    "TL081": {"a0": "2e5", "gbw": "3e6", "sr": "13e6", "vos": "3e-3", "ib": "30e-12",
              "ios": "5e-12", "cmrr_db": "86", "psrr_db": "86", "ri": "1e12", "ro": "100",
              "vsat": "13.5", "tcvos": "18e-6", "ib_dobla_c": "10",
              "_fuente": "TI TL081 (producto) y ST TL081 (SVR); αVIO de onsemi (ST da 10 µV/°C)",
              "_contrastado": ("a0", "gbw", "sr", "vos", "ib", "ios", "ri", "psrr_db",
                               "cmrr_db", "tcvos", "vsat"),
              "_no_en_hoja": ("ro", "ib_dobla_c"),
              "_condicion": {"a0": "200 V/mV típico con RL = 2 kΩ y VO = ±10 V",
                             "vsat": "típico con RL = 10 kΩ"}},
    "LM358": {"a0": "1e5", "gbw": "0.7e6", "sr": "0.3e6", "vos": "3e-3", "ib": "20e-9",
              "ios": "2e-9", "cmrr_db": "80", "psrr_db": "100", "ri": "1e7", "ro": "100",
              "vsat": "3.5", "tcvos": "7e-6",
              "_fuente": "TI LM358 (no LM358A/B ni LM358-N); Vsat de la hoja de Diodes",
              "_contrastado": ("a0", "gbw", "sr", "vos", "ib", "ios", "cmrr_db", "psrr_db",
                               "tcvos", "vsat"),
              "_no_en_hoja": ("ri", "ro"),
              "_condicion": {"vsat": "V+ − 1,5 V con V+ = 5 V"}},
    "OPA277": {"a0": "5.0119e6", "gbw": "1e6", "sr": "0.8e6", "vos": "10e-6", "ib": "0.5e-9",
               "ios": "0.5e-9", "cmrr_db": "140", "psrr_db": "130", "ri": "1e8", "ro": "50",
               "vsat": "13.5", "tcvos": "0.1e-6",
               "_fuente": "TI/Burr-Brown OPA277 (SBOS079); A0 = 134 dB",
               "_contrastado": ("a0", "gbw", "sr", "vos", "ib", "ios", "cmrr_db", "psrr_db",
                                "tcvos", "ri", "vsat"),
               "_no_en_hoja": ("ro",),
               "_condicion": {"ri": "diferencial 100 MΩ ∥ 3 pF (modo común 250 GΩ ∥ 3 pF)",
                              "vsat": "(V+) − 1,5 V con RL = 2 kΩ ((V+) − 1,2 V con 10 kΩ)"}},
}
_TIPICOS = "datos típicos de hoja; verifíquelos con la del fabricante"


def _f(texto, unidad: str, que: str) -> Fraction:
    return Fraction(_base(_mag(texto, unidad, que)))


def _d(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _qty(valor: Fraction, unidad: str) -> Quantity:
    return Quantity(_d(valor), parse_unit(unidad))


@dataclass(frozen=True)
class SolucionOpAmp:
    """Lo que devuelve ``resuelve_opamp`` (CI-AN-OA)."""

    montaje: str
    vo: Fraction                  # salida ideal (antes de saturar)
    vo_final: Fraction            # salida con la hipótesis de saturación aplicada
    ganancia: Fraction | None     # Vo/Vin (o Vo/Iin, o IL/Vin) ideal
    ri: Fraction | None           # resistencia de entrada ideal (None: ∞)
    saturado: bool
    realimentacion_negativa: bool
    vo_mna: Fraction              # MNA con A = 10⁶
    vo_a0: Fraction | None        # MNA con A = A0
    error_a0: Fraction | None     # (Vo(A0) − Vo ideal)/Vo ideal
    error_predicho: Fraction | None
    salida: str                   # «V» (tensión) o «A» (corriente en la carga)
    pasos: tuple
    verificacion: tuple
    convencion: str
    traza: Traza


# ---------------------------------------------------------------------------
# Netlists de los montajes (los mismos para el ideal y el MNA)
# ---------------------------------------------------------------------------

def _netlist(montaje: str, r: dict, ent: dict, ganancia_op) -> tuple:
    """`(circuito, nudo de salida, nudos inversores, salida es corriente)`.

    `ganancia_op` es `None` (op-amp ideal `O`) o la `A` de una fuente `E`.
    """
    c = Circuit(f"opamp-{montaje}")
    cuenta = {"R": 0, "V": 0, "I": 0, "E": 0, "O": 0}

    def ref(tipo):
        cuenta[tipo] += 1
        return f"{tipo}{cuenta[tipo]}"

    def res(valor, a, b):
        c.add(Component(ref("R"), "R", _qty(valor, "ohm"), {"1": a, "2": b}))

    def fuente_v(valor, a):
        c.add(Component(ref("V"), "V", _qty(valor, "V"), {"+": a, "-": "0"}))

    def opamp(mas, menos, out):
        if ganancia_op is None:
            c.add(Component(ref("O"), "O", None, {"+": mas, "-": menos, "o": out}))
        else:
            c.add(Component(ref("E"), "E", _qty(Fraction(ganancia_op), "1"),
                            {"+": out, "-": "0"}, {"cp": mas, "cn": menos}))

    inversores = []
    corriente = False
    if montaje == "inversor":
        fuente_v(ent["Vin"], "i")
        res(r["R1"], "i", "n")
        res(r["Rf"], "n", "o")
        opamp("0", "n", "o")
        inversores = ["n"]
    elif montaje == "no_inversor":
        fuente_v(ent["Vin"], "p")
        res(r["R1"], "n", "0")
        res(r["Rf"], "n", "o")
        opamp("p", "n", "o")
        inversores = ["n"]
    elif montaje == "seguidor":
        fuente_v(ent["Vin"], "p")
        opamp("p", "o", "o")
        inversores = ["o"]
    elif montaje == "sumador":
        res(r["Rf"], "n", "o")
        k = 1
        while f"V{k}" in ent:
            fuente_v(ent[f"V{k}"], f"i{k}")
            res(r[f"R{k}"], f"i{k}", "n")
            k += 1
        opamp("0", "n", "o")
        inversores = ["n"]
    elif montaje == "diferencial":
        fuente_v(ent["V1"], "a")
        fuente_v(ent["V2"], "b")
        res(r["R1"], "a", "n")
        res(r["R2"], "n", "o")
        res(r["R3"], "b", "p")
        res(r["R4"], "p", "0")
        opamp("p", "n", "o")
        inversores = ["n"]
    elif montaje == "instrumentacion":
        # Etapa de entrada: dos no inversores con R, Rg, R; luego diferencial.
        fuente_v(ent["V1"], "a")
        fuente_v(ent["V2"], "b")
        opamp("a", "na", "oa")
        opamp("b", "nb", "ob")
        res(r["R"], "oa", "na")
        res(r["Rg"], "na", "nb")
        res(r["R"], "nb", "ob")
        res(r["R3"], "oa", "n")
        res(r["R4"], "n", "o")
        res(r["R3"], "ob", "p")
        res(r["R4"], "p", "0")
        opamp("p", "n", "o")
        inversores = ["na", "nb", "n"]
    elif montaje == "conversor_iv":
        # La corriente Iin entra en el nudo inversor (fotodiodo, TIA).
        c.add(Component(ref("I"), "I", _qty(ent["Iin"], "A"), {"+": "n", "-": "0"}))
        res(r["R"], "n", "o")
        opamp("0", "n", "o")
        inversores = ["n"]
    elif montaje == "howland":
        # Fuente de Howland: R1 de V− a masa y R2 de V− a la salida; R3 de
        # Vin a V+ y R4 de la salida a V+; la carga RL de V+ a masa.
        fuente_v(ent["Vin"], "i")
        res(r["R1"], "n", "0")
        res(r["R2"], "n", "o")
        res(r["R3"], "i", "p")
        res(r["R4"], "o", "p")
        res(r["RL"], "p", "0")
        opamp("p", "n", "o")
        inversores = ["n"]
        corriente = True
    elif montaje == "amplificador_corriente":
        # Iin entra en V−; R2 de V− a x; R1 de x a masa; la carga flotante RL
        # va de la salida a x. Io (de o a x por RL) = −(1 + R2/R1)·Iin.
        c.add(Component(ref("I"), "I", _qty(ent["Iin"], "A"), {"+": "n", "-": "0"}))
        res(r["R2"], "n", "x")
        res(r["R1"], "x", "0")
        res(r["RL"], "o", "x")
        opamp("0", "n", "o")
        inversores = ["n"]
        corriente = True
    else:
        raise EntradaInvalida(f"montaje desconocido {montaje!r}: {', '.join(MONTAJES)}")
    return c, "o", inversores, corriente


def _ideal(montaje: str, r: dict, ent: dict) -> tuple:
    """`(vo o salida, ganancia, Ri, fórmula)` por las fórmulas del §10.4."""
    if montaje == "inversor":
        g = -r["Rf"] / r["R1"]
        return g * ent["Vin"], g, r["R1"], "Vo = −(Rf/R1)·Vin"
    if montaje == "no_inversor":
        g = 1 + r["Rf"] / r["R1"]
        return g * ent["Vin"], g, None, "Vo = (1 + Rf/R1)·Vin"
    if montaje == "seguidor":
        return ent["Vin"], Fraction(1), None, "Vo = Vin"
    if montaje == "sumador":
        vo = Fraction(0)
        k = 1
        while f"V{k}" in ent:
            vo -= r["Rf"] / r[f"R{k}"] * ent[f"V{k}"]
            k += 1
        return vo, None, None, "Vo = −Σ(Rf/Ri)·Vi"
    if montaje == "diferencial":
        vo = (1 + r["R2"] / r["R1"]) * r["R4"] / (r["R3"] + r["R4"]) * ent["V2"] \
            - r["R2"] / r["R1"] * ent["V1"]
        g = r["R2"] / r["R1"] if r["R2"] * r["R3"] == r["R4"] * r["R1"] else None
        return vo, g, 2 * r["R1"] if g is not None else None, \
            "Vo = (1+R2/R1)·R4/(R3+R4)·V2 − (R2/R1)·V1"
    if montaje == "instrumentacion":
        g = (1 + 2 * r["R"] / r["Rg"]) * (r["R4"] / r["R3"])
        return g * (ent["V2"] - ent["V1"]), g, None, "Vo = (1 + 2R/Rg)(R4/R3)·(V2 − V1)"
    if montaje == "conversor_iv":
        g = -r["R"]
        return g * ent["Iin"], g, Fraction(0), "Vo = −R·Iin"
    if montaje == "howland":
        # Con R2/R1 = R3/R5... la forma equilibrada: R1 = R5, R2 = R3 ⇒ IL = Vin/R4·…
        return None, None, None, ""
    if montaje == "amplificador_corriente":
        g = -(1 + r["R2"] / r["R1"])
        return g * ent["Iin"], g, Fraction(0), "Io = −(1 + R2/R1)·Iin (de la salida a x por RL)"
    raise EntradaInvalida(f"montaje desconocido {montaje!r}")


def _resuelve_mna(circuito: Circuit) -> dict:
    from academic_core.domain.engineering.mna.solver import solve_linear_dc
    resultado = solve_linear_dc(circuito)
    if resultado.status.name != "SOLVED":
        raise EntradaInvalida(f"el MNA no resolvió el montaje: {resultado.status.name}")
    tensiones = {n.node: Fraction(n.voltage.value) for n in resultado.node_voltages}
    tensiones["0"] = Fraction(0)
    return tensiones


def _camino_realimentacion(circuito: Circuit, salida: str, inversor: str) -> bool:
    """Hay un camino de componentes pasivos de la salida al nudo inversor.

    Sin pasar por masa (que no realimenta) ni por fuentes.
    """
    vecinos: dict = {}
    for comp in circuito.components:
        if comp.type not in ("R", "C", "L"):
            continue
        a, b = comp.pins["1"], comp.pins["2"]
        vecinos.setdefault(a, set()).add(b)
        vecinos.setdefault(b, set()).add(a)
    if salida == inversor:
        return True
    vistos, pila = {salida}, [salida]
    while pila:
        x = pila.pop()
        for y in vecinos.get(x, ()):
            if y == "0" or y in vistos:
                continue
            if y == inversor:
                return True
            vistos.add(y)
            pila.append(y)
    return False


def _estable_con_un_polo(montaje: str, r: dict, ent: dict) -> tuple:
    base, _o, _inv, _corr = _netlist(montaje, r, ent, None)
    return realimentacion_estable(base)


def realimentacion_estable(base: Circuit) -> tuple:
    """`(estable, Re máx)`: el circuito con sus op-amps `O` de un polo, en `s`.

    Cada op-amp ideal pasa a A0 = 10⁵ y GBW = 1 MHz (`E` + `RC` + `E`
    búfer). Con realimentación negativa todos los polos están en el semiplano
    izquierdo; con la positiva (o un lazo inestable) aparece uno a la
    derecha. Las fuentes independientes no cambian las frecuencias naturales.
    """
    from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
    c = Circuit("un-polo")
    k = 0
    a0, wa = Decimal(10) ** 5, 2 * decimal_pi() * Decimal(10)      # GBW = 1 MHz
    for comp in base.components:
        if comp.type != "O":
            # Las fuentes independientes se anulan en las frecuencias naturales.
            c.add(comp)
            continue
        k += 1
        x, y = f"ox{k}", f"oy{k}"
        c.add(Component(f"E{900 + 2 * k}", "E", Quantity(a0, parse_unit("1")),
                        {"+": x, "-": "0"},
                        {"cp": comp.pins["+"], "cn": comp.pins["-"]}))
        c.add(Component(f"R{900 + k}", "R", Quantity(Decimal(1000), parse_unit("ohm")),
                        {"1": x, "2": y}))
        c.add(Component(f"C{900 + k}", "C", Quantity(_UNO / (wa * 1000), parse_unit("F")),
                        {"1": y, "2": "0"}))
        c.add(Component(f"E{901 + 2 * k}", "E", Quantity(_UNO, parse_unit("1")),
                        {"+": comp.pins["o"], "-": "0"}, {"cp": y, "cn": "0"}))
    polos = MnaS(c).polos(wa)
    re_max = max(p.re for p in polos)
    return re_max < 0, re_max


def resuelve_opamp(montaje: str, resistencias: dict, entradas: dict, *,
                   vsat: str | None = None, a0: str | None = None) -> SolucionOpAmp:
    """El solver CI-AN-OA: un montaje del §10.4 con sus pasos y su segundo camino."""
    montaje = montaje.strip().lower().replace("-", "_").replace(" ", "_")
    if montaje not in MONTAJES:
        raise EntradaInvalida(f"montaje desconocido {montaje!r}: {', '.join(MONTAJES)}")
    r = {k: _f(v, "ohm", k) for k, v in resistencias.items()}
    if any(x <= 0 for x in r.values()):
        raise EntradaInvalida("las resistencias tienen que ser positivas")
    ent = {}
    for k, v in entradas.items():
        ent[k] = _f(v, "A" if k.startswith("I") else "V", k)
    faltan = {
        "inversor": ("R1", "Rf", "Vin"), "no_inversor": ("R1", "Rf", "Vin"),
        "seguidor": ("Vin",), "sumador": ("Rf", "V1", "R1"),
        "diferencial": ("R1", "R2", "R3", "R4", "V1", "V2"),
        "instrumentacion": ("R", "Rg", "R3", "R4", "V1", "V2"),
        "conversor_iv": ("R", "Iin"),
        "howland": ("R1", "R2", "R3", "R4", "RL", "Vin"),
        "amplificador_corriente": ("R1", "R2", "RL", "Iin"),
    }[montaje]
    falta = [k for k in faltan if k not in r and k not in ent]
    if falta:
        raise EntradaInvalida(f"{montaje}: faltan {', '.join(falta)}")
    if montaje == "sumador":
        k = 1
        while f"V{k}" in ent:
            if f"R{k}" not in r:
                raise EntradaInvalida(f"sumador: falta R{k} para V{k}")
            k += 1
    vsat_f = _f(vsat, "V", "Vsat") if vsat is not None else None
    if vsat_f is not None and vsat_f <= 0:
        raise EntradaInvalida("Vsat tiene que ser positiva")
    a0_f = _f(a0, "1", "A0") if a0 is not None else None
    if a0_f is not None and a0_f <= 1:
        raise EntradaInvalida("A0 tiene que ser mayor que 1")

    tr = Traza()
    pasos = []
    circuito, salida, inversores, corriente = _netlist(montaje, r, ent, None)
    # (1) realimentación negativa: camino y estabilidad con un polo.
    caminos = all(_camino_realimentacion(circuito, o_de, inv) for o_de, inv in
                  _salidas_e_inversores(circuito))
    with con_precision():
        estable, re_max = _estable_con_un_polo(montaje, r, ent)
    negativa = caminos and estable
    pasos.append(("CHECK", "realimentación negativa",
                  "camino salida → entrada inversora y polos en el semiplano izquierdo",
                  f"camino: {'sí' if caminos else 'no'}; Re(p) máx = {re_max} rad/s",
                  "el cortocircuito virtual solo vale con realimentación negativa"))
    tr.anade("realimentacion", "camino Vo → V− y lazo estable con un op-amp de un polo",
             despues=("negativa" if negativa else "NO es negativa"),
             motivo="sin realimentación negativa V+ = V− no se cumple: el op-amp satura")
    if not negativa:
        raise EntradaInvalida(
            "el montaje no tiene realimentación negativa (o el lazo es inestable): "
            "el cortocircuito virtual no vale y la salida va a ±Vsat")
    # (2)–(4) ideal por fórmula, con cortocircuito virtual y KCL.
    if montaje == "howland":
        vo, g, ri, formula = _howland_ideal(r, ent)
    else:
        vo, g, ri, formula = _ideal(montaje, r, ent)
    pasos.append(("FORMULATE", "cortocircuito virtual", "V+ = V−, I+ = I− = 0",
                  "el nudo inversor sigue al no inversor",
                  "elimina la ecuación del op-amp: queda un nudo por entrada"))
    pasos.append(("SOLVE", "KCL en el nudo inversor", formula, f"salida = {vo}",
                  "la corriente de la entrada solo puede ir por la realimentación"))
    tr.anade("virtual", "V+ = V−; KCL en el nudo inversor", despues=formula,
             motivo="el nudo inversor está a la tensión del no inversor y no entra corriente al op-amp")
    # (5) saturación.
    vo_final = vo
    saturado = False
    v_salida = vo if not corriente else None
    if vsat_f is not None:
        tensiones_ideal = _resuelve_mna(circuito)
        v_salida = tensiones_ideal[salida]
        if abs(v_salida) > vsat_f:
            saturado = True
            if not corriente:
                vo_final = vsat_f if v_salida > 0 else -vsat_f
    pasos.append(("CHECK", "hipótesis de zona lineal", "|Vo| < Vsat",
                  "sin dato de Vsat" if vsat_f is None else
                  f"|Vo| = {abs(v_salida)} V {'>' if saturado else '<'} Vsat = {vsat_f} V",
                  "si no se cumple, Vo = ±Vsat y la ganancia lineal ya no vale"))
    # Segundo camino: MNA con A = 10⁶ y con A0.
    c6, _o, _i, _c = _netlist(montaje, r, ent, _A_IDEAL)
    t6 = _resuelve_mna(c6)
    if corriente:
        vo_mna = _corriente_salida(montaje, r, t6)
    else:
        vo_mna = t6[salida]
    vo_a0 = error_a0 = error_predicho = None
    if a0_f is not None:
        ca, _o, _i, _c = _netlist(montaje, r, ent, a0_f)
        ta = _resuelve_mna(ca)
        vo_a0 = _corriente_salida(montaje, r, ta) if corriente else ta[salida]
        if vo != 0:
            error_a0 = (vo_a0 - vo) / vo
            gr = _ganancia_de_ruido(montaje, r)
            if gr is not None:
                error_predicho = -gr / (a0_f + gr)
    verificacion = [
        ("el MNA con A = 10⁶ da la salida ideal",
         vo == 0 and abs(vo_mna) < Fraction(1, 10 ** 12) or
         vo != 0 and abs((vo_mna - vo) / vo) <= Fraction(_ganancia_de_ruido(montaje, r) or 10, 10 ** 5),
         f"ideal = {_d(vo)}; MNA(10⁶) = {_d(vo_mna)}"),
        ("hay realimentación negativa", negativa, f"Re(p) máx = {re_max} rad/s"),
    ]
    if error_a0 is not None and error_predicho is None:
        verificacion.append((
            "el error de ganancia con A0 sale del MNA (sin fórmula cerrada de "
            "la ganancia de ruido en este montaje)",
            abs(error_a0) < Fraction(1, 100),
            f"MNA: {_d(error_a0)} con A0 = {_d(a0_f)}"))
    if error_a0 is not None and error_predicho is not None:
        verificacion.append((
            "el error de ganancia con A0 es −G_ruido/(A0 + G_ruido)",
            abs(error_a0 - error_predicho) <= abs(error_predicho) * Fraction(1, 10 ** 20),
            f"MNA: {_d(error_a0)}; predicho: {_d(error_predicho)}"))
    if saturado:
        verificacion.append((
            "la salida está dentro de la zona lineal", False,
            f"|Vo| = {abs(v_salida)} V supera Vsat = {vsat_f} V: Vo = {vo_final}"))
    return SolucionOpAmp(
        montaje=montaje, vo=vo, vo_final=vo_final, ganancia=g, ri=ri,
        saturado=saturado, realimentacion_negativa=negativa, vo_mna=vo_mna,
        vo_a0=vo_a0, error_a0=error_a0, error_predicho=error_predicho,
        salida="A" if corriente else "V", pasos=tuple(pasos),
        verificacion=tuple(verificacion),
        convencion=("op-amp ideal (A → ∞, Ri → ∞, Ro = 0) con realimentación "
                    "negativa comprobada; segundo camino con el MNA de producción "
                    "y el op-amp como fuente E de ganancia 10⁶ (y A0 si se da)"),
        traza=tr)


def _salidas_e_inversores(circuito: Circuit) -> list:
    return [(c.pins["o"], c.pins["-"]) for c in circuito.components if c.type == "O"]


def _ganancia_de_ruido(montaje: str, r: dict) -> Fraction | None:
    """`1/β` del lazo del op-amp (la de la última etapa en la instrumentación)."""
    if montaje in ("inversor", "no_inversor"):
        return 1 + r["Rf"] / r["R1"]
    if montaje in ("seguidor", "conversor_iv"):
        return Fraction(1)
    if montaje == "diferencial":
        return 1 + r["R2"] / r["R1"]
    if montaje == "sumador":
        g = Fraction(0)
        for k, v in r.items():
            if k.startswith("R") and k != "Rf":
                g += 1 / v
        return 1 + r["Rf"] * g
    return None


def _howland_ideal(r: dict, ent: dict) -> tuple:
    """Howland por nudos con V+ = V− = Vp.

    No inversor: Vo = Vp·(1 + R2/R1). KCL en V+:
    (Vin − Vp)/R3 + (Vo − Vp)/R4 = Vp/RL ⇒ Vp ⇒ IL = Vp/RL. Con
    R2/R1 = R4/R3 (equilibrio), IL = Vin/R3 sea cual sea RL.
    """
    r1, r2, r3, r4, rl = (r[k] for k in ("R1", "R2", "R3", "R4", "RL"))
    vin = ent["Vin"]
    coef = 1 / r3 + 1 / r4 + 1 / rl - (1 + r2 / r1) / r4
    if coef == 0:
        raise EntradaInvalida("la Howland no tiene solución con estas resistencias")
    vp = (vin / r3) / coef
    il = vp / rl
    ganancia = il / vin if vin != 0 else None
    equilibrada = r2 * r3 == r4 * r1
    formula = ("IL = Vin/R3 (equilibrada: R2/R1 = R4/R3)" if equilibrada
               else "IL = Vp/RL con Vp de la KCL en V+ (no equilibrada: depende de RL)")
    return il, ganancia, None, formula


def _corriente_salida(montaje: str, r: dict, t: dict) -> Fraction:
    if montaje == "howland":
        return t["p"] / r["RL"]
    # Amplificador de corriente: corriente por la carga RL, de o a x.
    return (t["o"] - t["x"]) / r["RL"]


# ---------------------------------------------------------------------------
# CI-AN-OPREAL: op-amp real
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AnalisisOpAmpReal:
    """Lo que devuelve ``analiza_opamp_real`` (CI-AN-OPREAL)."""

    datos: dict
    origen: str
    ganancia: Decimal
    ganancia_ruido: Decimal
    contribuciones: tuple          # (nombre, V a la salida)
    error_peor: Decimal
    error_rss: Decimal
    r_compensacion: Decimal
    error_compensado: Decimal
    fh: Decimal
    error_ganancia: Decimal
    tr: Decimal
    f_plena_potencia: Decimal | None
    distorsion_sr: bool | None
    ri_f: Decimal | None
    ro_f: Decimal | None
    polo_carga: Decimal | None
    mna_g0: Decimal
    mna_fh: Decimal
    mna_ro: Decimal | None
    filas: tuple
    verificacion: tuple
    pasos: tuple
    convencion: str


def _dato(datos: dict, k: str, que: str, unidad: str = "1") -> Decimal:
    if datos.get(k) in (None, ""):
        raise EntradaInvalida(f"falta el dato {que} ({k})")
    return Decimal(_base(_mag(datos[k], unidad, que)))


def analiza_opamp_real(montaje: str = "no_inversor", r1: str = "1k", rf: str = "99k", *,
                       opamp: str | dict = "741", r_mas: str | None = None,
                       vc: str = "0 V", dvs: str = "0 V", vp: str | None = None,
                       f_senal: str | None = None, cl: str | None = None,
                       f_impedancia: str | None = None) -> AnalisisOpAmpReal:
    """Errores de continua, ancho de banda, slew y cargas de un montaje con op-amp real.

    `montaje`: «inversor» o «no_inversor» (la ganancia de ruido es 1 + Rf/R1
    en los dos). `r_mas`: resistencia en la entrada no inversora (por defecto
    0; con «comp», la de compensación R1∥Rf). `vc`: tensión de modo común;
    `dvs`: variación de la alimentación; `vp`, `f_senal`: amplitud y
    frecuencia de la salida para la comprobación de slew; `cl`: carga
    capacitiva; `f_impedancia`: frecuencia para `Ri(f)` y `Ro(f)`.
    """
    montaje = montaje.strip().lower().replace("-", "_")
    if montaje not in ("inversor", "no_inversor"):
        raise EntradaInvalida("el op-amp real se analiza en «inversor» o «no_inversor»")
    if isinstance(opamp, str):
        if opamp not in OPAMPS:
            raise EntradaInvalida(f"op-amp desconocido {opamp!r}: {', '.join(OPAMPS)} o un dict")
        datos = dict(OPAMPS[opamp])
        sin = [k for k in datos if not k.startswith("_")
               and k not in datos.get("_contrastado", ())
               and k not in datos.get("_no_en_hoja", ())]
        libro = datos.get("_no_en_hoja", ())
        origen = (f"{opamp}: {_TIPICOS} ({datos.get('_fuente', '')}; sin contrastar: "
                  f"{', '.join(sin) or 'ninguno'}; la hoja no lo da (valor de libro): "
                  f"{', '.join(libro) or 'ninguno'})")
    else:
        datos, origen = dict(opamp), "datos del usuario"
    R1 = Decimal(_base(_mag(r1, "ohm", "R1")))
    RF = Decimal(_base(_mag(rf, "ohm", "Rf")))
    if R1 <= 0 or RF <= 0:
        raise EntradaInvalida("R1 y Rf tienen que ser positivas")
    with con_precision():
        a0 = _dato(datos, "a0", "A0")
        gbw = _dato(datos, "gbw", "GBW", "Hz")
        sr = _dato(datos, "sr", "SR", "V/s")
        vos = _dato(datos, "vos", "Vos", "V")
        ib = _dato(datos, "ib", "IB", "A")
        ios = _dato(datos, "ios", "Ios", "A")
        cmrr = Decimal(10) ** (_dato(datos, "cmrr_db", "CMRR (dB)") / 20)
        psrr = Decimal(10) ** (_dato(datos, "psrr_db", "PSRR (dB)") / 20)
        ri = _dato(datos, "ri", "Ri", "ohm")
        ro = _dato(datos, "ro", "Ro", "ohm")
        if min(a0, gbw, sr, cmrr, psrr, ri) <= 0 or ro < 0:
            raise EntradaInvalida("A0, GBW, SR, CMRR, PSRR y Ri positivos; Ro ≥ 0")
        if r_mas == "comp":
            RM = R1 * RF / (R1 + RF)
        elif r_mas is None:
            RM = _CERO
        else:
            RM = Decimal(_base(_mag(r_mas, "ohm", "R+")))
        VC = Decimal(_base(_mag(vc, "V", "Vc")))
        DVS = Decimal(_base(_mag(dvs, "V", "ΔVs")))
        gr = 1 + RF / R1                                   # ganancia de ruido
        g0 = -RF / R1 if montaje == "inversor" else gr
        # IB+ = IB + Ios/2 e IB− = IB − Ios/2 (convención: Ios = IB+ − IB−).
        ib_mas, ib_menos = ib + ios / 2, ib - ios / 2
        contribuciones = (
            ("Vos·(1 + Rf/R1)", vos * gr),
            ("IB−·Rf", ib_menos * RF),
            ("−IB+·R+·(1 + Rf/R1)", -ib_mas * RM * gr),
            ("Vc/CMRR·(1 + Rf/R1)", VC / cmrr * gr),
            ("ΔVs/PSRR·(1 + Rf/R1)", DVS / psrr * gr),
        )
        peor = sum((abs(v) for _n, v in contribuciones), _CERO)
        rss = decimal_sqrt(sum((v * v for _n, v in contribuciones), _CERO))
        r_comp = R1 * RF / (R1 + RF)
        # Con R+ = R1∥Rf, el error de IB queda en Ios·Rf.
        error_comp = abs(ios * RF)
        ft = gbw
        fh = ft / gr
        error_g = -gr / (a0 + gr)
        tr_s = Decimal("0.35") / fh
        two_pi = 2 * decimal_pi()
        VP = Decimal(_base(_mag(vp, "V", "Vp"))) if vp is not None else None
        FS = Decimal(_base(_mag(f_senal, "Hz", "f"))) if f_senal is not None else None
        f_fp = sr / (two_pi * VP) if VP is not None and VP > 0 else None
        distorsion = (two_pi * FS * VP > sr) if (FS is not None and VP is not None) else None
        CL = Decimal(_base(_mag(cl, "F", "CL"))) if cl is not None else None
        polo_cl = _UNO / (two_pi * ro * CL) if (CL is not None and ro > 0) else None
        FI = Decimal(_base(_mag(f_impedancia, "Hz", "f"))) if f_impedancia is not None else None
        ri_f = ro_f = None
        if FI is not None:
            # T(jf) = A(jf)·β con A de un polo: el factor es |1 + T(jf)|, un
            # complejo (con T a −90°, |1 + T| = √(1 + |T|²), no 1 + |T|).
            from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
            fa = gbw / a0
            a_jf = DecimalComplex(a0, _CERO) / DecimalComplex(_UNO, FI / fa)
            uno_mas_t = DecimalComplex(_UNO, _CERO) + a_jf * DecimalComplex(_UNO / gr, _CERO)
            ri_f = ri * uno_mas_t.modulus() if montaje == "no_inversor" else None
            ro_f = ro / uno_mas_t.modulus()
    filas = (
        ("Datos", origen, "", ""),
        ("Ganancia ideal", g0, "", "−Rf/R1" if montaje == "inversor" else "1 + Rf/R1"),
        ("Ganancia de ruido", gr, "", "1 + Rf/R1: fija el ancho de banda también en el inversor"),
        *((f"Error · {n}", v, "V", "contribución a la salida") for n, v in contribuciones),
        ("Error de continua (peor caso)", peor, "V", "Σ|contribuciones|"),
        ("Error de continua (RSS)", rss, "V", "√Σ contribuciones²"),
        ("R+ de compensación", r_comp, "Ω", "R1∥Rf"),
        ("Error de IB con R+ = R1∥Rf", error_comp, "V", "queda Ios·Rf"),
        ("fH", fh, "Hz", "GBW/(1 + Rf/R1)"),
        ("Error de ganancia", error_g, "", "−G_ruido/(A0 + G_ruido)"),
        ("tr", tr_s, "s", "0,35/fH"),
    )
    if f_fp is not None:
        filas += (("f a plena potencia", f_fp, "Hz", "SR/(2π·Vp)"),)
    if polo_cl is not None:
        filas += (("Polo de la carga capacitiva", polo_cl, "Hz", "1/(2π·Ro·CL)"),)
    # Segundo camino: MNA de alterna de producción con el macromodelo de un polo.
    with con_precision():
        g_mna, fh_mna, ro_mna = _mna_real(montaje, R1, RF, a0, gbw, ro, gr, FI)
        g_ro = _ganancia_con_ro(montaje, R1, RF, a0, ro)
    verificacion = [
        ("la ganancia en continua del MNA es la de A0 y Ro (dos ecuaciones nodales)",
         abs(g_mna / g_ro - 1) <= Decimal("1e-20"),
         f"MNA de continua: {g_mna}; fórmula: {g_ro}; sin Ro: {g0 * (1 + error_g)}"),
        ("el corte de −3 dB del MNA coincide con GBW/(1 + Rf/R1)",
         abs(fh_mna / fh - 1) <= Decimal("0.01") + gr / a0 * 2,
         f"MNA: {fh_mna} Hz; fórmula: {fh} Hz (un polo; la fórmula desprecia ro y G/A0)"),
    ]
    if ro_f is not None and FI is not None and ro_mna is not None:
        verificacion.append((
            "Ro(f) = Ro/|1 + T| coincide con la impedancia de salida del MNA",
            abs(ro_mna / ro_f - 1) <= Decimal("0.02"),
            f"MNA: {ro_mna} Ω; fórmula: {ro_f} Ω en {FI} Hz"))
    if distorsion is not None:
        verificacion.append((
            "no hay distorsión por slew (2π·f·Vp ≤ SR)", not distorsion,
            f"2π·f·Vp = {two_pi * FS * VP} V/s frente a SR = {sr} V/s"))
    pasos = (
        ("CLASSIFY", "op-amp real", montaje, origen, "se eligen los parámetros y se declaran"),
        ("SOLVE", "errores de continua", "contribuciones", f"peor = {peor} V, RSS = {rss} V",
         "cada fuente de error por su ganancia hasta la salida"),
        ("SOLVE", "alterna", "un polo", f"fH = {fh} Hz", "la ganancia de ruido fija el ancho de banda"),
        ("VERIFY", "MNA de alterna", "macromodelo de un polo", f"g = {g_mna}, fH = {fh_mna} Hz",
         "segundo camino con el motor de producción"),
    )
    return AnalisisOpAmpReal(
        datos=datos, origen=origen, ganancia=g0, ganancia_ruido=gr,
        contribuciones=contribuciones, error_peor=peor, error_rss=rss,
        r_compensacion=r_comp, error_compensado=error_comp, fh=fh,
        error_ganancia=error_g, tr=tr_s, f_plena_potencia=f_fp,
        distorsion_sr=distorsion, ri_f=ri_f, ro_f=ro_f, polo_carga=polo_cl,
        mna_g0=g_mna, mna_fh=fh_mna, mna_ro=ro_mna if FI is not None else None,
        filas=filas, verificacion=tuple(verificacion), pasos=pasos,
        convencion=("Ios = IB+ − IB−; error de salida con signo; un polo dominante; "
                    "CMRR y PSRR como error en la entrada; " + origen))


def _ganancia_con_ro(montaje: str, r1: Decimal, rf: Decimal, a0: Decimal,
                     ro: Decimal) -> Decimal:
    """Ganancia en continua con A0 finita y Ro, por Cramer de dos nudos.

    Incógnitas `vn` y `vo` con `Vin = 1`; la fuente interna `Vint` es
    `−A0·vn` (inversor) o `A0·(1 − vn)` (no inversor) y empuja por `Ro`:
    `(Vint − vo)/Ro = (vo − vn)/Rf` (sin carga).
    """
    g1, gf = 1 / r1, 1 / rf
    if montaje == "inversor":
        # KCL n: (1 − vn)g1 + (vo − vn)gf = 0  ⇒ −(g1+gf)vn + gf·vo = −g1
        a11, a12, b1 = -(g1 + gf), gf, -g1
        if ro == 0:
            a21, a22, b2 = a0, _UNO, _CERO              # vo = −A0·vn
        else:
            # (−A0vn − vo)/Ro − (vo − vn)gf = 0
            a21, a22, b2 = -a0 / ro + gf, -1 / ro - gf, _CERO
    else:
        a11, a12, b1 = -(g1 + gf), gf, _CERO
        if ro == 0:
            a21, a22, b2 = a0, _UNO, a0                 # vo = A0(1 − vn)
        else:
            a21, a22, b2 = -a0 / ro + gf, -1 / ro - gf, -a0 / ro
    det = a11 * a22 - a12 * a21
    return (a11 * b2 - a21 * b1) / det


def _mna_real(montaje, r1, rf, a0, gbw, ro, gr, f_imp=None):
    """Ganancia en continua, corte de −3 dB y ``|Zout(f_imp)|`` por el MNA de alterna.

    El op-amp es el macromodelo de un polo (`E` de ganancia A0, polo RC en
    `fa = GBW/A0`, búfer `E` y `Ro` en serie con la salida).
    """
    from academic_core.domain.engineering.ac import magnitude, solve_ac
    from academic_core.domain.engineering.circuits import _mnaut as m
    fa = gbw / a0

    def circuito(zout: bool, continua: bool = False):
        c = Circuit("opamp-real")
        m.add(c, "V", "vin", 0 if zout else 1, {"+": "i", "-": "0"})
        if montaje == "inversor":
            m.add(c, "R", "r1", r1, {"1": "i", "2": "n"})
            mas = "0"
        else:
            m.add(c, "R", "r1", r1, {"1": "n", "2": "0"})
            mas = "i"
        m.add(c, "R", "rf", rf, {"1": "n", "2": "o"})
        m.add(c, "E", "a", a0, {"+": "x", "-": "0"}, cp=mas, cn="n")
        m.add(c, "R", "rp", Decimal(1000), {"1": "x", "2": "y"})
        if not continua:                                 # en continua, C abierto
            m.add(c, "C", "cp", _UNO / (2 * decimal_pi() * fa * 1000), {"1": "y", "2": "0"})
        if ro > 0:
            m.add(c, "E", "b", _UNO, {"+": "z", "-": "0"}, cp="y", cn="0")
            m.add(c, "R", "ro", ro, {"1": "z", "2": "o"})
        else:
            m.add(c, "E", "b", _UNO, {"+": "o", "-": "0"}, cp="y", cn="0")
        if zout:
            m.add(c, "I", "it", 1, {"+": "o", "-": "0"})       # 1 A entra en o
        return c
    c = circuito(False)
    # Ganancia en continua por el MNA de continua (C abierto), no por una
    # alterna «baja»: a fa/1000 el polo ya quita 5·10⁻⁷ de A.
    g = Decimal(m.dc(circuito(False, continua=True))[0]["o"])
    f_bajo = fa / Decimal(1000)
    fh = m.menos3db(c, "o", f_bajo, f_bajo, gbw * 10, bajo=False)
    zo = None
    if f_imp is not None and ro > 0:
        zo = magnitude(solve_ac(circuito(True), m.q(f_imp, "Hz")).voltage_of("o"))
    return g, fh, zo
