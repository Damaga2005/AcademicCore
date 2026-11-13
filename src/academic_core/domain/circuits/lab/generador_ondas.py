# SPDX-License-Identifier: MIT
"""CI-7 ola 32 (§8.10, «Generador de funciones»): las formas que faltaban.

El §8.10 pide «senoidal, cuadrada, triangular, diente de sierra, pulso, ruido,
arbitraria, *chirp*, AM/FM» con «offset, duty» y la «amplitud en Vpp o Vrms
declarada». Hasta esta ola el generador daba senoide, cuadrada, pulso y
continua, con el offset fijo a 0 y una «amplitud» sin convención.

Cada forma se traduce a una onda **del motor certificado** (``mna.transient``);
aquí no se genera ninguna muestra salvo en el *chirp* (ver abajo):

========================  ===================================================
forma                     onda del motor
========================  ===================================================
triangular                ``pwl`` periódico (``r = 0``): off → off+A en T/4,
                          off−A en 3T/4, off en T
diente de sierra          ``pwl`` periódico: off−A → off+A en (1−ρ)·T y
                          vuelta a off−A en T, con retorno ρ = 1/1000
                          (declarado; un retorno nulo no es una PWL válida)
ruido                     ``noise``: gaussiano blanco, σ = valor eficaz,
                          muestras cada ``1/(2·B)`` con la «frecuencia» B
                          como ancho de banda, sembrado
AM                        ``am``: A·(1 + m·sen 2πfₘt)·sen 2πf_c t, es decir
                          ``va = A·m``, ``oc = 1/m``
FM                        ``sffm``: off + A·sen(2πf_c t + β·sen 2πfₘt)
arbitraria                ``pwl`` leída de un CSV ``t, v`` (``onda_csv``)
chirp lineal              ``pwl`` muestreada (ver abajo)
========================  ===================================================

**Convención de amplitud** (declarada, §8.10): ``pico`` (A), ``pp`` (Vpp) o
``rms`` (Vrms). Vale para las formas simétricas alrededor del offset, con
``A = Vpp/2`` y ``A = Vrms·k``: k = √2 (senoide, FM, chirp), √3 (triangular y
diente de sierra; el retorno de 1/1000 cambia el eficaz del diente de sierra
en < 0,1 %, declarado). El ruido solo admite ``rms`` (σ: un gaussiano no
tiene pico). El AM solo ``pico`` (la amplitud de la portadora sin modular).

**Chirp**: el motor no tiene un tipo para él. Se muestrea como PWL con
``M = 64`` muestras por periodo local; el error de interpolar una senoide en
línea recta es ≤ A·(2π/M)²/8 ≈ 1,2·10⁻³·A (cota declarada, y comprobada en
las pruebas contra la forma cerrada). Se rehúsa por encima de
``MAX_PUNTOS_CHIRP`` puntos.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

FORMAS_EXTRA = ("triangular", "diente_sierra", "ruido", "am", "fm", "arbitraria", "chirp")
CONVENCIONES = ("pico", "pp", "rms")
RETORNO_SIERRA = Decimal("0.001")
MUESTRAS_POR_PERIODO_CHIRP = 64
MAX_PUNTOS_CHIRP = 20000
_PRECISION = 50

#: factor A = Vrms·k de cada forma simétrica
_K_RMS = {"triangular": 3, "diente_sierra": 3, "fm": 2, "chirp": 2, "sine": 2}


def _dec(valor, nombre: str, *, positivo=False, no_negativo=False) -> Decimal:
    if isinstance(valor, (bool, float)):
        raise EntradaInvalida(f"{nombre}: usa Decimal, int o texto (no float)")
    try:
        d = valor if isinstance(valor, Decimal) else Decimal(str(valor).strip().replace(",", "."))
    except Exception as exc:  # noqa: BLE001 — se traduce
        raise EntradaInvalida(f"{nombre}: «{valor}» no es un número") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{nombre}: tiene que ser finito")
    if positivo and not d > 0:
        raise EntradaInvalida(f"{nombre}: tiene que ser > 0")
    if no_negativo and d < 0:
        raise EntradaInvalida(f"{nombre}: tiene que ser ≥ 0")
    return d


def amplitud_pico(forma: str, amplitud, convencion: str) -> Decimal:
    """La amplitud de pico ``A`` a partir de lo escrito y su convención."""
    if convencion not in CONVENCIONES:
        raise EntradaInvalida(f"convención {convencion!r}: use {', '.join(CONVENCIONES)}")
    a = _dec(amplitud, "amplitud", no_negativo=True)
    if forma == "ruido":
        if convencion != "rms":
            raise EntradaInvalida("ruido: la amplitud es el valor eficaz σ (convención rms); "
                                  "un ruido gaussiano no tiene pico ni pico a pico")
        return a
    if forma == "am":
        if convencion != "pico":
            raise EntradaInvalida("AM: la amplitud es el pico de la portadora sin modular "
                                  "(convención pico)")
        return a
    if forma == "arbitraria":
        return a
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        if convencion == "pico":
            return a
        if convencion == "pp":
            return a / 2
        return a * Decimal(_K_RMS[forma]).sqrt()


def _v(valor):
    from academic_core.domain.circuits.units import Quantity, parse_unit
    return Quantity(valor, parse_unit("V"))


def onda_generador(forma: str, *, amplitud="1", convencion="pico", offset="0",
                   frecuencia="1000", moduladora=None, indice=None, semilla=1,
                   csv=None, f_final=None, duracion=None) -> dict:
    """La onda (``parameters["wave"]`` del motor) de una forma del generador."""
    if forma not in FORMAS_EXTRA:
        raise EntradaInvalida(f"forma {forma!r}: use {', '.join(FORMAS_EXTRA)}")
    if forma == "arbitraria":
        from academic_core.domain.circuits.circuits.sim_transitorio import onda_csv
        if not csv or not str(csv).strip():
            raise EntradaInvalida("arbitraria: pega o carga un CSV «t, v»")
        return onda_csv(str(csv), "V")
    a = amplitud_pico(forma, amplitud, convencion)
    off = _dec(offset, "offset")
    f = _dec(frecuencia, "frecuencia", positivo=True)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        t = 1 / f
        if forma == "triangular":
            puntos = ((Decimal(0), off), (t / 4, off + a), (3 * t / 4, off - a), (t, off))
            return {"type": "pwl", "points": tuple((x, _v(y)) for x, y in puntos),
                    "r": Decimal(0)}
        if forma == "diente_sierra":
            subida = (1 - RETORNO_SIERRA) * t
            puntos = ((Decimal(0), off - a), (subida, off + a), (t, off - a))
            return {"type": "pwl", "points": tuple((x, _v(y)) for x, y in puntos),
                    "r": Decimal(0)}
        if forma == "ruido":
            s = _dec(semilla, "semilla")
            if s != s.to_integral_value() or s < 0:
                raise EntradaInvalida("semilla: un entero ≥ 0")
            return {"type": "noise", "vo": _v(off), "na": _v(a), "nt": 1 / (2 * f),
                    "seed": s}
        if forma == "am":
            if off != 0:
                raise EntradaInvalida("AM: sin offset (la onda AM del motor no lo tiene)")
            fm = _dec(moduladora, "frecuencia moduladora", positivo=True)
            m = _dec(indice, "índice de modulación m", positivo=True)
            return {"type": "am", "va": _v(a * m), "oc": 1 / m, "fm": fm, "fc": f,
                    "td": Decimal(0)}
        if forma == "fm":
            fm = _dec(moduladora, "frecuencia moduladora", positivo=True)
            beta = _dec(indice, "índice de modulación β", no_negativo=True)
            return {"type": "sffm", "vo": _v(off), "va": _v(a), "fc": f, "mdi": beta,
                    "fs": fm}
        # chirp lineal f → f_final en ``duracion``
        f1 = _dec(f_final, "frecuencia final", positivo=True)
        tc = _dec(duracion, "duración", positivo=True)
        return _chirp(a, off, f, f1, tc)


def fase_chirp(f0: Decimal, f1: Decimal, tc: Decimal, t: Decimal) -> Decimal:
    """Fase en ciclos de un chirp lineal: f0·t + (f1 − f0)·t²/(2·tc)."""
    return f0 * t + (f1 - f0) * t * t / (2 * tc)


def _chirp(a, off, f0, f1, tc) -> dict:
    from academic_core.domain.circuits.math.trig import decimal_sin, make_context
    m = MUESTRAS_POR_PERIODO_CHIRP
    ciclos = (f0 + f1) / 2 * tc               # ciclos totales (fase final)
    n = int((ciclos * m).to_integral_value(rounding="ROUND_CEILING")) + 1
    if n + 1 > MAX_PUNTOS_CHIRP:
        raise EntradaInvalida(
            f"chirp: harían falta {n + 1} puntos (más de {MAX_PUNTOS_CHIRP}); "
            "acorta la duración o baja las frecuencias")
    # muestras uniformes en **fase** (M por ciclo), no en tiempo: así hay M
    # por periodo local también donde la frecuencia es alta
    ctx = make_context()
    dos_pi = 2 * Decimal("3.14159265358979323846264338327950288419716939937510")
    puntos = []
    for k in range(n + 1):
        fase = min(ciclos, Decimal(k) / m)
        t = _tiempo_de_fase(f0, f1, tc, fase)
        puntos.append((t, _v(off + a * decimal_sin(dos_pi * fase, ctx))))
        if fase == ciclos:
            break
    return {"type": "pwl", "points": tuple(puntos)}


def _tiempo_de_fase(f0, f1, tc, fase) -> Decimal:
    """Inversa de :func:`fase_chirp` en [0, tc] (raíz positiva de la cuadrática)."""
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        if f1 == f0:
            return fase / f0
        c = (f1 - f0) / (2 * tc)
        disc = f0 * f0 + 4 * c * fase
        return (-f0 + disc.sqrt()) / (2 * c) if disc >= 0 else tc


def con_onda(circuito, ref_fuente: str, onda: dict):
    """Una **copia** del circuito con ``onda`` en la fuente de tensión
    ``ref_fuente`` (el original no cambia). Se valida con el motor."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.transient import _validate_wave
    salida = Circuit(circuito.name)
    encontrada = False
    for c in circuito.components:
        if c.ref == ref_fuente:
            if c.type.upper() != "V":
                raise EntradaInvalida(f"{ref_fuente}: el generador da tensión; la fuente "
                                      "tiene que ser V")
            params = {k: v for k, v in (c.parameters or {}).items() if k != "wave"}
            params["wave"] = dict(onda)
            c = Component(c.ref, c.type, c.value, dict(c.pins), params, dict(c.metadata or {}))
            try:
                _validate_wave(c)
            except Exception as exc:  # noqa: BLE001 — el motor dice por qué
                raise EntradaInvalida(f"la onda no es válida para el motor: {exc}") from exc
            encontrada = True
        salida.add(c)
    if not encontrada:
        raise EntradaInvalida(f"no hay fuente {ref_fuente!r} en el circuito")
    return salida
