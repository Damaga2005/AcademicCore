# SPDX-License-Identifier: MIT
"""DL-10: carreras con retardos en los circuitos de dos y tres biestables de las
enumeraciones (``test_dos_biestables_exhaustivo`` y
``tests/herramientas/enumeracion_tres_biestables.py``).

El modo en vivo del editor simula con retardo 0 (eso lo cubren las enumeraciones). Aquí el
mismo diseño del editor, con retardos en la NOT y en cada biestable (``set_delay``), pasa por
el puente al motor de eventos (``desde_plano`` + ``Simulador``). Los estímulos de ``a`` y del
reloj caen en instantes enteros elegidos para que coincidan a menudo con la llegada de un
cambio por un retardo: esas coincidencias son las carreras con retardo.

**Modelo de referencia** (``_referencia``). Está escrito aquí a partir del modelo declarado en
el docstring de ``motor.py``, no de su código, y con otra estructura: no usa cola. Avanza
instante a instante y, dentro de cada instante, por **niveles delta**:

- el nivel 0 trae los estímulos y lo que llega de instantes anteriores; lo que se programa
  con retardo 0 desde el nivel L va al L + 1;
- en cada nivel se aplican **a la vez** todos los cambios y después se evalúa una vez cada
  elemento afectado (como VHDL);
- NOT inercial (un pendiente; anula lo posterior a ahora), de transporte (anula lo ≥ t) o de
  ventana (puntos de control en +tcd y +tpd: ¬a si ``a`` lleva estable tpd, si no X);
- biestable: programa Q⁺ en t + d(Q⁺) (hacia X/U, el menor de tplh y tphl) si difiere del
  último valor programado (Q interno); lo que programó en el mismo ciclo delta se retira;
- flanco: Q⁺ con cada dato que cambió **en el mismo nivel** que el reloj con su valor de
  antes y con el de ahora (completaciones de X/U incluidas); si no coinciden, X (U si hay U);
- latch: transparente → Q⁺ = D; se cierra en un instante en que D cambia (en cualquier
  nivel) → X;
- arranque (t = 0): la NOT vale U y se evalúa; un latch transparente también;
- un instante que no se asienta en ``NIVELES_MAX`` niveles oscila; el motor tiene que dar
  ``INVALID_CYCLE``.

Se compara la forma de onda **entera** de todas las redes, instante a instante hasta un
horizonte fijo (un lazo de latches con retardo oscila sin fin, por eso el horizonte).

Límites declarados:
- el modelo comparte con el motor la **semántica declarada** (X ante una violación de
  setup/hold de ancho cero, U/X por completaciones). No prueba que esa semántica sea la
  física, sino que el motor, con su cola y sus niveles delta, la implementa en estos casos;
- las muestras de estímulos y retardos son aleatorias (semillas fijas), no exhaustivas;
- la única puerta es una NOT. Las puertas de varias entradas con retardo las cubren DL-5 y
  la regresión de transporte de ``test_dl5_motor.py``.
"""

from __future__ import annotations

import itertools
import random
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from test_dl10_intercambio import _construir_dos, _dos_biestables

sys.path.insert(0, str(Path(__file__).resolve().parent / "herramientas"))
import enumeracion_tres_biestables as TRES

from academic_core.domain.digital.digital2.motor import Estimulo, Simulador
from academic_core.domain.digital.digital2.puente import desde_plano
from academic_core.domain.entities import DomainError

NDATOS = {"DFF": 1, "TFF": 1, "JKFF": 2, "DLATCH": 1}
H = 40          # horizonte
INICIO = 12     # nada cambia antes: la U de la NOT ya se ha ido (retardos ≤ 3)


def _caracteristica(tipo, q, datos):
    """Q⁺ en un flanco (o latch transparente) con valores 0/1."""
    if tipo in ("DFF", "DLATCH"):
        return datos[0]
    if tipo == "TFF":
        return q ^ datos[0]
    j, k = datos
    return (j & (1 - q)) | ((1 - k) & q)


def _resolver(tipo, q, opciones_datos):
    """Todas las completaciones de las opciones de cada dato y de Q; un valor si coinciden."""
    def op(v):
        return (int(v),) if v in "01" else (0, 1)
    res, hay_u = set(), q == "U"
    for datos in opciones_datos:
        hay_u |= "U" in datos
        for qq in op(q):
            for d in itertools.product(*(op(v) for v in datos)):
                res.add(_caracteristica(tipo, qq, d))
    if len(res) == 1:
        return str(res.pop())
    return "U" if hay_u else "X"


def _d(par, v):
    """Retardo hacia ``v`` de un par (tplh, tphl): el menor hacia X/U (modelo declarado)."""
    return par[0] if v == "1" else par[1] if v == "0" else min(par)


def _fuente(k, s_):
    """Red de un pin: ``a``, ``na``, el otro de dos (``otro``) o un índice absoluto."""
    if s_ in ("a", "na"):
        return s_
    return 1 - k if s_ == "otro" else s_


class _OscilaRef(Exception):
    """El modelo no se asienta en un instante (lazo de retardo cero)."""


NIVELES_MAX = 2000


def _referencia(spec, ini, dn, dff, cambios_a, cambios_clk, a0, clk0, modelo="inercial",
                tcd=None):
    """Forma de onda de ``a``, ``clk``, ``na`` y de cada biestable en 0..H.

    ``dn`` y cada ``dff[k]`` son pares (tplh, tphl) enteros ≥ 0 (un entero vale por los dos).
    ``modelo`` es el de la NOT: ``inercial``, ``transporte`` o ``ventana`` (con ``tcd``; tpd es
    el mayor del par). Dentro de un instante, **niveles delta**: el nivel 0 trae los estímulos
    y lo que llega de instantes anteriores; lo que se programa con retardo 0 desde el nivel L
    va al L + 1. En cada nivel se aplican a la vez todos los cambios y después se evalúa una
    vez cada elemento afectado. Lanza ``_OscilaRef`` si un instante pasa de ``NIVELES_MAX``."""
    n = len(spec)
    dn = dn if isinstance(dn, tuple) else (dn, dn)
    dff = [x if isinstance(x, tuple) else (x, x) for x in dff]
    tpd = max(dn)
    redes = ["a", "clk", "na", *range(n)]
    cur = {"a": str(a0), "clk": str(clk0), "na": "U"} | {k: str(ini[k]) for k in range(n)}
    estim: dict[int, dict] = {}
    for r, cambios in (("a", cambios_a), ("clk", cambios_clk)):
        for t, v in cambios:
            estim.setdefault(t, {})[r] = str(v)
    # pendientes por conductor, en orden de programación: [t, nivel, valor (None: punto de
    # control de la ventana), ciclo (s, L) en que se programó]
    pend: dict = {"na": []} | {k: [] for k in range(n)}
    entradas = [[_fuente(k, s_) for s_ in spec[k][2]] for k in range(n)]
    ultimo: dict = {}                        # red → instante de su último cambio
    cierre: dict = {}                        # latch → instante en que se cerró
    st = {"s": 0, "L": 0, "evento": False}

    def ciclo():                             # el arranque va antes del nivel 0
        return (st["s"], st["L"] if st["evento"] else -1)

    def prog(cond, t, v):
        nivel = st["L"] + 1 if (st["evento"] and t == st["s"]) else 0
        pend[cond].append((t, nivel, v, ciclo()))

    def proyectado(cond):
        vals = [e[2] for e in pend[cond] if e[2] is not None]
        return vals[-1] if vals else cur[cond]

    def quitar(cond, pred):
        pend[cond] = [e for e in pend[cond] if not pred(e)]

    def retirar(cond):
        c = ciclo()
        quitar(cond, lambda e: e[3] == c and e[2] is not None)

    def neg(v):
        return {"0": "1", "1": "0"}.get(v, "U" if v == "U" else "X")

    def eval_not(arranque):
        s = st["s"]
        nuevo = neg(cur["a"])
        if modelo == "ventana":
            if arranque:
                t = s + tpd
                quitar("na", lambda e: e[0] >= t)
                if nuevo != proyectado("na"):
                    prog("na", t, nuevo)
            else:
                prog("na", s + tcd, None)
                prog("na", s + tpd, None)
            return
        t = s + _d(dn, nuevo)
        if modelo == "transporte":
            retirar("na")
            quitar("na", lambda e: e[0] >= t)
            if nuevo != proyectado("na"):
                prog("na", t, nuevo)
            return
        if pend["na"] and pend["na"][-1][2] == nuevo:
            return
        quitar("na", lambda e: e[0] > s)
        if nuevo != proyectado("na"):
            prog("na", t, nuevo)

    def ventana_na():
        s = st["s"]
        u = ultimo.get("a")
        return neg(cur["a"]) if (u is None or u <= s - tpd) else "X"

    def eval_ff(k, antes, cambio, en_instante, arranque):
        s = st["s"]
        tipo, flanco, _src = spec[k]
        ins = entradas[k]
        activo = "1" if flanco == "asc" else "0"
        clk = cur["clk"]
        clk_antes = clk if arranque else antes["clk"]
        q = proyectado(k)
        if tipo == "DLATCH":
            inactivo = "0" if activo == "1" else "1"
            dato = (not arranque) and ins[0] in en_instante
            cierra = clk_antes != clk and clk_antes != inactivo and clk == inactivo
            if cierra:
                cierre[k] = s
            if clk == inactivo and ((cierra and dato)
                                    or (clk_antes == clk and dato and cierre.get(k) == s)):
                nuevo = "X"
            elif clk_antes == clk == inactivo:
                return
            elif clk == activo:
                nuevo = _resolver(tipo, q, [(cur[ins[0]],)])
            else:
                nuevo = q                                        # se cierra sin cambio de D
        else:
            if arranque or not cambio["clk"] or clk != activo:
                return
            opciones = [(antes[r], cur[r]) if cambio[r] else (cur[r],) for r in ins]
            nuevo = _resolver(tipo, q, list(itertools.product(*opciones)))
        retirar(k)
        if nuevo == proyectado(k):
            return
        t = s + _d(dff[k], nuevo)
        quitar(k, lambda e: e[0] >= t)
        if nuevo != proyectado(k):
            prog(k, t, nuevo)

    onda = {r: [] for r in redes}
    for s in range(H + 1):
        st.update(s=s, L=0, evento=False)
        if s == 0:                                               # arranque
            eval_not(True)
            for k in range(n):
                eval_ff(k, cur, {}, set(), True)
        en_instante: set = set()
        st["evento"] = True
        while True:
            L = st["L"]
            de_nivel = {c: [e for e in pend[c] if e[0] == s and e[1] == L] for c in pend}
            hay_estimulo = L == 0 and s in estim
            if not hay_estimulo and not any(de_nivel.values()):
                if any(e[0] == s for c in pend for e in pend[c]):
                    raise AssertionError("nivel saltado en el modelo")
                break
            if L > NIVELES_MAX:
                raise _OscilaRef(s)
            antes = dict(cur)
            if hay_estimulo:
                cur.update(estim[s])
            for c, es in de_nivel.items():
                pend[c] = [e for e in pend[c] if not (e[0] == s and e[1] == L)]
                for e in es:
                    if e[2] is not None:
                        cur[c] = e[2]
            for r in redes:
                if cur[r] != antes[r]:
                    ultimo[r] = s
            if any(e[2] is None for e in de_nivel["na"]):         # puntos de control
                v = ventana_na()
                if v != cur["na"]:
                    cur["na"] = v
                    ultimo["na"] = s
            cambio = {r: cur[r] != antes[r] for r in redes}
            en_instante |= {r for r in redes if cambio[r]}
            if cambio["a"]:
                eval_not(False)
            for k in range(n):
                if cambio["clk"] or any(cambio[r] for r in entradas[k]):
                    eval_ff(k, antes, cambio, en_instante, False)
            st["L"] = L + 1
        for r in redes:
            onda[r].append(cur[r])
    return onda


def _motor(spec, ini, dn, dff, cambios_a, cambios_clk, a0, clk0, modelo="inercial",
           escala=1, tcd=None):
    """El diseño del editor en el motor de eventos. Con ``escala`` > 1 todos los instantes y
    retardos se dividen por ella (fracciones exactas en ``Decimal``); se lee en t/escala."""
    if len(spec) == 2:
        d, a, clk = _construir_dos(spec, ini)
    else:
        d, a, clk = TRES._construir(spec, ini)
    e_ = Decimal(escala)

    def par(x):
        x = x if isinstance(x, tuple) else (x, x)
        return str(Decimal(x[0]) / e_), str(Decimal(x[1]) / e_)
    ffs = [e for e, el in d.elements.items() if el["type"] in NDATOS]
    nots = [e for e, el in d.elements.items() if el["type"] == "NOT"]
    d.set_delay(nots[0], *par(dn))
    for e, r in zip(ffs, dff):
        d.set_delay(e, *par(r))
    els, wires = d.datos_planos()
    fijos = {e: {**els[e], "mode": "const", "initial": "LOW"} for e in (a, clk)}
    c, _alias = desde_plano({**els, **fijos}, wires, modelo=modelo,
                            contaminacion=None if tcd is None else Decimal(tcd) / e_)
    for e, v0, cambios in ((a, a0, cambios_a), (clk, clk0, cambios_clk)):
        c.redes[e] = str(v0)
        c.estimulos[f"s_{e}"] = Estimulo(
            f"s_{e}", e, ((Decimal(0), str(v0)),) + tuple((Decimal(t) / e_, str(v))
                                                         for t, v in cambios))
    try:
        tr = Simulador(c, max_delta=20_000).ejecutar(hasta=Decimal(H) / e_)
    except DomainError as e:
        if "INVALID_CYCLE" in str(e):
            return "oscila"
        raise
    nombre = {"a": a, "clk": clk, "na": nots[0]} | dict(enumerate(ffs))
    return {k: [tr.valor_en(r, Decimal(t) / e_) for t in range(H + 1)]
            for k, r in nombre.items()}


def _ondas(rng):
    """Cambios de ``a`` y del reloj en [INICIO, INICIO + 14], con valores alternos."""
    def onda(v0, n):
        ts = sorted(rng.sample(range(INICIO, INICIO + 15), n))
        out, v = [], v0
        for t in ts:
            v = 1 - v
            out.append((t, v))
        return out
    a0, clk0 = rng.randint(0, 1), rng.randint(0, 1)
    return a0, clk0, onda(a0, rng.randint(0, 4)), onda(clk0, rng.randint(2, 6))


def _coincidencias(spec, dn, dff, cambios_a, cambios_clk, ref):
    """¿Cambia el dato de algún biestable en el mismo instante que su reloj?"""
    tclk = {t for t, _v in cambios_clk}
    for k, (_t, _f, src) in enumerate(spec):
        for s_ in src:
            r = _fuente(k, s_)
            if any(ref[r][t] != ref[r][t - 1] for t in tclk):
                return True
    return False


_CUENTA = {"casos": 0, "coinciden": 0, "x": 0}
_HECHAS: set[int] = set()   # semillas terminadas en este proceso


@pytest.mark.parametrize("semilla", range(6))
def test_motor_con_retardos_igual_al_modelo_por_instantes(semilla):
    rng = random.Random(9100 + semilla)
    circuitos = list(_dos_biestables())
    for _ in range(700):
        spec = rng.choice(circuitos)
        ini = (rng.randint(0, 1), rng.randint(0, 1))
        dn, dff = rng.randint(1, 3), (rng.randint(1, 3), rng.randint(1, 3))
        a0, clk0, ca, cc = _ondas(rng)
        ref = _referencia(spec, ini, dn, dff, ca, cc, a0, clk0)
        mot = _motor(spec, ini, dn, dff, ca, cc, a0, clk0)
        assert mot == ref, (spec, ini, dn, dff, a0, clk0, ca, cc,
                            {k: (mot[k], ref[k]) for k in ref if mot[k] != ref[k]})
        _CUENTA["casos"] += 1
        _CUENTA["coinciden"] += _coincidencias(spec, dn, dff, ca, cc, ref)
        _CUENTA["x"] += any(v in "XU" for k in (0, 1) for v in ref[k][INICIO:])
    _HECHAS.add(semilla)


def _par(rng):
    """Retardo (tplh, tphl) con cada uno de 1 a 3: simétrico o no."""
    return (rng.randint(1, 3), rng.randint(1, 3))


_CUENTA2 = {"casos": 0, "coinciden": 0, "x": 0, "asimetricos": 0, "transporte": 0,
            "fraccion": 0, "tres": 0}
_HECHAS2: set[tuple[str, int]] = set()


def _caso(rng, circuitos, n):
    spec = rng.choice(circuitos)
    ini = tuple(rng.randint(0, 1) for _ in range(n))
    dn, dff = _par(rng), tuple(_par(rng) for _ in range(n))
    modelo = rng.choice(("inercial", "transporte"))
    escala = rng.choice((1, 2, 4))
    a0, clk0, ca, cc = _ondas(rng)
    ref = _referencia(spec, ini, dn, dff, ca, cc, a0, clk0, modelo)
    mot = _motor(spec, ini, dn, dff, ca, cc, a0, clk0, modelo, escala)
    assert mot == ref, (spec, ini, dn, dff, modelo, escala, a0, clk0, ca, cc,
                        {k: (mot[k], ref[k]) for k in ref if mot[k] != ref[k]})
    c = _CUENTA2
    c["casos"] += 1
    c["coinciden"] += _coincidencias(spec, dn, dff, ca, cc, ref)
    c["x"] += any(v in "XU" for k in range(n) for v in ref[k][INICIO:])
    c["asimetricos"] += any(p[0] != p[1] for p in (dn, *dff))
    c["transporte"] += modelo == "transporte"
    c["fraccion"] += escala > 1
    c["tres"] += n == 3


@pytest.mark.parametrize("semilla", range(6))
def test_retardos_asimetricos_transporte_y_fracciones(semilla):
    """Dos biestables con tplh ≠ tphl (el menor hacia X/U), la NOT inercial o de transporte
    y los instantes y retardos divididos por 1, 2 o 4 en el motor (fracciones exactas)."""
    rng = random.Random(9200 + semilla)
    circuitos = list(_dos_biestables())
    for _ in range(500):
        _caso(rng, circuitos, 2)
    _HECHAS2.add(("dos", semilla))


@pytest.mark.parametrize("semilla", range(4))
def test_tres_biestables_con_retardo(semilla):
    """Los 29 848 circuitos canónicos de tres biestables (muestreados) con retardos."""
    rng = random.Random(9300 + semilla)
    circuitos = TRES.circuitos()
    for _ in range(400):
        _caso(rng, circuitos, 3)
    _HECHAS2.add(("tres", semilla))


def test_las_muestras_ampliadas_no_son_vacias():
    """Recuentos mínimos de las dos pruebas anteriores (completa las semillas que falten)."""
    for s in range(6):
        if ("dos", s) not in _HECHAS2:
            test_retardos_asimetricos_transporte_y_fracciones(s)
    for s in range(4):
        if ("tres", s) not in _HECHAS2:
            test_tres_biestables_con_retardo(s)
    c = _CUENTA2
    assert c["casos"] == 4600 and c["tres"] == 1600, c
    assert c["coinciden"] >= 1000 and c["x"] >= 500, c
    assert c["asimetricos"] >= 3000 and c["transporte"] >= 1500 and c["fraccion"] >= 2000, c


_CUENTA3 = {"casos": 0, "oscila": 0, "nulos": 0, "ventana": 0, "transporte": 0, "tres": 0,
            "coinciden": 0, "x": 0}
_HECHAS3: set[int] = set()


def _par0(rng):
    """Par (tplh, tphl) con cada uno de 0 a 3, el 0 con más peso."""
    return (rng.choice((0, 0, 1, 2, 3)), rng.choice((0, 0, 1, 2, 3)))


@pytest.mark.parametrize("semilla", range(8))
def test_retardos_nulos_mezclados_y_ventana(semilla):
    """Retardos nulos mezclados con no nulos (niveles delta dentro de un instante), la NOT
    inercial, de transporte o de ventana (tcd entre 0 y tpd), con dos o tres biestables y la
    escala 1, 2 o 4. Igual al modelo por niveles, o los dos oscilan (``INVALID_CYCLE``)."""
    rng = random.Random(9400 + semilla)
    dos, tres = list(_dos_biestables()), TRES.circuitos()
    c = _CUENTA3
    for _ in range(400):
        n = rng.choice((2, 2, 3))
        spec = rng.choice(dos if n == 2 else tres)
        ini = tuple(rng.randint(0, 1) for _ in range(n))
        dn, dff = _par0(rng), tuple(_par0(rng) for _ in range(n))
        modelo = rng.choice(("inercial", "transporte", "ventana"))
        tcd = rng.randint(0, max(dn)) if modelo == "ventana" else None
        escala = rng.choice((1, 2, 4))
        a0, clk0, ca, cc = _ondas(rng)
        try:
            ref = _referencia(spec, ini, dn, dff, ca, cc, a0, clk0, modelo, tcd)
        except _OscilaRef:
            ref = "oscila"
        mot = _motor(spec, ini, dn, dff, ca, cc, a0, clk0, modelo, escala, tcd)
        caso = (spec, ini, dn, dff, modelo, tcd, escala, a0, clk0, ca, cc)
        if ref == "oscila" or mot == "oscila":
            assert ref == mot, (caso, ref if ref == "oscila" else "modelo asentado", mot
                                if mot == "oscila" else "motor asentado")
            c["oscila"] += 1
        else:
            assert mot == ref, (caso, {k: ("".join(mot[k]), "".join(ref[k]))
                                       for k in ref if mot[k] != ref[k]})
            c["coinciden"] += _coincidencias(spec, dn, dff, ca, cc, ref)
            c["x"] += any(v in "XU" for k in range(n) for v in ref[k][INICIO:])
        c["casos"] += 1
        c["nulos"] += 0 in (*dn, *(x for p in dff for x in p))
        c["ventana"] += modelo == "ventana"
        c["transporte"] += modelo == "transporte"
        c["tres"] += n == 3
    _HECHAS3.add(semilla)


def test_retardos_nulos_y_ventana_no_son_vacios():
    """Recuentos mínimos de la prueba anterior (completa las semillas que falten)."""
    for s in range(8):
        if s not in _HECHAS3:
            test_retardos_nulos_mezclados_y_ventana(s)
    c = _CUENTA3
    assert c["casos"] == 3200, c
    assert c["nulos"] >= 2000 and c["ventana"] >= 800 and c["transporte"] >= 800, c
    assert c["tres"] >= 800 and c["coinciden"] >= 500 and c["x"] >= 300, c
    # oscilar al azar es raro (hace falta un lazo de latches de retardo 0 con valores
    # distintos): se cubre con test_lazo_de_retardo_cero_oscila_en_los_dos


def test_las_muestras_tienen_carreras_con_retardo():
    """La prueba anterior no es vacía: muchas muestras tienen un dato que cambia en el mismo
    instante que el reloj y en bastantes sale X (o U) después del arranque. Con
    ``pytest -n`` se ejecutan aquí las semillas que este proceso no haya visto."""
    for s in sorted(set(range(6)) - _HECHAS):
        test_motor_con_retardos_igual_al_modelo_por_instantes(s)
    assert _CUENTA["casos"] == 4200, _CUENTA
    assert _CUENTA["coinciden"] >= 600, _CUENTA
    assert _CUENTA["x"] >= 300, _CUENTA


def test_carrera_con_retardo_a_mano():
    """Un caso escrito a mano: DFF1 (D = a) con retardo 2 y DFF2 (D = DFF1) por el mismo
    flanco; el reloj sube en 14 y en 16. En 16, Q1 cambia (llega de 14 + 2) a la vez que el
    flanco: carrera, Q2 = X. Con el segundo flanco en 17, no hay carrera y Q2 = 1."""
    spec = (("DFF", "asc", ("a",)), ("DFF", "asc", ("otro",)))
    for t2, esperado in ((16, "X"), (17, "1")):
        cc = [(14, 1), (15, 0), (t2, 1)]
        ref = _referencia(spec, (0, 0), 1, (2, 1), [(13, 1)], cc, 0, 0)
        mot = _motor(spec, (0, 0), 1, (2, 1), [(13, 1)], cc, 0, 0)
        assert mot == ref
        assert ref[0][16] == "1" and ref[1][H] == esperado, (ref[0], ref[1])


@pytest.mark.parametrize("dato_primero", [True, False])
def test_latch_que_se_abre_con_d_cambiando_y_retardos_asimetricos(dato_primero):
    """Regresión del motor (encontrada por las muestras con tplh ≠ tphl): el latch se abre
    en t = 10 a la vez que D baja de 1 a 0, con tplh = 2 y tphl = 3. Si la cola procesaba
    antes el reloj, el latch programaba el 1 viejo en 12 y el 0 en 13, y el anular «desde 13»
    dejaba un impulso de 1 en [12, 13) que con el otro orden no salía. Ahora lo programado
    en el mismo ciclo delta se retira al reevaluar: Q se queda en 0 con los dos órdenes."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    if dato_primero:
        dd, clk = d.add_input(0, 0), d.add_input(0, 40)
    else:
        clk, dd = d.add_input(0, 40), d.add_input(0, 0)
    la = d.add_gate("DLATCH", 60, 0)
    d.set_flipflop(la, inicial=0)
    d.set_delay(la, 2, 3)
    d.connect(dd, la, 0)
    d.connect(clk, la, 1)
    d.connect(la, d.add_output(140, 0), 0)
    els, wires = d.datos_planos()
    fijos = {e: {**els[e], "mode": "const", "initial": "LOW"} for e in (dd, clk)}
    c, _alias = desde_plano({**els, **fijos}, wires)
    for e, cambios in ((dd, ((0, "0"), (2, "1"), (10, "0"))),
                       (clk, ((0, "0"), (10, "1"), (20, "0")))):
        c.estimulos[f"s_{e}"] = Estimulo(f"s_{e}", e, tuple((Decimal(t), v)
                                                           for t, v in cambios))
    tr = Simulador(c).ejecutar()
    assert [tr.valor_en(la, Decimal(t)) for t in range(25)] == ["0"] * 25


def test_lo_que_madura_en_el_ciclo_en_proceso_no_se_anula():
    """Regresión del motor (encontrada con retardos nulos mezclados): JK1 (J = K = a,
    tplh = 3, tphl = 0) conmuta a 1 en el flanco de t = 23, que madura en t = 26 (nivel 0).
    En t = 26 sube otra vez el reloj a la vez que baja ``a``: JK1 da X con retardo 0. Antes
    ese «anular desde 26» borraba el 1 que maduraba en el mismo ciclo delta (aún en la cola,
    detrás del estímulo del reloj), así que K de JK0 no cambiaba en el nivel 0 y JK0 se
    quedaba en 1; con el otro orden de la cola vería la carrera. Ahora lo comprometido se
    aplica: K de JK0 (= Q1) cambia 0 → 1 a la vez que su flanco y, con Q0 = 1, J = 1/0 y
    K = 0/1 dan 1 o 0: X en 26 + 1 (hacia X, el menor de (2, 1))."""
    spec = (("JKFF", "asc", ("a", "otro")), ("JKFF", "asc", ("a", "a")))
    args = (spec, (1, 0), (3, 1), ((2, 1), (3, 0)), [(12, 1), (14, 0), (19, 1), (26, 0)],
            [(23, 1), (25, 0), (26, 1)], 0, 0, "transporte")
    mot = _motor(*args)
    assert mot == _referencia(*args)
    assert mot[1][26] == "X"                     # Q1: el 1 de t = 26 y después la X
    assert mot[0][26] == "1" and mot[0][27:] == ["X"] * (H - 26)


def test_lazo_de_retardo_cero_oscila_en_los_dos():
    """Dos latches transparentes desde el arranque, cada uno con D = el otro, Q = (0, 1) y
    retardo 0: intercambian sus valores en cada nivel delta sin fin. El modelo por niveles
    oscila y el motor da ``INVALID_CYCLE``. Con retardo 1 en los dos, intercambian sus
    valores cada instante (sin error) hasta que el reloj los cierra en t = 20 mientras su D
    cambia: X. Con 0 en uno y 1 en el otro se asientan en (1, 1). Las formas de onda
    coinciden con el modelo."""
    spec = (("DLATCH", "asc", ("otro",)), ("DLATCH", "asc", ("otro",)))
    args = ((0, 1), (1, 1), ((0, 0), (0, 0)), [], [(20, 0)], 0, 1)
    with pytest.raises(_OscilaRef):
        _referencia(spec, *args)
    assert _motor(spec, *args) == "oscila"
    args = ((0, 1), (1, 1), ((1, 1), (1, 1)), [], [(20, 0)], 0, 1)
    ref = _referencia(spec, *args)
    assert _motor(spec, *args) == ref
    assert "".join(ref[0][:21]) == "01" * 10 + "0"   # oscila con periodo 2
    assert ref[0][21:] == ["X"] * (H - 20)           # se cierra con D cambiando: X
    args = ((0, 1), (1, 1), ((0, 0), (1, 1)), [], [(20, 0)], 0, 1)
    ref = _referencia(spec, *args)
    assert _motor(spec, *args) == ref
    assert ref[0][1:] == ["1"] * H and ref[1][1:] == ["1"] * H


@pytest.mark.parametrize("orden", [("a_lat", "z_not"), ("z_lat", "a_not")])
def test_lazo_que_oscila_al_arrancar_no_depende_del_orden(orden):
    """Regresión: latch transparente desde t = 0 con D = NOT(Q), Q inicial 0, retardo 0.
    Con el motor anterior, el resultado dependía del orden de los ids. Con el latch delante,
    su U de arranque llegaba primero y una reevaluación borraba el valor de la NOT, aún en la
    cola, y el lazo se quedaba en U. Con la NOT delante oscilaba: ``INVALID_CYCLE``. Ahora lo
    del arranque está comprometido y es ``INVALID_CYCLE`` con los dos órdenes."""
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta
    lat, nt = orden
    c = Circuito()
    c.red("en", "1")
    c.red("q", "0")
    c.red("nq", "U")
    c.puerta(Puerta(lat, "DLATCH", ("nq", "en"), "q"))
    c.puerta(Puerta(nt, "NOT", ("q",), "nq"))
    with pytest.raises(DomainError, match="INVALID_CYCLE"):
        Simulador(c, max_delta=2000).ejecutar()
