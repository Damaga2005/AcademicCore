# SPDX-License-Identifier: MIT
"""D maestro-esclavo de **puertas con retardo** (DL-8b) en el motor de eventos de DL-5, y su
ventana de setup/hold **exacta en ese modelo**.

Puertas (las de ``biestables.maestro_esclavo_d``): inversor de CLK (``inv``), inversor de D
(``invd``) y dos latches D de cuatro NAND (maestro ``g1``–``g4``, esclavo ``g5``–``g8``), cada
una con su retardo inercial (subida = bajada).

:func:`ventana_d_maestro_esclavo` da el setup y el hold mínimos para un flanco de subida:

- **Contextos**: antes del flanco D lleva estable mucho tiempo (todo asentado), así que el
  estado depende solo de (Q anterior, D anterior); D cambia una vez, al valor contrario. Son
  4 contextos; se prueban todos. Cambios múltiples de D cerca del flanco **no** se miran.
- **Por qué basta una rejilla**: todos los retardos (y el semiperiodo) son múltiplos de
  G = mcd de los retardos. Cada suceso del motor ocurre en x + (múltiplo de G) si lo causa el
  cambio de D en x, o en un múltiplo de G si lo causa el reloj; el orden entre ellos (y por
  tanto lo que filtra el retardo inercial) solo cambia cuando x pasa por un múltiplo de G.
  El resultado es constante en cada intervalo abierto (kG, (k+1)G): basta probar kG y
  kG + G/2. En kG exacto hay sucesos simultáneos y el resultado depende de su orden en la
  cola del motor (hasta el semiperiodo elegido lo cambia): por eso ese punto se declara
  aparte («> kG»).
- **Mínimo**: el menor punto m de la rejilla desde el que todos los puntos hasta ``maximo``
  capturan bien. Si m es un punto medio kG + G/2, el mínimo es «> kG» (en kG exacto el
  resultado depende de sucesos simultáneos); si m = kG, «≥ kG».

Límite: el resultado es exacto **para este modelo** (retardo inercial fijo, sin anchura
mínima aparte, sin metaestabilidad) y en [0, ``maximo``]; por encima de ``maximo`` se apoya en
las cotas suficientes (``cota_setup``, ``cota_hold``), comprobadas en la rejilla exhaustiva.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import gcd

from academic_core.domain.digital.mensajes import campo, con_detalle, registrar
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

PUERTAS = ("inv", "invd", "g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8")


#: textos del maestro-esclavo de puertas (DL-13 corte 20)
TEXTOS = {
    "me.e.puerta": "puerta desconocida «{k}» (son {lista})",
    "me.e.exacto": "retardo de {p}: un número exacto (entero, texto, Decimal o fracción), no {v}",
    "me.e.no_numero": "retardo de {p}: «{v}» no es un número",
    "me.e.positivo": "retardo de {p}: tiene que ser positivo",
    "me.e.maximo": "máximo: tiene que ser positivo",
    "me.e.tope": "ni en {tope} se captura bien: sube el máximo",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_SEQ: {msg}"), msg)


def _dec(x: Fraction) -> Decimal:
    return Decimal(x.numerator) / Decimal(x.denominator)


def _retardos(retardos) -> dict:
    out = {}
    for k in retardos:
        if k not in PUERTAS:
            raise _bad(_m("me.e.puerta", k=_campo(k), lista=", ".join(PUERTAS)))
    for p in PUERTAS:
        v = retardos.get(p, 1)
        if isinstance(v, bool) or not isinstance(v, (int, str, Decimal, Fraction)):
            raise _bad(_m("me.e.exacto", p=p, v=_campo(v, repr)))
        try:
            f = Fraction(str(v).strip()) if not isinstance(v, (int, Fraction)) else Fraction(v)
        except (ValueError, ZeroDivisionError):
            raise _bad(_m("me.e.no_numero", p=p, v=_campo(v))) from None
        if f <= 0:
            raise _bad(_m("me.e.positivo", p=p))
        out[p] = f
    return out


def simular(muestras, T, retardos, q0: int = 0, desfase_d=0) -> list[str]:
    """Las puertas en el motor de eventos, cada una con su retardo. D cambia en
    ``T·i + desfase_d`` y CLK a la mitad de cada muestra; Q se lee al final de cada una."""
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    r = _retardos(retardos)
    T = Fraction(str(T)) if not isinstance(T, Fraction) else T
    des = Fraction(str(desfase_d)) if not isinstance(desfase_d, Fraction) else desfase_d
    c = Circuito()
    ini = {"d": "U", "clk": "U", "nclk": 1, "dn": "U", "sm": 1, "rm": 1, "qm": q0,
           "qmn": 1 - q0, "ss": 1, "rs": 1, "q": q0, "qn": 1 - q0}
    for n, v in ini.items():
        c.red(n, str(v))
    for nm, idx in (("d", 0), ("clk", 1)):
        cam = []
        for i, m in enumerate(muestras):
            if not cam or cam[-1][1] != str(m[idx]):
                off = (T / 2 if nm == "clk" else des) if i else 0
                cam.append((_dec(T * i + off), str(m[idx])))
        c.estimulo(Estimulo("e" + nm, nm, tuple(cam)))
    puertas = (("inv", "NOT", ("clk",), "nclk"), ("invd", "NOT", ("d",), "dn"),
               ("g1", "NAND", ("d", "nclk"), "sm"), ("g2", "NAND", ("dn", "nclk"), "rm"),
               ("g3", "NAND", ("sm", "qmn"), "qm"), ("g4", "NAND", ("rm", "qm"), "qmn"),
               ("g5", "NAND", ("qm", "clk"), "ss"), ("g6", "NAND", ("qmn", "clk"), "rs"),
               ("g7", "NAND", ("ss", "qn"), "q"), ("g8", "NAND", ("rs", "q"), "qn"))
    for pid, tipo, ent, sal in puertas:
        d = _dec(r[pid])
        c.puerta(Puerta(pid, tipo, ent, sal, d, d))
    tr = Simulador(c).ejecutar(_dec(T * len(muestras)))
    return [tr.valor_en("q", _dec(T * (i + 1)) - Decimal("0.5")) for i in range(len(muestras))]


def cota_hold(retardos) -> Fraction:
    """Cota suficiente de hold: h ≥ inv (el maestro ya está cerrado)."""
    return _retardos(retardos)["inv"]


def cota_setup(retardos) -> Fraction:
    """Cota suficiente de setup: s ≥ máx(g1 + g3 + g4, invd + g2 + g4 + g3) − inv (el maestro
    se asienta, realimentación incluida, antes de que llegue CLK' = 0)."""
    r = _retardos(retardos)
    asentado = max(r["g1"] + r["g3"] + r["g4"], r["invd"] + r["g2"] + r["g4"] + r["g3"])
    return max(asentado - r["inv"], Fraction(0))


@dataclass(frozen=True)
class Ventana:
    setup: Fraction          # mínimo (ver ``setup_incluido``)
    setup_incluido: bool     # True: s ≥ setup; False: s > setup
    hold: Fraction
    hold_incluido: bool
    paso: Fraction           # G
    maximo: Fraction         # hasta dónde se barrió
    cota_setup: Fraction
    cota_hold: Fraction


def _mcd(vals) -> Fraction:
    den = 1
    for v in vals:
        den = den * v.denominator // gcd(den, v.denominator)
    g = 0
    for v in vals:
        g = gcd(g, int(v * den))
    return Fraction(g, den)


def semiperiodo(retardos) -> Fraction:
    """Semiperiodo de la prueba: holgado (4 veces la suma de retardos) y múltiplo de G."""
    r = _retardos(retardos)
    G = _mcd(list(r.values()))
    return (sum(r.values(), Fraction(0)) * 4 // G + 1) * G


def _captura(r, q0, d0, x, despues, semi) -> bool:
    """¿Captura bien con D cambiando ``x`` antes (setup) o después (hold) del flanco?"""
    d1 = 1 - d0
    T = 2 * semi
    des = semi + x if despues else semi - x
    q = simular([(d0, 0), (d1, 1)], T, r, q0, des)[-1]
    return q == str(d0 if despues else d1)


def ventana_d_maestro_esclavo(retardos=None, maximo=None) -> Ventana:
    """Setup y hold mínimos exactos (en el modelo de eventos) del D maestro-esclavo de
    puertas para el flanco de subida. ``maximo``: hasta dónde barrer (por defecto, la suma de
    los diez retardos, que supera las dos cotas)."""
    r = _retardos(retardos or {})
    total = sum(r.values(), Fraction(0))
    G = _mcd(list(r.values()))
    tope = Fraction(str(maximo)) if maximo is not None else total
    if tope <= 0:
        raise _bad(_m("me.e.maximo"))
    semi = semiperiodo(r)
    puntos = [k * G / 2 for k in range(int(tope / (G / 2)) + 1)]
    resultado = []
    for despues in (False, True):
        m = None
        for x in reversed(puntos):
            if not despues and x == 0:
                break                            # cambio en el mismo flanco: no es setup
            if all(_captura(r, q0, d0, x, despues, semi) for q0 in (0, 1) for d0 in (0, 1)):
                m = x
            else:
                break
        if m is None:
            raise _bad(_m("me.e.tope", tope=campo(tope)))
        incluido = (m / G).denominator == 1
        resultado.append((m if incluido else m - G / 2, incluido))
    (s, si), (h, hi) = resultado
    return Ventana(s, si, h, hi, G, tope, cota_setup(r), cota_hold(r))
