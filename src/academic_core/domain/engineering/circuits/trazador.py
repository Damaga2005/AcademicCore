# SPDX-License-Identifier: MIT
"""CI-7: el trazador de curvas (§8.10).

El instrumento barre un dispositivo y dibuja sus características, como el de
un banco de laboratorio:

- **Diodo**: `I-V`, barriendo la tensión del ánodo.
- **BJT**: la familia `Ic-Vce`, una curva por cada escalón de corriente de base
  (emisor a masa).
- **MOSFET**: la familia `Id-Vds`, una curva por cada escalón de `Vgs` (fuente
  y sustrato a masa).

No hay motor nuevo: cada punto sale de los modelos certificados del MNA
(`mna.diode.shockley_current`, `mna.bjt.bjt_terminal_currents`,
`mna.mosfet.mos_terminal_currents`). En el BJT la corriente de base es la
variable que se impone, así que para cada `Vce` se busca por bisección la
`Vbe` que da esa `Ib` (la `Ib` crece con `Vbe`).

**Límite de potencia**: como en el trazador real, el barrido de cada curva se
detiene en cuanto `|V·I|` supera `p_max`; el punto en que se cortó se guarda
(`corte`) y se dibuja la hipérbola `I = p_max/V`. Las magnitudes se dan en
valor absoluto: un PNP o un PMOS se trazan como su NPN/NMOS espejo y se dice.

**Segundo camino** (identidades que no usan el barrido):

- Diodo: la inversa `V = n·Vt·ln(I/Is + 1)` devuelve la tensión barrida.
- BJT: KCL `Ic + Ib + Ie = 0`, la `Ib` hallada coincide con la impuesta y, con
  la unión de colector bien en inversa, `Ic/Ib → βF`.
- MOSFET: `Id(Vds = 0) = 0`, continuidad entre óhmica y saturación en
  `Vds = Vov` y la corriente de saturación igual a la de la ley cuadrática
  escrita aparte, `Kp/2·Vov²·(1 + λ·Vds)`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.math.logarithm import make_context
from academic_core.domain.engineering.mna.bjt import BJTParams, bjt_terminal_currents
from academic_core.domain.engineering.mna.diode import DiodeParams, shockley_current
from academic_core.domain.engineering.mna.mosfet import (
    MOSParams,
    mos_operating_point,
    mos_terminal_currents,
)

#: Tope de puntos por curva y de curvas por familia (el trazado es O(N·M)).
MAX_PUNTOS = 400
MAX_CURVAS = 12

#: Tolerancia relativa de las comprobaciones del segundo camino.
TOLERANCIA = Decimal("1e-9")

CONVENCION = (
    "magnitudes en valor absoluto (un PNP o PMOS se traza como su espejo "
    "NPN/NMOS); emisor o fuente y sustrato a masa; el barrido de cada curva "
    "se detiene al superar |V·I| > P_max, como un trazador con límite de "
    "potencia")


@dataclass(frozen=True)
class CurvaTrazada:
    """Una curva de la familia: su parámetro, sus puntos y dónde se cortó."""

    parametro: str                 # «Ib = 10 µA», «Vgs = 2 V» o «I-V»
    puntos: tuple                  # ((x, y), ...) en Decimal, |V| y |I|
    regiones: tuple = ()           # la región de cada punto (MOSFET/BJT)
    corte: tuple | None = None     # (x, y) del primer punto con |V·I| > P_max


@dataclass(frozen=True)
class Trazado:
    """El resultado del trazador: la familia de curvas y su verificación."""

    dispositivo: str               # diodo | bjt | mosfet
    eje_x: str
    eje_y: str
    curvas: tuple
    p_max: Decimal | None
    hiperbola: tuple               # ((x, p_max/x), ...) dentro del rango
    verificacion: tuple            # (comprobación, valor, ¿cumple?)
    convencion: str = CONVENCION
    avisos: tuple = ()
    status: str = "SOLVED"


# --------------------------------------------------------------------------- #
# Validación
# --------------------------------------------------------------------------- #

def _d(valor, que: str) -> Decimal:
    if isinstance(valor, bool) or isinstance(valor, float):
        raise EntradaInvalida(f"{que}: se espera un número exacto, no {valor!r}")
    try:
        d = valor if isinstance(valor, Decimal) else Decimal(str(valor))
    except Exception as exc:  # noqa: BLE001 — el mensaje lo dice
        raise EntradaInvalida(f"{que}: {valor!r} no es un número") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{que}: tiene que ser finito")
    return d


def _positivo(valor, que: str) -> Decimal:
    d = _d(valor, que)
    if d <= 0:
        raise EntradaInvalida(f"{que} tiene que ser positivo, y es {d}")
    return d


def _n_puntos(n) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= MAX_PUNTOS:
        raise EntradaInvalida(f"los puntos por curva van de 2 a {MAX_PUNTOS}")
    return n


def _escalones(valores, que: str) -> tuple:
    lista = tuple(_d(v, que) for v in valores)
    if not lista:
        raise EntradaInvalida(f"hace falta al menos un escalón de {que}")
    if len(lista) > MAX_CURVAS:
        raise EntradaInvalida(f"como mucho {MAX_CURVAS} escalones de {que}")
    if len(set(lista)) != len(lista):
        raise EntradaInvalida(f"los escalones de {que} se repiten")
    return lista


def _p_max(valor) -> Decimal | None:
    return None if valor is None else _positivo(valor, "el límite de potencia")


def _rejilla(desde: Decimal, hasta: Decimal, n: int, ctx) -> tuple:
    paso = ctx.divide(ctx.subtract(hasta, desde), Decimal(n - 1))
    return tuple(ctx.add(desde, ctx.multiply(paso, Decimal(i))) for i in range(n))


def _hiperbola(p_max, x_min, x_max, y_max, ctx) -> tuple:
    """La curva `I = P_max/V` dentro de la ventana (sin el tramo infinito)."""
    if p_max is None or x_max <= 0:
        return ()
    desde = max(x_min, ctx.divide(p_max, y_max) if y_max > 0 else x_min)
    if desde <= 0:
        desde = ctx.divide(x_max, Decimal(100))
    if desde >= x_max:
        return ()
    return tuple((x, ctx.divide(p_max, x)) for x in _rejilla(desde, x_max, 48, ctx))


def _eng(valor: Decimal, unidad: str) -> str:
    """El valor con prefijo SI para los rótulos («20 µA», «2,5 V»)."""
    prefijos = ((Decimal("1e3"), "k"), (Decimal(1), ""), (Decimal("1e-3"), "m"),
                (Decimal("1e-6"), "µ"), (Decimal("1e-9"), "n"), (Decimal("1e-12"), "p"))
    magnitud = abs(valor)
    for factor, prefijo in prefijos:
        if magnitud >= factor:
            return f"{float(valor / factor):.4g} {prefijo}{unidad}"
    return f"{float(valor):.4g} {unidad}"


def _cerca(a: Decimal, b: Decimal) -> bool:
    escala = max(abs(a), abs(b), Decimal("1e-30"))
    return abs(a - b) <= escala * TOLERANCIA


def _barre(xs, corriente, p_max, region=None):
    """Recorre la rejilla y corta al superar la potencia."""
    puntos, regiones, corte = [], [], None
    for x in xs:
        y = corriente(x)
        if not y.is_finite():
            raise EntradaInvalida(f"la corriente se desborda en {x} V: reduce el rango")
        y = abs(y)
        if p_max is not None and abs(x) * y > p_max:
            corte = (abs(x), y)
            break
        puntos.append((abs(x), y))
        if region is not None:
            regiones.append(region(x))
    return tuple(puntos), tuple(regiones), corte


# --------------------------------------------------------------------------- #
# Diodo
# --------------------------------------------------------------------------- #

def traza_diodo(i_s, n, vt, v_min, v_max, puntos: int = 101,
                p_max=None) -> Trazado:
    """La característica `I-V` de un diodo de Shockley entre `v_min` y `v_max`."""
    ctx = make_context()
    p = DiodeParams(Is=_positivo(i_s, "Is"), n=_positivo(n, "n"),
                    Vt=_positivo(vt, "Vt"))
    v_min, v_max = _d(v_min, "la tensión mínima"), _d(v_max, "la tensión máxima")
    if v_min >= v_max:
        raise EntradaInvalida("la tensión mínima tiene que ser menor que la máxima")
    pm = _p_max(p_max)
    xs = _rejilla(v_min, v_max, _n_puntos(puntos), ctx)
    puntos_, _, corte = _barre(xs, lambda v: shockley_current(v, p, ctx), pm)
    # Los puntos guardan |V| e |I|; para la I-V del diodo interesa el signo.
    con_signo = tuple((x, shockley_current(x, p, ctx)) for x in xs[:len(puntos_)])
    curva = CurvaTrazada("I-V", con_signo, corte=corte)
    verificacion = []
    for v, i in con_signo:
        if i > -p.Is:   # la inversa existe mientras I/Is + 1 > 0
            v_inv = ctx.multiply(ctx.multiply(p.n, p.Vt),
                                 ctx.ln(ctx.add(ctx.divide(i, p.Is), Decimal(1))))
            if not (_cerca(v_inv, v) or abs(v_inv - v) <= Decimal("1e-30")):
                verificacion.append(("V = n·Vt·ln(I/Is + 1)", f"{v} V", False))
                break
    else:
        verificacion.append(("V = n·Vt·ln(I/Is + 1)", f"{len(con_signo)} puntos", True))
    i_max = max((abs(i) for _, i in con_signo), default=Decimal(0))
    return Trazado(
        "diodo", "V (V)", "I (A)", (curva,), pm,
        _hiperbola(pm, max(v_min, Decimal(0)), v_max, i_max, ctx),
        tuple(verificacion),
        convencion="I con su signo (inversa negativa); el barrido se detiene "
                   "al superar |V·I| > P_max",
        avisos=((f"el barrido se cortó por potencia en {_eng(corte[0], 'V')}",)
                if corte else ()))


# --------------------------------------------------------------------------- #
# BJT
# --------------------------------------------------------------------------- #

def _bjt_params(polaridad, i_s, beta_f, beta_r, n_f, n_r, vt) -> BJTParams:
    pol = str(polaridad).upper()
    if pol not in ("NPN", "PNP"):
        raise EntradaInvalida(f"la polaridad es NPN o PNP, no {polaridad!r}")
    ctx = make_context()
    bf, br = _positivo(beta_f, "βF"), _positivo(beta_r, "βR")
    return BJTParams(
        polarity=pol, Is=_positivo(i_s, "Is"), Bf=bf, Br=br,
        Nf=_positivo(n_f, "NF"), Nr=_positivo(n_r, "NR"), Vt=_positivo(vt, "Vt"),
        alphaF=ctx.divide(bf, ctx.add(bf, Decimal(1))),
        alphaR=ctx.divide(br, ctx.add(br, Decimal(1))))


def _corrientes_bjt(vce: Decimal, vbe: Decimal, p: BJTParams, ctx):
    """(Ic, Ib, Ie) en magnitudes de NPN: el PNP se evalúa con signos espejo."""
    if p.polarity == "NPN":
        return bjt_terminal_currents(vce, vbe, Decimal(0), p, ctx)
    ic, ib, ie = bjt_terminal_currents(-vce, -vbe, Decimal(0), p, ctx)
    return -ic, -ib, -ie


def _vbe_para_ib(ib: Decimal, vce: Decimal, p: BJTParams, ctx) -> Decimal:
    """La `Vbe` que da la `Ib` impuesta (bisección: `Ib` crece con `Vbe`)."""
    bajo, alto = Decimal(-1), Decimal("1.5")
    for _ in range(160):
        medio = ctx.divide(ctx.add(bajo, alto), Decimal(2))
        _, ib_m, _ = _corrientes_bjt(vce, medio, p, ctx)
        if not ib_m.is_finite() or ib_m > ib:
            alto = medio
        else:
            bajo = medio
        if alto - bajo <= Decimal("1e-40"):
            break
    return ctx.divide(ctx.add(bajo, alto), Decimal(2))


def traza_bjt(polaridad, i_s, beta_f, beta_r, n_f, n_r, vt, vce_max,
              ib_escalones, puntos: int = 61, p_max=None) -> Trazado:
    """La familia `Ic-Vce` de un BJT de Ebers-Moll, una curva por cada `Ib`."""
    ctx = make_context()
    p = _bjt_params(polaridad, i_s, beta_f, beta_r, n_f, n_r, vt)
    vce_max = _positivo(vce_max, "Vce máxima")
    escalones = _escalones(ib_escalones, "Ib")
    if any(ib <= 0 for ib in escalones):
        raise EntradaInvalida("los escalones de Ib tienen que ser positivos")
    pm = _p_max(p_max)
    xs = _rejilla(Decimal(0), vce_max, _n_puntos(puntos), ctx)
    curvas, verificacion = [], []
    kcl_max = Decimal(0)
    residuo_ib = Decimal(0)
    for ib in escalones:
        memo: dict = {}

        def vbe_de(vce, ib=ib, memo=memo):
            if vce not in memo:
                memo[vce] = _vbe_para_ib(ib, vce, p, ctx)
            return memo[vce]

        def ic_de(vce):
            return _corrientes_bjt(vce, vbe_de(vce), p, ctx)[0]

        def zona(vce):
            # unión de colector en directa más allá de 0,4 V: saturación
            return "saturación" if vbe_de(vce) - vce > Decimal("0.4") else "activa"
        puntos_, regiones, corte = _barre(xs, ic_de, pm, zona)
        curvas.append(CurvaTrazada(f"Ib = {_eng(ib, 'A')}", puntos_, regiones, corte))
        for vce, _ in puntos_:
            ic, ib_h, ie = _corrientes_bjt(vce, vbe_de(vce), p, ctx)
            kcl_max = max(kcl_max, abs(ic + ib_h + ie) / max(abs(ic), ib))
            residuo_ib = max(residuo_ib, abs(ib_h - ib) / ib)
        if puntos_:
            vce_f, ic_f = puntos_[-1]
            if vce_f >= 10 * p.Vt * p.Nr:
                beta_medida = ctx.divide(ic_f, ib)
                ok = abs(beta_medida - p.Bf) <= p.Bf * Decimal("1e-3")
                verificacion.append((f"Ic/Ib → βF (Ib = {_eng(ib, 'A')}, Vce = {_eng(vce_f, 'V')})",
                                     f"{beta_medida:.10g} frente a {p.Bf}", ok))
    verificacion.insert(0, ("KCL Ic + Ib + Ie = 0", f"residuo relativo {kcl_max:.3g}",
                            kcl_max <= TOLERANCIA))
    verificacion.insert(1, ("la Ib hallada es la impuesta",
                            f"residuo relativo {residuo_ib:.3g}",
                            residuo_ib <= Decimal("1e-12")))
    i_max = max((y for c in curvas for _, y in c.puntos), default=Decimal(0))
    avisos = tuple(f"{c.parametro}: cortada por potencia en {_eng(c.corte[0], 'V')}"
                   for c in curvas if c.corte)
    if p.polarity == "PNP":
        avisos += ("PNP trazado en magnitudes: |Ic| frente a |Vce|",)
    return Trazado("bjt", "|Vce| (V)", "|Ic| (A)", tuple(curvas), pm,
                   _hiperbola(pm, Decimal(0), vce_max, i_max, ctx),
                   tuple(verificacion), avisos=avisos,
                   status="SOLVED" if all(v[2] for v in verificacion) else "UNVERIFIED")


# --------------------------------------------------------------------------- #
# MOSFET
# --------------------------------------------------------------------------- #

def traza_mosfet(polaridad, kp, vto, lam, vds_max, vgs_escalones,
                 puntos: int = 81, p_max=None) -> Trazado:
    """La familia `Id-Vds` de un MOSFET de nivel 1, una curva por cada `Vgs`.

    Fuente y sustrato a masa, así que no hay efecto sustrato (`γ` no entra).
    """
    ctx = make_context()
    pol = str(polaridad).upper()
    if pol not in ("NMOS", "PMOS"):
        raise EntradaInvalida(f"la polaridad es NMOS o PMOS, no {polaridad!r}")
    lam = _d(lam, "λ")
    if lam < 0:
        raise EntradaInvalida("λ no puede ser negativa")
    p = MOSParams(polarity=pol, Kp=_positivo(kp, "Kp"), Vto=_positivo(vto, "Vto"),
                  Lambda=lam, Phi=Decimal("0.6"), Gamma=Decimal(0))
    vds_max = _positivo(vds_max, "Vds máxima")
    escalones = _escalones(vgs_escalones, "Vgs")
    if any(v <= 0 for v in escalones):
        raise EntradaInvalida("los escalones de Vgs se dan en magnitud positiva")
    pm = _p_max(p_max)
    xs = _rejilla(Decimal(0), vds_max, _n_puntos(puntos), ctx)
    s = Decimal(1) if pol == "NMOS" else Decimal(-1)

    def i_d(vds, vgs):
        return mos_terminal_currents(s * vds, s * vgs, Decimal(0), Decimal(0), p, ctx)[0]

    def region(vds, vgs):
        op = mos_operating_point(s * vds, s * vgs, Decimal(0), Decimal(0), p, ctx)
        return {"cutoff": "corte", "triode": "óhmica",
                "saturation": "saturación"}.get(op[0], op[0]) if op else "?"

    curvas, verificacion = [], []
    origen_ok, continuidad_ok, cuadratica_ok = True, True, True
    for vgs in escalones:
        puntos_, regiones, corte = _barre(
            xs, lambda vds, vgs=vgs: i_d(vds, vgs), pm,
            lambda vds, vgs=vgs: region(vds, vgs))
        curvas.append(CurvaTrazada(f"Vgs = {_eng(vgs, 'V')}", puntos_, regiones, corte))
        vov = vgs - p.Vto
        if i_d(Decimal(0), vgs) != 0:
            origen_ok = False
        if vov > 0:
            # continuidad en el borde óhmica/saturación
            antes = abs(i_d(vov - Decimal("1e-30"), vgs))
            en = abs(i_d(vov, vgs))
            if not _cerca(antes, en):
                continuidad_ok = False
            for vds, idm in puntos_:
                if vds >= vov:
                    ley = (p.Kp / 2) * vov * vov * (1 + p.Lambda * vds)
                    if not _cerca(idm, ley):
                        cuadratica_ok = False
    verificacion.append(("Id(Vds = 0) = 0", "en todas las curvas", origen_ok))
    verificacion.append(("continuidad óhmica/saturación en Vds = Vov",
                         "en las curvas que conducen", continuidad_ok))
    verificacion.append(("saturación = Kp/2·Vov²·(1 + λ·Vds)",
                         "en los puntos con Vds ≥ Vov", cuadratica_ok))
    i_max = max((y for c in curvas for _, y in c.puntos), default=Decimal(0))
    avisos = tuple(f"{c.parametro}: cortada por potencia en {_eng(c.corte[0], 'V')}"
                   for c in curvas if c.corte)
    avisos += tuple(f"Vgs = {_eng(v, 'V')} no supera Vto = {_eng(p.Vto, 'V')}: la curva es Id = 0 (corte)"
                    for v in escalones if v <= p.Vto)
    if pol == "PMOS":
        avisos += ("PMOS trazado en magnitudes: |Id| frente a |Vds|",)
    return Trazado("mosfet", "|Vds| (V)", "|Id| (A)", tuple(curvas), pm,
                   _hiperbola(pm, Decimal(0), vds_max, i_max, ctx),
                   tuple(verificacion), avisos=avisos,
                   status="SOLVED" if all(v[2] for v in verificacion) else "UNVERIFIED")
