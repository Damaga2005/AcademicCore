# SPDX-License-Identifier: MIT
"""CI-6 §8.6 y §8.8: pequeña señal más allá del Bode de `corre("AC")`.

* **Zin(f)**: se **quita** la fuente de entrada y se mide la impedancia de
  puerto entre la entrada y el común (resto de fuentes anuladas).
* **Zout(f)**: impedancia de puerto entre la salida y el común con todas las
  fuentes anuladas (la entrada en corto si es de tensión).
  Segundo camino de las dos: `Z(s)` por **MNA simbólico** (CI-2, ola 13)
  evaluada en `s = jω`, fasor a fasor.
* **Métricas** de una respuesta `H(jω)` (§8.6, §8.9.4): ganancia en la
  primera frecuencia, `fc` (−3 dB respecto a la ganancia de referencia),
  ancho de banda (dos cruces de −3 dB alrededor del pico, o `fc` si es paso
  bajo), pico de resonancia y `Q = f_pico/BW`, frecuencia de ganancia unidad,
  `GBW = |H(f_ref)|·fc`, margen de fase y de ganancia (de una ganancia de
  lazo) y retardo de grupo `τg = −dφ/dω`. Cada cruce se **refina por
  bisección** en `log f` evaluando el motor de CA en frecuencias nuevas
  (`TOL_CRUCE` relativo), no interpolando entre los puntos del barrido.
* **Ganancia de lazo** con una **sonda de lazo** (fuente de tensión de 0 V
  insertada en el lazo, `+` hacia el lado que recibe la señal, B; `−` hacia
  el que la devuelve, A): inyección de tensión `Tv = −v_A/v_B`, de corriente
  `Ti = i_A/i_B` (corrientes que salen del nodo de la sonda hacia cada lado)
  y la combinación de **Tian/Middlebrook** `T = (Tv·Ti − 1)/(Tv + Ti + 2)`,
  exacta para un lazo unilateral aunque ningún lado tenga impedancia ideal.
* **`.tf`**: ganancia, `Rin` y `Rout` en continua (exactas, `H(s)` y `Z(s)`
  simbólicas en `s = 0`) y `H(s)` con sus polos y ceros.

Límites: el MNA simbólico tiene su tope de incógnitas (§4.11; `TOPE_MNA`) y
no admite dispositivos no lineales: fuera de alcance, el segundo camino se
declara no disponible y la medida no se sella. Las métricas suponen una
respuesta con un solo cruce de cada nivel en el intervalo barrido; si hay
varios se da el primero y se dice.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

TOL_CRUCE = Decimal("1e-10")
TOL_FASOR = Decimal("1e-9")
MAX_BISECCIONES = 200


def _hz(x):
    from academic_core.domain.circuits.units import Quantity, parse_unit
    return Quantity(Decimal(x), parse_unit("Hz"))


def _complejos(circuito: Circuit, definicion, freqs) -> list:
    from academic_core.domain.circuits.ac.response import frequency_response
    res = frequency_response(circuito, definicion, [_hz(f) for f in freqs])
    out = []
    for f, p in zip(freqs, res.points):
        v = None if p.value is None else p.value.value
        if v is None:
            raise InvarianteRota(f"AC en {f} Hz: {p.status.value} ({p.diagnostic})")
        out.append((Decimal(f), _a_decimal_complex(v)))
    return out


def _a_decimal_complex(v):
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    if isinstance(v, DecimalComplex):
        return v
    re, im = v.re, v.im
    return DecimalComplex(Decimal(re.numerator) / Decimal(re.denominator),
                          Decimal(im.numerator) / Decimal(im.denominator))


def _sin_fuente(circuito: Circuit, ref: str) -> Circuit:
    out = Circuit(f"{circuito.name}-{ref}")
    hallada = False
    for c in circuito.components:
        if c.ref.upper() == ref.upper():
            hallada = True
            continue
        out.add(c)
    if not hallada:
        raise EntradaInvalida(f"no hay fuente {ref!r} en el circuito")
    return out


def _evalua_jw(expr, f: Decimal):
    from academic_core.domain.circuits.circuits.simbolico import _sin_coaccion, evalua
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    from academic_core.domain.circuits.math.trig import decimal_pi
    w = 2 * decimal_pi() * f
    return evalua(expr, {"s": DecimalComplex(Decimal(0), w)}, convierte=_sin_coaccion)


def _cerca_c(a, b, tol=TOL_FASOR) -> bool:
    da = a.re - b.re
    di = a.im - b.im
    escala = max(abs(a.re), abs(a.im), abs(b.re), abs(b.im), Decimal("1e-30"))
    return max(abs(da), abs(di)) <= tol * escala


def _con_prueba(circuito: Circuit, nudo: str, comun: str) -> tuple:
    """Fuentes independientes anuladas (V en corto, I abierta) y 1 A de prueba
    entrando en `nodo`. (La «impedancia de puerto» del motor da la de la rama
    cuando una sola rama une los dos nodos: no es la vista desde el puerto.)"""
    from academic_core.domain.circuits.ac.impedance import deactivate_sources
    from academic_core.domain.circuits.units import Quantity, parse_unit
    out = Circuit(f"{circuito.name}+prueba")
    for c in deactivate_sources(circuito):
        out.add(c)
    usados = {c.ref.upper() for c in circuito.components}
    k = 9100
    while f"I{k}" in usados:
        k += 1
    ref = f"I{k}"
    out.add(Component(ref, "I", Quantity(Decimal(1), parse_unit("A")),
                      {"+": nudo, "-": comun}))
    return out, ref


def impedancia(circuito: Circuit, nudo: str, comun: str, freqs, *, quita: str | None = None):
    """Impedancia vista desde `(nodo, comun)` en cada frecuencia, con el segundo
    camino simbólico. `quita`: fuente que se retira antes (Zin)."""
    from academic_core.domain.circuits.ac.response import Endpoint, ResponseDefinition
    from academic_core.domain.circuits.circuits.mna_simbolico import equivalente_mna
    c = _sin_fuente(circuito, quita) if quita else circuito
    cp, ref = _con_prueba(c, nudo, comun)
    zs = _complejos(cp, ResponseDefinition("transfer", (Endpoint("current", branch=ref),
                                                        Endpoint("voltage", nudo, comun), ref)),
                    freqs)
    # la corriente de la fuente de prueba va de + a − por dentro: −1 A entra en `nodo`
    zs = [(f, -z) for f, z in zs]
    inf = equivalente_mna(c, nudo, comun, {})
    if inf is None or inf.estado != "SOLVED":
        return zs, "segundo camino no disponible (fuera del alcance del MNA simbólico)"
    for f, z in zs:
        r = _a_decimal_complex(_evalua_jw(inf.expresion, f))
        if not _cerca_c(z, r):
            raise InvarianteRota(f"Z en {f} Hz: motor {z} y MNA simbólico {r}")
    return zs, f"Z(s) = {inf.texto} por MNA simbólico en s = jω (todas las frecuencias)"


def transferencia(circuito: Circuit, fuente: str, entrada: str, salida: str, comun: str, freqs):
    from academic_core.domain.circuits.ac.response import Endpoint, ResponseDefinition
    d = ResponseDefinition("transfer", (Endpoint("voltage", entrada, comun),
                                        Endpoint("voltage", salida, comun), fuente))
    return [(f, v) for f, v in _complejos(circuito, d, freqs)]


# ----------------------------------------------------------- métricas ----

def _db(z) -> Decimal:
    m = z.modulus()
    if m <= 0:
        return Decimal("-Infinity")
    return Decimal(20) * Decimal(math.log10(float(m))) if m < Decimal("1e-300") else \
        Decimal(20) * (m.ln() / Decimal(10).ln())


def _fase_grados(z) -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_pi
    return z.phase() * 180 / decimal_pi()


def _biseca(fun, f_lo: Decimal, f_hi: Decimal, nivel: Decimal) -> Decimal:
    """Raíz de fun(f) − nivel en [f_lo, f_hi] por bisección en log f."""
    from academic_core.domain.circuits.circuits.sim_control import punto
    a, b = f_lo, f_hi
    ga = fun(a) - nivel
    for _ in range(MAX_BISECCIONES):
        punto("AC: bisección")
        if (b - a) <= TOL_CRUCE * a:
            break
        m = (a * b).sqrt()
        gm = fun(m) - nivel
        if gm == 0:
            return m
        if (gm < 0) == (ga < 0):
            a, ga = m, gm
        else:
            b = m
    return (a * b).sqrt()


def _maximo(fun, a: Decimal, b: Decimal) -> Decimal:
    """Máximo de fun en [a, b] por sección áurea en log f (unimodal)."""
    phi = (Decimal(5).sqrt() - 1) / 2
    la, lb = a.ln(), b.ln()
    c, d = lb - phi * (lb - la), la + phi * (lb - la)
    fc, fd = fun(c.exp()), fun(d.exp())
    for _ in range(MAX_BISECCIONES):
        if (lb - la) <= TOL_CRUCE:
            break
        if fc > fd:
            lb, d, fd = d, c, fc
            c = lb - phi * (lb - la)
            fc = fun(c.exp())
        else:
            la, c, fc = c, d, fd
            d = la + phi * (lb - la)
            fd = fun(d.exp())
    return ((la + lb) / 2).exp()


def _cruces(fs, ys, nivel):
    return [(fs[i - 1], fs[i]) for i in range(1, len(ys))
            if (ys[i - 1] - nivel) * (ys[i] - nivel) < 0 or ys[i] == nivel]


def metricas(evalua_h, freqs, *, es_lazo: bool = False) -> dict:
    """Métricas de `H(jω)`; `evalua_h(f) -> complejo` se usa para refinar."""
    freqs = [Decimal(f) for f in freqs]
    hs = [evalua_h(f) for f in freqs]
    mag = [_db(h) for h in hs]
    out: dict = {"ganancia_f0_db": mag[0], "f0": freqs[0]}

    def mag_de(f):
        return _db(evalua_h(f))
    k_pico = max(range(len(mag)), key=lambda i: mag[i])
    pico = mag[k_pico]
    ref = mag[0]
    avisos = []
    if k_pico not in (0, len(mag) - 1) and pico - ref > Decimal("0.01"):
        # el pico se refina por sección áurea en log f entre los vecinos de la rejilla
        f_pico = _maximo(mag_de, freqs[k_pico - 1], freqs[k_pico + 1])
        pico = mag_de(f_pico)
        out["pico_db"], out["f_pico"] = pico, f_pico
        nivel = pico - 3
        izq = _cruces(freqs[:k_pico + 1], mag[:k_pico + 1], nivel)
        der = _cruces(freqs[k_pico:], mag[k_pico:], nivel)
        if izq and der:
            fl = _biseca(mag_de, *izq[-1], nivel)
            fh = _biseca(mag_de, *der[0], nivel)
            out["f_baja_3db"], out["f_alta_3db"] = fl, fh
            out["bw"] = fh - fl
            out["q"] = out["f_pico"] / (fh - fl)
    if "bw" not in out:
        nivel = ref - 3
        cr = _cruces(freqs, mag, nivel)
        if cr:
            if len(cr) > 1:
                avisos.append(f"{len(cr)} cruces de −3 dB: se da el primero")
            fc = _biseca(mag_de, *cr[0], nivel)
            out["fc"] = fc
            out["bw"] = fc
            out["gbw"] = (Decimal(10) ** (ref / 20)) * fc
    c0 = _cruces(freqs, mag, Decimal(0))
    if c0:
        f1 = _biseca(mag_de, *c0[0], Decimal(0))
        out["f_ganancia_unidad"] = f1
        if es_lazo:
            fase = _fase_grados(evalua_h(f1))
            mf = 180 + fase
            while mf > 180:
                mf -= 360
            while mf <= -180:
                mf += 360
            out["margen_fase"] = mf
    if es_lazo:
        # margen de ganancia: donde la fase (desenvuelta) pasa por −180°
        fases = _desenvuelve([_fase_grados(h) for h in hs])
        cr = _cruces(freqs, fases, Decimal(-180))
        if cr:
            ref_fase = fases[freqs.index(cr[0][0])]

            def fase_de(f):
                # continuidad: el múltiplo de 360° más cercano a la fase desenvuelta
                # del extremo izquierdo del corchete (−180° es el corte de phase())
                p = _fase_grados(evalua_h(f))
                return p + 360 * round((ref_fase - p) / 360)
            f180 = _biseca(fase_de, *cr[0], Decimal(-180))
            out["f_fase_180"] = f180
            out["margen_ganancia_db"] = -mag_de(f180)
    if avisos:
        out["avisos"] = avisos
    return out


def cortes(evalua_h, freqs) -> dict:
    """Las frecuencias donde |H| cae a 1/√2 del máximo del barrido, a cada lado de él.

    ``{"max_db", "f_max"[, "inferior"][, "superior"][, "ancho"]}``: ``inferior`` es el corte de un paso alto,
    ``superior`` el de un paso bajo, y un paso banda tiene los dos. Si no hay corte en la banda, no sale."""
    freqs = [Decimal(f) for f in freqs]

    def mag_de(f):
        return _db(evalua_h(f))
    mag = [mag_de(f) for f in freqs]
    k = max(range(len(mag)), key=lambda i: mag[i])
    f_max, tope = freqs[k], mag[k]
    if 0 < k < len(mag) - 1 and max(tope - mag[k - 1], tope - mag[k + 1]) > Decimal("1e-6"):
        f_max = _maximo(mag_de, freqs[k - 1], freqs[k + 1])
        tope = max(tope, mag_de(f_max))
    out = {"max_db": tope, "f_max": f_max}
    nivel = tope - 10 * Decimal(2).log10()
    izq = _cruces(freqs[:k + 1], mag[:k + 1], nivel)
    der = _cruces(freqs[k:], mag[k:], nivel)
    if izq:
        out["inferior"] = _biseca(mag_de, *izq[-1], nivel)
    if der:
        out["superior"] = _biseca(mag_de, *der[0], nivel)
    if izq and der:
        out["ancho"] = out["superior"] - out["inferior"]
    return out


def _desenvuelve(fases):
    out = [fases[0]]
    for p in fases[1:]:
        d = p - out[-1]
        while d > 180:
            p -= 360
            d -= 360
        while d < -180:
            p += 360
            d += 360
        out.append(p)
    return out


def retardo_grupo(evalua_h, f: Decimal, rel: Decimal = Decimal("1e-6")) -> Decimal:
    """τg = −dφ/dω por diferencia central en f·(1 ± rel)."""
    from academic_core.domain.circuits.math.trig import decimal_pi
    f = Decimal(f)
    a, b = f * (1 - rel), f * (1 + rel)
    pa, pb = evalua_h(a).phase(), evalua_h(b).phase()
    d = pb - pa
    pi = decimal_pi()
    while d > pi:
        d -= 2 * pi
    while d < -pi:
        d += 2 * pi
    return -d / (2 * pi * (b - a))


# ----------------------------------------------------- ganancia de lazo ----

def ganancia_lazo(circuito: Circuit, sonda: str, freqs) -> list:
    """T(jω) por la sonda `sonda` (fuente V de 0 V en el lazo, `+` en B)."""
    from academic_core.domain.circuits.ac.response import Endpoint, ResponseDefinition
    from academic_core.domain.circuits.units import Quantity, parse_unit
    vp = next((c for c in circuito.components if c.ref.upper() == sonda.upper()), None)
    if vp is None or vp.type.upper() != "V":
        raise EntradaInvalida(f"la sonda de lazo {sonda!r} debe ser una fuente V del circuito")
    if vp.value is not None and vp.value.to_base() != 0:
        raise EntradaInvalida("la sonda de lazo debe valer 0 V (no altera el punto de trabajo)")
    b, a = vp.pins["+"], vp.pins["-"]
    gnd = "0" if "0" in circuito.nets else next(n for n in circuito.nets if n.upper() == "GND")
    # inyección de tensión: la sonda a 1 V, el resto anulado
    cv = Circuit(f"{circuito.name}+Tv")
    for c in circuito.components:
        if c.ref.upper() == sonda.upper():
            cv.add(Component(c.ref, "V", Quantity(Decimal(1), parse_unit("V")), dict(c.pins)))
        else:
            cv.add(c)
    tv = _complejos(cv, ResponseDefinition("transfer", (Endpoint("voltage", b, gnd),
                                                        Endpoint("voltage", a, gnd), vp.ref)),
                    freqs)
    # inyección de corriente: 1 A entrando en B, la sonda en corto (0 V)
    usados = {c.ref.upper() for c in circuito.components}
    k = 9000
    while f"I{k}" in usados:
        k += 1
    iz = f"I{k}"
    ci = Circuit(f"{circuito.name}+Ti")
    for c in circuito.components:
        ci.add(c)
    ci.add(Component(iz, "I", Quantity(Decimal(1), parse_unit("A")), {"+": b, "-": gnd}))
    ti = _complejos(ci, ResponseDefinition("transfer", (Endpoint("current", branch=iz),
                                                        Endpoint("current", branch=vp.ref), iz)),
                    freqs)
    out = []
    for (f, rv), (_f, ri) in zip(tv, ti):
        # rv = v_A/v_B → Tv = −v_A/v_B. ri = i(sonda)/lectura(I_z); la lectura de
        # una fuente I es −(lo que entrega), así que i(sonda) por amperio inyectado
        # es r = −ri. i(sonda) va de + a − dentro de la sonda (de B hacia A):
        # i_A (sale del nodo hacia A) = r; i_B (hacia B) = 1 − r. Ti = i_A/i_B
        Tv = -rv
        r = -ri
        if (1 - r).modulus() == 0:
            # lado A ideal (fuente de tensión): i_B = 0, Ti → ∞ y T → Tv
            out.append((f, Tv, Tv, None))
            continue
        Ti = r / (1 - r)
        T = (Tv * Ti - 1) / (Tv + Ti + 2)
        out.append((f, T, Tv, Ti))
    return out


# --------------------------------------------------------------- .tf ----

def tf_continua(circuito: Circuit, fuente: str, entrada: str, salida: str,
                comun: str) -> dict:
    """Ganancia, Rin y Rout en continua por el OP sellado de CI-1 (exacto, en
    fracciones), sin el MNA simbólico: para circuitos cuya H(s) no es racional
    (líneas de transmisión, CI-6). Rin: sin la fuente y 1 A de prueba en la
    entrada; Rout: fuentes anuladas y 1 A de prueba en la salida."""
    from fractions import Fraction

    from academic_core.domain.circuits.circuits.solver import resolver_dc

    def v(c, n):
        sol = resolver_dc(c).solucion.tensiones
        return Fraction(sol.get(n, 0)) - Fraction(sol.get(comun, 0)) if n != comun \
            else Fraction(0)
    ve, vs = v(circuito, entrada), v(circuito, salida)
    rin = v(_con_prueba(_sin_fuente(circuito, fuente), entrada, comun)[0], entrada)
    rout = v(_con_prueba(circuito, salida, comun)[0], salida)
    return {"ganancia_dc": vs / ve if ve != 0 else None, "rin_dc": rin, "rout_dc": rout}


def tf(circuito: Circuit, fuente: str, entrada: str, salida: str, comun: str) -> dict:
    """§8.8 `.tf`: ganancia, Rin y Rout en continua (exactas) y H(s) con polos/ceros."""
    from academic_core.domain.circuits.circuits.control_bridge import circuito_a_transferencia
    from academic_core.domain.circuits.circuits.mna_simbolico import (
        equivalente_mna, transferencia_mna,
    )
    from academic_core.domain.circuits.circuits.sim_control import memo, punto
    from academic_core.domain.circuits.circuits.simbolico import evalua

    def paso(nombre, fn):
        # §8.1/§8.2: un punto de control entre las cuatro resoluciones simbólicas y,
        # con una memoria activa (`simulacion._tf`), reanudar no repite las hechas
        def calcula():
            punto(f".tf: {nombre}")
            return fn()
        return memo(lambda: (".tf", nombre), calcula)
    h = paso("H(s)", lambda: transferencia_mna(circuito, entrada, salida, comun, {}))
    zin = paso("Zin(s)", lambda: equivalente_mna(_sin_fuente(circuito, fuente), entrada,
                                                 comun, {}))
    zout = paso("Zout(s)", lambda: equivalente_mna(circuito, salida, comun, {}))
    for nombre, inf in (("H(s)", h), ("Zin(s)", zin), ("Zout(s)", zout)):
        if inf is None or inf.estado != "SOLVED":
            raise EntradaInvalida(f".tf: {nombre} fuera del alcance del MNA simbólico")

    def en0(expr):
        try:
            return evalua(expr, {"s": Fraction(0)})
        except ZeroDivisionError:
            return None                      # polo en el origen: infinita en continua
    puente = paso("polos y ceros", lambda: circuito_a_transferencia(circuito, entrada, salida,
                                                                    comun))
    return {"ganancia_dc": en0(h.expresion), "rin_dc": en0(zin.expresion),
            "rout_dc": en0(zout.expresion), "h_s": h.texto, "zin_s": zin.texto,
            "zout_s": zout.texto,
            "polos": tuple(puente.polos) if puente.estado == "SOLVED" else None,
            "ceros": tuple(puente.ceros) if puente.estado == "SOLVED" else None}


# ------------------------------------------- §8.6 modelo π frente al dispositivo ----

#: tolerancia de §8.6: «modelo π (M2) vs. AC con el dispositivo completo (< 2 % en MF)»
TOL_PI = Decimal("0.02")


def contrasta_hibrido_pi(circuito: Circuit, entrada: str, salida: str, f) -> dict:
    """§8.6: la ganancia `V(salida)/V(entrada)` a `f` (frecuencia media) por el
    **modelo π de libro** frente a la del **dispositivo completo** linealizado.

    * Dispositivo completo: `ac.small_signal.solve_small_signal_ac` (jacobiano
      del modelo de Ebers-Moll del motor en su punto Q).
    * Modelo π: con el punto Q del OP no lineal (`sim_op`), cada BJT pasa a
      `rπ = Bf/gm` entre base y emisor y `gm·vbe` de colector a emisor, con
      `gm = |IC|/(Nf·Vt)` (la fórmula del libro, sin las corrientes inversas
      ni el término de recombinación del modelo); las fuentes de continua a
      tierra AC (V a 0 V, I abiertas), la fuente con `ac_mag` vale su amplitud;
      se resuelve con el motor de CA lineal (`ac.response`).
    Devuelve las dos ganancias y la diferencia relativa de módulo; si pasa del
    2 % se rehúsa (`InvarianteRota`): el π no vale en ese punto (p. ej. un BJT
    fuera de activa). Solo BJT (D, M y J no se sustituyen aquí)."""
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.circuits.pasos import Traza
    from academic_core.domain.circuits.circuits.sim_op import op_no_lineal
    from academic_core.domain.circuits.units import Quantity, parse_unit
    tipos = {c.type.upper() for c in circuito.components}
    if "Q" not in tipos or tipos & {"D", "M", "J"}:
        raise EntradaInvalida("contraste π: circuitos con BJT y sin D, M ni J")
    fq = _hz(f)
    ss = solve_small_signal_ac(circuito, fq)
    if ss.status != ACStatus.SOLVED:
        raise InvarianteRota(f"contraste π: pequeña señal del dispositivo: {ss.status}")
    v = {nv.node: nv.phasor for nv in ss.node_voltages}

    def fasor(n):
        z = v.get(n)
        return complex(0) if z is None else complex(float(z.re), float(z.im))
    if fasor(entrada) == 0:
        raise EntradaInvalida(f"contraste π: V({entrada}) = 0 en alterna")
    completo = fasor(salida) / fasor(entrada)
    # punto Q por el OP no lineal (C abiertos, L en corto)
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    dc = Circuit(circuito.name + "-dc")
    for c in dc_equivalent(circuito).components:
        if c.type.upper() in ("V", "I") and "ac_mag" in (c.parameters or {}):
            c = Component(c.ref, c.type, c.value, dict(c.pins),
                          {k: x for k, x in c.parameters.items()
                           if k not in ("ac_mag", "ac_phase")}, dict(c.metadata or {}))
        dc.add(c)
    s0 = op_no_lineal(dc, {}, Traza())[0]
    pi = Circuit(circuito.name + "-pi")
    datos = {}
    usadas = {c.ref.upper() for c in circuito.components}

    def libre(letra: str) -> str:
        k = 9000
        while f"{letra}{k}" in usadas:
            k += 1
        usadas.add(f"{letra}{k}")
        return f"{letra}{k}"
    for c in circuito.components:
        t = c.type.upper()
        par = dict(c.parameters or {})
        if t == "Q":
            d = s0.dispositivos[c.ref]
            if d["region"] != "activa":
                raise InvarianteRota(f"contraste π: {c.ref} en {d['region']}, no en activa")
            nf, vt, bf = par["Nf"].to_base(), par["Vt"].to_base(), par["Bf"].to_base()
            gm = abs(d["Ic"]) / (nf * vt)
            rpi = bf / gm
            b, e, cc = c.pins["B"], c.pins["E"], c.pins["C"]
            pi.add(Component(libre("R"), "R", Quantity(rpi, parse_unit("ohm")),
                             {"1": b, "2": e}))
            pi.add(Component(libre("G"), "G", Quantity(gm, parse_unit("S")),
                             {"+": e, "-": cc}, {"cp": b, "cn": e}))
            datos[c.ref] = {"gm": gm, "rpi": rpi, "Ic": d["Ic"]}
        elif t in ("V", "I") and "ac_mag" in par:
            amp = par["ac_mag"]
            pi.add(Component(c.ref, t, amp, dict(c.pins),
                             {k: x for k, x in par.items() if k not in ("ac_mag", "ac_phase")},
                             dict(c.metadata or {})))
            fuente = c.ref
        elif t == "V":
            pi.add(Component(c.ref, "V", Quantity(Decimal(0), parse_unit("V")), dict(c.pins)))
        elif t == "I":
            continue
        else:
            pi.add(c)
    if "fuente" not in locals():
        raise EntradaInvalida("contraste π: ninguna fuente lleva ac_mag")
    (_f, hz), = transferencia(pi, fuente, entrada, salida, "0", [fq.to_base()])
    z = _a_decimal_complex(hz)
    modelo = complex(float(z.re), float(z.im))
    rel = abs(abs(modelo) - abs(completo)) / abs(completo)
    out = {"completo": completo, "pi": modelo, "rel": rel, "dispositivos": datos,
           "f": fq.to_base()}
    if rel > float(TOL_PI):
        raise InvarianteRota(f"contraste π: |Av| difiere {rel:.3%} (> {TOL_PI:%}) entre el "
                             "modelo π y el dispositivo completo")
    return out



__all__ = ["impedancia", "transferencia", "metricas", "retardo_grupo", "cortes", "ganancia_lazo",
           "tf", "TOL_CRUCE", "contrasta_hibrido_pi", "TOL_PI"]
