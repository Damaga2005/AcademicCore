# SPDX-License-Identifier: MIT
"""CI-2 (§4.7): fuentes periódicas en un tramo sin final (o con muchos periodos).

**Sin diodos** la red es lineal y basta **un periodo**. Desde el instante `t_p`
en que todas las fuentes a trozos se repiten con el periodo común `T` (el mcm
de los periodos de los `pulse`; las demás ya constantes), y separando el
régimen senoidal `x_p(t)` (fasores, como en `transitorio_general`):

    y(t_p + kT + τ) = y_zs(τ) + Ψ(τ)·y_k,         y_{k+1} = Φ·y_k + g

con `y_zs` la respuesta de un periodo desde estado nulo, `Ψ(τ)` la de estado
unidad sin fuentes (una resolución por almacenador), `Φ = Ψ(T)` y `g = y_zs(T)`.
El estado al empezar el periodo `k` sale de la matriz aumentada
`z_k = M^k·z_0`, `M = [[Φ, g], [0, 1]]`, por potencias binarias a 50 cifras:
sirve para cualquier `k` sin invertir nada (también si `I − Φ` es singular).
Así el número de trozos no crece con la duración.

**Con diodos** no es lineal: se resuelve periodo a periodo (`con_diodos_orden_n`)
hasta que el estado al empezar el periodo y la secuencia de estados de los
diodos se repiten (a 10⁻²⁵ relativo); desde ahí se repite el último periodo.
Es un **cierre numérico declarado**: si el cambio por periodo deja de bajar
(`VENTANA`) se buscan subarmónicos (el estado se repite cada q periodos, q ≤ n/4);
si ninguno baja, se rehúsa; sin tope de periodos desde el 2026-11-08 (antes 5000).

**Segundos caminos.** Sin diodos, los dos primeros periodos se resuelven
también trozo a trozo (`transitorio_ondas.cadena`, con su contraste numérico
por trozo) y el mapa de un periodo tiene que dar lo mismo, en valores y en el
estado final.

**Fuera.** Una `exp` junto a un pulso periódico en un tramo sin final (no se
repite nunca); con diodos, el régimen que no se repite de ningún orden q ≤ n/4
tras n periodos (ver `VENTANA`). Desde el 2026-11-08 la SFFM sin final con diodos
se resuelve (periodo mcm(1/fc, 1/fs)) y un subarmónico de orden q se cierra con
un bloque de q periodos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from functools import partial
from math import gcd

from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, con_precision,
)
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio_general import (
    _D, _fasores, almacenadores, copia_fuentes, resuelve_tramo, senos_de,
)

#: con al menos tantos periodos completos se usa el mapa de un periodo
PERIODOS_MIN = 4
#: (2026-11-08) sin tope de la razón entre el mcm de los periodos y el menor
#: (antes 10⁴) ni de periodos con diodos (antes 5000): se sigue mientras el
#: cambio del estado en un periodo baje: se rehúsa si el mayor cambio de los
#: últimos `VENTANA` periodos no es menor que `CONTRAE` por el de los
#: `VENTANA` anteriores (no converge: subarmónico, caos o una red sin
#: pérdidas). (2026-11-08, sexta ronda) `CONTRAE` pasa de 0,999999 a 0,9: con
#: 0,999999 el ruido de una rotación irracional lo cumplía por azar y, como se
#: volvían a buscar órdenes cada vez, la guarda no saltaba nunca (el bucle no
#: acababa). Ahora: cada ventana debe bajar el mayor cambio a ≤ 0,9 del de la
#: anterior, así que un orden vivo cierra en ≤ 546 ventanas (0,9⁵⁴⁶ < 10⁻²⁵); los
#: órdenes q > 1 candidatos se eligen **una vez** (q ≤ n/4 la primera vez que q = 1
#: no baja) y un orden descartado no vuelve: hay un número finito de candidatos y
#: cada uno vive un número acotado de ventanas, así que el bucle acaba. A cambio,
#: un régimen que converge más despacio que 0,9 cada 50 periodos (multiplicador
#: > 0,9979 por periodo) se rehúsa (falla cerrado: da t_fin).
VENTANA = 50
CONTRAE = Decimal("0.9")
#: el estado se repite si cambia menos que esto (relativo) en un periodo
TOL_REPITE = Decimal("1e-25")


def _tipo(c) -> str | None:
    w = (c.parameters or {}).get("wave")
    return None if w is None else str(w.get("type", "")).lower()


def _mcm(periodos: list) -> Fraction:
    """mcm de racionales: mcm de numeradores / mcd de denominadores."""
    num, den = 0, 0
    for p in periodos:
        p = Fraction(p)
        num = p.numerator if num == 0 else num * p.numerator // gcd(num, p.numerator)
        den = p.denominator if den == 0 else gcd(den, p.denominator)
    return Fraction(num, den)


class SinPeriodoComun(EntradaInvalida):
    """Una onda que no se repite (`exp`) junto a otras periódicas en un tramo sin
    final. `refs`: las fuentes que no se repiten. Sin diodos, `transitorio_ondas`
    lo resuelve por superposición (2026-11-10); con diodos, bajo demanda."""

    def __init__(self, mensaje: str, refs: list):
        super().__init__(mensaje)
        self.refs = list(refs)


def plan_periodico(circuito, a: Decimal, b: Decimal | None, con_senos: bool = False):
    """`(t_p, T, t_rep)` si el tramo `[a, b)` se resuelve por periodos, o None.

    `t_rep` es el final de los periodos completos (None si el tramo no acaba).
    Con `con_senos` (diodos) también las senoides marcan el periodo.
    """
    from academic_core.domain.circuits.circuits.transitorio_ondas import (
        ONDAS_A_TROZOS, _spec, ultimo_quiebre,
    )
    periodos, inicio, raras, refs_raras = [], [a], [], []
    for c in circuito.components:
        tipo = _tipo(c)
        if tipo in ONDAS_A_TROZOS:
            spec = _spec(c)
            if tipo == "pulse" and spec["period"] > 0:
                periodos.append(Fraction(spec["period"]))
                inicio.append(spec["td"])
            elif tipo == "pwl" and spec.get("r") is not None:
                # 2026-11-09: repite [r, t_n] desde t_n con periodo t_n − r
                tn = spec["points"][-1][0]
                periodos.append(Fraction(tn - spec["r"]))
                inicio.append(tn)
            else:
                u = ultimo_quiebre(spec)
                if u is None:
                    raras.append(f"{c.ref} ({tipo})")
                    refs_raras.append(c.ref.upper())
                else:
                    inicio.append(u)
        elif tipo == "sine" and con_senos:
            periodos.append(1 / Fraction(_spec(c)["freq"]))
        elif tipo == "am" and con_senos:
            periodos.append(1 / Fraction(_spec(c)["fc"]))
            periodos.append(1 / Fraction(_spec(c)["fm"]))
        elif tipo == "sffm" and con_senos:
            # 2026-11-08: sin(ωc·t + φc + m·sin(ωs·t + φs)) se repite con el mcm de
            # 1/fc y 1/fs (racionales: fc, fs son decimales exactos); antes se rehusaba
            periodos.append(1 / Fraction(_spec(c)["fc"]))
            periodos.append(1 / Fraction(_spec(c)["fs"]))
    if not periodos or (not con_senos and not any(
            _tipo(c) == "pulse" or (_tipo(c) == "pwl" and _spec(c).get("r") is not None)
            for c in circuito.components)):
        return None
    if raras:
        if b is None:
            raise SinPeriodoComun(
                f"{', '.join(raras)} no se repite(n) nunca junto al periodo: en un tramo "
                f"sin final no hay régimen periódico; da t_fin", refs_raras)
        return None
    periodo = _mcm(periodos)
    with con_precision():
        T = _D(periodo)
        t_p = max(inicio)
        if b is None:
            return t_p, T, None
        k = int(((b - t_p) / T).to_integral_value(rounding="ROUND_FLOOR")) if b > t_p else 0
        if k < PERIODOS_MIN:
            return None
        return t_p, T, t_p + k * T


# --------------------------------------------------------------------------- #
# Sin diodos: el mapa de un periodo
# --------------------------------------------------------------------------- #

def _regimen(circuito, orden: list) -> list:
    """`[(ω, P_re, P_im), ...]` del régimen senoidal de cada estado."""
    senos = senos_de(circuito)
    cant = [("estado", r) for r in orden]
    out = [dict() for _ in orden]
    for seno in senos:
        for j, (pr, pi) in enumerate(_fasores(circuito, seno, cant)):
            w = seno.omega
            a = out[j].get(w, (Decimal(0), Decimal(0)))
            out[j][w] = (a[0] + pr, a[1] + pi)
    return [tuple((w, pr, pi) for w, (pr, pi) in sorted(d.items())) for d in out]


def _xp(regimen, t) -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin, make_context
    with con_precision():
        ctx = make_context()
        return sum((pr * decimal_cos(w * t, ctx) - pi * decimal_sin(w * t, ctx)
                    for w, pr, pi in regimen), Decimal(0))


def _mat_vec(M, v):
    return [sum((M[i][j] * v[j] for j in range(len(v))), Decimal(0)) for i in range(len(M))]


def _mat_mat(A, B):
    n = len(A)
    return [[sum((A[i][k] * B[k][j] for k in range(n)), Decimal(0)) for j in range(n)]
            for i in range(n)]


@dataclass
class Periodico:
    """El mapa de un periodo y cómo evaluar el estado en cualquier t ≥ t_p."""

    t_p: Decimal
    periodo: Decimal
    orden: list
    zs: list            # [(t_a, t_b, [Respuesta por estado])] del primer periodo
    unidad: list        # [ [Respuesta por estado] para cada estado unidad j ]
    M: list             # (n+1)×(n+1)
    z0: list            # [y_0..., 1]
    regimen: list       # régimen senoidal de cada estado
    _cuadrados: list = field(default_factory=list)
    _cache: dict = field(default_factory=dict)

    def z(self, k: int) -> list:
        """`M^k·z_0` por potencias binarias (con los cuadrados guardados)."""
        if k in self._cache:
            return self._cache[k]
        with con_precision():
            if not self._cuadrados:
                self._cuadrados.append(self.M)
            v, b, i = list(self.z0), k, 0
            while b:
                while len(self._cuadrados) <= i:
                    q = self._cuadrados[-1]
                    self._cuadrados.append(_mat_mat(q, q))
                if b & 1:
                    v = _mat_vec(self._cuadrados[i], v)
                b >>= 1
                i += 1
        if len(self._cache) > 64:
            self._cache.clear()
        self._cache[k] = v
        return v

    def estados(self, t) -> list:
        """El estado de todos los almacenadores en `t` (absoluto, ≥ t_p)."""
        with con_precision():
            t = _D(t)
            dt = t - self.t_p
            k = int((dt / self.periodo).to_integral_value(rounding="ROUND_FLOOR"))
            tau = dt - k * self.periodo
            if tau < 0:
                k, tau = k - 1, tau + self.periodo
            if tau >= self.periodo:
                k, tau = k + 1, tau - self.periodo
            zk = self.z(k)
            tt = self.t_p + tau
            pieza = self.zs[-1]
            for p in self.zs:
                if p[0] <= tt < p[1]:
                    pieza = p
                    break
            out = []
            for i, _r in enumerate(self.orden):
                y = pieza[2][i].evalua(tt)
                for j in range(len(self.orden)):
                    y += self.unidad[j][i].evalua(tt) * zk[j]
                out.append(y + _xp(self.regimen[i], t))
            return out


@dataclass
class _TerminoPeriodico:
    per: Periodico
    indice: int

    def evalua(self, dt) -> Decimal:
        with con_precision():
            return self.per.estados(self.per.t_p + _D(dt))[self.indice]


def lineal(tr, t_p: Decimal, periodo: Decimal, t_rep, x: dict, todos: dict, ref: str,
           sol, traza: Traza, verifica: bool, i: int) -> dict:
    """Añade a `sol` el tramo `[t_p, t_rep)` por el mapa de un periodo; devuelve x(t_rep)."""
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto,
    )
    from academic_core.domain.circuits.circuits.transitorio_ondas import (
        cadena, parte_tramo,
    )
    alm = almacenadores(tr.circuito)
    orden = sorted(alm)
    if ref not in alm:
        raise EntradaInvalida(f"{ref} no está en el tramo {i}")
    for r, v in x.items():
        if r not in alm and todos[r][0] == "L" and v != 0:
            raise EntradaInvalida(f"{r} sale del circuito en el tramo {i} con i = {v} A")
    n = len(orden)
    with con_precision():
        fin1 = t_p + periodo
    piezas = parte_tramo(tr, t_p, fin1, Traza(), i)
    regimen = _regimen(piezas[0].circuito, orden)
    traza.anade("CLASSIFY", "TRANSITORIO",
                f"tramo {i}: periódico desde t = {t_p} s con T = {periodo} s"
                + ("" if t_rep is None else f" hasta {t_rep} s"),
                despues=f"{len(piezas)} trozo(s) por periodo, {n} almacenador(es)",
                motivo="red lineal: el mapa de un periodo (N + 1 resoluciones) da el "
                       "estado al empezar cualquier periodo, z_k = M^k·z_0")
    # respuesta de un periodo desde estado nulo (sin senoides: van en el régimen)
    cero = {r: Fraction(0) for r in orden}
    zs, estado = [], dict(cero)
    for k, p in enumerate(piezas):
        a = _D(p.t_ini)
        b = _D(p.t_fin)
        est, _ = resuelve_tramo(copia_fuentes(p.circuito, "dc"), a, estado, [], traza,
                                f"tramo {i}, periodo, trozo {k} desde estado nulo")
        zs.append((a, b, est))
        estado = {r: Fraction(e.evalua(b)) for r, e in zip(orden, est)}
    g = [_D(estado[r]) for r in orden]
    # estado unidad, sin fuentes: una resolución por almacenador para todo el periodo
    libre = copia_fuentes(copia_fuentes(piezas[0].circuito, "dc"), "ac", None)
    unidad = []
    for j, rj in enumerate(orden):
        e = {r: Fraction(1 if r == rj else 0) for r in orden}
        est, _ = resuelve_tramo(libre, t_p, e, [], traza,
                                f"tramo {i}, periodo, {rj} = 1 sin fuentes")
        unidad.append(est)
    with con_precision():
        phi = [[unidad[j][r].evalua(fin1) for j in range(n)] for r in range(n)]
        M = [phi[r] + [g[r]] for r in range(n)] + [[Decimal(0)] * n + [Decimal(1)]]
        y0 = [_D(x[r]) - _xp(regimen[k], t_p) for k, r in enumerate(orden)]
    per = Periodico(t_p, periodo, orden, zs, unidad, M, y0 + [Decimal(1)], regimen)
    _traza_permanente(per, n, traza, i)
    k_ref = orden.index(ref)
    sol.tramos.append(TramoResuelto(
        t_p, t_rep, None, None, per.estados(t_p)[k_ref], None,
        f"x(t) periódico desde {t_p}: y_k = Φ^k·y_0 + Σ Φ^i·g, T = {periodo} s",
        terminos=(_TerminoPeriodico(per, k_ref),), exacto=False,
        iniciales={r: x[r] for r in orden}))
    if verifica:
        _contrasta_dos_periodos(tr, per, x, todos, ref, traza, i, cadena, parte_tramo,
                                SolucionTransitorio)
    if t_rep is None:
        return x
    final = per.estados(t_rep)
    out = dict(x)
    out.update({r: Fraction(v) for r, v in zip(orden, final)})
    return out


def _traza_permanente(per: Periodico, n: int, traza: Traza, i: int) -> None:
    """El permanente periódico `y* = (I − Φ)^{-1}·g`, si existe (solo informa)."""
    from fractions import Fraction as Fr
    A = [[Fr(int(r == c)) - Fr(per.M[r][c]) for c in range(n)] + [Fr(per.M[r][n])]
         for r in range(n)]
    for c in range(n):
        piv = next((r for r in range(c, n) if A[r][c] != 0), None)
        if piv is None:
            traza.anade("ASSUME", "TRANSITORIO", f"tramo {i}: I − Φ singular",
                        motivo="no hay un único permanente periódico (un modo no decae); "
                               "M^k sigue valiendo")
            return
        A[c], A[piv] = A[piv], A[c]
        for r in range(n):
            if r != c and A[r][c] != 0:
                f = A[r][c] / A[c][c]
                A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    ystar = [A[r][n] / A[r][r] for r in range(n)]
    traza.anade("SOLVE", "TRANSITORIO", f"tramo {i}: permanente periódico",
                despues=", ".join(f"{r}* = {float(v):.9g}" for r, v in zip(per.orden, ystar)),
                motivo="y* = (I − Φ)^{-1}·g al empezar cada periodo (sin el régimen "
                       "senoidal)")


def _contrasta_dos_periodos(tr, per, x, todos, ref, traza, i, cadena, parte_tramo,
                            SolucionTransitorio) -> None:
    """Dos periodos trozo a trozo contra el mapa de un periodo (valores y estado)."""
    with con_precision():
        fin2 = per.t_p + 2 * per.periodo
    trozos = parte_tramo(tr, per.t_p, fin2, Traza(), i)
    tipo = todos[ref][0]
    aux = SolucionTransitorio(ref, tipo, "V" if tipo == "C" else "A", [], None, True,
                              almacenadores=len(todos))
    x2 = cadena(trozos, x, todos, ref, aux, Traza(), True)
    k_ref = per.orden.index(ref)
    peor, escala = Decimal(0), Decimal(1)
    with con_precision():
        puntos = []
        for p in trozos:
            a, b = _D(p.t_ini), _D(p.t_fin)
            puntos += [a + (b - a) / 3, a + 2 * (b - a) / 3]
        for t in puntos:
            v1, v2 = aux.evalua(t), per.estados(t)[k_ref]
            escala = max(escala, abs(v1))
            peor = max(peor, abs(v1 - v2))
        final = per.estados(fin2)
        for r, v in zip(per.orden, final):
            escala = max(escala, abs(_D(x2[r])))
            peor = max(peor, abs(_D(x2[r]) - v))
        rel = peor / escala
    if rel > Decimal("1e-20"):
        raise InvarianteRota(
            f"tramo {i}: el mapa de un periodo se aparta de la cadena de trozos ({rel}): "
            f"no se muestra")
    traza.anade("VERIFY", "TRANSITORIO", f"tramo {i}: mapa de un periodo contra dos "
                f"periodos trozo a trozo",
                despues=f"peor desvío relativo {rel} en {len(puntos)} puntos y el estado "
                        f"final", motivo="la cadena no usa ni la superposición ni M^k; cada "
                                         "trozo, además, contra solve_transient")


# --------------------------------------------------------------------------- #
# Con diodos: periodo a periodo hasta que se repite
# --------------------------------------------------------------------------- #

@dataclass
class _Repite:
    sol: object          # SolucionTransitorio del último periodo resuelto
    inicio: Decimal      # dónde empieza ese periodo
    periodo: Decimal

    def evalua(self, dt) -> Decimal:
        with con_precision():
            dt = _D(dt)
            k = (dt / self.periodo).to_integral_value(rounding="ROUND_FLOOR")
            tau = dt - k * self.periodo
            tau = min(max(tau, Decimal(0)), self.periodo)
            return self.sol.evalua(self.inicio + tau)


def con_diodos(tramos, ref: str, modelos: dict, estado, traza: Traza):
    """Transitorio con diodos; un último tramo sin final con fuentes periódicas
    se resuelve periodo a periodo hasta que se repite."""
    from academic_core.domain.circuits.circuits.transitorio import (
        EstadoInicial, SolucionTransitorio, TramoResuelto,
    )
    from academic_core.domain.circuits.circuits.transitorio_general import (
        con_diodos_orden_n,
    )
    from academic_core.domain.circuits.circuits.transitorio_ondas import (
        _parte, parte_tramo,
    )
    ultimo = tramos[-1]
    plan = None
    if ultimo.t_fin is None:
        try:
            plan = plan_periodico(ultimo.circuito, _D(ultimo.t_ini), None, con_senos=True)
        except EntradaInvalida:
            # (séptima ronda) una onda que no se repite junto al periodo: sin
            # régimen periódico; `con_diodos_orden_n` sigue bajo demanda
            plan = None
    if plan is None:
        return con_diodos_orden_n(_parte(tramos, traza), ref, modelos, estado, traza)
    t_p, periodo, _ = plan
    previos = _parte(tramos[:-1], traza)
    if t_p > _D(ultimo.t_ini):
        previos += parte_tramo(ultimo, _D(ultimo.t_ini), t_p, traza, len(tramos) - 1)
    todos_tr: list = []
    if previos:
        s0 = con_diodos_orden_n(previos, ref, modelos, estado, traza)
        todos_tr += s0.tramos
        x = s0.estado_final
        n_alm = s0.almacenadores
    else:
        x = None
    traza.anade("CLASSIFY", "DIODO_T", f"periódico desde t = {t_p} s con T = {periodo} s",
                motivo="con diodos no hay mapa lineal: periodo a periodo hasta que el "
                       "estado y la secuencia de estados de los diodos se repiten")
    per = _Periodos(ultimo, len(tramos) - 1, ref, modelos, estado, x, t_p, periodo, traza)
    while True:
        cierre = per.siguiente()
        todos_tr += per.sols[-1].tramos
        if cierre is not None:
            todos_tr.append(cierre)
            return per.solucion(todos_tr)
        n = len(per.sols)
        if n >= 2 * VENTANA and n % VENTANA == 0 and not per.vigila():
            # (séptima ronda) antes se rehusaba: sin régimen periódico demostrado, el
            # resto se calcula bajo demanda, periodo a periodo, sin dejar de buscar
            # el cierre (coste proporcional a t)
            b = per.inicios[-1] + periodo
            traza.anade("ASSUME", "DIODO_T",
                        f"sin régimen periódico demostrado tras {n} periodos: desde "
                        f"t = {b} s, x(t) se calcula bajo demanda",
                        motivo=f"en {VENTANA} periodos el cambio del estado no bajó a "
                               f"{CONTRAE} del anterior, ni cada q periodos con los q "
                               f"buscados (caótico, cuasiperiódico o lento): cada periodo "
                               f"se resuelve cuando se pide un t en él, con los mismos "
                               f"segmentos certificados, y si el estado se repite se cierra")
            todos_tr.append(TramoResuelto(
                b, None, None, None, per.sols[-1].evalua(b), None,
                f"x(t) desde t = {b} s: periodo a periodo bajo demanda (sin régimen "
                f"periódico demostrado)",
                terminos=(_Continua(per, b),), exacto=False, iniciales=dict(per.x)))
            return per.solucion(todos_tr)


class _Periodos:
    """Periodo a periodo con la historia que decide el cierre (q = 1 el periódico
    normal; q > 1 un subarmónico, 2026-11-08): estado al acabar cada periodo,
    secuencia de estados de los diodos, solución e inicio."""

    def __init__(self, ultimo, i_tramo, ref, modelos, estado, x, t_p, periodo, traza):
        self.ultimo, self.i_tramo, self.ref, self.modelos = ultimo, i_tramo, ref, modelos
        self.estado, self.x, self.t_p, self.periodo, self.traza = (
            estado, x, t_p, periodo, traza)
        self.xs_fin: list = []
        self.firmas: list = []
        self.sols: list = []
        self.inicios: list = []
        self.seguidos = {1}         # órdenes q cuyo cambio se vigila en cada periodo
        self.descartados: set = set()
        self.buscados = False       # los órdenes q > 1 se buscan una sola vez
        self.bloque = None          # el cierre, si lo hay
        self.salida = None          # la solución devuelta (bajo demanda la avisa)

    def siguiente(self):
        """Resuelve un periodo más; el `TramoResuelto` del cierre si se repite."""
        from academic_core.domain.circuits.circuits.transitorio import (
            EstadoInicial, TramoResuelto,
        )
        from academic_core.domain.circuits.circuits.transitorio_general import (
            con_diodos_orden_n,
        )
        from academic_core.domain.circuits.circuits.transitorio_ondas import parte_tramo
        k = len(self.sols)
        with con_precision():
            a = self.t_p + k * self.periodo
            b = a + self.periodo
        trozos = parte_tramo(self.ultimo, a, b, Traza(), self.i_tramo)
        est = self.estado if self.x is None else EstadoInicial("valores", valores=dict(self.x))
        sk = con_diodos_orden_n(trozos, self.ref, self.modelos, est,
                                self.traza if k < 2 else Traza())
        if not getattr(sk, "continuacion_unica", True) and self.salida is not None:
            self.salida.continuacion_unica = False
        self.firmas.append([dict(t.estados) for t in sk.tramos])
        self.sols.append(sk)
        self.inicios.append(a)
        self.x = sk.estado_final
        self.xs_fin.append(self.x)
        # vigilados, y bajo demanda (`bloque` aún sin hallar tras la guarda) todos
        # los q ≤ n/4: el cierre se sigue buscando
        qs = self.seguidos if not self.buscados or self.seguidos else range(1, (k + 1) // 4 + 1)
        for q in sorted(qs):
            cambio = _cambio(self.xs_fin, self.firmas, k, q)
            if cambio is not None and cambio <= TOL_REPITE:
                j0 = k - q + 1
                self.traza.anade(
                    "ASSUME", "DIODO_T",
                    f"se repite tras {k + 1} periodos (t = {b} s)"
                    + (f", cada {q} periodos (subarmónico)" if q > 1 else ""),
                    despues=f"cambio relativo del estado en {q} periodo(s) {cambio}",
                    motivo=f"desde aquí se repite el último bloque de {q} periodo(s) "
                           f"(cierre numérico: estado igual a {TOL_REPITE} y la "
                           f"misma secuencia de estados de los diodos)")
                self.bloque = (b, _Bloque(tuple(self.sols[j0:]), self.inicios[j0],
                                          self.periodo,
                                          partial(self.simula, self.inicios[j0], q)))
                return TramoResuelto(
                    b, None, None, None, sk.evalua(b), None,
                    f"x(t) = x(t − {q}T) desde t = {b} s (periódico"
                    + (f", subarmónico de orden {q})" if q > 1 else ")"),
                    terminos=(self.bloque[1],), exacto=False, iniciales=dict(self.x))
        return None

    def simula(self, a0: Decimal, q: int, x: dict) -> tuple:
        """(2026-11-11) Los q periodos desde `a0` con el estado `x` al empezar:
        `(sols, x_final)`. Lo usa `laplace_tramos` para refinar el punto fijo del
        régimen (el cierre es numérico, a `TOL_REPITE`)."""
        from academic_core.domain.circuits.circuits.transitorio import EstadoInicial
        from academic_core.domain.circuits.circuits.transitorio_general import (
            con_diodos_orden_n,
        )
        from academic_core.domain.circuits.circuits.transitorio_ondas import parte_tramo
        sols = []
        for j in range(q):
            with con_precision():
                a = a0 + j * self.periodo
                b = a + self.periodo
            trozos = parte_tramo(self.ultimo, a, b, Traza(), self.i_tramo)
            sk = con_diodos_orden_n(trozos, self.ref, self.modelos,
                                    EstadoInicial("valores", valores=dict(x)), Traza())
            sols.append(sk)
            x = sk.estado_final
        return sols, dict(x)

    def vigila(self) -> bool:
        """La guarda de convergencia al acabar una ventana: ¿queda algún q vivo?"""
        k = len(self.sols) - 1
        n = k + 1
        vivos = {q for q in self.seguidos if _converge(self.xs_fin, self.firmas, k, q)}
        self.descartados |= self.seguidos - vivos
        if not vivos and not self.buscados:
            # el de orden 1 no baja: se buscan subarmónicos de orden ≤ n/4, una vez
            self.buscados = True
            vivos = {q for q in range(2, n // 4 + 1)
                     if q not in self.descartados
                     and _converge(self.xs_fin, self.firmas, k, q)}
            self.descartados |= set(range(2, n // 4 + 1)) - vivos
        self.seguidos = vivos
        return bool(vivos)

    def solucion(self, todos_tr):
        from academic_core.domain.circuits.circuits.transitorio import SolucionTransitorio
        sk = self.sols[-1]
        out = SolucionTransitorio(self.ref.upper(), sk.tipo, sk.unidad_x, todos_tr, None,
                                  True, almacenadores=sk.almacenadores)
        out.continuacion_unica = all(getattr(s, "continuacion_unica", True) for s in self.sols)
        self.salida = out
        return out


@dataclass
class _Continua:
    """(Séptima ronda) x(t) bajo demanda tras la guarda: cada periodo se resuelve
    cuando se pide un t en él; si el estado se repite, se cierra con su bloque."""

    per: _Periodos
    inicio: Decimal          # donde empieza el tramo bajo demanda

    def evalua(self, dt) -> Decimal:
        with con_precision():
            t = self.inicio + _D(dt)
            per = self.per
            while per.bloque is None and per.inicios[-1] + per.periodo < t:
                per.siguiente()
            if per.bloque is not None and t >= per.bloque[0]:
                return per.bloque[1].evalua(t - per.bloque[0])
            k = int(((t - per.t_p) / per.periodo).to_integral_value(rounding="ROUND_FLOOR"))
            k = min(max(k, 0), len(per.sols) - 1)
            return per.sols[k].evalua(t)


def _cambio(xs_fin: list, firmas: list, k: int, q: int):
    """Cambio relativo del estado en q periodos al acabar el periodo k, si las
    secuencias de estados de los dos últimos bloques de q coinciden (None si no)."""
    if k + 1 < 2 * q or xs_fin[k - q] is None:
        return None
    if firmas[k - q + 1:k + 1] != firmas[k - 2 * q + 1:k - q + 1]:
        return None
    x1, x0 = xs_fin[k], xs_fin[k - q]
    with con_precision():
        escala = max([Decimal(1)] + [abs(_D(v)) for v in x1.values()])
        return max(abs(_D(x1[r]) - _D(x0[r])) for r in x1) / escala


def _converge(xs_fin: list, firmas: list, k: int, q: int) -> bool:
    """¿Baja el cambio en q periodos? El mayor de los últimos `VENTANA` contra el de
    los `VENTANA` anteriores (sin cambios comparables, no)."""
    ult = [c for c in (_cambio(xs_fin, firmas, j, q) for j in range(k - VENTANA + 1, k + 1))
           if c is not None]
    pre = [c for c in (_cambio(xs_fin, firmas, j, q)
                       for j in range(k - 2 * VENTANA + 1, k - VENTANA + 1)) if c is not None]
    if not ult:
        return False
    if max(ult) <= TOL_REPITE:
        # (sexta ronda) ya repetido: el ruido de redondeo (~10⁻⁴⁹) no baja de una
        # ventana a otra y antes se descartaba un orden que ya había cerrado
        return True
    return not pre or max(ult) <= CONTRAE * max(pre)


@dataclass
class _Bloque:
    """Un bloque de q periodos que se repite: `sols[j]` es el periodo j del bloque."""

    sols: tuple
    inicio: Decimal      # dónde empieza el bloque
    periodo: Decimal     # T (el bloque dura q·T)
    #: (2026-11-11) x ↦ (sols, x_final) del bloque desde el estado x (None: no se
    #: puede rehacer); `laplace_tramos` refina con él el punto fijo
    simula: object = field(default=None, compare=False, repr=False)

    def evalua(self, dt) -> Decimal:
        with con_precision():
            q = len(self.sols)
            largo = q * self.periodo
            dt = _D(dt)
            n = (dt / largo).to_integral_value(rounding="ROUND_FLOOR")
            tau = min(max(dt - n * largo, Decimal(0)), largo)
            j = min(int((tau / self.periodo).to_integral_value(rounding="ROUND_FLOOR")), q - 1)
            return self.sols[j].evalua(self.inicio + tau)
