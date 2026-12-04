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
from itertools import pairwise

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


def resolucion_para_mtbf(objetivo_s, tau, t_w, f_clk, f_dato) -> Decimal:
    """Inversa de :func:`mtbf`: el tiempo de resolución t_r con el que el MTBF vale
    ``objetivo_s``: t_r = τ·ln(MTBF·T_w·f_clk·f_dato). Si el objetivo se cumple sin tiempo de
    resolución, 0."""
    obj, tau, t_w = _d(objetivo_s, "objetivo"), _d(tau, "τ"), _d(t_w, "T_w")
    f_clk, f_dato = _d(f_clk, "f_clk"), _d(f_dato, "f_dato")
    with localcontext() as ctx:
        ctx.prec = 28
        x = obj * t_w * f_clk * f_dato
        return max(Decimal(0), tau * x.ln())


def mtbf_periodos(periodo_reloj, tau, t_w, intervalo_dato, t_resolucion=None) -> MTBF:
    """:func:`mtbf` con **periodos** en lugar de frecuencias: f_clk = 1/``periodo_reloj`` y
    f_dato = 1/``intervalo_dato`` (tiempo medio entre cambios de la entrada asíncrona).

    Sin ``t_resolucion`` se toma el periodo entero (modelo de un sincronizador de dos
    biestables sin lógica entre ellos en el que se desprecian tpd y setup, el de muchas
    transparencias: MTBF = (α·T/T0)·e^(T/τ) con α el intervalo y T0 la ventana)."""
    T = _d(periodo_reloj, "periodo del reloj")
    alfa = _d(intervalo_dato, "intervalo entre cambios del dato")
    tr = T if t_resolucion is None else t_resolucion
    with localcontext() as ctx:
        ctx.prec = 28
        return mtbf(tr, tau, t_w, 1 / T, 1 / alfa)


_SEGUNDOS = {"s": Decimal(1), "años": Decimal(365 * 24 * 3600)}


def periodo_para_mtbf(objetivo, tau, t_w, intervalo_dato, paso, unidad: str = "s",
                      maximo_pasos: int = 10**7) -> Decimal | None:
    """El menor periodo múltiplo de ``paso`` con MTBF ≥ ``objetivo`` en el modelo de
    :func:`mtbf_periodos` sin ``t_resolucion`` (todo el periodo resuelve). ``unidad`` del
    objetivo: «s» o «años» (de 365 días, como :attr:`MTBF.mtbf_anios`). ``None`` si ni con
    ``maximo_pasos`` pasos.

    MTBF(T) = (α·T/T0)·e^(T/τ) es estrictamente creciente en T > 0, así que basta una
    búsqueda binaria sobre el número de pasos (exacta en ``Decimal`` de 28 cifras)."""
    if unidad not in _SEGUNDOS:
        raise _bad("unidad del objetivo: «s» o «años»")
    obj = _d(objetivo, "objetivo") * _SEGUNDOS[unidad]
    h, t = _d(paso, "paso"), _d(tau, "τ")

    def cumple(n: int) -> bool:
        if n * h / t > 10_000:            # e^(10 000) supera cualquier objetivo útil
            return True
        return mtbf_periodos(n * h, t, t_w, intervalo_dato).mtbf_s >= obj

    if not cumple(maximo_pasos):
        return None
    lo, hi = 0, maximo_pasos              # cumple(hi); lo = 0 nunca (periodo nulo)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cumple(mid):
            hi = mid
        else:
            lo = mid
    return hi * h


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


# --- consecuencias de la metaestabilidad en un sincronizador (modelo discreto) ------------

MAX_FLANCOS = 64
MAX_TRAYECTORIAS = 4096


@dataclass(frozen=True)
class Sincronizado:
    flancos: tuple            # instantes de muestreo k·T
    ideal: str                # lo que capturaría un biestable sin ventana (valor en t⁻)
    violaciones: tuple        # índices de los flancos con un cambio del dato en la ventana
    trayectorias: tuple       # salidas posibles de la última etapa, una cadena por flanco
    metaestable: tuple        # con una etapa: flancos tras los que la salida puede estar
                              # metaestable cuando la lee la lógica siguiente


def sincronizador_posibles(inicial: int, cambios, periodo, flancos: int, etapas: int,
                           t_setup, t_hold) -> Sincronizado:
    """Salidas posibles de un sincronizador de ``etapas`` biestables D con un dato asíncrono.

    El dato vale ``inicial`` y cambia en los instantes ``cambios`` (estrictamente crecientes;
    cada uno invierte el valor). El reloj muestrea en k·``periodo`` (k = 1 … ``flancos``).
    Si el dato cambia dentro de la ventana (t − t_setup, t + t_hold) de un flanco, la primera
    etapa queda **metaestable** y se resuelve al valor viejo o al nuevo: no se sabe cuál.

    Supuesto (declarado): se resuelve antes de que la siguiente etapa la muestree; la
    probabilidad de que no ocurra es la del MTBF (:func:`mtbf_sincronizador`). Con ese
    supuesto la salida de una cadena de 2 o más etapas siempre es 0 o 1, y lo único incierto
    es **en qué flanco** aparece cada cambio. Con una sola etapa no hay tiempo de resolución:
    la lógica que lee la salida puede verla metaestable (``metaestable``).

    Se enumeran todas las resoluciones (hasta ``MAX_TRAYECTORIAS``). Las cadenas de
    ``trayectorias`` dan la salida de la última etapa justo después de cada flanco.
    """
    if inicial not in (0, 1) or isinstance(inicial, bool):
        raise _bad("valor inicial del dato: 0 o 1")
    T = _d(periodo, "periodo")
    ts, th = _d(t_setup, "t_setup", False), _d(t_hold, "t_hold", False)
    if isinstance(flancos, bool) or not isinstance(flancos, int) or not 1 <= flancos <= MAX_FLANCOS:
        raise _bad(f"entre 1 y {MAX_FLANCOS} flancos")
    if isinstance(etapas, bool) or not isinstance(etapas, int) or not 1 <= etapas <= 8:
        raise _bad("etapas entre 1 y 8")
    if ts + th >= T:
        raise _bad("t_setup + t_hold tiene que ser menor que el periodo")
    cs = [_d(c, "instante de cambio", False) for c in cambios]
    if any(b <= a for a, b in pairwise(cs)):
        raise _bad("los instantes de cambio tienen que ser estrictamente crecientes")

    def valor(t: Decimal, incluido: bool) -> int:
        n = sum(1 for c in cs if c < t or (incluido and c == t))
        return inicial ^ (n & 1)
    tiempos = tuple(T * k for k in range(1, flancos + 1))
    ideal, opciones, viol = [], [], []
    for k, t in enumerate(tiempos):
        antes = valor(t, False)
        ideal.append(antes)
        en_ventana = any(t - ts < c < t + th or c == t for c in cs)
        viejo, nuevo = valor(t - ts, True), valor(t + th, False)
        if en_ventana:
            viol.append(k)
            opciones.append(sorted({viejo, nuevo, antes}))
        else:
            opciones.append([antes])
    n_tray = 1
    for o in opciones:
        n_tray *= len(o)
        if n_tray > MAX_TRAYECTORIAS:
            raise _bad(f"más de {MAX_TRAYECTORIAS} salidas posibles: acorta la simulación")
    trays = set()

    def recorrer(k: int, elegidos: list) -> None:
        if k == flancos:
            reg = [0] * etapas            # todas las etapas empiezan a 0 (convenio)
            sal = []
            for v in elegidos:
                reg = [v] + reg[:-1]
                sal.append(str(reg[-1]))
            trays.add("".join(sal))
            return
        for v in opciones[k]:
            recorrer(k + 1, elegidos + [v])
    recorrer(0, [])
    meta = tuple(k for k in viol if len(opciones[k]) > 1) if etapas == 1 else ()
    return Sincronizado(tiempos, "".join(map(str, ideal)), tuple(viol),
                        tuple(sorted(trays)), meta)


# ---------------------------------------------------------------------------------------
# Resolución en tiempo continuo (modelo propio, sin caso oficial)
#
# Si el dato cambia a una distancia Δ = (instante del cambio − instante del flanco) con
# |Δ| < T0/2 (T0 = ventana de captura, la T_w de :func:`mtbf`), el biestable queda
# metaestable y tarda
#
#     t_res(Δ) = τ · ln(T0 / (2·|Δ|))
#
# en resolverse (además de su tcq); durante ese tiempo su salida vale X. Resuelve al valor
# **nuevo** si el dato cambió antes del flanco (Δ < 0) y al **viejo** si cambió después
# (Δ > 0); con Δ = 0 no se resuelve nunca. Fuera de la ventana no hay metaestabilidad.
#
# Por qué esta ley: si Δ es uniforme en (−T0/2, T0/2), P(t_res > t) = P(|Δ| < (T0/2)·e^(−t/τ))
# = e^(−t/τ), la ley exponencial de los libros. Con un cambio del dato uniforme en un periodo
# Tc, la probabilidad de que un flanco no se haya resuelto en t es (T0/Tc)·e^(−t/τ), y la tasa
# de fallos que resulta es exactamente 1/MTBF de :func:`mtbf` con T_w = T0. El modelo es, por
# tanto, una forma determinista de esa ley (cada Δ tiene **un** tiempo de resolución), no
# una descripción física del biestable: en un circuito real t_res depende además del ruido.
# ---------------------------------------------------------------------------------------


def _ds(x, que: str) -> Decimal:
    """Como :func:`_d` pero admite negativos (distancias con signo)."""
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal)):
        raise _bad(f"{que} tiene que ser exacto (entero, Decimal o texto), no {x!r}")
    try:
        d = Decimal(str(x).strip())
    except ArithmeticError:
        raise _bad(f"{que} «{x}» no es un número") from None
    if not d.is_finite():
        raise _bad(f"{que} tiene que ser finito")
    return d


@dataclass(frozen=True)
class Resolucion:
    delta: Decimal                  # instante del cambio − instante del flanco
    metaestable: bool               # |Δ| < T0/2
    t_resolucion: Decimal | None    # tiempo extra hasta resolverse; None: nunca (Δ = 0)
    valor: int | None               # al que resuelve; None si no resuelve


def resolucion(delta, tau, t0, viejo: int, nuevo: int) -> Resolucion:
    """Tiempo de resolución y valor final de un biestable cuyo dato pasa de ``viejo`` a
    ``nuevo`` a una distancia ``delta`` del flanco (negativa: antes del flanco)."""
    if viejo not in (0, 1) or nuevo not in (0, 1) or isinstance(viejo, bool) \
            or isinstance(nuevo, bool):
        raise _bad("valores viejo y nuevo: 0 o 1")
    d, tau, t0 = _ds(delta, "Δ"), _d(tau, "τ"), _d(t0, "T0")
    with localcontext() as ctx:
        ctx.prec = 28
        mitad = t0 / 2
        if abs(d) >= mitad:
            return Resolucion(d, False, Decimal(0), nuevo if d < 0 else viejo)
        if d == 0:
            return Resolucion(d, True, None, None)
        return Resolucion(d, True, tau * (mitad / abs(d)).ln(), nuevo if d < 0 else viejo)


def probabilidad_sin_resolver(t, tau, t0, periodo) -> Decimal:
    """P(un flanco sigue sin resolver t después) con el cambio del dato uniforme en un
    periodo: (T0/Tc)·e^(−t/τ). Requiere T0 ≤ Tc."""
    t, tau, t0, tc = _d(t, "t", False), _d(tau, "τ"), _d(t0, "T0"), _d(periodo, "periodo")
    if t0 > tc:
        raise _bad("la ventana T0 no puede ser mayor que el periodo")
    with localcontext() as ctx:
        ctx.prec = 28
        x = t / tau
        if x > 10_000:
            return Decimal(0)
        return t0 / tc * (-x).exp()


@dataclass(frozen=True)
class SincronizadoContinuo:
    tiempos: tuple[Decimal, ...]                  # flancos k·T (k = 1 … flancos)
    resoluciones: tuple[Resolucion | None, ...]   # None: ningún cambio en la ventana
    primera: str        # valor al que llega la 1.ª etapa tras cada flanco ("X": nunca)
    salida: str         # 2.ª etapa justo después de cada flanco ("X": muestreó sin resolver)
    fallos: tuple[int, ...]   # flancos (índice desde 0) cuya resolución no llega a tiempo


def sincronizador_continuo(inicial: int, cambios, periodo, flancos: int, tcq, t_setup,
                           tau, t0) -> SincronizadoContinuo:
    """Sincronizador de dos biestables D (mismo reloj, sin lógica entre ellos) con el modelo
    de resolución continuo de :func:`resolucion`.

    El dato vale ``inicial`` y cambia (invirtiéndose) en ``cambios``, estrictamente
    crecientes; el reloj sube en k·``periodo``. La primera etapa está lista en
    kT + tcq + t_res; la segunda la muestrea en (k+1)T y necesita el dato estable
    ``t_setup`` antes: si tcq + t_res > T − t_setup (o no se resuelve nunca) es un **fallo**
    y la segunda etapa da X (supuesto conservador: no se modela cómo se resuelve ella). Las
    dos etapas empiezan a 0 (convenio de :func:`sincronizador_posibles`). Como mucho un
    cambio en cada ventana (|Δ| < T0/2) y T0 < T."""
    if inicial not in (0, 1) or isinstance(inicial, bool):
        raise _bad("valor inicial del dato: 0 o 1")
    T, tcq, ts = _d(periodo, "periodo"), _d(tcq, "tcq", False), _d(t_setup, "t_setup", False)
    tau, t0 = _d(tau, "τ"), _d(t0, "T0")
    if isinstance(flancos, bool) or not isinstance(flancos, int) or not 1 <= flancos <= MAX_FLANCOS:
        raise _bad(f"entre 1 y {MAX_FLANCOS} flancos")
    if t0 >= T:
        raise _bad("la ventana T0 tiene que ser menor que el periodo")
    if tcq + ts >= T:
        raise _bad("tcq + t_setup tiene que ser menor que el periodo")
    cs = [_d(c, "instante de cambio", False) for c in cambios]
    if any(b <= a for a, b in pairwise(cs)):
        raise _bad("los instantes de cambio tienen que ser estrictamente crecientes")
    disponible = T - tcq - ts
    tiempos = tuple(T * k for k in range(1, flancos + 1))
    res, primera, fallos = [], [], []
    for k, t in enumerate(tiempos):
        dentro = [i for i, c in enumerate(cs) if abs(c - t) < t0 / 2]
        if len(dentro) > 1:
            raise _bad(f"más de un cambio del dato en la ventana del flanco {k + 1}")
        if dentro:
            i = dentro[0]
            viejo = inicial ^ (i & 1)
            r = resolucion(cs[i] - t, tau, t0, viejo, viejo ^ 1)
            res.append(r)
            primera.append("X" if r.valor is None else str(r.valor))
            if r.t_resolucion is None or r.t_resolucion > disponible:
                fallos.append(k)
        else:
            res.append(None)
            n = sum(1 for c in cs if c < t)
            primera.append(str(inicial ^ (n & 1)))
    salida = ["0"] + ["X" if k in fallos else primera[k] for k in range(flancos - 1)]
    return SincronizadoContinuo(tiempos, tuple(res), "".join(primera), "".join(salida),
                                tuple(fallos))
