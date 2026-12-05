# SPDX-License-Identifier: MIT
"""DL-10: carreras con retardos **no nulos** en los circuitos de dos biestables de
``test_dos_biestables_exhaustivo``.

El modo en vivo del editor simula con retardo 0 (eso lo cubren las enumeraciones de
``test_dl10_intercambio.py`` y ``tests/herramientas/enumeracion_tres_biestables.py``). Aquí
el mismo diseño del editor, con un retardo entero ≥ 1 en la NOT y en cada biestable
(``DigitalDesign.set_delay``), pasa por el puente al motor de eventos (``desde_plano`` +
``Simulador``), con estímulos de ``a`` y del reloj en instantes enteros elegidos para que
coincidan a menudo con la llegada de un cambio por un retardo. Esas coincidencias son las
carreras con retardo: el reloj de un biestable llega en el mismo instante que el cambio de su
dato, que sale de otro biestable o de la NOT.

**Modelo de referencia.** Escrito aquí, a partir del modelo declarado en el docstring de
``motor.py`` y de ``Simulador._biestable``/``valores.biestable``, no de su código. No usa
cola ni ciclos delta: avanza instante a instante, aplica a la vez todo lo que madura en ese
instante y después evalúa cada elemento con los valores de antes y de después:

- NOT inercial, como mucho un cambio pendiente: un valor nuevo igual al pendiente lo deja
  estar; si es otro, anula el pendiente y lo programa si difiere del actual;
- biestable: programa Q⁺ en ``t + d`` si difiere del último valor programado (Q «interno»);
- flanco: Q⁺ con cada dato que cambió **en ese instante** con su valor de antes y con el de
  ahora (las completaciones de X/U también); si no coinciden, ``X`` (``U`` si hay una U);
- latch: transparente → Q⁺ = D; se cierra en el mismo instante en que cambia D → ``X``;
- arranque (t = 0): la NOT vale U y se evalúa; un latch transparente también; un biestable
  por flanco no hace nada.

Se compara la forma de onda **entera** de todas las redes, instante a instante hasta un
horizonte fijo (un lazo de latches transparentes con retardo oscila sin fin, por eso el
horizonte).

Límites declarados: el modelo comparte con el motor la **semántica declarada** (X ante una
violación de setup/hold de ancho cero, U/X por completaciones), así que no prueba que esa
semántica sea la física; prueba que el motor con cola y niveles delta la implementa en estos
casos. Solo retardos enteros, simétricos (tplh = tphl) y ≥ 1, el modelo inercial por defecto
y los 1296 circuitos de dos biestables; las muestras de estímulos y retardos son aleatorias
(semillas fijas), no exhaustivas.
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


def _referencia(spec, ini, dn, dff, cambios_a, cambios_clk, a0, clk0, modelo="inercial"):
    """Forma de onda de ``a``, ``clk``, ``na`` y de cada biestable en 0..H. ``dn`` y cada
    ``dff[k]`` son pares (tplh, tphl) enteros ≥ 1 (un entero vale por los dos)."""
    n = len(spec)
    dn = dn if isinstance(dn, tuple) else (dn, dn)
    dff = [x if isinstance(x, tuple) else (x, x) for x in dff]
    redes = ["a", "clk", "na", *range(n)]
    cur = {"a": str(a0), "clk": str(clk0), "na": "U"} | {k: str(ini[k]) for k in range(n)}
    estim = {("a", t): str(v) for t, v in cambios_a} | {("clk", t): str(v)
                                                       for t, v in cambios_clk}
    pend = {"na": []} | {k: [] for k in range(n)}            # [(t, v)] por conductor
    entradas = [[_fuente(k, s_) for s_ in spec[k][2]] for k in range(n)]

    def proyectado(cond):
        return pend[cond][-1][1] if pend[cond] else cur[cond]

    def programar(cond, t, nuevo):
        """Anula lo pendiente en ``t`` o después y programa si difiere de lo proyectado."""
        pend[cond] = [x for x in pend[cond] if x[0] < t]
        if nuevo != proyectado(cond):
            pend[cond].append((t, nuevo))

    def eval_not(s):
        nuevo = {"0": "1", "1": "0"}.get(cur["a"], "U" if cur["a"] == "U" else "X")
        if modelo == "transporte":
            programar("na", s + _d(dn, nuevo), nuevo)
            return
        if pend["na"] and pend["na"][-1][1] == nuevo:
            return
        pend["na"] = [x for x in pend["na"] if x[0] <= s]
        if nuevo != proyectado("na"):
            pend["na"].append((s + _d(dn, nuevo), nuevo))

    def eval_ff(k, s, antes, cambio):
        tipo, flanco, _src = spec[k]
        ins = entradas[k]
        activo = "1" if flanco == "asc" else "0"
        clk, clk_antes = cur["clk"], antes["clk"]
        q = proyectado(k)
        if tipo == "DLATCH":
            if s == 0:
                if clk != activo:
                    return
                nuevo = _resolver(tipo, q, [(cur[ins[0]],)])
            elif clk_antes == activo and clk != activo:          # se cierra
                if not cambio[ins[0]]:
                    return
                nuevo = "X"
            elif clk == activo:
                nuevo = _resolver(tipo, q, [(cur[ins[0]],)])
            else:
                return
        else:
            if s == 0 or clk_antes == clk or clk != activo:
                return
            opciones = [(antes[r], cur[r]) if cambio[r] else (cur[r],) for r in ins]
            nuevo = _resolver(tipo, q, list(itertools.product(*opciones)))
        if nuevo != q:
            programar(k, s + _d(dff[k], nuevo), nuevo)

    onda = {r: [] for r in redes}
    for s in range(H + 1):
        antes = dict(cur)
        if s:
            for r in ("a", "clk"):
                if (r, s) in estim:
                    cur[r] = estim[(r, s)]
            for cond, lista in pend.items():
                while lista and lista[0][0] == s:
                    cur[cond] = lista.pop(0)[1]
        cambio = {r: cur[r] != antes[r] for r in redes}
        if cambio["a"] or s == 0:
            eval_not(s)
        for k in range(n):
            if s == 0 or cambio["clk"] or any(cambio[r] for r in entradas[k]):
                eval_ff(k, s, antes, cambio)
        for r in redes:
            onda[r].append(cur[r])
    return onda


def _motor(spec, ini, dn, dff, cambios_a, cambios_clk, a0, clk0, modelo="inercial",
           escala=1):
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
    c, _alias = desde_plano({**els, **fijos}, wires, modelo=modelo)
    for e, v0, cambios in ((a, a0, cambios_a), (clk, clk0, cambios_clk)):
        c.redes[e] = str(v0)
        c.estimulos[f"s_{e}"] = Estimulo(
            f"s_{e}", e, ((Decimal(0), str(v0)),) + tuple((Decimal(t) / e_, str(v))
                                                         for t, v in cambios))
    tr = Simulador(c).ejecutar(hasta=Decimal(H) / e_)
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
