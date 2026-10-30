# SPDX-License-Identifier: MIT
"""CI-9 (ola 32): verificación de los osciladores de RF y del cristal.

La ola 14 dio las fórmulas de Colpitts, Hartley y cristal; la ola 15 los
dejó sin transitorio («sin función de lazo»). Aquí se contrastan por dos
caminos que no usan las fórmulas:

1. **Frecuencias naturales** del circuito de pequeña señal: el MNA en `s`
   (`filtros_mna_s.MnaS`) da `det(G + s·C)` y sus raíces (Durand-Kerner).
   En la condición crítica de Barkhausen el par dominante está **sobre el
   eje jω** y su parte imaginaria es `ω0`; por encima, en el semiplano
   derecho (arranca); por debajo, en el izquierdo (no arranca).
2. **Transitorio** del mismo circuito con el motor certificado F8-L
   (`mna.transient`, trapezoidal a paso fijo) en la condición crítica, con
   una condición inicial pequeña: la frecuencia se mide por cruces por cero
   y la amplitud tiene que mantenerse (ni crece ni decae).

Modelo de pequeña señal (el del temario, Sedra-Smith), **convención de
nombres declarada**:

- Colpitts: `C2` entre base (o puerta) y emisor, `C1` entre colector y
  emisor en paralelo con la carga `R`, `L` entre base y colector y una
  transconductancia ideal `gm` (sin `rπ` ni `ro`). Con esos nombres la
  condición exacta del modelo es `gm·R = C2/C1` y `ω0² = (C1+C2)/(L·C1·C2)`.
- Hartley: `L2` (más el mutuo) en la base, `L1` en el colector, `C` entre
  base y colector; el acoplamiento es aditivo y la toma es el emisor. El
  par acoplado se sustituye por su equivalente en T exacto (`L1+M`, `L2+M`
  y `−M` en la rama común). Condición exacta: `gm·R = (L1+M)/(L2+M)`.
- Cristal: modelo de Butterworth-Van Dyke (`Ls`, `Cs`, `Rs` en serie, con
  `C0` en paralelo). `fs` son las frecuencias naturales con los terminales
  en cortocircuito, `fp` en circuito abierto y `fL` con `CL` en paralelo
  con los terminales (la carga del oscilador).
- Pierce (opcional): un inversor de transconductancia `gm` con resistencia
  de salida `R`, `C1` a la entrada, `C2` a la salida y el cristal entre
  ambas. La `gm` crítica se busca por bisección sobre el signo de la parte
  real del par dominante; la frecuencia de oscilación se compara con `fL`
  de `CL = C1·C2/(C1+C2)`, que es una **aproximación** (la diferencia se da
  en ppm, no se oculta).

Ola 37: `rπ`, `ro`, `Cπ`, `Cμ` entran por `Transistor` en los constructores;
la `gm` crítica con ellos, la polarización, la amplitud estabilizada y el
crecimiento del Pierce están en `osciladores_rf_real`. El Hartley con M ≠ 0
tiene transitorio con `circuito_hartley_acoplado` (transformador ideal, sin
inductancias negativas). El contraste con un BJT real en ngspice está en las
pruebas (`external`).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt
from academic_core.domain.engineering.units import Quantity, parse_unit

from .contrato import EntradaInvalida
from .filtros_mna_s import MnaS
from .osciladores import Oscilador
from .osciladores_verificacion import _frecuencia_cruces

__all__ = [
    "Transistor", "VerificacionRF", "circuito_colpitts", "circuito_hartley",
    "circuito_hartley_acoplado", "circuito_cristal", "verifica_rf",
]

_UNO = Decimal(1)
_CERO = Decimal(0)
_PI = decimal_pi()
#: Tolerancia de «sobre el eje jω» del par dominante: |Re|/|p|.
_TOL_EJE = Decimal("1e-20")
#: Tolerancia de la frecuencia natural frente a la fórmula (relativa).
_TOL_POLO = Decimal("1e-20")
#: Tolerancia del transitorio trapezoidal (error de fase ~ (ωh)²/12).
_TOL_TRANSITORIO = Decimal("1e-3")


@dataclass(frozen=True)
class VerificacionRF:
    """El contraste de un oscilador de RF o de un cristal."""

    tipo: str
    f_formula: Decimal
    f_polos: Decimal | None = None
    re_critico: Decimal | None = None          # Re(p)/|p| en la condición crítica
    re_dado: Decimal | None = None             # Re(p) máx con la gm dada (rad/s)
    f_transitorio: Decimal | None = None
    deriva_amplitud: Decimal | None = None     # pico final / pico inicial − 1
    fp_polos: Decimal | None = None            # cristal
    fl_polos: Decimal | None = None            # cristal con carga
    q_polos: Decimal | None = None             # cristal con Rs
    gm_critica_pierce: Decimal | None = None
    f_pierce: Decimal | None = None
    pierce_ppm: Decimal | None = None
    verificacion: tuple = ()
    pasos: tuple = ()
    convencion: str = ""
    motivo: str = ""


def _q(valor: Decimal, unidad: str) -> Quantity:
    return Quantity(valor, parse_unit(unidad))


def _comp(circuito: Circuit, ref: str, tipo: str, valor: Decimal, unidad: str,
          pins: dict, params: dict | None = None) -> None:
    circuito.add(Component(ref, tipo, _q(valor, unidad), pins, params or {}))


def _valores(osc: Oscilador) -> dict:
    return {nombre: valor for nombre, valor, _u in osc.componentes}


def _transconductancia(circuito: Circuit, gm: Decimal, control: str,
                       salida: str) -> None:
    """El transistor como fuente `gm·v(control)` que sale de `salida`.

    `G` inyecta `gm·(Vcp − Vcn)` en su pin `+`; con `+` en masa y `−` en el
    colector, la corriente `gm·vbe` sale del colector hacia el emisor.
    """
    circuito.add(Component("G1", "G", _q(gm, "S"), {"+": "0", "-": salida},
                           {"cp": control, "cn": "0"}))


@dataclass(frozen=True)
class Transistor:
    """Parásitos del híbrido-π (Ω y F; `None` = no está).

    `rpi` entre base y emisor, `ro` entre colector y emisor, `cpi` entre
    base y emisor y `cmu` entre base y colector. El emisor es la masa de
    señal del modelo.
    """

    rpi: Decimal | None = None
    ro: Decimal | None = None
    cpi: Decimal | None = None
    cmu: Decimal | None = None


def _parasitos(c: Circuit, transistor: Transistor | None) -> None:
    if transistor is None:
        return
    for valor, nombre in ((transistor.rpi, "rπ"), (transistor.ro, "ro"),
                          (transistor.cpi, "Cπ"), (transistor.cmu, "Cμ")):
        if valor is not None and valor <= 0:
            raise EntradaInvalida(f"{nombre} tiene que ser positivo")
    if transistor.rpi is not None:
        _comp(c, "R7", "R", transistor.rpi, "Ω", {"1": "b", "2": "0"})
    if transistor.ro is not None:
        _comp(c, "R8", "R", transistor.ro, "Ω", {"1": "c", "2": "0"})
    if transistor.cpi is not None:
        _comp(c, "C7", "C", transistor.cpi, "F", {"1": "b", "2": "0"})
    if transistor.cmu is not None:
        _comp(c, "C8", "C", transistor.cmu, "F", {"1": "b", "2": "c"})


def circuito_colpitts(osc: Oscilador, gm: Decimal, r: Decimal,
                      ic: Decimal | None = None,
                      transistor: Transistor | None = None) -> Circuit:
    """Pequeña señal del Colpitts con la convención del módulo."""
    v = _valores(osc)
    c = Circuit("colpitts-ps")
    # La condición inicial es una corriente en L con los condensadores
    # descargados: es la única coherente (L une b y c en continua).
    _comp(c, "L1", "L", v["L"], "H", {"1": "b", "2": "c"},
          None if ic is None else {"ic": _q(ic, "A")})
    _comp(c, "C2", "C", v["C2"], "F", {"1": "b", "2": "0"},
          None if ic is None else {"ic": _q(_CERO, "V")})
    _comp(c, "C1", "C", v["C1"], "F", {"1": "c", "2": "0"},
          None if ic is None else {"ic": _q(_CERO, "V")})
    _comp(c, "R1", "R", r, "Ω", {"1": "c", "2": "0"})
    _transconductancia(c, gm, "b", "c")
    _parasitos(c, transistor)
    return c


def circuito_hartley(osc: Oscilador, gm: Decimal, r: Decimal,
                     ic: Decimal | None = None,
                     transistor: Transistor | None = None) -> Circuit:
    """Pequeña señal del Hartley con el par acoplado en T."""
    v = _valores(osc)
    m = v.get("M", _CERO)
    c = Circuit("hartley-ps")
    # Sin mutuo, la toma es directamente el emisor (masa).
    toma = "x" if m != 0 else "0"
    # Condición inicial: corriente en L2 (la de la base), el resto en reposo.
    _comp(c, "L2", "L", v["L2"] + m, "H", {"1": "b", "2": toma},
          None if ic is None else {"ic": _q(ic, "A")})
    _comp(c, "L1", "L", v["L1"] + m, "H", {"1": "c", "2": toma},
          None if ic is None else {"ic": _q(_CERO, "A")})
    if m != 0:
        _comp(c, "L3", "L", -m, "H", {"1": "x", "2": "0"},
              None if ic is None else {"ic": _q(ic, "A")})
    _comp(c, "C1", "C", v["C"], "F", {"1": "b", "2": "c"},
          None if ic is None else {"ic": _q(_CERO, "V")})
    _comp(c, "R1", "R", r, "Ω", {"1": "c", "2": "0"})
    _transconductancia(c, gm, "b", "c")
    _parasitos(c, transistor)
    return c


def circuito_hartley_acoplado(osc: Oscilador, gm: Decimal, r: Decimal,
                              ic: Decimal | None = None,
                              transistor: Transistor | None = None) -> Circuit:
    """El Hartley con el par acoplado **sin inductancias negativas**.

    Equivalente exacto de `[[L2, M], [M, L1]]` para el transitorio de F8-L
    (que no tiene acoplamiento ni admite la `−M` del T): inductancia
    magnetizante `L2` en el devanado de la base, transformador ideal de
    relación `n = M/L2` y fuga `L1 − M²/L2` (≥ 0 porque `M² ≤ L1·L2`) en el
    del colector. Con `i_b` entrando en `b` y `i_c` saliendo por `c`:
    `v_b = L2·di_b/dt + M·di_c/dt` y `−v_c = M·di_b/dt + L1·di_c/dt`, que
    es el acoplamiento aditivo de la toma en el emisor.
    """
    v = _valores(osc)
    m = v.get("M", _CERO)
    if m == 0:
        return circuito_hartley(osc, gm, r, ic, transistor)
    l1, l2 = v["L1"], v["L2"]
    fuga = l1 - m * m / l2
    if fuga < 0:
        raise EntradaInvalida("M² > L1·L2: el acoplamiento no es físico")
    c = Circuit("hartley-acoplado")
    _comp(c, "L2", "L", l2, "H", {"1": "b", "2": "0"},
          None if ic is None else {"ic": _q(ic, "A")})
    # Secundario: de la toma (0) por la fuga hasta y; el transformador de y
    # a c con v(y) − v(c) = n·v(b). Con k = 1 no hay fuga y y es la toma.
    y = "y" if fuga > 0 else "0"
    c.add(Component("T1", "T", Quantity(m / l2, parse_unit("1")),
                    {"1": "b", "2": "0", "3": y, "4": "c"}, {}))
    if fuga > 0:
        _comp(c, "L1", "L", fuga, "H", {"1": "0", "2": "y"},
              None if ic is None else {"ic": _q(_CERO, "A")})
    _comp(c, "C1", "C", v["C"], "F", {"1": "b", "2": "c"},
          None if ic is None else {"ic": _q(_CERO, "V")})
    _comp(c, "R1", "R", r, "Ω", {"1": "c", "2": "0"})
    _transconductancia(c, gm, "b", "c")
    _parasitos(c, transistor)
    return c


def circuito_cristal(osc: Oscilador, terminales: str, rs: Decimal | None = None,
                     cl: Decimal | None = None) -> Circuit:
    """El resonador BVD con los terminales `abierto`, `corto` o `carga`."""
    v = _valores(osc)
    c = Circuit(f"cristal-{terminales}")
    a = "0" if terminales == "corto" else "a"
    _comp(c, "L1", "L", v["Ls"], "H", {"1": a, "2": "x"})
    if rs:
        _comp(c, "R1", "R", rs, "Ω", {"1": "x", "2": "y"})
        _comp(c, "C1", "C", v["Cs"], "F", {"1": "y", "2": "0"})
    else:
        _comp(c, "C1", "C", v["Cs"], "F", {"1": "x", "2": "0"})
    if terminales != "corto":
        _comp(c, "C2", "C", v["C0"], "F", {"1": a, "2": "0"})
    if terminales == "carga":
        _comp(c, "C3", "C", cl, "F", {"1": a, "2": "0"})
    return c


def _par_dominante(circuito: Circuit, escala: Decimal) -> tuple:
    """`(p, polos)`: el polo complejo de mayor parte real (Im > 0)."""
    polos = MnaS(circuito).polos(escala)
    complejos = [p for p in polos if p.im > 0]
    if not complejos:
        raise EntradaInvalida("el circuito no tiene un par de polos complejos")
    return max(complejos, key=lambda p: p.re), polos


def _transitorio(circuito: Circuit, nudo: str, f0: Decimal, ciclos: int,
                 por_ciclo: int) -> tuple:
    from academic_core.domain.engineering.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    h = _UNO / (f0 * Decimal(por_ciclo))
    # `tstop = N·h` exacto: F8-L absorbe el residuo de redondeo de la suma
    # de los pasos (antes tomaba un último paso de ~1e-50 s y Newton fallaba).
    res = solve_transient(circuito, TransientConfig(
        "TR", h * Decimal(ciclos * por_ciclo), h, h, h,
        Decimal("1e-6"), Decimal("1e-12"), False))
    if res.status != TransientStatus.COMPLETED:
        raise EntradaInvalida(f"el transitorio no terminó: {res.status.value}")
    t = res.times
    v = res.node_trajectory(nudo)
    f, _periodo, _cruces = _frecuencia_cruces(t, v)
    # Picos por ciclo: el primero tras el arranque frente al último.
    n = por_ciclo
    picos = [max(abs(x) for x in v[k:k + n]) for k in range(n, len(v) - n, n)]
    deriva = picos[-1] / picos[0] - _UNO if picos and picos[0] != 0 else None
    return f, deriva


def _f_de(p) -> Decimal:
    return p.im / (Decimal(2) * _PI)


def verifica_rf(osc: Oscilador, *, gm: Decimal | str | None = None,
                r: Decimal | str = "1000", ciclos: int = 12,
                por_ciclo: int = 400, transitorio: bool = True,
                rs: Decimal | str | None = None, cl: Decimal | str | None = None,
                pierce: tuple | None = None) -> VerificacionRF:
    """Contrasta un Colpitts, un Hartley o un cristal con el MNA y F8-L.

    - Colpitts/Hartley: `r` es la carga del modelo de pequeña señal (la
      frecuencia crítica no depende de ella; la `gm` crítica sí). Con `gm`
      se comprueba además el sentido del arranque.
    - Cristal: `rs` (Ω) para el `Q`, `cl` (F) para `fL` y `pierce =
      (C1, C2, R)` para la `gm` crítica del Pierce.
    """
    if not isinstance(osc, Oscilador):
        raise EntradaInvalida("se esperaba un Oscilador del dominio")
    if osc.tipo not in ("colpitts", "hartley", "cristal"):
        raise EntradaInvalida(
            f"la verificación de RF es para Colpitts, Hartley o cristal, no "
            f"para {osc.tipo}")
    w0 = Decimal(2) * _PI * osc.f0
    verificacion = []
    pasos = [("CLASSIFY", "verificación de RF", osc.tipo,
              f"fórmula = {osc.f0} Hz", "MNA en s y transitorio F8-L")]
    if osc.tipo == "cristal":
        return _verifica_cristal(osc, w0, verificacion, pasos, rs, cl, pierce)

    rd = Decimal(r)
    if rd <= 0:
        raise EntradaInvalida("R tiene que ser positiva")
    critica = osc.ganancia_minima / rd
    construye = circuito_colpitts if osc.tipo == "colpitts" else circuito_hartley
    p, _polos = _par_dominante(construye(osc, critica, rd), w0)
    re_rel = p.re / p.modulus()
    f_polos = _f_de(p)
    verificacion.append((
        "en la condición crítica el par dominante está sobre el eje jω",
        abs(re_rel) <= _TOL_EJE,
        f"Re(p)/|p| = {re_rel} con gm·R = {osc.ganancia_minima}"))
    verificacion.append((
        "la frecuencia natural coincide con la fórmula",
        abs(f_polos / osc.f0 - _UNO) <= _TOL_POLO,
        f"MNA: {f_polos} Hz; fórmula: {osc.f0} Hz"))
    pasos.append(("SOLVE", "MNA en s", "det(G + s·C) = 0",
                  f"p = {p.re} ± j{p.im} rad/s", "Durand-Kerner"))
    re_dado = None
    if gm not in (None, ""):
        gmd = Decimal(gm)
        if gmd <= 0:
            raise EntradaInvalida("gm tiene que ser positiva")
        pd, _pp = _par_dominante(construye(osc, gmd, rd), w0)
        re_dado = pd.re
        arranca = gmd * rd > osc.ganancia_minima
        verificacion.append((
            "el arranque que dice la condición es el que dan los polos",
            (pd.re > 0) == arranca,
            f"gm·R = {gmd * rd}; mínimo = {osc.ganancia_minima}; "
            f"Re(p) = {pd.re} rad/s"))
    f_tr = None
    deriva = None
    motivo = ""
    # Con M ≠ 0 el transitorio va por el modelo con transformador ideal
    # (F8-L no tiene acoplamiento ni admite la −M del equivalente en T): es
    # otro circuito exacto del mismo par, distinto del que dan los polos.
    construye_tr = circuito_hartley_acoplado if osc.tipo == "hartley" \
        else construye
    if transitorio:
        try:
            f_tr, deriva = _transitorio(
                construye_tr(osc, critica, rd, ic=Decimal("1e-6")), "b",
                osc.f0, ciclos, por_ciclo)
            verificacion.append((
                "el transitorio oscila a la frecuencia de la fórmula",
                abs(f_tr / osc.f0 - _UNO) <= _TOL_TRANSITORIO,
                f"cruces: {f_tr} Hz; trapezoidal con {por_ciclo} pasos por "
                "ciclo (error de fase ~ (ωh)²/12)"))
            verificacion.append((
                "en la condición crítica la amplitud se mantiene",
                deriva is not None and abs(deriva) <= Decimal("0.01"),
                f"pico final / pico inicial − 1 = {deriva}"))
            pasos.append(("VERIFY", "F8-L trapezoidal", f"{ciclos} ciclos",
                          f"f = {f_tr} Hz", "cruces por cero ascendentes"))
        except EntradaInvalida as exc:
            motivo = f"transitorio no disponible: {exc}"
            verificacion.append(("el transitorio terminó", False, motivo))
    return VerificacionRF(
        tipo=osc.tipo, f_formula=osc.f0, f_polos=f_polos, re_critico=re_rel,
        re_dado=re_dado, f_transitorio=f_tr, deriva_amplitud=deriva,
        verificacion=tuple(verificacion), pasos=tuple(pasos),
        convencion=_CONVENCION[osc.tipo], motivo=motivo)


def _verifica_cristal(osc, w0, verificacion, pasos, rs, cl, pierce):
    v = _valores(osc)
    fp_formula = osc.f0 * decimal_sqrt(_UNO + v["Cs"] / v["C0"])
    p_s, _ = _par_dominante(circuito_cristal(osc, "corto"), w0)
    p_p, _ = _par_dominante(circuito_cristal(osc, "abierto"), w0)
    fs_polos, fp_polos = _f_de(p_s), _f_de(p_p)
    verificacion.append((
        "fs es la frecuencia natural con los terminales en corto",
        abs(fs_polos / osc.f0 - _UNO) <= _TOL_POLO,
        f"MNA: {fs_polos} Hz; fórmula: {osc.f0} Hz"))
    verificacion.append((
        "fp es la frecuencia natural en circuito abierto",
        abs(fp_polos / fp_formula - _UNO) <= _TOL_POLO,
        f"MNA: {fp_polos} Hz; fórmula: {fp_formula} Hz"))
    fl_polos = q_polos = None
    if cl not in (None, ""):
        cld = Decimal(cl)
        if cld <= 0:
            raise EntradaInvalida("CL tiene que ser positiva")
        fl_formula = osc.f0 * decimal_sqrt(_UNO + v["Cs"] / (v["C0"] + cld))
        p_l, _ = _par_dominante(circuito_cristal(osc, "carga", cl=cld), w0)
        fl_polos = _f_de(p_l)
        verificacion.append((
            "fL es la frecuencia natural con la carga CL",
            abs(fl_polos / fl_formula - _UNO) <= _TOL_POLO,
            f"MNA: {fl_polos} Hz; fórmula: {fl_formula} Hz"))
    if rs not in (None, ""):
        rsd = Decimal(rs)
        if rsd <= 0:
            raise EntradaInvalida("Rs tiene que ser positiva")
        p_r, _ = _par_dominante(circuito_cristal(osc, "corto", rs=rsd), w0)
        q_polos = p_r.modulus() / (Decimal(2) * abs(p_r.re))
        q_formula = w0 * v["Ls"] / rsd
        verificacion.append((
            "el Q de los polos con Rs coincide con ωs·Ls/Rs",
            abs(q_polos / q_formula - _UNO) <= _TOL_POLO,
            f"|p|/(2|Re p|) = {q_polos}; ωs·Ls/Rs = {q_formula}"))
    gm_c = f_pierce = ppm = None
    motivo = ""
    if pierce is not None:
        gm_c, f_pierce, ppm, motivo = _pierce(osc, pierce, rs, w0)
        if gm_c is None:
            verificacion.append(("el Pierce tiene gm crítica", False, motivo))
        else:
            verificacion.append((
                "el Pierce oscila cerca de fL con CL = C1·C2/(C1+C2)",
                abs(ppm) <= Decimal(100),
                f"f = {f_pierce} Hz a gm crítica = {gm_c} S; desviación "
                f"frente a fL = {ppm} ppm (aproximación declarada, cota 100 ppm)"))
    pasos.append(("SOLVE", "MNA en s", "corto, abierto y carga",
                  f"fs = {fs_polos} Hz, fp = {fp_polos} Hz", "Durand-Kerner"))
    return VerificacionRF(
        tipo="cristal", f_formula=osc.f0, f_polos=fs_polos, fp_polos=fp_polos,
        fl_polos=fl_polos, q_polos=q_polos, gm_critica_pierce=gm_c,
        f_pierce=f_pierce, pierce_ppm=ppm, verificacion=tuple(verificacion),
        pasos=tuple(pasos), convencion=_CONVENCION["cristal"], motivo=motivo)


def _circuito_pierce(osc, c1, c2, r, rs, gm) -> Circuit:
    v = _valores(osc)
    c = Circuit("pierce-ps")
    _comp(c, "C1", "C", c1, "F", {"1": "a", "2": "0"})
    _comp(c, "C2", "C", c2, "F", {"1": "b", "2": "0"})
    _comp(c, "R1", "R", r, "Ω", {"1": "b", "2": "0"})
    _comp(c, "C3", "C", v["C0"], "F", {"1": "a", "2": "b"})
    _comp(c, "L1", "L", v["Ls"], "H", {"1": "a", "2": "x"})
    if rs:
        _comp(c, "R2", "R", rs, "Ω", {"1": "x", "2": "y"})
        _comp(c, "C4", "C", v["Cs"], "F", {"1": "y", "2": "b"})
    else:
        _comp(c, "C4", "C", v["Cs"], "F", {"1": "x", "2": "b"})
    # Inversor: la corriente gm·v(a) sale de la salida b.
    _transconductancia(c, gm, "a", "b")
    return c


def _pierce(osc, pierce, rs, w0) -> tuple:
    try:
        c1, c2, r = (Decimal(x) for x in pierce)
    except Exception as exc:  # noqa: BLE001 - se declara
        return None, None, None, f"Pierce: (C1, C2, R) no válidos: {exc}"
    if min(c1, c2, r) <= 0:
        return None, None, None, "Pierce: C1, C2 y R tienen que ser positivas"
    rsd = Decimal(rs) if rs not in (None, "") else None
    if rsd is None:
        return None, None, None, ("Pierce: sin Rs el resonador no tiene "
                                  "pérdidas y la gm crítica es cero")

    def re_max(gm):
        p, _ = _par_dominante(_circuito_pierce(osc, c1, c2, r, rsd, gm), w0)
        return p
    bajo, alto = Decimal("1e-9"), Decimal("1e-9")
    while re_max(alto).re < 0:
        alto *= 2
        if alto > Decimal(100):
            return None, None, None, "Pierce: no arranca con gm ≤ 100 S"
    if re_max(bajo).re >= 0:
        return None, None, None, "Pierce: arranca ya con gm = 1 nS"
    for _ in range(200):
        medio = (bajo + alto) / 2
        if re_max(medio).re < 0:
            bajo = medio
        else:
            alto = medio
        if alto - bajo <= Decimal("1e-30") * alto:
            break
    p = re_max(alto)
    f = _f_de(p)
    v = _valores(osc)
    cl = c1 * c2 / (c1 + c2)
    fl = osc.f0 * decimal_sqrt(_UNO + v["Cs"] / (v["C0"] + cl))
    return alto, f, (f / fl - _UNO) * Decimal(1_000_000), ""


_CONVENCION = {
    "colpitts": (
        "Pequeña señal: C2 entre base y emisor, C1 entre colector y emisor "
        "con la carga R, L entre base y colector y gm ideal (sin rπ ni ro). "
        "La condición gm·R = C2/C1 y f0 son exactas para este modelo; con un "
        "transistor real son aproximadas."),
    "hartley": (
        "Pequeña señal: L2 (+M) en la base, L1 (+M) en el colector, toma en "
        "el emisor, C entre base y colector, acoplamiento aditivo en T "
        "exacto y gm ideal. gm·R = (L1+M)/(L2+M) y f0 son exactas para este "
        "modelo."),
    "cristal": (
        "Modelo de Butterworth-Van Dyke: fs con terminales en corto, fp en "
        "abierto, fL con CL en paralelo con los terminales. El Pierce es un "
        "inversor gm con R de salida; su frecuencia frente a fL es una "
        "aproximación que se cuantifica en ppm."),
}
