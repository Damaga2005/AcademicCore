# SPDX-License-Identifier: MIT
"""Metaestabilidad, sincronizadores y cruce de dominios de reloj (§8.4).

Modelo de fallo (el habitual en los libros de diseño digital; los símbolos cambian de uno a
otro, aquí T_w es la ventana de captura y τ la constante de resolución del biestable):

    MTBF = e^(t_r / τ) / (T_w · f_clk · f_dato)

con t_r el tiempo de resolución disponible. Es un **modelo estadístico** con parámetros de
la hoja de datos (o medidos); su resultado es un orden de magnitud, no una garantía. Todo se
calcula en ``Decimal`` (28 cifras), en segundos y hercios.

Sincronizador de N biestables en cadena: cada etapa intermedia da un periodo menos su
retardo y el setup de la siguiente, t_r = (N − 1)·(T_clk − tpd − t_setup). Simplificación
declarada: ignora el desfase de reloj y la lógica entre etapas (no debería haberla).

:func:`cruces` dice qué conexiones registro → registro cruzan de un dominio de reloj a
otro (aviso de §8.4: con más de un reloj hay que sincronizar); no decide si el cruce está
bien sincronizado más que mirando si el destino es la primera etapa de una cadena de al
menos dos biestables sin lógica en medio.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal, localcontext

from academic_core.errors import ValidationError


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_METASTABILITY: {msg}")


def _d(x, que: str, positivo: bool = True) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal)):
        raise _bad(f"{que} tiene que ser exacto (entero, Decimal o texto), no {x!r}")
    try:
        d = Decimal(str(x).strip())
    except ArithmeticError:
        raise _bad(f"{que} «{x}» no es un número") from None
    if not d.is_finite() or d < 0 or (positivo and d == 0):
        raise _bad(f"{que} tiene que ser finito y {'> 0' if positivo else '≥ 0'}")
    return d


@dataclass(frozen=True)
class MTBF:
    t_resolucion: Decimal
    mtbf_s: Decimal
    exponente: Decimal          # t_r / τ
    tasa_capturas: Decimal      # T_w · f_clk · f_dato (por segundo)

    @property
    def mtbf_anios(self) -> Decimal:
        return self.mtbf_s / Decimal(365 * 24 * 3600)


def mtbf(t_resolucion, tau, t_w, f_clk, f_dato) -> MTBF:
    tr = _d(t_resolucion, "t_r", positivo=False)
    tau, t_w = _d(tau, "τ"), _d(t_w, "T_w")
    f_clk, f_dato = _d(f_clk, "f_clk"), _d(f_dato, "f_dato")
    with localcontext() as ctx:
        ctx.prec = 28
        x = tr / tau
        if x > 10_000:
            raise _bad("t_r/τ > 10 000: el MTBF no cabe en ningún número útil")
        tasa = t_w * f_clk * f_dato
        return MTBF(tr, x.exp() / tasa, x, tasa)


def resolucion_sincronizador(etapas: int, f_clk, tpd, t_setup) -> Decimal:
    if isinstance(etapas, bool) or not isinstance(etapas, int) or not 1 <= etapas <= 8:
        raise _bad("etapas entre 1 y 8")
    periodo = 1 / _d(f_clk, "f_clk")
    holgura = periodo - _d(tpd, "tpd", False) - _d(t_setup, "t_setup", False)
    if holgura < 0:
        raise _bad("el periodo no llega ni para tpd + setup: no hay tiempo de resolución")
    return (etapas - 1) * holgura


def mtbf_sincronizador(etapas: int, f_clk, f_dato, tpd, t_setup, tau, t_w) -> MTBF:
    return mtbf(resolucion_sincronizador(etapas, f_clk, tpd, t_setup), tau, t_w, f_clk, f_dato)


def etapas_necesarias(objetivo_s, f_clk, f_dato, tpd, t_setup, tau, t_w, maximo: int = 8
                      ) -> int | None:
    """Menor número de etapas con MTBF ≥ ``objetivo_s``; ``None`` si ni con ``maximo``."""
    obj = _d(objetivo_s, "objetivo")
    for n in range(2, maximo + 1):
        if mtbf_sincronizador(n, f_clk, f_dato, tpd, t_setup, tau, t_w).mtbf_s >= obj:
            return n
    return None


@dataclass(frozen=True)
class Cruce:
    origen: str
    destino: str
    de: str
    a: str
    sincronizado: bool


def cruces(reloj_de: Mapping[str, str], conexiones: Iterable[tuple[str, str, bool]]
           ) -> tuple[list[Cruce], list[str]]:
    """``reloj_de``: registro → nombre de su reloj. ``conexiones``: (origen, destino,
    directa) con ``directa`` = sin lógica combinacional entre medias. Devuelve los cruces y
    los avisos (varios dominios; cruces sin sincronizador de dos etapas)."""
    con = [(str(o), str(d), bool(x)) for o, d, x in conexiones]
    for o, d, _ in con:
        for r in (o, d):
            if r not in reloj_de:
                raise _bad(f"registro «{r}» sin reloj")
    sale: dict = {}
    for o, d, x in con:
        sale.setdefault(o, []).append((d, x))
    out, avisos = [], []
    dominios = sorted(set(reloj_de.values()))
    if len(dominios) > 1:
        avisos.append(f"{len(dominios)} dominios de reloj ({', '.join(dominios)}): los datos "
                      "que pasan de uno a otro necesitan sincronización")
    for o, d, x in con:
        if reloj_de[o] == reloj_de[d]:
            continue
        # sincronizado: la conexión es directa y el destino alimenta directamente a otro
        # registro de su mismo dominio (segunda etapa)
        seg = any(xx and reloj_de[dd] == reloj_de[d] for dd, xx in sale.get(d, []))
        c = Cruce(o, d, reloj_de[o], reloj_de[d], x and seg)
        out.append(c)
        if not c.sincronizado:
            avisos.append(f"{o} ({c.de}) → {d} ({c.a}) cruza de dominio sin sincronizador de "
                          "dos etapas")
    return out, avisos
