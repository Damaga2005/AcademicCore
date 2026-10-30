# SPDX-License-Identifier: MIT
"""CI-9 (olas 13 y 16–20): las topologías de los filtros activos (§10.11).

Cada topología tiene tres piezas, separadas a propósito:

- el **diseño** (`disena_*`): de `f0`, `Q` y la capacidad de referencia salen
  los valores de los componentes, con las fórmulas cerradas del temario;
- la **función de red desde los componentes** (`tf_de_componentes`): el
  análisis del circuito escrito con los valores, sin suponer que salen del
  diseño (es lo que usan el redondeo a series E y las sensibilidades);
- el **netlist** (`componentes_netlist`): solo conexiones y valores, que el
  MNA de alterna resuelve sin conocer ninguna de las dos fórmulas anteriores.

Topologías:

| nombre | respuesta | op-amps | ganancia en su referencia |
|---|---|---:|---|
| `rc`, `cr` | 1.er orden paso bajo / alto, con seguidor | 1 | +1 |
| `sallen-key`, `sallen-key-pa` | 2.º orden paso bajo / alto | 1 | +1 |
| `mfb`, `mfb-pa`, `mfb-pbanda` | paso bajo / alto / banda | 1 | −1 / −1 / −min(1, Q²) |
| `tow-thomas-pb`, `tow-thomas-pbanda` | biquad de estado de Tow-Thomas | 3 | +1 / −1 |
| `khn` | biquad de estado KHN con sumador: cualquier numerador de grado ≤ 2 con los signos que admite (paso bajo, alto, banda, notch, paso todo) | 4 | la del numerador, escalado |
| `todo-1` | paso todo de primer orden | 1 | +1 en continua |
| `ota-1` | gm-C de primer orden (paso bajo, alto o todo) con seguidor | 1 + 2 OTA | la del numerador |
| `ota-biquad` | gm-C de dos integradores: cualquier numerador de grado ≤ 2 (con `n2 ≥ 0` tras el signo) | 1 + 5 OTA | la del numerador |
| `gic-pb` | FDNR de Bruton (GIC de Antoniou con dos C) + seguidor | 3 | +1 |
| `gic-pa`, `gic-pbanda`, `gic-notch` | RLC con la bobina a tierra simulada por un GIC de Antoniou + seguidor | 3 | +1 |
| `sc-1`, `sc-biquad` | condensadores conmutados: integrador con pérdidas / dos integradores con ramas conmutadas de signo libre (equivalente continuo `G = ±fclk·Cs`) | 1 / 2 | −(numerador) |

El op-amp de los netlists es el ideal (`O`) o, si se pide, un macromodelo
con fuentes `E` (ganancia `A0`, producto ganancia-ancho de banda `GBW` y un
segundo polo opcional `f2`), para ver el efecto del op-amp real en el
circuito (olas 20 y 24). El OTA es una fuente de corriente controlada por
tensión `G` ideal (resistencia de salida infinita, sin límite de
excursión); el seguidor de salida evita que la etapa siguiente cargue su
nudo de alta impedancia.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.control.tf import TransferFunctionTF, make_tf
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt

__all__ = [
    "Etapa",
    "OpAmpReal",
    "OtaReal",
    "RAMAS_SC",
    "TECNOLOGIAS",
    "TOPOLOGIAS",
    "componentes_netlist",
    "conductancias_sc",
    "disena_etapa",
    "omega0_q",
    "tf_de_componentes",
]

TOPOLOGIAS = ("rc", "cr", "sallen-key", "sallen-key-pa", "mfb", "mfb-pa",
              "mfb-pbanda", "tow-thomas-pb", "tow-thomas-pbanda", "khn",
              "todo-1", "ota-1", "ota-biquad", "gic-pb", "gic-pa",
              "gic-pbanda", "gic-notch", "sc-1", "sc-biquad")

#: Tecnologías de realización por secciones (olas 21 y 22). Los
#: condensadores conmutados se diseñan aquí por su equivalente continuo
#: (`R = 1/(fclk·C)`) y se simulan por cargas en `filtros_sc.py`; el LC en
#: escalera no va por secciones (`filtros_lc.py`).
TECNOLOGIAS = ("rc", "ota", "gic", "sc")

_UNO = Decimal(1)
_CERO = Decimal(0)

#: Factor de la resistencia de polarización del FDNR respecto de
#: `1/(ω0·C)`. Con 1000 el polo que añade queda en `f0/1000`, por debajo de
#: cualquier banda de paso razonable; se declara en las filas.
_RG_BIAS_FACTOR = Decimal(1000)


def _w(f: Decimal) -> Decimal:
    return Decimal(2) * decimal_pi() * f


@dataclass(frozen=True)
class Etapa:
    """Una etapa realizada: topología, componentes y su función de red.

    `forma` es el tipo de numerador de la sección: `pb` (constante), `pa`
    (`s^m`), `pbanda` (`s`), `notch` (`s² + ωz²`) o `todo` (`D(−s)`). `fz` es
    la frecuencia del cero de un notch (Hz).
    """

    topologia: str
    f0: Decimal
    q: Decimal | None
    componentes: tuple
    tf: TransferFunctionTF
    filas: tuple
    forma: str = "pb"
    fz: Decimal | None = None
    #: Lo que no es un valor de componente: en el OTA, el signo con el que
    #: se conecta cada entrada (`s4`, `s5`: ±1, entradas cruzadas o no).
    extra: dict | None = None

    @property
    def magnitudes(self) -> dict:
        return {nombre: valor for nombre, valor, _unidad in self.componentes}

    @property
    def invierte(self) -> bool:
        """Si la ganancia en su referencia es negativa.

        Referencia: `s = 0` si el numerador no se anula ahí; si no, `s → ∞`
        (o el centro, que en un paso banda tiene el mismo signo).
        """
        num = self.tf.num.coeffs
        den = self.tf.den.coeffs
        if num[-1] != 0:
            return (num[-1] / den[-1]) < 0
        return (num[0] / den[0]) < 0


@dataclass(frozen=True)
class OpAmpReal:
    """Macromodelo: `A(s) = A0/((1 + s/ωa)·(1 + s/ω2))`, `ωa = 2π·GBW/A0`.

    `f2` (Hz) es el segundo polo; sin él, el modelo es de un polo (ola 20).
    La ola 27 añade, opcionales y declarados:

    - `ro` (Ω): resistencia de salida en serie con la fuente de tensión
      interna; la realimentación se toma **después** de `ro`, como en un
      op-amp real.
    - `cmrr`: rechazo de modo común **lineal** (`A0/|Acm|`, no dB). El
      modelo suma `Acm·(V+ + V−)/2` a la salida diferencial, con
      `Acm = A0/cmrr`.
    """

    a0: Decimal
    gbw: Decimal
    f2: Decimal | None = None
    ro: Decimal | None = None
    cmrr: Decimal | None = None


@dataclass(frozen=True)
class OtaReal:
    """OTA no ideal (ola 27): `ro` (Ω) y `gbw` (Hz), ambos opcionales.

    El OTA ideal es una fuente `G` de transconductancia `gm` con salida de
    impedancia infinita. Con `ro`, se añade una conductancia `1/ro` en
    paralelo con la salida; con `gbw`, una capacidad parásita
    `Cp = gm/(2π·GBW)` en el mismo nudo. Juntas dan un transconductor de
    ganancia en continua `gm·ro` y polo `1/(2π·ro·Cp)`.
    """

    ro: Decimal | None = None
    gbw: Decimal | None = None


# ---------------------------------------------------------------------------
# Función de red desde los componentes
# ---------------------------------------------------------------------------

def tf_de_componentes(topologia: str, v: dict,
                      extra: dict | None = None) -> TransferFunctionTF:
    """`H(s)` de la topología escrita con los valores de sus componentes.

    `extra` lleva lo que no es un componente: en `khn`, el signo con el que
    entra cada salida al sumador ya está en las resistencias, así que no hace
    falta. Las expresiones salen del análisis nodal con op-amp ideal.
    """
    t = topologia
    if t == "rc":
        return make_tf((_UNO,), (v["R"] * v["C"], _UNO))
    if t == "cr":
        rc = v["R"] * v["C"]
        return make_tf((rc, _CERO), (rc, _UNO))
    if t == "sallen-key":
        r1, r2, c1, c2 = v["R1"], v["R2"], v["C1"], v["C2"]
        return make_tf((_UNO,), (r1 * r2 * c1 * c2, c2 * (r1 + r2), _UNO))
    if t == "mfb":
        r1, r2, r3, c1, c2 = v["R1"], v["R2"], v["R3"], v["C1"], v["C2"]
        return make_tf((-r2 / r1,),
                       (r2 * r3 * c1 * c2, c2 * (r2 + r3 + r2 * r3 / r1), _UNO))
    if t == "sallen-key-pa":
        r1, r2, c1, c2 = v["R1"], v["R2"], v["C1"], v["C2"]
        a2 = r1 * r2 * c1 * c2
        return make_tf((a2, _CERO, _CERO), (a2, r1 * (c1 + c2), _UNO))
    if t == "mfb-pa":
        r1, r2, c1, c2, c3 = v["R1"], v["R2"], v["C1"], v["C2"], v["C3"]
        return make_tf((-r1 * r2 * c1 * c2, _CERO, _CERO),
                       (r1 * r2 * c2 * c3, r1 * (c1 + c2 + c3), _UNO))
    if t == "mfb-pbanda":
        r1, r2, r3, c1, c2 = v["R1"], v["R2"], v["R3"], v["C1"], v["C2"]
        return make_tf((-c1 * r3 / r1, _CERO),
                       (c1 * c2 * r3, c1 + c2, _UNO / r1 + _UNO / r2))
    if t in ("tow-thomas-pb", "tow-thomas-pbanda"):
        r1, r2, r3, r4 = v["R1"], v["R2"], v["R3"], v["R4"]
        r5, r6, c1, c2 = v["R5"], v["R6"], v["C1"], v["C2"]
        m = r6 / r5
        den = (_UNO, _UNO / (r2 * c1), m / (r3 * r4 * c1 * c2))
        if t == "tow-thomas-pbanda":
            return make_tf((-_UNO / (r1 * c1), _CERO), den)
        return make_tf((_UNO / (r1 * r3 * c1 * c2),), den)
    if t == "khn":
        ri1, ri2, c1, c2 = v["Ri1"], v["Ri2"], v["C1"], v["C2"]
        rk1, rk2, ra, rb = v["Rk1"], v["Rk2"], v["Ra"], v["Rb"]
        rs = v["Rs"]
        t1, t2 = ri1 * c1, ri2 * c2
        k = rk2 / rk1
        a = rb / (ra + rb)
        b = ra / (ra + rb)
        g_h = rs / v["RH"] if "RH" in v else _CERO
        g_b = rs / v["RB"] if "RB" in v else _CERO
        g_l = rs / v["RL"] if "RL" in v else _CERO
        f = -(_UNO + k) * a
        num = (f * g_h * t1 * t2, -f * g_b * t2, f * g_l)
        while len(num) > 1 and num[0] == 0:
            num = num[1:]
        return make_tf(num, (t1 * t2, (_UNO + k) * b * t2, k))
    if t == "todo-1":
        r1, r2, r3, c = v["R1"], v["R2"], v["R3"], v["C"]
        r = r2 / r1
        return make_tf((-r * r3 * c, _UNO), (r3 * c, _UNO))
    signos = extra or {}
    if t == "ota-1":
        cb, cg = v.get("Cb", _CERO), v.get("Cg", _CERO)
        gi = v.get("Gi", _CERO) * Decimal(signos.get("s4", 1))
        num = (cb, gi) if cb != 0 else (gi,)
        return make_tf(num, (cb + cg, v["Gd"]))
    if t == "ota-biquad":
        c1 = v["C1"]
        cb = v.get("Cb", _CERO)
        c2 = v.get("C2", _CERO) + cb
        g1, g2, g3 = v["G1"], v["G2"], v["G3"]
        g4 = v.get("G4", _CERO) * Decimal(signos.get("s4", 1))
        g5 = v.get("G5", _CERO) * Decimal(signos.get("s5", 1))
        num = (c1 * cb, g5 * c1, g4 * g2)
        while len(num) > 1 and num[0] == 0:
            num = num[1:]
        return make_tf(num, (c1 * c2, g3 * c1, g1 * g2))
    if t in ("sc-1", "sc-biquad"):
        return _tf_sc(t, v, signos)
    if t == "gic-pb":
        # FDNR: Z = 1/(s²·D), D = Cg1·Cg3·Rg2·Rg4/Rg5; Vin–Ca–Rb–X–FDNR.
        d = v["Cg1"] * v["Cg3"] * v["Rg2"] * v["Rg4"] / v["Rg5"]
        return make_tf((_UNO,), (d * v["Rb"], d / v["Ca"], _UNO))
    if t in ("gic-pa", "gic-pbanda", "gic-notch"):
        # Bobina a tierra: L = Cg2·Rg1·Rg3·Rg5/Rg4.
        ind = v["Cg2"] * v["Rg1"] * v["Rg3"] * v["Rg5"] / v["Rg4"]
        r, c = v["R"], v["C"]
        if t == "gic-pbanda":     # Vin–R–X; X: C ∥ L a tierra
            return make_tf((ind, _CERO), (r * ind * c, ind, r))
        if t == "gic-pa":         # Vin–C–X; X: R ∥ L a tierra
            return make_tf((r * ind * c, _CERO, _CERO), (r * ind * c, ind, r))
        # gic-notch: Vin–R–X; X–C–Y; Y: L a tierra
        return make_tf((ind * c, _CERO, _UNO), (ind * c, r * c, _UNO))
    raise EntradaInvalida(f"topología desconocida: {t!r}")


#: Ramas conmutadas de las secciones SC: `(nombre, nudo fuente, integrador)`.
#: `in` es la entrada, `v1`/`v2` las salidas de los integradores.
RAMAS_SC = {
    "sc-1": (("Cs1", "in", 1), ("Csd", "v1", 1)),
    "sc-biquad": (("Cs1", "in", 1), ("Csd", "v1", 1), ("Csf", "v2", 1),
                  ("Csc", "v1", 2), ("Cs2", "in", 2)),
}


def conductancias_sc(topologia: str, v: dict, signos: dict) -> dict:
    """`G = ±fclk·Cs` de cada rama conmutada (el signo, de la fase)."""
    fclk = Decimal(signos["fclk"])
    return {nombre: Decimal(signos.get(nombre, 1)) * v[nombre] * fclk
            for nombre, _fuente, _n in RAMAS_SC[topologia] if nombre in v}


def _tf_sc(t: str, v: dict, signos: dict) -> TransferFunctionTF:
    """Equivalente continuo de una sección SC (`R = 1/(fclk·Cs)`).

    Primer orden: `H = −(s·Cb + G1)/(s·C1 + Gd)`. Biquad (dos integradores
    con tierra virtual, salida `v2`): del análisis nodal con
    `s·C1·v1 + Gd·v1 + Gf·v2 + G1·Vin = 0` y
    `s·C2·v2 + Gc·v1 + G2·Vin + s·Cb·Vin = 0`:
    `H = −(s²·C1·Cb + s·(C1·G2 + Gd·Cb) + Gd·G2 − Gc·G1)/
    (s²·C1·C2 + s·Gd·C2 − Gc·Gf)`.
    """
    g = conductancias_sc(t, v, signos)
    g1, gd = g.get("Cs1", _CERO), g["Csd"]
    cb = v.get("Cb", _CERO)
    if t == "sc-1":
        num = (-cb, -g1) if cb != 0 else (-g1,)
        return make_tf(num, (v["C1"], gd))
    c1, c2 = v["C1"], v["C2"]
    gf, gc, g2 = g["Csf"], g["Csc"], g.get("Cs2", _CERO)
    num = (-c1 * cb, -(c1 * g2 + gd * cb), -(gd * g2 - gc * g1))
    while len(num) > 1 and num[0] == 0:
        num = num[1:]
    return make_tf(num, (c1 * c2, gd * c2, -gc * gf))


def omega0_q(tf: TransferFunctionTF) -> tuple:
    """`(ω0, Q)` del denominador; en primer orden, `(ωc, None)`."""
    den = tf.den.coeffs
    if len(den) == 2:
        return den[1] / den[0], None
    if len(den) != 3:
        raise EntradaInvalida("ω0 y Q solo se leen de una sección de orden ≤ 2")
    a2, a1, a0 = den
    return decimal_sqrt(a0 / a2), decimal_sqrt(a0 * a2) / a1


# ---------------------------------------------------------------------------
# Diseño
# ---------------------------------------------------------------------------

def _etapa(topologia, f0, q, valores: dict, unidades: dict, filas,
           forma, fz=None, extra: dict | None = None) -> Etapa:
    componentes = tuple((nombre, valor, unidades[nombre[0]])
                        for nombre, valor in valores.items())
    return Etapa(topologia, f0, q, componentes,
                 tf_de_componentes(topologia, valores, extra), tuple(filas),
                 forma=forma, fz=fz, extra=extra)


_UNID = {"R": "Ω", "C": "F", "G": "S", "L": "H"}


def _rc(f0, c, forma):
    r = _UNO / (_w(f0) * c)
    nombre = "RC" if forma == "pb" else "CR"
    filas = ((f"{nombre} · R", r, "Ω", "1/(2π·f0·C)"),
             (f"{nombre} · C", c, "F", "elegido"),
             (f"{nombre} · seguidor", "op-amp", "",
              "evita la carga de la etapa siguiente"))
    return _etapa("rc" if forma == "pb" else "cr", f0, None,
                  {"R": r, "C": c}, _UNID, filas, forma)


def _sallen_key(f0, q, c2):
    """Sallen-Key paso bajo de ganancia unidad con R1 = R2 (ola 13)."""
    c1 = Decimal(4) * q * q * c2
    r = _UNO / (_w(f0) * Decimal(2) * q * c2)
    filas = (("Sallen-Key · R1 = R2", r, "Ω", "1/(2π·f0·2Q·C2)"),
             ("Sallen-Key · C1", c1, "F", "4Q²·C2"),
             ("Sallen-Key · C2", c2, "F", "elegido"))
    return _etapa("sallen-key", f0, q, {"R1": r, "R2": r, "C1": c1, "C2": c2},
                  _UNID, filas, "pb")


def _mfb(f0, q, c2):
    """MFB paso bajo con R1 = R2 = R3 y ganancia −1 (ola 13)."""
    r = _UNO / (_w(f0) * c2 * Decimal(3) * q)
    c1 = Decimal(9) * q * q * c2
    filas = (("MFB · R1 = R2 = R3", r, "Ω", "1/(2π·f0·C2·3Q)"),
             ("MFB · C1", c1, "F", "(3Q)²·C2"),
             ("MFB · C2", c2, "F", "elegido"),
             ("MFB · ganancia", Decimal(-1), "", "−R2/R1"))
    return _etapa("mfb", f0, q, {"R1": r, "R2": r, "R3": r, "C1": c1, "C2": c2},
                  _UNID, filas, "pb")


def _sallen_key_pa(f0, q, c):
    """Sallen-Key paso alto con C1 = C2 (ola 16): `R2/R1 = 4Q²`."""
    w0 = _w(f0)
    r1 = _UNO / (Decimal(2) * q * w0 * c)
    r2 = Decimal(2) * q / (w0 * c)
    filas = (("Sallen-Key PA · R1", r1, "Ω", "1/(2Q·2π·f0·C)"),
             ("Sallen-Key PA · R2", r2, "Ω", "2Q/(2π·f0·C)"),
             ("Sallen-Key PA · C1 = C2", c, "F", "elegido"))
    return _etapa("sallen-key-pa", f0, q, {"R1": r1, "R2": r2, "C1": c, "C2": c},
                  _UNID, filas, "pa")


def _mfb_pa(f0, q, c):
    """MFB paso alto con C1 = C2 = C3 y ganancia −1 (ola 16): `R2/R1 = 9Q²`."""
    w0 = _w(f0)
    r1 = _UNO / (Decimal(3) * q * w0 * c)
    r2 = Decimal(3) * q / (w0 * c)
    filas = (("MFB PA · R1", r1, "Ω", "1/(3Q·2π·f0·C)"),
             ("MFB PA · R2", r2, "Ω", "3Q/(2π·f0·C)"),
             ("MFB PA · C1 = C2 = C3", c, "F", "elegido"),
             ("MFB PA · ganancia", Decimal(-1), "", "−C1/C3"))
    return _etapa("mfb-pa", f0, q,
                  {"R1": r1, "R2": r2, "C1": c, "C2": c, "C3": c},
                  _UNID, filas, "pa")


def _mfb_pbanda(f0, q, c):
    """MFB paso banda (Delyiannis-Friend) con C1 = C2 (ola 16)."""
    w0 = _w(f0)
    h0 = min(_UNO, q * q)
    r3 = Decimal(2) * q / (w0 * c)
    r1 = q / (h0 * w0 * c)
    r2 = q / ((Decimal(2) * q * q - h0) * w0 * c)
    filas = (("MFB PB · R1", r1, "Ω", "Q/(H0·2π·f0·C)"),
             ("MFB PB · R2", r2, "Ω", "Q/((2Q²−H0)·2π·f0·C)"),
             ("MFB PB · R3", r3, "Ω", "2Q/(2π·f0·C)"),
             ("MFB PB · C1 = C2", c, "F", "elegido"),
             ("MFB PB · ganancia en el centro", -h0, "", "−R3/(2·R1) = −min(1, Q²)"))
    return _etapa("mfb-pbanda", f0, q,
                  {"R1": r1, "R2": r2, "R3": r3, "C1": c, "C2": c},
                  _UNID, filas, "pbanda")


def _tow_thomas(f0, q, c, salida):
    """Tow-Thomas (ola 17): integrador con pérdidas, integrador e inversor.

    `C1 = C2 = C`, `R3 = R4 = R5 = R6 = R = 1/(ω0·C)`, `R2 = Q·R`. Salida
    paso bajo (`V2`, ganancia `R/R1` en continua, `R1 = R`) o paso banda
    (`V1`, ganancia `−R2/R1` en el centro, `R1 = R2`). `ω0` y `Q` se ajustan
    por separado: `ω0` con `R` y `Q` con `R2`.
    """
    r = _UNO / (_w(f0) * c)
    r2 = q * r
    r1 = r if salida == "pb" else r2
    nombre = "tow-thomas-pb" if salida == "pb" else "tow-thomas-pbanda"
    valores = {"R1": r1, "R2": r2, "R3": r, "R4": r, "R5": r, "R6": r,
               "C1": c, "C2": c}
    filas = (("Tow-Thomas · R = R3 = R4 = R5 = R6", r, "Ω", "1/(2π·f0·C)"),
             ("Tow-Thomas · R2", r2, "Ω", "Q·R"),
             ("Tow-Thomas · R1", r1, "Ω",
              "R (ganancia 1 en continua)" if salida == "pb"
              else "R2 (ganancia −1 en el centro)"),
             ("Tow-Thomas · C1 = C2", c, "F", "elegido"))
    return _etapa(nombre, f0, q, valores, _UNID, filas,
                  "pb" if salida == "pb" else "pbanda")


def _khn(f0, q, c, numerador: tuple, forma: str, fz=None):
    """Biquad de estado KHN con sumador (ola 17).

    Tres op-amps dan `V_PA`, `V_PB` y `V_PBj` (paso alto, banda y bajo) con
    dos integradores de constante `τ = Ri·C`; un cuarto op-amp suma
    `−Rs·(V_PA/RH + V_PB/RB + V_PBj/RL)`. Con `k = Rk2/Rk1`,
    `a = Rb/(Ra+Rb)` y `b = Ra/(Ra+Rb)`:

    `H = −(1+k)·a·(gH·τ²·s² − gB·τ·s + gL)/(τ²·s² + (1+k)·b·τ·s + k)`,
    `gX = Rs/RX`, `ω0 = √k/τ`, `Q = √k/((1+k)·b)`.

    Para `Q ≥ 1` se toma `k = 1` y `b = 1/(2Q)`; para `Q < 1`, `b = ½` y
    `√k = (1 − √(1−Q²))/Q`. El numerador pedido `n2·s² + n1·s + n0` (sobre el
    denominador mónico) fija `gH ∝ n2`, `gB ∝ −n1·τ`, `gL ∝ n0·τ²`, escalados
    para que el mayor sea 1; si los signos piden ganancias de signo contrario
    hace falta un inversor más y se declara.
    """
    n2, n1, n0 = numerador
    w0 = _w(f0)
    if q >= 1:
        k = _UNO
        b = _UNO / (Decimal(2) * q)
    else:
        b = Decimal("0.5")
        x = (_UNO - decimal_sqrt(_UNO - q * q)) / q
        k = x * x
    a = _UNO - b
    tau = decimal_sqrt(k) / w0
    ri = tau / c
    gh, gb, gl = n2, -n1 * tau, n0 * tau * tau
    if all(g <= 0 for g in (gh, gb, gl)):
        gh, gb, gl = -gh, -gb, -gl
    if any(g < 0 for g in (gh, gb, gl)):
        raise EntradaInvalida(
            "el numerador pide sumar salidas del KHN con signos opuestos; "
            "hace falta un inversor más, que no se ofrece")
    mayor = max(gh, gb, gl)
    if mayor <= 0:
        raise EntradaInvalida("numerador nulo en el KHN")
    valores = {"Ri1": ri, "Ri2": ri, "C1": c, "C2": c, "Rk1": ri, "Rk2": k * ri,
               "Ra": Decimal(2) * ri * b, "Rb": Decimal(2) * ri * a, "Rs": ri}
    filas = [("KHN · Ri1 = Ri2", ri, "Ω", "τ/C, τ = √k/(2π·f0)"),
             ("KHN · C1 = C2", c, "F", "elegido"),
             ("KHN · Rk2/Rk1", k, "", "k: ω0 = √k/τ"),
             ("KHN · Ra (entrada)", valores["Ra"], "Ω", "2·Ri·b, b = 1/(2Q) o ½"),
             ("KHN · Rb (desde PB)", valores["Rb"], "Ω", "2·Ri·(1−b)")]
    for nombre, g, salida in (("RH", gh, "paso alto"), ("RB", gb, "paso banda"),
                              ("RL", gl, "paso bajo")):
        if g > 0:
            valores[nombre] = ri * mayor / g
            filas.append((f"KHN · {nombre} (sumador, {salida})", valores[nombre],
                          "Ω", "Rs/g"))
    filas.append(("KHN · Rs (sumador)", valores["Rs"], "Ω", "realimentación"))
    return _etapa("khn", f0, q, valores, _UNID, filas, forma, fz)


def _todo_1(f0, c):
    """Paso todo de primer orden: `H = (1 − s·R3·C)/(1 + s·R3·C)`, R1 = R2."""
    r3 = _UNO / (_w(f0) * c)
    filas = (("Paso todo 1.er orden · R3", r3, "Ω", "1/(2π·f0·C)"),
             ("Paso todo 1.er orden · C", c, "F", "elegido"),
             ("Paso todo 1.er orden · R1 = R2", r3, "Ω", "iguales (ganancia ±1)"))
    return _etapa("todo-1", f0, None, {"R1": r3, "R2": r3, "R3": r3, "C": c},
                  _UNID, filas, "todo")


def _signo_y_escala(numerador: tuple) -> tuple:
    """`(numerador', signo)`: el primer coeficiente no nulo pasa a positivo y,
    si el principal es mayor que 1, se divide por él (la ganancia de ajuste
    del filtro compensa el factor)."""
    signo = 1
    for coef in numerador:
        if coef != 0:
            signo = 1 if coef > 0 else -1
            break
    salida = tuple(coef * Decimal(signo) for coef in numerador)
    if salida[0] > 1:
        salida = tuple(coef / salida[0] for coef in salida)
    return salida, signo


def _ota_1(f0, c, numerador: tuple, forma: str):
    """gm-C de primer orden (ola 21): nudo X con `Cb` desde la entrada, `Cg` a
    tierra, un OTA de amortiguamiento `Gd` y un OTA de entrada `Gi`.

    `H = (s·Cb + σ·Gi)/(s·(Cb + Cg) + Gd)`; con `Cb + Cg = C`, `Gd = ωc·C`,
    `Cb = n1·C`, `Gi = |n0|·C`, `σ = signo(n0)`.
    """
    (n1, n0), _signo = _signo_y_escala(numerador)
    wc = _w(f0)
    valores = {}
    cb = n1 * c
    if cb > 0:
        valores["Cb"] = cb
    if c - cb > 0:
        valores["Cg"] = c - cb
    valores["Gd"] = wc * c
    extra = {"s4": 1}
    if n0 != 0:
        valores["Gi"] = abs(n0) * c
        extra["s4"] = 1 if n0 > 0 else -1
    filas = [("OTA 1.er orden · Gd", valores["Gd"], "S", "2π·f0·C (amortiguamiento)")]
    if "Cb" in valores:
        filas.append(("OTA 1.er orden · Cb", cb, "F", "n1·C, desde la entrada"))
    if "Cg" in valores:
        filas.append(("OTA 1.er orden · Cg", valores["Cg"], "F", "C − Cb, a tierra"))
    if "Gi" in valores:
        filas.append(("OTA 1.er orden · Gi", valores["Gi"], "S",
                      "|n0|·C" + (" (entradas cruzadas)" if extra["s4"] < 0 else "")))
    filas.append(("OTA 1.er orden · seguidor", "op-amp", "",
                  "el nudo del OTA es de alta impedancia"))
    return _etapa("ota-1", f0, None, valores, _UNID, filas, forma, extra=extra)


def _ota_biquad(f0, q, c, numerador: tuple, forma: str, fz=None):
    """gm-C de dos integradores con entradas directas (ola 21).

    Nudo 1: `C1` a tierra; OTA `G1` inyecta `−g1·V2` y `G4` inyecta
    `σ4·g4·Vin`. Nudo 2 (salida, con seguidor): `C2` a tierra y `Cb` desde
    la entrada; `G2` inyecta `g2·V1`, `G3` amortigua (`−g3·V2`) y `G5`
    inyecta `σ5·g5·Vin`. Del análisis nodal:

    `H = (s²·Cb/C2' + s·σ5·g5/C2' + σ4·g4·g2/(C1·C2'))/(s² + s·g3/C2' +
    g1·g2/(C1·C2'))`, `C2' = C2 + Cb`.

    Con `C1 = C2' = C`, `g1 = g2 = ω0·C` y `g3 = ω0·C/Q` el numerador pedido
    da `Cb = n2·C`, `g5 = |n1|·C` y `g4 = |n0|·C/ω0` (los signos, cruzando
    las entradas del OTA).
    """
    (n2, n1, n0), _signo = _signo_y_escala(numerador)
    w0 = _w(f0)
    g = w0 * c
    valores = {"C1": c}
    cb = n2 * c
    if c - cb > 0:
        valores["C2"] = c - cb
    if cb > 0:
        valores["Cb"] = cb
    valores.update({"G1": g, "G2": g, "G3": g / q})
    extra = {"s4": 1, "s5": 1}
    if n0 != 0:
        valores["G4"] = abs(n0) * c / w0
        extra["s4"] = 1 if n0 > 0 else -1
    if n1 != 0:
        valores["G5"] = abs(n1) * c
        extra["s5"] = 1 if n1 > 0 else -1
    filas = [("OTA biquad · G1 = G2", g, "S", "2π·f0·C"),
             ("OTA biquad · G3", valores["G3"], "S", "2π·f0·C/Q (amortiguamiento)"),
             ("OTA biquad · C1 = C2 + Cb", c, "F", "elegido")]
    if "Cb" in valores:
        filas.append(("OTA biquad · Cb", cb, "F", "n2·C, desde la entrada"))
    if "G4" in valores:
        filas.append(("OTA biquad · G4", valores["G4"], "S",
                      "|n0|·C/ω0" + (" (entradas cruzadas)" if extra["s4"] < 0 else "")))
    if "G5" in valores:
        filas.append(("OTA biquad · G5", valores["G5"], "S",
                      "|n1|·C" + (" (entradas cruzadas)" if extra["s5"] < 0 else "")))
    filas.append(("OTA biquad · seguidor", "op-amp", "",
                  "el nudo del OTA es de alta impedancia"))
    return _etapa("ota-biquad", f0, q, valores, _UNID, filas, forma, fz, extra)


def _gic_bobina(w0, c) -> dict:
    """GIC de Antoniou como bobina a tierra: `Z = s·Cg2·Rg1·Rg3·Rg5/Rg4`.

    Con todas las R iguales a `Rg` y `Cg2 = C`, `L = C·Rg²`; para
    `L = 1/(ω0²·C)` sale `Rg = 1/(ω0·C)`.
    """
    rg = _UNO / (w0 * c)
    return {"Rg1": rg, "Cg2": c, "Rg3": rg, "Rg4": rg, "Rg5": rg}


def _gic(f0, q, c, forma: str, fz=None):
    """Secciones con GIC (ola 21).

    - `gic-pbanda`: `Vin–R–X`, en X `C` y la bobina a tierra:
      `H = (s/(RC))/(s² + s/(RC) + 1/(LC))`, `R = Q/(ω0·C)`.
    - `gic-pa`: `Vin–C–X`, en X `R` y la bobina: `H = s²/(…)`, `R = Q/(ω0·C)`.
    - `gic-notch` (`ωz = ω0`): `Vin–R–X–C–Y`, en Y la bobina:
      `H = (s²LC + 1)/(s²LC + sRC + 1)`, `R = 1/(ω0·Q·C)`.
    - `gic-pb` (Bruton): `Vin–Ca–Rb–X`, en X un FDNR `Z = 1/(s²·D)`,
      `D = Cg1·Cg3·Rg2·Rg4/Rg5`: `H = 1/(s²·D·Rb + s·D/Ca + 1)`; con
      `Ca = Cg1 = Cg3 = C`: `Rb = Q/(ω0·C)`, `Rg2 = Rg5 = 1/(ω0·C)` y
      `Rg4 = 1/(ω0·Q·C)`. En continua el nudo X queda flotante (un circuito
      real necesita una resistencia de polarización en paralelo con `Ca`).
    """
    w0 = _w(f0)
    if forma == "pb":
        rg = _UNO / (w0 * c)
        valores = {"Ca": c, "Rb": q / (w0 * c), "Cg1": c, "Rg2": rg,
                   "Cg3": c, "Rg4": _UNO / (w0 * q * c), "Rg5": rg}
        # Polarización (ola 27): sin ella el nudo X queda flotante en
        # continua. Va en paralelo con Ca y solo entra en el netlist «real»
        # (estabilidad y offset), no en la H(s) ideal de diseño.
        rg_bias = _RG_BIAS_FACTOR * rg
        filas = (("GIC FDNR · Ca", c, "F", "elegido"),
                 ("GIC FDNR · Rb", valores["Rb"], "Ω", "Q/(2π·f0·C)"),
                 ("GIC FDNR · Cg1 = Cg3", c, "F", "D = Cg1·Cg3·Rg2·Rg4/Rg5"),
                 ("GIC FDNR · Rg2 = Rg5", rg, "Ω", "1/(2π·f0·C)"),
                 ("GIC FDNR · Rg4", valores["Rg4"], "Ω", "1/(2π·f0·Q·C)"),
                 ("GIC FDNR · Rg de polarización", rg_bias, "Ω",
                  f"{_RG_BIAS_FACTOR}/(2π·f0·C), en paralelo con Ca; fuera de "
                  "la H(s) ideal"),
                 ("GIC FDNR · seguidor", "op-amp", "", "salida desde el nudo del FDNR"))
        return _etapa("gic-pb", f0, q, valores, _UNID, filas, forma,
                      extra={"Rg": rg_bias})
    bobina = _gic_bobina(w0, c)
    rg = bobina["Rg1"]
    if forma == "notch":
        r = _UNO / (w0 * q * c)
        nombre, regla = "gic-notch", "1/(2π·f0·Q·C)"
    else:
        r = q / (w0 * c)
        nombre = "gic-pa" if forma == "pa" else "gic-pbanda"
        regla = "Q/(2π·f0·C)"
    valores = {"R": r, "C": c, **bobina}
    filas = ((f"GIC · R", r, "Ω", regla),
             ("GIC · C", c, "F", "elegido"),
             ("GIC · Rg1 = Rg3 = Rg4 = Rg5", rg, "Ω", "1/(2π·f0·C): L = C·Rg²"),
             ("GIC · Cg2", c, "F", "L = Cg2·Rg1·Rg3·Rg5/Rg4"),
             ("GIC · L simulada", c * rg * rg, "H", "1/((2π·f0)²·C)"),
             ("GIC · seguidor", "op-amp", "", "salida desde el nudo de la bobina"))
    return _etapa(nombre, f0, q, valores, _UNID, filas, forma, fz)


def _sc(f0, q, c, numerador: tuple, forma: str, fclk: Decimal, fz=None):
    """Sección de condensadores conmutados (ola 22) por su equivalente continuo.

    Cada conductancia `G` es un condensador conmutado `Cs = |G|/fclk`; el
    signo lo da la fase de los interruptores (inversora sin retardo para
    `G > 0`, no inversora para `G < 0`), así que no hacen falta inversores.

    Primer orden (`C1 = C`): `Gd = ωc·C`, `Cb = n1·C`, `G1 = n0·C`.
    Biquad (`C1 = C2 = C`): `Gc = ω0·C`, `Gf = −ω0·C`, `Gd = ω0·C/Q`,
    `Cb = n2·C`, `G2 = n1·C − Gd·n2`, `G1 = (Gd·G2 − n0·C²)/Gc`, con el
    numerador `n` ya con su primer coeficiente positivo y `n2 ≤ 1`. La
    sección invierte: `H = −N/D`.
    """
    numerador, _signo = _signo_y_escala(numerador)
    w0 = _w(f0)
    extra = {"fclk": fclk}
    if q is None:
        n1, n0 = numerador
        conductancias = {"Csd": w0 * c, "Cs1": n0 * c}
        valores = {"C1": c}
        if n1 > 0:
            valores["Cb"] = n1 * c
        topologia = "sc-1"
    else:
        n2, n1, n0 = numerador
        gd = w0 * c / q
        gc = w0 * c
        g2 = n1 * c - gd * n2
        g1 = (gd * g2 - n0 * c * c) / gc
        conductancias = {"Cs1": g1, "Csd": gd, "Csf": -w0 * c, "Csc": gc,
                         "Cs2": g2}
        valores = {"C1": c, "C2": c}
        if n2 > 0:
            valores["Cb"] = n2 * c
        topologia = "sc-biquad"
    filas = [("SC · C1" + (" = C2" if q is not None else ""), c, "F",
              "integradores (elegido)")]
    if "Cb" in valores:
        filas.append(("SC · Cb", valores["Cb"], "F", "sin conmutar, desde la entrada"))
    for nombre, g in conductancias.items():
        if g == 0:
            continue
        valores[nombre] = abs(g) / fclk
        extra[nombre] = 1 if g > 0 else -1
        filas.append((f"SC · {nombre}", valores[nombre], "F",
                      f"|G|/fclk, G = {g:.6g} S "
                      + ("(fase inversora)" if g > 0 else "(fase no inversora)")))
    return _etapa(topologia, f0, q, valores, _UNID, filas, forma, fz, extra)


def _bilineal(coefs: tuple, k: Decimal) -> tuple:
    """`P(s)` (grado ≤ 2, descendente) con `s = k·(z−1)/(z+1)`, por `(z+1)^m`.

    Devuelve los coeficientes en `z` (descendentes) de `(z+1)^m·P(s(z))`, `m`
    el grado del denominador de la sección (1 o 2).
    """
    if len(coefs) == 2:
        a1, a0 = coefs
        return (a1 * k + a0, a0 - a1 * k)
    a2, a1, a0 = coefs
    kk = k * k
    return (a2 * kk + a1 * k + a0, Decimal(2) * (a0 - a2 * kk),
            a2 * kk - a1 * k + a0)


def _sc_z(f0, q, c, numerador: tuple, forma: str, fclk: Decimal, fz=None):
    """Sección SC diseñada **exactamente en z** (ola 22).

    La sección continua (ya predistorsionada) pasa a `z` por la bilineal
    `s = 2·fclk·(z−1)/(z+1)`. Con interruptores ideales, la red `sc-biquad`
    tiene (análisis de cargas por fases, φ1 y φ2, entrada mantenida):

    `D(z) = (1+a)·z² − (2 + a − b·c)·z + 1`,
    `N'(z) = z²·[(e + P2 − Q2)(1+a) − c·P1] + z·[c·(Q1 − b·Q2) − (e + P2 − Q2)
    − e·(1+a)] + e`, `H = −N'/D`,

    con todo normalizado por `C` (`a` amortiguamiento, `b` y `c` el lazo, `e`
    el condensador sin conmutar, `P` las ramas que entregan su carga en φ1 y
    `Q` las que la entregan en φ2). De `z² + d1·z + d0` salen `a = 1/d0 − 1`
    y `b·c = (1+a)·(1 + d1 + d0)` (`b = c`); el numerador se ajusta probando
    en qué fase entra cada rama de entrada (todas las cargas ≥ 0).

    Primer orden: `H = ((1+a)·Q1 − P1 − e)·z + e)/((1+a)·z − 1)`.
    """
    numerador, _signo = _signo_y_escala(numerador)
    kk = Decimal(2) * fclk
    w0 = _w(f0)
    extra = {"fclk": fclk, "modo": "bilineal"}
    if q is None:
        nz = _bilineal(numerador, kk)
        dz = _bilineal((_UNO, w0), kk)
        rho = -dz[1] / dz[0]
        a = _UNO / rho - _UNO
        b1, b0 = nz[0] / dz[0], nz[1] / dz[0]
        escala = max(abs(b1), abs(b0)) * (_UNO + a)
        for signo in (1, -1):
            lam = Decimal(signo) / escala
            e = lam * (_UNO + a) * b0
            if e < 0:
                continue
            x = lam * (_UNO + a) * b1 + e
            p1, q1 = (_CERO, x / (_UNO + a)) if x >= 0 else (-x, _CERO)
            break
        else:
            raise EntradaInvalida("sección SC de primer orden sin realización")
        valores = {"C1": c, "Csd": a * c}
        extra["Csd"] = 1
        if e > 0:
            valores["Cb"] = e * c
        if p1 > 0:
            valores["Cs1"], extra["Cs1"] = p1 * c, 1
        elif q1 > 0:
            valores["Cs1"], extra["Cs1"] = q1 * c, -1
        topologia = "sc-1"
    else:
        nz = _bilineal(numerador, kk)
        dz = _bilineal((_UNO, w0 / q, w0 * w0), kk)
        d1, d0 = dz[1] / dz[0], dz[2] / dz[0]
        a = _UNO / d0 - _UNO
        bc = (_UNO + a) * (_UNO + d1 + d0)
        b = c_ = decimal_sqrt(bc)
        objetivo = tuple(x / dz[0] * (_UNO + a) for x in nz)
        mayor = max(abs(x) for x in objetivo)
        objetivo = tuple(x / mayor for x in objetivo)
        solucion = None
        for signo in (1, -1):
            t2, t1, t0 = (x * Decimal(signo) for x in objetivo)
            e = t0
            if e < 0:
                continue
            for fase1 in ("P", "Q"):
                for fase2 in ("P", "Q"):
                    # Incógnitas g1, g2 ≥ 0: t2 = (e + δ2)(1+a) − c·P1,
                    # t1 = c·(Q1 − b·Q2) − (e + δ2) − e·(1+a), δ2 = P2 − Q2.
                    s2 = _UNO if fase2 == "P" else -_UNO
                    # Coeficientes de g1 y g2 en cada ecuación.
                    a11 = -c_ if fase1 == "P" else _CERO
                    a12 = s2 * (_UNO + a)
                    r1 = t2 - e * (_UNO + a)
                    a21 = c_ if fase1 == "Q" else _CERO
                    a22 = -s2 - (c_ * b if fase2 == "Q" else _CERO)
                    r2 = t1 + e + e * (_UNO + a)
                    det = a11 * a22 - a12 * a21
                    if det == 0:
                        continue
                    g1 = (r1 * a22 - a12 * r2) / det
                    g2 = (a11 * r2 - r1 * a21) / det
                    if g1 >= 0 and g2 >= 0:
                        solucion = (e, fase1, g1, fase2, g2)
                        break
                if solucion:
                    break
            if solucion:
                break
        if solucion is None:
            raise EntradaInvalida("el numerador de la sección no tiene realización "
                                  "SC con estas ramas")
        e, fase1, g1, fase2, g2 = solucion
        valores = {"C1": c, "C2": c, "Csd": a * c, "Csf": b * c, "Csc": c_ * c}
        extra.update({"Csd": 1, "Csf": -1, "Csc": 1})
        if e > 0:
            valores["Cb"] = e * c
        if g1 > 0:
            valores["Cs1"], extra["Cs1"] = g1 * c, (1 if fase1 == "P" else -1)
        if g2 > 0:
            valores["Cs2"], extra["Cs2"] = g2 * c, (1 if fase2 == "P" else -1)
        topologia = "sc-biquad"
    filas = [("SC · C1" + (" = C2" if q is not None else ""), c, "F",
              "integradores (elegido)"),
             ("SC · diseño", "exacto en z", "",
              "bilineal s = 2·fclk·(z−1)/(z+1) sobre la sección predistorsionada")]
    for nombre in ("Cb", "Csd", "Csf", "Csc", "Cs1", "Cs2"):
        if nombre in valores:
            fase = ("sin conmutar" if nombre == "Cb" else
                    "carga en φ1" if extra.get(nombre, 1) > 0 else "carga en φ2")
            filas.append((f"SC · {nombre}", valores[nombre], "F", fase))
    return _etapa(topologia, f0, q, valores, _UNID, filas, forma, fz, extra)


def disena_etapa(forma: str, f0: Decimal, q: Decimal | None, c: Decimal, *,
                 alta_q: str = "mfb", numerador: tuple | None = None,
                 fz: Decimal | None = None, tecnologia: str = "rc",
                 fclk: Decimal | None = None, sc_modo: str = "bilineal") -> Etapa:
    """Elige la topología de una sección y la diseña.

    Regla (la del §10.11 con el valor por defecto de la ola 13): `Q ≤ 10`
    Sallen-Key (o MFB en paso banda); `10 < Q ≤ 50` la que diga `alta_q`
    (`mfb` por defecto, `khn` o `tow-thomas`); `Q > 50` biquad de estado
    (Tow-Thomas si se pidió, si no KHN). El notch y el paso todo de segundo
    orden van siempre por KHN, que es el que da un numerador general.
    """
    if alta_q not in ("mfb", "khn", "tow-thomas"):
        raise EntradaInvalida(
            f"alta_q desconocido {alta_q!r}: mfb, khn o tow-thomas")
    if tecnologia not in TECNOLOGIAS:
        raise EntradaInvalida(
            f"tecnología desconocida {tecnologia!r}: {', '.join(TECNOLOGIAS)}")
    if q is not None and q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
    if tecnologia == "sc":
        if fclk is None or fclk <= 0:
            raise EntradaInvalida("los condensadores conmutados necesitan fclk > 0")
        w0 = _w(f0)
        if q is None:
            num = {"pb": (_CERO, w0), "pa": (_UNO, _CERO),
                   "todo": (-_UNO, w0)}.get(forma)
            if num is None:
                raise EntradaInvalida(f"sección de primer orden sin topología: {forma}")
            if sc_modo == "bilineal":
                return _sc_z(f0, None, c, num, forma, fclk)
            return _sc(f0, None, c, num, forma, fclk)
        if numerador is None:
            numerador = {"pb": (_CERO, _CERO, w0 * w0), "pa": (_UNO, _CERO, _CERO),
                         "pbanda": (_CERO, w0 / q, _CERO)}.get(forma)
            if numerador is None:
                raise EntradaInvalida(f"la forma {forma!r} necesita su numerador")
        if sc_modo == "bilineal":
            return _sc_z(f0, q, c, numerador, forma, fclk, fz)
        if sc_modo != "equivalente":
            raise EntradaInvalida(f"sc_modo desconocido {sc_modo!r}: bilineal o equivalente")
        return _sc(f0, q, c, numerador, forma, fclk, fz)
    if tecnologia == "ota":
        if q is None:
            wc = _w(f0)
            num = {"pb": (_CERO, wc), "pa": (_UNO, _CERO),
                   "todo": (-_UNO, wc)}.get(forma)
            if num is None:
                raise EntradaInvalida(f"sección de primer orden sin topología: {forma}")
            return _ota_1(f0, c, num, forma)
        if numerador is None:
            w0 = _w(f0)
            numerador = {"pb": (_CERO, _CERO, w0 * w0), "pa": (_UNO, _CERO, _CERO),
                         "pbanda": (_CERO, w0 / q, _CERO)}.get(forma)
            if numerador is None:
                raise EntradaInvalida(f"la forma {forma!r} necesita su numerador")
        return _ota_biquad(f0, q, c, numerador, forma, fz)
    if tecnologia == "gic" and q is not None:
        if forma in ("pb", "pa", "pbanda"):
            return _gic(f0, q, c, forma)
        if forma == "notch" and fz is not None and \
                abs(fz - f0) <= Decimal("1e-30") * f0:
            return _gic(f0, q, c, forma, fz)
        # El notch con ωz ≠ ω0 y el paso todo no tienen realización GIC de un
        # solo nudo en esta implementación: van por KHN (se declara).
    if q is None:
        if forma == "pb":
            return _rc(f0, c, "pb")
        if forma == "pa":
            return _rc(f0, c, "pa")
        if forma == "todo":
            return _todo_1(f0, c)
        raise EntradaInvalida(f"sección de primer orden sin topología: {forma}")
    estado = q > Decimal(50) or (q > Decimal(10) and alta_q != "mfb")
    if forma in ("notch", "todo"):
        return _khn(f0, q, c, numerador, forma, fz)
    w0 = _w(f0)
    if forma == "pb":
        if estado:
            if alta_q == "tow-thomas":
                return _tow_thomas(f0, q, c, "pb")
            return _khn(f0, q, c, (_CERO, _CERO, w0 * w0), "pb")
        return _mfb(f0, q, c) if q > Decimal(10) else _sallen_key(f0, q, c)
    if forma == "pa":
        if estado:
            return _khn(f0, q, c, (_UNO, _CERO, _CERO), "pa")
        return _mfb_pa(f0, q, c) if q > Decimal(10) else _sallen_key_pa(f0, q, c)
    if forma == "pbanda":
        if estado:
            if alta_q == "tow-thomas":
                return _tow_thomas(f0, q, c, "pbanda")
            return _khn(f0, q, c, (_CERO, w0 / q, _CERO), "pbanda")
        return _mfb_pbanda(f0, q, c)
    raise EntradaInvalida(f"forma de sección desconocida: {forma!r}")


# ---------------------------------------------------------------------------
# Netlist
# ---------------------------------------------------------------------------

#: Polaridad de las entradas `(+, −)` de los dos op-amps del GIC de
#: Antoniou (nudos 1 a 5 de la cadena `Z1…Z5`; A1 sale en el 2 y A2 en el
#: 4). Con op-amp ideal la polaridad no cambia `Z`; con el macromodelo real
#: decide la estabilidad. Se eligió midiendo las cuatro combinaciones con
#: `MnaS.polos` (A0 = 1e5, GBW = 10 MHz, f0 = 1 kHz): como bobina (C en Z2)
#: solo `A1(+1, −3)`, `A2(+3, −5)` deja los polos en el semiplano izquierdo;
#: como FDNR (C en Z1 y Z3), solo `A1(+3, −1)`, `A2(+5, −3)`, con un polo en
#: el origen que es el del nudo flotante en continua (no de la polaridad).
#: Las pruebas lo contrastan con los valores propios generalizados de scipy.
GIC_POLARIDAD = {"bobina": (("1", "3"), ("3", "5")),
                 "fdnr": (("3", "1"), ("5", "3"))}


def componentes_netlist(etapa_o_valores, topologia: str, entrada: str,
                        salida: str, prefijo: str, cuenta: dict,
                        opamp: OpAmpReal | None = None, *,
                        extra: dict | None = None, registro: dict | None = None,
                        fuentes: bool = False,
                        gic_polaridad: dict | None = None,
                        bias: bool = False,
                        ota_model: OtaReal | None = None) -> list:
    """Los `Component` de una etapa entre dos redes.

    Solo conexiones y valores. `cuenta` numera las referencias para que una
    cascada no las repita. Con `opamp`, cada op-amp ideal se sustituye por el
    macromodelo: `E` de ganancia `A0` sobre la entrada diferencial, un RC de
    polo `ωa = 2π·GBW/A0` y un seguidor `E` de ganancia 1 (y otro RC y otro
    seguidor si hay segundo polo). Con `fuentes`, cada op-amp lleva una
    fuente `V` de 0 V en serie con su entrada `+` (para el offset y el ruido
    de entrada, ola 24). `registro` recibe, por op-amp, `(ref de la fuente o
    None, nudo +, nudo −, nudo de salida)`.

    Ola 27: `opamp.ro` añade una resistencia en serie con la salida y
    `opamp.cmrr` el término de modo común; `ota_model` añade `ro` y
    `Cp = gm/(2π·GBW)` a cada OTA; `bias` añade la resistencia de
    polarización del FDNR (solo para estabilidad y offset).
    """
    from academic_core.domain.engineering.circuit import Component
    from academic_core.domain.engineering.units import Quantity, parse_unit

    if isinstance(etapa_o_valores, Etapa):
        valores = etapa_o_valores.magnitudes
        extra = etapa_o_valores.extra if extra is None else extra
    else:
        valores = etapa_o_valores
    signos = extra or {}
    unidades = {"R": parse_unit("ohm"), "C": parse_unit("F"),
                "G": parse_unit("S"), "L": parse_unit("H"),
                "V": parse_unit("V")}
    adimensional = parse_unit("1")

    def ref(letra: str) -> str:
        cuenta[letra] = cuenta.get(letra, 0) + 1
        return f"{letra}{cuenta[letra]}"

    def pasivo(nombre: str, a: str, b: str):
        letra = nombre[0]
        return Component(ref(letra), letra,
                         Quantity(valores[nombre], unidades[letra]),
                         {"1": a, "2": b})

    def ota(nombre: str, hacia: str, cp: str, cn: str, signo: int = 1):
        """OTA: inyecta `g·(Vcp − Vcn)` en `hacia` (cruzado si signo < 0)."""
        if signo < 0:
            cp, cn = cn, cp
        lista = [Component(ref("G"), "G", Quantity(valores[nombre], unidades["G"]),
                           {"+": hacia, "-": "0"}, {"cp": cp, "cn": cn})]
        if ota_model is not None:
            if ota_model.ro is not None:
                lista.append(Component(ref("R"), "R",
                                       Quantity(ota_model.ro, unidades["R"]),
                                       {"1": hacia, "2": "0"}))
            if ota_model.gbw is not None:
                cp_val = valores[nombre] / _w(ota_model.gbw)
                lista.append(Component(ref("C"), "C",
                                       Quantity(cp_val, unidades["C"]),
                                       {"1": hacia, "2": "0"}))
        return lista

    contador_op = [0]

    def op(mas: str, menos: str, out: str) -> list:
        contador_op[0] += 1
        n_op = contador_op[0]
        lista = []
        fuente = None
        if fuentes:
            fuente = ref("V")
            nuevo = f"{prefijo}vp{n_op}"
            lista.append(Component(fuente, "V", Quantity(_CERO, unidades["V"]),
                                   {"+": nuevo, "-": mas}))
            mas = nuevo
        if registro is not None:
            registro.setdefault("opamps", []).append((fuente, mas, menos, out))
        if opamp is None:
            return lista + [Component(ref("O"), "O", None,
                                      {"+": mas, "-": menos, "o": out})]
        x = f"{prefijo}ox{n_op}"
        y = f"{prefijo}oy{n_op}"
        rm = Decimal(1000)
        cm = opamp.a0 / (_w(opamp.gbw) * rm)
        if opamp.cmrr is None:
            lista.append(Component(ref("E"), "E",
                                   Quantity(opamp.a0, adimensional),
                                   {"+": x, "-": "0"}, {"cp": mas, "cn": menos}))
        else:
            # Salida = A0·(V+ − V−) + Acm·(V+ + V−)/2, con Acm = A0/CMRR.
            # E_n lleva ganancia −½ para que xp − xn sea la **suma**.
            xd, xp, xn, xc = (f"{prefijo}od{n_op}", f"{prefijo}op{n_op}",
                              f"{prefijo}on{n_op}", f"{prefijo}oc{n_op}")
            lista += [
                Component(ref("E"), "E", Quantity(opamp.a0, adimensional),
                          {"+": xd, "-": "0"}, {"cp": mas, "cn": menos}),
                Component(ref("E"), "E", Quantity(Decimal("0.5"), adimensional),
                          {"+": xp, "-": "0"}, {"cp": mas, "cn": "0"}),
                Component(ref("E"), "E", Quantity(Decimal("-0.5"), adimensional),
                          {"+": xn, "-": "0"}, {"cp": menos, "cn": "0"}),
                Component(ref("E"), "E",
                          Quantity(opamp.a0 / opamp.cmrr, adimensional),
                          {"+": xc, "-": xd}, {"cp": xp, "cn": xn}),
            ]
            x = xc
        lista += [
            Component(ref("R"), "R", Quantity(rm, unidades["R"]),
                      {"1": x, "2": y}),
            Component(ref("C"), "C", Quantity(cm, unidades["C"]),
                      {"1": y, "2": "0"}),
        ]
        if opamp.f2 is not None:
            z = f"{prefijo}oz{n_op}"
            w = f"{prefijo}ow{n_op}"
            lista += [
                Component(ref("E"), "E", Quantity(_UNO, adimensional),
                          {"+": z, "-": "0"}, {"cp": y, "cn": "0"}),
                Component(ref("R"), "R", Quantity(rm, unidades["R"]),
                          {"1": z, "2": w}),
                Component(ref("C"), "C",
                          Quantity(_UNO / (_w(opamp.f2) * rm), unidades["C"]),
                          {"1": w, "2": "0"}),
            ]
            y = w
        # La realimentación se toma en `out`, después de `ro`: el lazo
        # incluye la caída en la resistencia de salida.
        interno = f"{prefijo}os{n_op}" if opamp.ro is not None else out
        lista.append(Component(ref("E"), "E", Quantity(_UNO, adimensional),
                               {"+": interno, "-": "0"}, {"cp": y, "cn": "0"}))
        if opamp.ro is not None:
            lista.append(Component(ref("R"), "R", Quantity(opamp.ro, unidades["R"]),
                                   {"1": interno, "2": out}))
        if registro is not None:
            # Resistencias del macromodelo (polos y ro): no son del circuito y
            # su ruido ya está en el `en` del op-amp.
            registro.setdefault("internos", []).extend(
                c.ref for c in lista if c.type == "R")
        return lista

    def gic(puerto: str, z: tuple, tipo: str) -> list:
        """GIC de Antoniou entre `puerto` y tierra con las impedancias `z`."""
        n = {"1": puerto, "2": f"{prefijo}g2", "3": f"{prefijo}g3",
             "4": f"{prefijo}g4", "5": f"{prefijo}g5"}
        (a1m, a1n), (a2m, a2n) = (gic_polaridad or GIC_POLARIDAD)[tipo]
        return [pasivo(z[0], n["1"], n["2"]), pasivo(z[1], n["2"], n["3"]),
                pasivo(z[2], n["3"], n["4"]), pasivo(z[3], n["4"], n["5"]),
                pasivo(z[4], n["5"], "0"),
                *op(n[a1m], n[a1n], n["2"]), *op(n[a2m], n[a2n], n["4"])]

    p = prefijo
    na, nb, nn = f"{p}a", f"{p}b", f"{p}n"
    t = topologia
    if t == "rc":
        return [pasivo("R", entrada, na), pasivo("C", na, "0"),
                *op(na, salida, salida)]
    if t == "cr":
        return [pasivo("C", entrada, na), pasivo("R", na, "0"),
                *op(na, salida, salida)]
    if t == "sallen-key":
        return [pasivo("R1", entrada, na), pasivo("R2", na, nb),
                pasivo("C1", na, salida), pasivo("C2", nb, "0"),
                *op(nb, salida, salida)]
    if t == "mfb":
        return [pasivo("R1", entrada, na), pasivo("C1", na, "0"),
                pasivo("R2", na, salida), pasivo("R3", na, nn),
                pasivo("C2", nn, salida), *op("0", nn, salida)]
    if t == "sallen-key-pa":
        return [pasivo("C1", entrada, na), pasivo("C2", na, nb),
                pasivo("R1", na, salida), pasivo("R2", nb, "0"),
                *op(nb, salida, salida)]
    if t == "mfb-pa":
        return [pasivo("C1", entrada, na), pasivo("R1", na, "0"),
                pasivo("C3", na, salida), pasivo("C2", na, nn),
                pasivo("R2", nn, salida), *op("0", nn, salida)]
    if t == "mfb-pbanda":
        return [pasivo("R1", entrada, na), pasivo("R2", na, "0"),
                pasivo("C1", na, nn), pasivo("C2", na, salida),
                pasivo("R3", nn, salida), *op("0", nn, salida)]
    if t in ("tow-thomas-pb", "tow-thomas-pbanda"):
        v1 = salida if t == "tow-thomas-pbanda" else f"{p}v1"
        v2 = salida if t == "tow-thomas-pb" else f"{p}v2"
        v3, n1, n2, n3 = f"{p}v3", f"{p}n1", f"{p}n2", f"{p}n3"
        return [pasivo("R1", entrada, n1), pasivo("C1", n1, v1),
                pasivo("R2", n1, v1), *op("0", n1, v1),
                pasivo("R3", v1, n2), pasivo("C2", n2, v2), *op("0", n2, v2),
                pasivo("R5", v2, n3), pasivo("R6", n3, v3), *op("0", n3, v3),
                pasivo("R4", v3, n1)]
    if t == "khn":
        hp, bp, lp = f"{p}hp", f"{p}bp", f"{p}lp"
        n1, p1, n2, n3, ns = f"{p}n1", f"{p}p1", f"{p}n2", f"{p}n3", f"{p}ns"
        lista = [pasivo("Ra", entrada, p1), pasivo("Rb", bp, p1),
                 pasivo("Rk1", lp, n1), pasivo("Rk2", hp, n1), *op(p1, n1, hp),
                 pasivo("Ri1", hp, n2), pasivo("C1", n2, bp), *op("0", n2, bp),
                 pasivo("Ri2", bp, n3), pasivo("C2", n3, lp), *op("0", n3, lp)]
        for nombre, red in (("RH", hp), ("RB", bp), ("RL", lp)):
            if nombre in valores:
                lista.append(pasivo(nombre, red, ns))
        lista += [pasivo("Rs", ns, salida), *op("0", ns, salida)]
        return lista
    if t == "todo-1":
        return [pasivo("R1", entrada, nn), pasivo("R2", nn, salida),
                pasivo("R3", entrada, na), pasivo("C", na, "0"),
                *op(na, nn, salida)]
    if t == "ota-1":
        lista = [*ota("Gd", na, "0", na)]
        if "Cb" in valores:
            lista.append(pasivo("Cb", entrada, na))
        if "Cg" in valores:
            lista.append(pasivo("Cg", na, "0"))
        if "Gi" in valores:
            lista.extend(ota("Gi", na, entrada, "0", signos.get("s4", 1)))
        return lista + op(na, salida, salida)
    if t == "ota-biquad":
        x1, x2 = f"{p}x1", f"{p}x2"
        lista = [pasivo("C1", x1, "0"),
                 *ota("G1", x1, "0", x2), *ota("G2", x2, x1, "0"),
                 *ota("G3", x2, "0", x2)]
        if "C2" in valores:
            lista.append(pasivo("C2", x2, "0"))
        if "Cb" in valores:
            lista.append(pasivo("Cb", entrada, x2))
        if "G4" in valores:
            lista.extend(ota("G4", x1, entrada, "0", signos.get("s4", 1)))
        if "G5" in valores:
            lista.extend(ota("G5", x2, entrada, "0", signos.get("s5", 1)))
        return lista + op(x2, salida, salida)
    if t in ("sc-1", "sc-biquad"):
        # Equivalente continuo: cada rama conmutada es una VCCS que inyecta
        # G·(V_fuente − V_tierra virtual) en el nudo del integrador.
        g = conductancias_sc(t, valores, signos)
        nudo = {1: f"{p}n1", 2: f"{p}n2"}
        v1 = salida if t == "sc-1" else f"{p}v1"
        fuente = {"in": entrada, "v1": v1, "v2": salida}
        lista = [pasivo("C1", nudo[1], v1), *op("0", nudo[1], v1)]
        if t == "sc-biquad":
            lista += [pasivo("C2", nudo[2], salida), *op("0", nudo[2], salida)]
        if "Cb" in valores:
            lista.append(pasivo("Cb", entrada, nudo[2 if t == "sc-biquad" else 1]))
        for nombre, desde, n in RAMAS_SC[t]:
            if nombre not in g:
                continue
            cp, cn = fuente[desde], nudo[n]
            if g[nombre] < 0:
                cp, cn = cn, cp
            lista.append(Component(ref("G"), "G",
                                   Quantity(abs(g[nombre]), unidades["G"]),
                                   {"+": nudo[n], "-": "0"}, {"cp": cp, "cn": cn}))
        return lista
    if t == "gic-pb":
        lista = [pasivo("Ca", entrada, na), pasivo("Rb", na, nb),
                 *gic(nb, ("Cg1", "Rg2", "Cg3", "Rg4", "Rg5"), "fdnr"),
                 *op(nb, salida, salida)]
        if bias and "Rg" in signos:
            # Polarización en paralelo con Ca: da camino de continua al nudo
            # del FDNR. No forma parte de la H(s) ideal.
            lista.append(Component(ref("R"), "R",
                                   Quantity(signos["Rg"], unidades["R"]),
                                   {"1": entrada, "2": na}))
        return lista
    if t in ("gic-pa", "gic-pbanda", "gic-notch"):
        bobina = ("Rg1", "Cg2", "Rg3", "Rg4", "Rg5")
        if t == "gic-pbanda":
            lista = [pasivo("R", entrada, na), pasivo("C", na, "0"),
                     *gic(na, bobina, "bobina")]
        elif t == "gic-pa":
            lista = [pasivo("C", entrada, na), pasivo("R", na, "0"),
                     *gic(na, bobina, "bobina")]
        else:
            lista = [pasivo("R", entrada, na), pasivo("C", na, nb),
                     *gic(nb, bobina, "bobina")]
        return lista + op(na, salida, salida)
    raise EntradaInvalida(f"topología sin circuito: {t!r}")
