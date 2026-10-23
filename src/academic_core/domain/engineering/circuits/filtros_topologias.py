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

El op-amp de los netlists es el ideal (`O`) o, si se pide, un macromodelo
de un polo con fuentes `E` (ganancia `A0` y producto ganancia-ancho de banda
`GBW`), para ver el efecto de la GBW finita en el circuito (ola 20).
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
    "TOPOLOGIAS",
    "componentes_netlist",
    "disena_etapa",
    "omega0_q",
    "tf_de_componentes",
]

TOPOLOGIAS = ("rc", "cr", "sallen-key", "sallen-key-pa", "mfb", "mfb-pa",
              "mfb-pbanda", "tow-thomas-pb", "tow-thomas-pbanda", "khn",
              "todo-1")

_UNO = Decimal(1)
_CERO = Decimal(0)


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
    """Macromodelo de un polo: `A(s) = A0/(1 + s/ωa)`, `ωa = 2π·GBW/A0`."""

    a0: Decimal
    gbw: Decimal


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
    raise EntradaInvalida(f"topología desconocida: {t!r}")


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
           forma, fz=None) -> Etapa:
    componentes = tuple((nombre, valor, unidades[nombre[0]])
                        for nombre, valor in valores.items())
    return Etapa(topologia, f0, q, componentes,
                 tf_de_componentes(topologia, valores), tuple(filas),
                 forma=forma, fz=fz)


_UNID = {"R": "Ω", "C": "F"}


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


def disena_etapa(forma: str, f0: Decimal, q: Decimal | None, c: Decimal, *,
                 alta_q: str = "mfb", numerador: tuple | None = None,
                 fz: Decimal | None = None) -> Etapa:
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
    if q is None:
        if forma == "pb":
            return _rc(f0, c, "pb")
        if forma == "pa":
            return _rc(f0, c, "pa")
        if forma == "todo":
            return _todo_1(f0, c)
        raise EntradaInvalida(f"sección de primer orden sin topología: {forma}")
    if q <= 0:
        raise EntradaInvalida(f"Q tiene que ser positivo, y es {q}")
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

def componentes_netlist(etapa_o_valores, topologia: str, entrada: str,
                        salida: str, prefijo: str, cuenta: dict,
                        opamp: OpAmpReal | None = None) -> list:
    """Los `Component` de una etapa entre dos redes.

    Solo conexiones y valores. `cuenta` numera las referencias para que una
    cascada no las repita. Con `opamp`, cada op-amp ideal se sustituye por el
    macromodelo de un polo: `E` de ganancia `A0` sobre la entrada
    diferencial, un RC de polo `ωa = 2π·GBW/A0` y un seguidor `E` de ganancia 1.
    """
    from academic_core.domain.engineering.circuit import Component
    from academic_core.domain.engineering.units import Quantity, parse_unit

    valores = (etapa_o_valores.magnitudes
               if isinstance(etapa_o_valores, Etapa) else etapa_o_valores)
    unidades = {"R": parse_unit("ohm"), "C": parse_unit("F")}
    adimensional = parse_unit("1")

    def ref(letra: str) -> str:
        cuenta[letra] = cuenta.get(letra, 0) + 1
        return f"{letra}{cuenta[letra]}"

    def pasivo(nombre: str, a: str, b: str):
        letra = nombre[0]
        return Component(ref(letra), letra,
                         Quantity(valores[nombre], unidades[letra]),
                         {"1": a, "2": b})

    contador_op = [0]

    def op(mas: str, menos: str, out: str) -> list:
        if opamp is None:
            return [Component(ref("O"), "O", None,
                              {"+": mas, "-": menos, "o": out})]
        contador_op[0] += 1
        x = f"{prefijo}ox{contador_op[0]}"
        y = f"{prefijo}oy{contador_op[0]}"
        rm = Decimal(1000)
        cm = opamp.a0 / (_w(opamp.gbw) * rm)
        return [
            Component(ref("E"), "E", Quantity(opamp.a0, adimensional),
                      {"+": x, "-": "0"}, {"cp": mas, "cn": menos}),
            Component(ref("R"), "R", Quantity(rm, unidades["R"]),
                      {"1": x, "2": y}),
            Component(ref("C"), "C", Quantity(cm, unidades["C"]),
                      {"1": y, "2": "0"}),
            Component(ref("E"), "E", Quantity(_UNO, adimensional),
                      {"+": out, "-": "0"}, {"cp": y, "cn": "0"}),
        ]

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
    raise EntradaInvalida(f"topología sin circuito: {t!r}")
