# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.1): polo-cero arrastrable.

El §8.9.1 pide en el diagrama polo-cero la región de estabilidad y **arrastrar
polos** de modo que el Bode y la respuesta reaccionen. Este módulo es la parte
de dominio: el sistema ``H(s) = K·Π(s − zᵢ)/Π(s − pⱼ)`` con **polos y ceros
reales o en pares conjugados**, el movimiento de un polo (o cero) conservando
esa simetría, y sus respuestas — todas calculadas con el dominio de control
(``control.tf.ZPK``, ``control.response.step_response``: fracciones parciales
analíticas), no con un algoritmo nuevo.

Convenciones (declaradas):

* Polos y ceros son ``(re, im)`` en ``Decimal``. Un elemento con ``im = 0`` es
  real; los demás vienen **en pares conjugados** (se validan).
* **Ganancia**: ``K`` se elige para que ``H(0) = 1`` (ganancia en continua
  unidad) cuando no hay polo ni cero en el origen; si lo hay, ``K = 1``. Así
  mover un polo cambia la **forma** de la respuesta y no su escala.
* **Mover** un elemento real lo deja real (solo cambia ``re``); mover un
  elemento de un par complejo mueve su conjugado a la imagen especular, y el
  ``im`` se fuerza a ``> 0`` para el representante (el otro lleva ``−im``).
  Un par no puede volverse real arrastrándolo (no hay colisión automática).
* **Estable** = todos los polos con ``re < 0`` (estricto). Con un polo en
  ``re = 0`` se dice «marginal».
* Fase **desenvuelta** a lo largo de la rejilla de frecuencias.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

_PRECISION = 50
_TOL = Decimal("1e-30")


def _d(valor, nombre: str) -> Decimal:
    if isinstance(valor, bool) or isinstance(valor, float):
        raise EntradaInvalida(f"{nombre}: no se aceptan float; usa Decimal, int o texto")
    try:
        d = valor if isinstance(valor, Decimal) else Decimal(str(valor).strip().replace(",", "."))
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{nombre}: «{valor}» no es un número") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{nombre}: tiene que ser finito")
    return d


def _par(z, nombre: str) -> tuple:
    try:
        re, im = z
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida(f"{nombre}: tiene que ser un par (re, im)") from exc
    return (_d(re, f"{nombre}.re"), _d(im, f"{nombre}.im"))


def _valida_simetria(elementos: tuple, nombre: str) -> None:
    """Los complejos (im ≠ 0) tienen que venir en pares conjugados exactos."""
    pendientes = [e for e in elementos if e[1] != 0]
    while pendientes:
        re, im = pendientes.pop()
        conj = (re, -im)
        if conj not in pendientes:
            raise EntradaInvalida(
                f"{nombre}: {re}{'+' if im >= 0 else ''}{im}j no tiene su conjugado "
                "(un sistema real necesita pares conjugados)")
        pendientes.remove(conj)


@dataclass(frozen=True)
class SistemaPC:
    """Polos y ceros de un sistema real, con ``H(0) = 1`` si es posible."""

    polos: tuple
    ceros: tuple = ()

    def __post_init__(self) -> None:
        polos = tuple(_par(p, f"polo {i}") for i, p in enumerate(self.polos))
        ceros = tuple(_par(z, f"cero {i}") for i, z in enumerate(self.ceros))
        if not polos:
            raise EntradaInvalida("hace falta al menos un polo")
        if len(ceros) > len(polos):
            raise EntradaInvalida("sistema impropio: más ceros que polos")
        _valida_simetria(polos, "polos")
        _valida_simetria(ceros, "ceros")
        object.__setattr__(self, "polos", polos)
        object.__setattr__(self, "ceros", ceros)

    # -- propiedades ----------------------------------------------------------
    def estado(self) -> str:
        """``"estable"``, ``"marginal"`` o ``"inestable"``."""
        mayor = max(p[0] for p in self.polos)
        return "estable" if mayor < 0 else ("marginal" if mayor == 0 else "inestable")

    def ganancia(self) -> Decimal:
        """``K`` con ``H(0) = 1``; ``1`` si hay un polo o cero en el origen."""
        if any(e == (0, 0) or (e[0] == 0 and e[1] == 0) for e in (*self.polos, *self.ceros)):
            return Decimal(1)
        with localcontext() as ctx:
            ctx.prec = _PRECISION
            num = Decimal(1)
            usados = set()
            den = Decimal(1)
            for p in self.polos:
                if p[1] == 0:
                    den *= -p[0]
                elif p not in usados:
                    den *= p[0] ** 2 + p[1] ** 2
                    usados.add(p)
                    usados.add((p[0], -p[1]))
            usados = set()
            for z in self.ceros:
                if z[1] == 0:
                    num *= -z[0]
                elif z not in usados:
                    num *= z[0] ** 2 + z[1] ** 2
                    usados.add(z)
                    usados.add((z[0], -z[1]))
            return den / num

    def a_zpk(self):
        from academic_core.domain.circuits.control.tf import ZPK
        from academic_core.domain.circuits.math import DecimalComplex
        return ZPK(self.ganancia(),
                   tuple(DecimalComplex(*z) for z in self.ceros),
                   tuple(DecimalComplex(*p) for p in self.polos))

    # -- mover ----------------------------------------------------------------
    def mover(self, que: str, indice: int, re, im) -> "SistemaPC":
        """Un sistema nuevo con el polo/cero ``indice`` movido a ``(re, im)``."""
        if que not in ("polo", "cero"):
            raise EntradaInvalida("«polo» o «cero»")
        lista = list(self.polos if que == "polo" else self.ceros)
        if not 0 <= indice < len(lista):
            raise EntradaInvalida(f"no hay {que} {indice}")
        r, i = _d(re, "re"), _d(im, "im")
        viejo = lista[indice]
        if viejo[1] == 0:
            lista[indice] = (r, Decimal(0))
        else:
            i = abs(i)
            if i == 0:
                i = abs(viejo[1]) * Decimal("1e-3") or Decimal("1e-3")   # el par no colapsa a real
            conj = (viejo[0], -viejo[1])
            j = lista.index(conj, 0) if conj != viejo else None
            lista[indice] = (r, i if viejo[1] > 0 else -i)
            if j is not None:
                lista[j] = (r, -lista[indice][1])
        nuevos = tuple(lista)
        return replace(self, **({"polos": nuevos} if que == "polo" else {"ceros": nuevos}))


@dataclass(frozen=True)
class RespuestaFrecuencia:
    frecuencias: tuple             # Hz
    db: tuple
    fase_rad: tuple                # desenvuelta
    avisos: tuple = field(default_factory=tuple)


def bode(sistema: SistemaPC, frecuencias_hz) -> RespuestaFrecuencia:
    """``|H(j2πf)|`` en dB y fase desenvuelta, con ``ZPK.evaluate``."""
    from academic_core.domain.circuits.math import DecimalComplex
    zpk = sistema.a_zpk()
    dos_pi = Decimal("6.28318530717958647692528676655900576839433879875021")
    pi = dos_pi / 2
    db, fase = [], []
    previo = None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for f in frecuencias_hz:
            f = _d(f, "f")
            if f <= 0:
                raise EntradaInvalida("las frecuencias tienen que ser > 0")
            h = zpk.evaluate(DecimalComplex(Decimal(0), dos_pi * f))
            mod2 = h.re * h.re + h.im * h.im
            db.append(10 * mod2.log10() if mod2 > 0 else Decimal("-Infinity"))
            ang = _atan2(h.im, h.re)
            if previo is not None:
                while ang - previo > pi:
                    ang -= dos_pi
                while ang - previo < -pi:
                    ang += dos_pi
            previo = ang
            fase.append(ang)
    return RespuestaFrecuencia(tuple(_d(f, "f") for f in frecuencias_hz), tuple(db), tuple(fase))


def _atan2(y: Decimal, x: Decimal) -> Decimal:
    """``atan2`` del dominio matemático (sin ``float``)."""
    from academic_core.domain.circuits.math.trig import decimal_atan2
    return decimal_atan2(y, x)


def escalon(sistema: SistemaPC, tiempos) -> tuple:
    """La respuesta al escalón (fracciones parciales analíticas del dominio de
    control). Devuelve ``(tiempos, valores, etiquetas)``."""
    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.control.response import step_response
    from academic_core.domain.circuits.control.tf import zpk_to_tf
    try:
        h = zpk_to_tf(sistema.a_zpk())
        res = step_response(h, tuple(_d(t, "t") for t in tiempos))
    except ControlError as exc:
        raise EntradaInvalida(f"respuesta al escalón no disponible: {exc}") from exc
    return res.times, res.values, res.tags


def parsea(texto: str) -> tuple:
    """Polos o ceros de un texto (ver ``_parsea``); lo que no se entiende es
    ``EntradaInvalida``, nunca una excepción de ``Decimal``."""
    try:
        return _parsea(texto)
    except ArithmeticError as exc:      # exponentes fuera del rango de Decimal
        raise EntradaInvalida(f"número fuera de rango: {exc}") from exc


def _parsea(texto: str) -> tuple:
    """Lee polos o ceros de un texto: ``-10 -30+95.4j -2-3i`` (separados por
    espacios o punto y coma; la coma es el separador decimal, como en el resto
    de la interfaz). Cada complejo (``im ≠ 0``) añade su
    conjugado si no se escribió; los reales no se duplican. Devuelve una tupla
    de pares ``(re, im)`` con el conjugado justo después de su representante."""
    import re as _re
    salida: list = []
    for token in _re.split(r"[;\s]+", texto.strip().replace(",", ".")):
        if not token:
            continue
        m = _re.fullmatch(r"([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)?(?:([+-]\d*(?:\.\d+)?(?:[eE][+-]?\d+)?)[ij])?",
                          token.replace(" ", ""))
        solo_im = _re.fullmatch(r"([+-]?\d*(?:\.\d+)?(?:[eE][+-]?\d+)?)[ij]", token)
        if solo_im:
            parte = solo_im.group(1)
            par = (Decimal(0), Decimal(parte + "1" if parte in ("", "+", "-") else parte))
        elif m and m.group(0):
            par = (Decimal(m.group(1) or "0"),
                   Decimal((m.group(2) + "1") if m.group(2) in ("+", "-") else (m.group(2) or "0")))
        else:
            raise EntradaInvalida(f"«{token}» no es un polo o cero (ejemplos: -10, -3+4j)")
        if not par[0].is_finite() or not par[1].is_finite():
            raise EntradaInvalida(f"«{token}» no es finito")
        if par[1] < 0:
            if (par[0], -par[1]) in salida:
                continue                      # ya está como conjugado
            salida.extend([(par[0], -par[1]), par])
            continue
        if par[1] > 0:
            if par in salida:
                continue
            salida.extend([par, (par[0], -par[1])])
            continue
        salida.append(par)                # real: un polo doble se escribe dos veces
    return tuple(salida)
