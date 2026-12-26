"""Transitorio en coma flotante de circuitos cuyos dispositivos guardan carga en sus uniones.

Diodos con TT/CJO, bipolares con CJE/CJC/TF/TR, MOS con capacidades de puerta o de unión y JFET con CGS/CGD.
Su constante de tiempo suele ser miles de veces menor que el paso que se dibuja, y el trapecio de paso fijo
de `mna.rapido` no lo aguanta: oscila, y al recalcular el estado en cada quiebro de las fuentes perdía la carga
(la recuperación inversa de un diodo no salía). Aquí:

* las incógnitas que pasan de un instante a otro son las **cargas** (y los flujos de las bobinas), que son lo
  que no puede saltar. En un quiebro, o si una fuente salta, las tensiones se recolocan solas;
* **TR-BDF2** (Bank y otros, 1985; estimador de Hosea y Shampine, 1996): un paso de trapecio hasta γh y otro
  de Gear hasta h, con γ = 2 − √2 para que ambos usen la misma matriz. Es de orden 2 y amortigua lo rápido
  (L-estable), así que no oscila;
* **paso interno** elegido por el error estimado en cada tensión; los instantes que se devuelven son los de la
  rejilla pedida, siempre pisados y nunca interpolados;
* **conmutaciones**: donde un circuito con realimentación está a punto de saltar (un astable, un biestable) hay un
  modo que crece, y un paso implícito mucho mayor que su tiempo lo apaga: sigue el equilibrio inestable y no
  conmuta. Se ve en el signo del determinante de la matriz del paso, que cambia; ese paso se rehace más corto;
* tras cada quiebro, un paso diminuto de Euler hacia atrás: las corrientes de carga justo después no se conocen.

A un transistor sin ninguna capacidad se le pone una despreciable (`_parasitas`): sin ella un salto no tiene duración.

La carga de puerta de un MOS (Meyer) no es función de las tensiones: se acumula como en ngspice, con la media
de la capacidad al principio y al final de cada etapa. El exceso de fase (PTF) no está aquí: `admite` lo dice.
"""

from __future__ import annotations

import math

GAMMA = 2.0 - math.sqrt(2.0)
#: coeficiente del error local de TR-BDF2
_K = (-3.0 * GAMMA * GAMMA + 4.0 * GAMMA - 2.0) / (12.0 * (2.0 - GAMMA))
#: tolerancia del paso interno: relativa a lo mayor que ha valido cada estado, y suelo absoluto (V o A)
REL, ABS = 1e-6, 1e-7
#: la de Newton, bastante menor: si no, su resto se confunde con el error del paso y este no deja de encoger
PRECISION = 1e-9
#: una unión que en un paso pedido pesa menos que esta conductancia (S) no guarda nada: su tensión ya no es un
#: estado (la fija el resto del circuito y puede saltar), y no cuenta para el error
CONDUCTANCIA_NULA = 1e-8
#: el paso de Euler tras un quiebro y el menor paso admitido, en fracciones del paso pedido
ARRANQUE, MINIMO = 1e-4, 1e-10
MAX_PASOS = 400_000
#: si Newton ha necesitado más vueltas con la matriz de antes, esa matriz ya no se parece a la del circuito y no
#: sirve para medir el error (un diodo que se vacía pasa de nF a pF en un paso): se rehace
VUELTAS = 2
#: pasos seguidos sin convergencia tras los que se deja el trapecio y se arranca con Euler
FALLOS = 3
#: por debajo de esta fracción del paso pedido ya no se busca un modo que crezca
QUIETO = 1e-7


def _tiene_carga(d) -> bool:
    p = d.p
    if d.tipo == "D":
        return p.Tt is not None or p.Cjo is not None or p.Cjsw is not None
    if d.tipo == "J":
        return p.Cgs is not None or p.Cgd is not None
    return bool(p.con_cargas)


def admite(sis) -> bool:
    """¿Hay carga en alguna unión, o transistores con condensadores o bobinas, y sabe con todo el circuito?"""
    con = [d for d in sis.dispositivos if _tiene_carga(d) or (d.tipo != "D" and (sis.caps or sis.bobs))]
    return bool(con) and not any(d.tipo == "Q" and d.p.Ptf is not None and d.p.Tf is not None for d in con)


class _Cargas:
    """Las cargas de todos los dispositivos, en una lista por ramas: ``(entra, sale, signo)``."""

    def __init__(self, sis):
        self.disp = [d for d in sis.dispositivos if _tiene_carga(d)]
        self.ramas, self.donde = [], []
        for d in self.disp:
            self.donde.append(len(self.ramas))
            if d.tipo == "D":
                a, k = d.idx
                self.ramas.append((a, k, 1.0))
            elif d.tipo == "Q":
                c, b, e = d.idx
                s = 1.0 if d.p.polarity == "NPN" else -1.0
                self.ramas += [(b, e, s), (b, c, s)]
            elif d.tipo == "J":
                dr, g, sr = d.idx
                s = 1.0 if d.p.polarity == "NCHAN" else -1.0
                self.ramas += [(g, sr, s), (g, dr, s)]
            else:
                dr, g, sr, b = d.idx
                s = 1.0 if d.p.polarity == "NMOS" else -1.0
                self.ramas += [(g, sr, s), (g, dr, s), (g, b, s), (b, dr, s), (b, sr, s)]

    def en(self, x, previo):
        """``(q, c, cruces, memoria)`` en `x`: carga y capacidad de cada rama, transcapacidades del bipolar y lo
        que el MOS necesita recordar. `previo` = (q, memoria) del punto del que se viene, o None. None si desborda."""
        from academic_core.domain.circuits.mna.rapido_no_lineal import (
            _bjt_cargas_f, _diodo_cargas_f, _jfet_cargas_f, _mos_charge_state_f, _v,
        )
        q, c, cruces, memoria = [], [], [], {}
        for d, pos in zip(self.disp, self.donde):
            v = [_v(x, i) for i in d.idx]
            if d.tipo == "D":
                r = _diodo_cargas_f(v[0] - v[1], d.p)
                if r is None:
                    return None
                q.append(r[0])
                c.append(r[1])
            elif d.tipo == "Q":
                r = _bjt_cargas_f(*v, d.p)
                if r is None:
                    return None
                q += r[0]
                c += r[1][:2]
                if r[1][2]:
                    cruces.append((d.idx[1], d.idx[2], d.idx[0], r[1][2]))
            elif d.tipo == "J":
                r = _jfet_cargas_f(*v, d.p)
                if r is None:
                    return None
                q += r[0]
                c += r[1]
            else:
                antes = None
                if previo is not None:
                    tensiones, medias = previo[1][pos]
                    antes = (*previo[0][pos:pos + 3], *(0.0,) * 7, *tensiones, *(0.0,) * 2, *medias)
                r = _mos_charge_state_f(*v, d.p, antes)
                if r is None:
                    return None
                q += r[0]
                c += r[1]
                memoria[pos] = (tuple(r[3][:3]), tuple(r[2]))
        return q, c, cruces, memoria


def _parasitas(sis, h: float) -> list:
    """Un transistor sin capacidades conmuta en tiempo nulo, y al saltar (un astable) no hay estado siguiente que
    buscar. Se le pone una mínima entre base y emisor (puerta y fuente): con 1 kΩ, una diezmilésima del paso pedido, y
    nunca más de la diezmilésima del menor C del circuito. Entre base y colector no: la ganancia la multiplicaría."""
    c = min([1e-7 * h] + [1e-4 * x[3] for x in sis.caps])
    return [("", d.idx[1], d.idx[2], c) for d in sis.dispositivos if d.tipo != "D" and not _tiene_carga(d)]


def integra(sis, h: float, pasos: int, inicio: tuple, t0: float, h_final: float | None = None,
            finura: float = 1.0, reposo: bool = False):
    """Como `mna.rapido.transitorio` (misma forma de resultado): `pasos` pasos `h` y, si se da, uno de `h_final`.

    `inicio` = (x, ic, vl, historia de las líneas, cargas o None). `finura` < 1 aprieta la tolerancia. `reposo`: las
    uniones empiezan descargadas, como los condensadores (`uic` en SPICE), y no en equilibrio con ellos."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna import rapido as R
    from academic_core.domain.circuits.mna.rapido_no_lineal import SinConvergencia, newton

    ctx = make_context()
    n = sis.n
    cargas = _Cargas(sis)
    caps = [(ref, i1, i2, c) for ref, i1, i2, c in sis.caps] + _parasitas(sis, h)
    bobs = [(ref, k, ind) for ref, k, ind in sis.bobs]
    nc, nl = len(caps), len(bobs)
    atenua = R._atenuaciones(sis)
    lineas = list(sis.lineas)

    def tension(x, i):
        return 0.0 if i is None else x[i]

    def lineales(x):
        return [c * (tension(x, i1) - tension(x, i2)) for _r, i1, i2, c in caps] + [ind * x[k] for _r, k, ind in bobs]

    x = list(inicio[0][:n])
    guardado = inicio[4] if len(inicio) > 4 else None
    if guardado:
        q_dev = [v for d in cargas.disp for v in guardado[d.ref][0]]
        mem = {pos: guardado[d.ref][1] for d, pos in zip(cargas.disp, cargas.donde) if d.tipo == "M"}
    else:
        r = cargas.en([0.0] * n if reposo else x, None)
        if r is None:
            raise R.SingularRapido("cargas de unión no finitas en el estado inicial")
        q_dev, mem = r[0], r[3]
    reales = nc - sum(1 for c in caps if not c[0])
    q = lineales(x) + list(q_dev)            # carga de cada C, flujo de cada L, carga de cada unión
    i = None                                 # sus derivadas; None: aún no se conocen (tras un quiebro)
    hist0 = inicio[3] if len(inicio) > 3 and inicio[3] else {}
    hists = []
    for ln in lineas:
        previa = hist0.get(ln[0].upper())
        hists.append(tuple(list(col) for col in previa) if previa is not None else
                     ([t0],) + tuple([v] for v in R._estado_linea(x, ln)))
    td_min = min((ln[8] for ln in lineas), default=math.inf)
    ramas_c = [(i1, i2, c) for _r, i1, i2, c in caps] + [(ip, im, None) for ip, im, _s in cargas.ramas]
    pico_c = [abs(tension(x, a) - tension(x, b)) for a, b, _c in ramas_c]
    q_max = [0.0] * len(cargas.ramas)
    pico_l = [abs(x[k]) for _r, k, _ind in bobs]

    def matriz(a0):
        filas = [dict(f) for f in sis.g]
        for _r, i1, i2, c in caps:
            R._sella_c(filas, i1, i2, a0 * c)
        for _r, k, ind in bobs:
            R._suma(filas[k], k, -a0 * ind)
        for ln in lineas:
            R._sella_branin(filas, ln)
        return filas

    def etapa(t, a0, pasado, filas, lu, x0, desde):
        """Resuelve en `t` con ``derivada = a0·q + pasado`` en cada rama. Devuelve (x, q, derivadas, memoria, lu,
        capacidades, vueltas)."""
        b = R._b_en(sis, t, ctx)
        for (_r, i1, i2, _c), p in zip(caps, pasado):
            if i1 is not None:
                b[i1] -= p
            if i2 is not None:
                b[i2] += p
        for (_r, k, _ind), p in zip(bobs, pasado[nc:]):
            b[k] += p
        for ln, hl in zip(lineas, hists):
            e1, e2 = R._fuentes_branin(hl, t, ln[7], ln[8])
            at = atenua.get(ln[0].upper(), 1.0)
            b[ln[1]], b[ln[2]] = at * e1, at * e2
        de_dev = pasado[nc + nl:]

        def extra(xx):
            r = cargas.en(xx, desde)
            if r is None:
                return None, None
            aportes, bloques = {}, []
            for (ip, im, s), qq, cc, p in zip(cargas.ramas, r[0], r[1], de_dev):
                cur = s * (a0 * qq + p)
                if ip is not None:
                    aportes[ip] = aportes.get(ip, 0.0) + cur
                if im is not None:
                    aportes[im] = aportes.get(im, 0.0) - cur
                g = a0 * cc
                if g:
                    bloques.append(((ip, im), (ip, im), ((g, -g), (-g, g))))
            for ib, ie, ic, cx in r[2]:
                g = a0 * cx
                bloques.append(((ib, ie), (ib, ic), ((g, -g), (-g, g))))
            return aportes, bloques

        xn, lu, vueltas = newton(filas, b, sis.dispositivos, x0, congelar=True, lu_previa=lu, devolver_lu=True,
                              extra=extra, aceptar_delta=True, precision=PRECISION)
        r = cargas.en(xn, desde)
        if r is None:
            raise SinConvergencia("cargas no finitas")
        qn = lineales(xn) + r[0]
        return xn, qn, [a0 * a + p for a, p in zip(qn, pasado)], r[3], lu, r[1], vueltas

    def signo_corto():
        """El signo del determinante con un paso infinitamente corto, o None si no hay nada que amplifique."""
        from academic_core.domain.circuits.mna.rapido_no_lineal import evalua
        if all(d.tipo == "D" for d in sis.dispositivos):
            return None
        corto = 1e14 / h
        filas_ = matriz(corto)
        estatica = evalua(x, sis.dispositivos)
        r_ = cargas.en(x, None)
        if estatica is None or r_ is None:
            return None
        bloques = list(estatica[1])
        for (ip, im, _s), cc in zip(cargas.ramas, r_[1]):
            bloques.append(((ip, im), (ip, im), ((corto * cc, -corto * cc), (-corto * cc, corto * cc))))
        for filas_i, cols_i, mat in bloques:
            for ri, fila in zip(filas_i, mat):
                for ci, v in zip(cols_i, fila):
                    if ri is not None and ci is not None and v:
                        R._suma(filas_[ri], ci, v)
        try:
            return R.factoriza(filas_).signo()
        except R.SingularRapido:
            return None

    def error(lu, a0, hh, i0, i1, i2, xn, qn, c_dev):
        """El error local de cada estado (tensión de cada capacidad, corriente de cada bobina), en fracciones de
        su tolerancia: el de las cargas pasado por la matriz del circuito. Las demás incógnitas (la corriente de
        una fuente, la tensión de una resistencia en serie con un C) pueden saltar y no se miran."""
        k = 2.0 * _K * hh * a0
        e = [k * (a / GAMMA - b / (GAMMA * (1.0 - GAMMA)) + c / (1.0 - GAMMA)) for a, b, c in zip(i0, i1, i2)]
        rhs = [0.0] * n
        for (_r, a, b, _c), v in zip(caps, e):
            if a is not None:
                rhs[a] += v
            if b is not None:
                rhs[b] -= v
        for (_r, kk, _ind), v in zip(bobs, e[nc:]):
            rhs[kk] -= v
        for (ip, im, s), v in zip(cargas.ramas, e[nc + nl:]):
            if ip is not None:
                rhs[ip] += s * v
            if im is not None:
                rhs[im] -= s * v
        dx = lu.resuelve(rhs)
        peor = 0.0
        for j, (ip, im, cc) in enumerate(ramas_c):
            if cc is None:
                cc = c_dev[j - nc]
                if cc <= CONDUCTANCIA_NULA * h:
                    continue
            pico_c[j] = max(pico_c[j], abs(tension(xn, ip) - tension(xn, im)))
            nivel = pico_c[j]
            if j >= nc:
                # en una unión manda la carga: con la de difusión (exponencial) una tensión casi exacta aún es una
                # carga inexacta, que es la que decide cuándo corta; y ya vacía, su tensión da igual
                q_max[j - nc] = max(q_max[j - nc], abs(qn[nl + j]))
                nivel = q_max[j - nc] / cc
            peor = max(peor, abs(tension(dx, ip) - tension(dx, im)) / (finura * (REL * nivel + ABS)))
        for j, (_r, kk, _ind) in enumerate(bobs):
            pico_l[j] = max(pico_l[j], abs(xn[kk]))
            peor = max(peor, abs(dx[kk]) / (finura * (REL * pico_l[j] + ABS * 1e-3)))
        return peor

    metas = [t0 + k * h for k in range(1, pasos + 1)]
    if h_final is not None:
        metas.append(metas[-1] + h_final)
    minimo = MINIMO * h
    paso = ARRANQUE * h
    t, total = t0, 0
    lu, lu_a0, filas, x_ant, h_ant = None, None, None, None, None
    if reposo and (cargas.disp or reales < nc):
        q[reales:nc] = [0.0] * (nc - reales)
        # las tensiones de t = 0 son las que hay con las uniones aún sin cargar: un paso instantáneo
        nada = 1e-9 * h
        try:
            x = etapa(t0, 1.0 / nada, [-v / nada for v in q], matriz(1.0 / nada), None, x, (q[nc + nl:], mem))[0]
        except SinConvergencia:
            pass
    tiempos, estados = [t0], [x + [0.0]]
    fallo, seguidos, signo = "", 0, signo_corto()
    for meta in metas:
        while meta - t > minimo:
            total += 1
            if total > MAX_PASOS:
                raise R.SingularRapido(f"más de {MAX_PASOS} pasos internos hasta t = {t:g} s")
            if paso < minimo:
                raise R.SingularRapido(f"t = {t:g} s: el paso interno llega al mínimo ({fallo})")
            falta = meta - t
            hh = min(paso, td_min)
            recorta = hh >= falta * 0.999
            hh = falta if recorta else (falta / 2.0 if hh > falta / 2.0 else hh)
            euler = i is None
            a0 = (1.0 / hh) if euler else 2.0 / (GAMMA * hh)
            if lu_a0 is None or abs(a0 - lu_a0) > 1e-12 * a0:
                filas, lu, lu_a0 = matriz(a0), None, a0
            try:
                if euler:
                    xn, qn, i_n, mem_n, lu, c_n, _k = etapa(t + hh, a0, [-v / hh for v in q], filas, lu, x, (q[nc + nl:], mem))
                    e = 0.0
                else:
                    r_h = GAMMA * hh / h_ant if h_ant else 0.0
                    guia = x if x_ant is None or r_h > 3.0 else [a + (a - b) * r_h for a, b in zip(x, x_ant)]
                    xg, qg, ig, mg, lu, _c, _k = etapa(t + GAMMA * hh, a0, [-a0 * a - b for a, b in zip(q, i)], filas, lu, guia,
                                               (q[nc + nl:], mem))
                    b1, b2 = 1.0 / (GAMMA * (1.0 - GAMMA) * hh), (1.0 - GAMMA) / (GAMMA * hh)
                    r_g = (1.0 - GAMMA) / GAMMA
                    pasado = [b2 * a - b1 * b for a, b in zip(q, qg)]
                    xn, qn, i_n, mem_n, lu, c_n, vueltas = etapa(
                        t + hh, a0, pasado, filas, lu, [a + (a - b) * r_g for a, b in zip(xg, x)], (qg[nc + nl:], mg))
                    if vueltas > VUELTAS:
                        xn, qn, i_n, mem_n, lu, c_n, _k = etapa(t + hh, a0, pasado, filas, None, xn, (qg[nc + nl:], mg))
                    e = error(lu, a0, hh, i, ig, i_n, xn, qn, c_n)
            except SinConvergencia as exc:
                fallo, paso, lu, lu_a0 = f"sin convergencia: {exc}", hh / 8.0, None, None
                x_ant, seguidos = None, seguidos + 1
                if seguidos >= FALLOS and not euler:
                    # una unión que se acaba de vaciar corta su corriente de golpe y el trapecio, que la arrastra,
                    # ya no tiene solución razonable: se arranca otra vez, como tras un quiebro
                    i, paso = None, min(paso, ARRANQUE * h)
                continue
            seguidos = 0
            if signo is not None and lu.signo() != signo:
                if hh <= QUIETO * h:
                    signo = lu.signo()          # no era un modo que crece: la referencia no valía
                    continue
                fallo, paso = "un modo que crece más deprisa que el paso", hh / 4.0
                continue
            if e > 1.0:
                fallo, paso = f"error {e:.3g} veces la tolerancia", hh * max(0.1, 0.9 * e ** (-1.0 / 3.0))
                continue
            x_ant, h_ant = (None, None) if euler else (x, hh)
            x, q, i, mem = xn, qn, i_n, mem_n
            t = meta if recorta else t + hh
            for ln, hl in zip(lineas, hists):
                hl[0].append(t)
                for col, val in zip(hl[1:], R._estado_linea(x, ln)):
                    col.append(val)
            crece = min(4.0, 0.9 * max(e, 1e-6) ** (-1.0 / 3.0))
            siguiente = hh * crece
            # cambiar el paso obliga a factorizar otra vez: solo si se gana algo
            paso = min(h, max(paso, siguiente) if recorta and siguiente > paso * 0.5 else
                       hh if 1.0 <= crece < 1.3 else siguiente)
        t = meta
        tiempos.append(meta)
        estados.append(x + [0.0])
    hist = {}
    for ln, hl in zip(lineas, hists):
        corte = tiempos[-1] - ln[8]
        j = 0
        while j < len(hl[0]) - 1 and hl[0][j + 1] <= corte:
            j += 1
        hist[ln[0].upper()] = tuple(tuple(c[j:]) for c in hl)
    fin = {}
    for d, pos, sigue in zip(cargas.disp, cargas.donde, cargas.donde[1:] + [len(cargas.ramas)]):
        fin[d.ref] = (tuple(q[nc + nl + pos:nc + nl + sigue]), mem.get(pos))
    i = i or [0.0] * len(q)
    return R.TrazaRapida(tiempos, estados, sis,
                         ({ref.upper(): i[j] for j, (ref, *_r) in enumerate(caps) if ref},
                          {ref.upper(): i[nc + j] for j, (ref, *_r) in enumerate(bobs)}, hist, fin, {}))


__all__ = ["admite", "integra"]
