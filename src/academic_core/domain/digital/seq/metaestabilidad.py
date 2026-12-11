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

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

#: textos de la metaestabilidad y los sincronizadores (DL-13 corte 20)
TEXTOS = {
    "meta.e.tau_y_pendiente": "da τ o la pendiente 1/τ, no los dos",
    "meta.e.falta_tau": "falta τ (o la pendiente 1/τ)",
    "meta.e.no_cabe": "t_r/τ > 10 000: el MTBF no cabe en ningún número útil",
    "meta.e.unidad": "unidad del objetivo: «s» o «años»",
    "meta.e.etapas": "etapas entre 1 y 8",
    "meta.e.sin_resolucion": "el periodo no llega ni para tpd + setup: no hay tiempo de resolución",
    "meta.e.medidas": "las dos medidas tienen que ser a tiempos distintos",
    "meta.e.crecer": "el MTBF tiene que crecer con el tiempo de espera",
    "meta.e.fuera_rango": "t₂/τ > 10 000: fuera de rango",
    "meta.e.inicial": "valor inicial del dato: 0 o 1",
    "meta.e.ventana_periodo": "t_setup + t_hold tiene que ser menor que el periodo",
    "meta.e.crecientes": "los instantes de cambio tienen que ser estrictamente crecientes",
    "meta.e.viejo_nuevo": "valores viejo y nuevo: 0 o 1",
    "meta.e.t0_mayor": "la ventana T0 no puede ser mayor que el periodo",
    "meta.e.t0_menor": "la ventana T0 tiene que ser menor que el periodo",
    "meta.e.tcq_periodo": "tcq + t_setup tiene que ser menor que el periodo",
    "meta.e.exacto": "{que} tiene que ser exacto (entero, Decimal o texto), no {x}",
    "meta.e.no_numero": "{que} «{x}» no es un número",
    "meta.e.positivo": "{que} tiene que ser finito y > 0",
    "meta.e.no_negativo": "{que} tiene que ser finito y ≥ 0",
    "meta.e.finito": "{que} tiene que ser finito",
    "meta.e.sin_reloj": "registro «{r}» sin reloj",
    "meta.e.flancos": "entre 1 y {n} flancos",
    "meta.e.trayectorias": "más de {n} salidas posibles: acorta la simulación",
    "meta.e.dos_cambios": "más de un cambio del dato en la ventana del flanco {k}",
    "meta.dominios": "{n} dominios de reloj ({lista}): los datos que pasan de uno a otro "
                     "necesitan sincronización",
    "meta.cruce": "{o} ({de}) → {d} ({a}) cruza de dominio sin sincronizador de dos etapas",
    "meta.que.periodo_reloj": "periodo del reloj",
    "meta.que.intervalo": "intervalo entre cambios del dato",
    "meta.que.objetivo": "objetivo",
    "meta.que.paso": "paso",
    "meta.que.periodo": "periodo",
    "meta.que.instante": "instante de cambio",
    "meta.que.pendiente": "pendiente 1/τ",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_METASTABILITY: {msg}"), msg)


def _d(x, que: str, positivo: bool = True) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal)):
        raise _bad(_m("meta.e.exacto", que=que, x=_campo(x, repr)))
    try:
        d = Decimal(str(x).strip())
    except ArithmeticError:
        raise _bad(_m("meta.e.no_numero", que=que, x=_campo(x))) from None
    if not d.is_finite() or d < 0 or (positivo and d == 0):
        raise _bad(_m("meta.e.positivo" if positivo else "meta.e.no_negativo", que=que))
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


def _tau(tau, pendiente, tr: Decimal) -> Decimal | None:
    """τ, o 1/``pendiente`` (la constante «T» de algunas hojas de datos, en 1/s: la pendiente
    de ln MTBF frente al tiempo de espera). Exactamente uno de los dos, salvo con t_r = 0, en
    que τ no interviene y puede faltar."""
    if tau is not None and pendiente is not None:
        raise _bad(_m("meta.e.tau_y_pendiente"))
    if tau is None and pendiente is None:
        if tr == 0:
            return None
        raise _bad(_m("meta.e.falta_tau"))
    if tau is not None:
        return _d(tau, "τ")
    with localcontext() as ctx:
        ctx.prec = 28
        return 1 / _d(pendiente, _m("meta.que.pendiente"))


def mtbf(t_resolucion, tau, t_w, f_clk, f_dato, *, pendiente=None) -> MTBF:
    tr = _d(t_resolucion, "t_r", positivo=False)
    tau = _tau(tau, pendiente, tr)
    t_w = _d(t_w, "T_w")
    f_clk, f_dato = _d(f_clk, "f_clk"), _d(f_dato, "f_dato")
    with localcontext() as ctx:
        ctx.prec = 28
        x = Decimal(0) if tau is None else tr / tau
        if x > 10_000:
            raise _bad(_m("meta.e.no_cabe"))
        tasa = t_w * f_clk * f_dato
        return MTBF(tr, x.exp() / tasa, x, tasa)


def resolucion_para_mtbf(objetivo_s, tau, t_w, f_clk, f_dato) -> Decimal:
    """Inversa de :func:`mtbf`: el tiempo de resolución t_r con el que el MTBF vale
    ``objetivo_s``: t_r = τ·ln(MTBF·T_w·f_clk·f_dato). Si el objetivo se cumple sin tiempo de
    resolución, 0."""
    obj, tau, t_w = _d(objetivo_s, _m("meta.que.objetivo")), _d(tau, "τ"), _d(t_w, "T_w")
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
    T = _d(periodo_reloj, _m("meta.que.periodo_reloj"))
    alfa = _d(intervalo_dato, _m("meta.que.intervalo"))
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
        raise _bad(_m("meta.e.unidad"))
    obj = _d(objetivo, _m("meta.que.objetivo")) * _SEGUNDOS[unidad]
    h, t = _d(paso, _m("meta.que.paso")), _d(tau, "τ")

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
        raise _bad(_m("meta.e.etapas"))
    periodo = 1 / _d(f_clk, "f_clk")
    holgura = periodo - _d(tpd, "tpd", False) - _d(t_setup, "t_setup", False)
    if holgura < 0:
        raise _bad(_m("meta.e.sin_resolucion"))
    return (etapas - 1) * holgura


def mtbf_sincronizador(etapas: int, f_clk, f_dato, tpd, t_setup, tau, t_w, *,
                       pendiente=None) -> MTBF:
    return mtbf(resolucion_sincronizador(etapas, f_clk, tpd, t_setup), tau, t_w, f_clk, f_dato,
                pendiente=pendiente)


@dataclass(frozen=True)
class Ajuste:
    pendiente: Decimal     # 1/τ, en 1/s
    tau: Decimal
    t_w: Decimal           # ventana (la «T0» de la hoja de datos), en s


def ajustar_mtbf(t1, mtbf1, t2, mtbf2, f_clk, f_dato) -> Ajuste:
    """Constantes τ y T_w del modelo de :func:`mtbf` a partir de **dos medidas** (tiempo de
    espera t_i, MTBF_i) con las mismas frecuencias, como se caracteriza un biestable real:
    1/τ = (ln MTBF₂ − ln MTBF₁)/(t₂ − t₁) y T_w = e^(t₂/τ)/(MTBF₂·f_clk·f_dato)."""
    a, b = _d(t1, "t₁", False), _d(t2, "t₂", False)
    m1, m2 = _d(mtbf1, "MTBF₁"), _d(mtbf2, "MTBF₂")
    f_clk, f_dato = _d(f_clk, "f_clk"), _d(f_dato, "f_dato")
    if a == b:
        raise _bad(_m("meta.e.medidas"))
    with localcontext() as ctx:
        ctx.prec = 28
        k = (m2.ln() - m1.ln()) / (b - a)
        if k <= 0:
            raise _bad(_m("meta.e.crecer"))
        if k * b > 10_000:
            raise _bad(_m("meta.e.fuera_rango"))
        return Ajuste(k, 1 / k, (k * b).exp() / (m2 * f_clk * f_dato))


def etapas_necesarias(objetivo_s, f_clk, f_dato, tpd, t_setup, tau, t_w, maximo: int = 8
                      ) -> int | None:
    """Menor número de etapas con MTBF ≥ ``objetivo_s``; ``None`` si ni con ``maximo``."""
    obj = _d(objetivo_s, _m("meta.que.objetivo"))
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
                raise _bad(_m("meta.e.sin_reloj", r=r))
    sale: dict = {}
    for o, d, x in con:
        sale.setdefault(o, []).append((d, x))
    out, avisos = [], []
    dominios = sorted(set(reloj_de.values()))
    if len(dominios) > 1:
        avisos.append(_m("meta.dominios", n=len(dominios), lista=", ".join(dominios)))
    for o, d, x in con:
        if reloj_de[o] == reloj_de[d]:
            continue
        # sincronizado: la conexión es directa y el destino alimenta directamente a otro
        # registro de su mismo dominio (segunda etapa)
        seg = any(xx and reloj_de[dd] == reloj_de[d] for dd, xx in sale.get(d, []))
        c = Cruce(o, d, reloj_de[o], reloj_de[d], x and seg)
        out.append(c)
        if not c.sincronizado:
            avisos.append(_m("meta.cruce", o=o, de=c.de, d=d, a=c.a))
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
        raise _bad(_m("meta.e.inicial"))
    T = _d(periodo, _m("meta.que.periodo"))
    ts, th = _d(t_setup, "t_setup", False), _d(t_hold, "t_hold", False)
    if isinstance(flancos, bool) or not isinstance(flancos, int) or not 1 <= flancos <= MAX_FLANCOS:
        raise _bad(_m("meta.e.flancos", n=MAX_FLANCOS))
    if isinstance(etapas, bool) or not isinstance(etapas, int) or not 1 <= etapas <= 8:
        raise _bad(_m("meta.e.etapas"))
    if ts + th >= T:
        raise _bad(_m("meta.e.ventana_periodo"))
    cs = [_d(c, _m("meta.que.instante"), False) for c in cambios]
    if any(b <= a for a, b in pairwise(cs)):
        raise _bad(_m("meta.e.crecientes"))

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
            raise _bad(_m("meta.e.trayectorias", n=MAX_TRAYECTORIAS))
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
        raise _bad(_m("meta.e.exacto", que=que, x=_campo(x, repr)))
    try:
        d = Decimal(str(x).strip())
    except ArithmeticError:
        raise _bad(_m("meta.e.no_numero", que=que, x=_campo(x))) from None
    if not d.is_finite():
        raise _bad(_m("meta.e.finito", que=que))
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
        raise _bad(_m("meta.e.viejo_nuevo"))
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
    t, tau, t0, tc = _d(t, "t", False), _d(tau, "τ"), _d(t0, "T0"), _d(periodo, _m("meta.que.periodo"))
    if t0 > tc:
        raise _bad(_m("meta.e.t0_mayor"))
    with localcontext() as ctx:
        ctx.prec = 28
        x = t / tau
        if x > 10_000:
            return Decimal(0)
        return t0 / tc * (-x).exp()


_PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494")


def _erfc(z: Decimal) -> Decimal:
    """erfc en ``Decimal`` (60 cifras): serie de Taylor de erf para |z| < 3 y fracción
    continua de erfc para z ≥ 3 (erfc(−z) = 2 − erfc(z))."""
    with localcontext() as ctx:
        ctx.prec = 60
        if z < 0:
            return 2 - _erfc(-z)
        if z < 3:
            term, suma, n, z2 = z, z, 0, z * z
            while True:
                n += 1
                term *= -z2 / n
                paso = term / (2 * n + 1)
                suma += paso
                if abs(paso) < Decimal("1e-45"):
                    break
            return 1 - 2 / _PI.sqrt() * suma
        if z > 100:
            return Decimal(0)
        # erfc(z) = e^(−z²)/√π · 1/(z + (1/2)/(z + 1/(z + (3/2)/(z + …))))
        f = z
        for k in range(400, 0, -1):
            f = z + Decimal(k) / 2 / f
        return (-z * z).exp() / _PI.sqrt() / f


def _phi(x: Decimal) -> Decimal:
    """Función de distribución de la normal estándar."""
    with localcontext() as ctx:
        ctx.prec = 60
        return _erfc(-x / Decimal(2).sqrt()) / 2


@dataclass(frozen=True)
class ResolucionConRuido:
    p_nuevo: Decimal          # probabilidad de resolver al valor nuevo
    p_sin_resolver: Decimal   # probabilidad de seguir sin resolver ``t`` después del flanco


def resolucion_con_ruido(delta, tau, t0, sigma, t=0) -> ResolucionConRuido:
    """:func:`resolucion` con **ruido**: el instante efectivo del cambio es Δ + n, con n
    normal de media 0 y desviación ``sigma`` (el ruido de tensión del biestable referido a
    tiempo). Entonces P(nuevo) = Φ(−Δ/σ) y P(t_res > t) = Φ((a − Δ)/σ) − Φ((−a − Δ)/σ) con
    a = (T0/2)·e^(−t/τ). Con Δ = 0 ya no se queda metaestable para siempre: resuelve a cada
    lado con probabilidad 1/2. Promediado en Δ uniforme sobre un intervalo que contenga la
    ventana con holgura de varios σ, P(t_res > t) es la misma que sin ruido (el ruido mueve
    los Δ, no cambia su medida): el MTBF no cambia. En ``Decimal`` (erfc propia, 60 cifras;
    el resultado se redondea a 28)."""
    d, tau, t0 = _ds(delta, "Δ"), _d(tau, "τ"), _d(t0, "T0")
    sg, t = _d(sigma, "σ"), _d(t, "t", False)
    with localcontext() as ctx:
        ctx.prec = 60
        x = t / tau
        a = t0 / 2 * (-x).exp() if x <= 10_000 else Decimal(0)
        pn = _phi(-d / sg)
        ps = max(Decimal(0), _phi((a - d) / sg) - _phi((-a - d) / sg))
    return ResolucionConRuido(+pn, +ps)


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
        raise _bad(_m("meta.e.inicial"))
    T, tcq, ts = _d(periodo, _m("meta.que.periodo")), _d(tcq, "tcq", False), _d(t_setup, "t_setup", False)
    tau, t0 = _d(tau, "τ"), _d(t0, "T0")
    if isinstance(flancos, bool) or not isinstance(flancos, int) or not 1 <= flancos <= MAX_FLANCOS:
        raise _bad(_m("meta.e.flancos", n=MAX_FLANCOS))
    if t0 >= T:
        raise _bad(_m("meta.e.t0_menor"))
    if tcq + ts >= T:
        raise _bad(_m("meta.e.tcq_periodo"))
    cs = [_d(c, _m("meta.que.instante"), False) for c in cambios]
    if any(b <= a for a, b in pairwise(cs)):
        raise _bad(_m("meta.e.crecientes"))
    disponible = T - tcq - ts
    tiempos = tuple(T * k for k in range(1, flancos + 1))
    res, primera, fallos = [], [], []
    for k, t in enumerate(tiempos):
        dentro = [i for i, c in enumerate(cs) if abs(c - t) < t0 / 2]
        if len(dentro) > 1:
            raise _bad(_m("meta.e.dos_cambios", k=k + 1))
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
