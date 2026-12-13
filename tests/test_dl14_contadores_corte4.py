# SPDX-License-Identifier: MIT
"""DL-14 corte 4: división de frecuencia (``seq.division``), contadores de rizado
(``seq.rizado``), registros diseñados con biestables (``seq.registros_diseno``) y la pestaña
«Contadores» (``application.digital_contadores``, ``ui.digital_contadores_view``).

Oráculos independientes del motor:

- un simulador síncrono escrito aquí con las ecuaciones características de los libros
  (D: Q⁺ = D; T: Q⁺ = T ⊕ Q; JK: Q⁺ = JQ' + K'Q; SR: Q⁺ = S + R'Q) que evalúa las
  ecuaciones del motor por su cuenta;
- la regla de los libros para el sentido de un contador de rizado (flanco de bajada y
  reloj de Q, o flanco de subida y reloj de Q': cuenta hacia arriba) frente a la
  simulación por eventos;
- registros de desplazamiento hechos con listas de Python (no con las ecuaciones);
- un contador entero con decodificación de los bits a 1 escrita aquí.
"""

from __future__ import annotations

import itertools
import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import asincrono as A
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import division as DV
from academic_core.domain.digital.seq import registros as REG
from academic_core.domain.digital.seq import registros_diseno as RD
from academic_core.domain.digital.seq import rizado as RZ
from academic_core.errors import ValidationError


def _car(tipo: str, q: int, p: dict) -> int | None:
    if tipo == "D":
        return p["D"]
    if tipo == "T":
        return p["T"] ^ q
    if tipo == "JK":
        return (p["J"] & (1 - q)) | ((1 - p["K"]) & q)
    if p["S"] and p["R"]:
        return None
    return p["S"] | ((1 - p["R"]) & q)


PINES = {"D": ("D",), "T": ("T",), "JK": ("J", "K"), "SR": ("S", "R")}


def _paso_oraculo(tipo, ecs: dict, nb, codigo: str, extra=None) -> str | None:
    env = {b: int(codigo[i]) for i, b in enumerate(nb)}
    env.update(extra or {})
    out = ""
    for i, b in enumerate(nb):
        suf = b[1:]
        p = {pin: evaluate(ecs[f"{pin}{suf}"], env) for pin in PINES[tipo]}
        q = _car(tipo, env[b], p)
        if q is None:
            return None
        out += str(q)
    return out


# -- recorrido de un contador dado ------------------------------------------------------------

def _ecs_aleatorias(rnd, tipo, nb):
    lits = list(nb) + [b + "'" for b in nb] + ["1", "0"]
    ecs = {}
    for b in nb:
        for pin in PINES[tipo]:
            ts = [" ".join(rnd.sample(lits, rnd.randint(1, 2))) for _ in range(rnd.randint(1, 2))]
            ecs[f"{pin}{b[1:]}"] = " + ".join(ts)
    return ecs


@pytest.mark.parametrize("semilla", range(40))
def test_recorrido_igual_que_el_simulador_de_los_libros(semilla):
    rnd = random.Random(semilla)
    tipo = rnd.choice(["D", "T", "JK"])
    k = rnd.randint(1, 4)
    nb = tuple(f"Q{i}" for i in range(k - 1, -1, -1))
    ecs = {f: parse_expr(e) for f, e in _ecs_aleatorias(rnd, tipo, nb).items()}
    ini = "".join(rnd.choice("01") for _ in range(k))
    r = DV.recorrido(tipo, ecs, nb, ini, ciclos=2 ** k + 2)
    c = ini
    esperado = [c]
    for _ in range(2 ** k + 2):
        c = _paso_oraculo(tipo, ecs, nb, c)
        esperado.append(c)
    assert list(r.estados) == esperado
    # el ciclo: los códigos que se repiten con periodo; sentido por la definición
    r2 = DV.recorrido(tipo, ecs, nb, ini)
    assert r2.ciclo and set(r2.ciclo) <= set(esperado)
    vals = [int(x, 2) for x in r2.ciclo]
    L = len(vals)
    sube = L >= 2 and any(all(vals[(i + j) % L] == vals[i] + j for j in range(L)) for i in range(L))
    baja = L >= 2 and any(all(vals[(i + j) % L] == vals[i] - j for j in range(L)) for i in range(L))
    assert r2.sentido == ("asc" if sube else "desc" if baja else None)


def test_recorrido_errores():
    with pytest.raises(ValidationError):
        DV.recorrido("D", {"D0": "X"}, ("Q0",), "0")          # entrada que no es bit
    with pytest.raises(ValidationError):
        DV.recorrido("D", {"D1": "Q0"}, ("Q0",), "0")         # función que no toca
    with pytest.raises(ValidationError):
        DV.recorrido("D", {"D0": "Q0'"}, ("Q0",), "01")       # inicial de otro ancho
    with pytest.raises(ValidationError):
        DV.recorrido("SR", {"S0": "1", "R0": "1"}, ("Q0",), "0")   # S = R = 1


# -- división -----------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(30))
def test_division_contra_fuerza_bruta(semilla):
    rnd = random.Random(semilla)
    p = rnd.randint(1, 8)
    base = [rnd.randint(0, 1) for _ in range(p)]
    v = base * rnd.randint(1, 4)
    d = DV.division(v)
    # periodo mínimo por fuerza bruta: el menor desplazamiento que deja la señal igual
    L = len(v)
    pm = next(s for s in range(1, L + 1) if L % s == 0 and v == v[s:] + v[:s])
    assert d.periodo == pm
    assert d.altos == sum(v[:pm])
    assert d.ciclo_trabajo == Fraction(sum(v), L)


def test_division_errores():
    for malo in ([], [0, 2]):
        with pytest.raises(ValidationError):
            DV.division(malo)


@pytest.mark.parametrize("texto,hz", [("1.5 kHz", Decimal(1500)), ("25kHz", Decimal(25000)), ("60 Hz", Decimal(60)),
                                      ("2 MHz", Decimal(2_000_000)), ("1,5 kHz", Decimal(1500)), (440, Decimal(440))])
def test_frecuencia(texto, hz):
    assert DV.frecuencia(texto) == hz


@pytest.mark.parametrize("malo", ["", "kHz", "-3 Hz", "0", "abc Hz", True])
def test_frecuencia_mala(malo):
    with pytest.raises(ValidationError):
        DV.frecuencia(malo)


@pytest.mark.parametrize("semilla", range(20))
def test_frecuencias_cadena_contra_fracciones(semilla):
    rnd = random.Random(semilla)
    f = rnd.randint(1, 10**6)
    ns = [rnd.randint(1, 16) for _ in range(rnd.randint(1, 5))]
    got = DV.frecuencias(f, ns)
    acc = Fraction(f)
    for g, n in zip(got, ns, strict=True):
        acc /= n
        # exacto cuando el cociente es decimal finito; si no, Decimal con 28 cifras
        assert abs(Fraction(g) - acc) <= acc * Fraction(1, 10**25)


@pytest.mark.parametrize("cod", DV.CODIFICACIONES)
@pytest.mark.parametrize("tipo", ["D", "T", "JK", "SR"])
def test_divisor_medido_con_el_simulador_de_los_libros(cod, tipo):
    for n in range(2, 13):
        if cod == "johnson" and n % 2:
            continue
        if cod == "anillo" and n > 8:
            continue
        for altos in sorted({1, n // 2, n - 1}):
            if cod == "johnson" and altos != n // 2:
                continue
            dv = DV.disenar_divisor(n, altos, biestable=tipo, codificacion=cod)
            d = dv.diseno
            nb = d.sintesis.bits
            c = d.secuencia[0]
            ys = []
            for _ in range(3 * n):
                env = {b: int(c[i]) for i, b in enumerate(nb)}
                ys.append(evaluate(d.sintesis.salidas["Y"], env))
                c = _paso_oraculo(tipo, d.ecuaciones, nb, c)
            assert ys[:n] * 3 == ys, (cod, tipo, n)
            # periodo exacto n: ningún desplazamiento menor la deja igual
            assert all(ys[:n] != ys[s:s + n] for s in range(1, n)), (cod, tipo, n)
            assert sum(ys[:n]) == altos
            assert dv.medida == DV.Division(n, altos) and dv.cumple


def test_divisor_ciclo_de_trabajo_y_errores():
    assert DV.disenar_divisor(10, ciclo_trabajo="30%").medida == DV.Division(10, 3)
    assert DV.disenar_divisor(8, ciclo_trabajo=Fraction(3, 4)).medida == DV.Division(8, 6)
    for kw in ({"n": 5, "ciclo_trabajo": "50%"}, {"n": 7, "codificacion": "johnson"},
               {"n": 10, "codificacion": "anillo"}, {"n": 1}, {"n": 4, "altos": 4},
               {"n": 4, "codificacion": "gray"}, {"n": 4, "salida": "Q0"}):
        with pytest.raises(ValidationError):
            DV.disenar_divisor(**kw)


def _decod_oraculo(etapas, decodifica, carga, borrado):
    """Contador entero en base mixta con el decodificador de los unos escrito aquí."""
    def bits(v):
        s = ""
        for m in etapas:
            w = 4 if m == 10 else m.bit_length() - 1
            s = format(v % m, f"0{w}b") + s
            v //= m
        return s
    total = 1
    for m in etapas:
        total *= m
    unos = {i for i, ch in enumerate(bits(decodifica)) if ch == "1"}

    def act(v):
        return all(bits(v)[i] == "1" for i in unos)
    v, vistos, trans = carga, [carga], set()
    while True:
        if borrado == "sincrono":
            v = carga if act(v) else (v + 1) % total
        else:
            v = (v + 1) % total
            if act(v):
                trans.add(v)
                v = carga
        if v == carga:
            return tuple(vistos), tuple(sorted(trans))
        vistos.append(v)


@pytest.mark.parametrize("semilla", range(40))
def test_modulo_por_decodificacion_contra_oraculo(semilla):
    rnd = random.Random(semilla)
    etapas = tuple(rnd.choice([2, 4, 8, 10, 16]) for _ in range(rnd.randint(1, 3)))
    total = 1
    for m in etapas:
        total *= m
    dec = rnd.randint(1, total - 1)
    borrado = rnd.choice(["asincrono", "sincrono"])
    r = DV.modulo_por_decodificacion(dec, etapas, 0, borrado)
    sec, trans = _decod_oraculo(etapas, dec, 0, borrado)
    assert (r.secuencia, r.transitorios) == (sec, trans)


@pytest.mark.parametrize("n", range(2, 16))
def test_binario_con_decodificacion_de_unos_da_n_o_n_mas_1(n):
    """Contando hacia arriba, el primer código que contiene los unos de N es N."""
    assert DV.modulo_por_decodificacion(n, (16,), borrado="asincrono").modulo == n
    assert DV.modulo_por_decodificacion(n, (16,), borrado="sincrono").modulo == n + 1


def test_modulo_por_decodificacion_errores():
    for args in ((0, (16,)), (16, (16,)), (5, (12,)), (5, ()), (5, (16,), 0, "otro"), (3, (16,), 7)):
        with pytest.raises(ValidationError):
            DV.modulo_por_decodificacion(*args)


def test_cronograma_de_un_diseno_con_entradas():
    from academic_core.domain.digital.seq.contadores import disenar_contador
    d = disenar_contador("00 01 10 11", "D", ("A", "B"), sentido="X")
    cr = DV.cronograma(d, 4, entradas=[1, 1, 0, 0])
    assert cr.estados == ("00", "01", "10", "01", "00")
    with pytest.raises(ValidationError):
        DV.cronograma(d, 2, inicio="0")


# -- rizado -------------------------------------------------------------------------------

@pytest.mark.parametrize("tipo", RZ.TIPOS)
@pytest.mark.parametrize("flanco", ["asc", "desc"])
@pytest.mark.parametrize("fuente", ["Q", "Q'"])
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_sentido_de_rizado_segun_la_regla_de_los_libros(tipo, flanco, fuente, n):
    a = RZ.analizar_rizado(RZ.contador_rizado(n, tipo, flanco, fuente))
    regla = "asc" if (fuente == "Q") == (flanco == "desc") else "desc"
    if n == 1:
        assert a.modulo == 2
    else:
        assert a.sentido == regla
        assert a.modulo == 2 ** n


@pytest.mark.parametrize("tau", [1, 2, 3])
@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_retardos_k_tau_y_divisiones(tau, n):
    a = RZ.analizar_rizado(RZ.contador_rizado(n, "T", "desc", "Q", tpd=tau))
    assert {k: int(v) for k, v in a.retardos.items()} == {f"Q{k}": (k + 1) * tau for k in range(n)}
    assert a.asentamiento == n * tau
    assert a.frecuencia_maxima() == Fraction(1, n * tau)
    assert a.frecuencia_maxima(t_extra=2) == Fraction(1, n * tau + 2)
    assert {k: d.periodo for k, d in a.divisiones.items()} == {f"Q{k}": 2 ** (k + 1) for k in range(n)}
    assert all(d.ciclo_trabajo == Fraction(1, 2) for d in a.divisiones.values())
    assert a.frecuencia("Q0", "1 kHz") == Decimal(500)


@pytest.mark.parametrize("n", [2, 3, 4])
def test_muestras_sin_asentar_justo_en_el_limite(n):
    bs = RZ.contador_rizado(n, "T", "desc", "Q", tpd=1)
    assert RZ.analizar_rizado(bs, periodo=2 * n).muestras_sin_asentar        # P/2 = n·tpd
    assert not RZ.analizar_rizado(bs, periodo=2 * n + 1).muestras_sin_asentar


@pytest.mark.parametrize("modulo", range(2, 16))
def test_modulo_arriba_con_clr(modulo):
    a = RZ.analizar_rizado(RZ.contador_rizado(4, "JK", "desc", "Q", modulo=modulo))
    assert a.ciclo == tuple(format(v, "04b") for v in range(modulo))
    assert a.decodificados == (format(modulo, "04b"),)
    assert format(modulo, "04b") in a.falsos
    # la misma simulación que el contador de DL-8 (T por flanco de bajada)
    s1 = A.simular(RZ.contador_rizado(4, "T", "desc", "Q", modulo=modulo), 40, 20)
    s2 = A.simular(A.contador(4, "asc", modulo), 40, 20)
    assert s1.asentados == s2.asentados


@pytest.mark.parametrize("n", [2, 3, 4])
def test_disenar_rizado_hacia_abajo_cumple_si_y_solo_si_no_cruza_el_msb(n):
    """Límite declarado: la carga al llegar a todo unos se dispara también en el estado
    intermedio al pasar de 10…0 a 01…1; así que cumple ⇔ N ≤ 2^(n−1)."""
    for N in range(2, 2 ** n):
        for flanco in ("asc", "desc"):
            d = RZ.disenar_rizado(n, "desc", "JK", flanco, modulo=N)
            assert RZ.cumple(d) == (N <= 2 ** (n - 1)), (n, N, flanco)


@pytest.mark.parametrize("sentido", ["asc", "desc"])
@pytest.mark.parametrize("flanco", ["asc", "desc"])
@pytest.mark.parametrize("tipo", RZ.TIPOS)
def test_disenar_rizado_sin_modulo_cumple(sentido, flanco, tipo):
    d = RZ.disenar_rizado(4, sentido, tipo, flanco)
    assert RZ.cumple(d)
    assert RZ.analizar_rizado(d.biestables).sentido == sentido


def test_rizado_errores():
    for args in ((0,), (11,), (3, "SR"), (3, "T", "desc", "Q''"), (3, "T", "desc", "Q", 8),
                 (3, "T", "desc", "Q", 1)):
        with pytest.raises(ValidationError):
            RZ.contador_rizado(*args)
    with pytest.raises(ValidationError):
        RZ.disenar_rizado(3, "otro")
    with pytest.raises(ValidationError):
        RZ.disenar_rizado(3, "asc", "T", "medio")
    with pytest.raises(ValidationError):
        RZ.analizar_rizado(RZ.contador_rizado(2), periodo=0)


# -- registros ----------------------------------------------------------------------------

def _op_oraculo(op, q: list, ser_d, ser_i, par: list) -> list:
    """q y par: listas con el bit de más peso primero."""
    n = len(q)
    if op == "conservar":
        return q[:]
    if op == "borrar":
        return [0] * n
    if op == "poner":
        return [1] * n
    if op == "complementar":
        return [1 - x for x in q]
    if op == "cargar":
        return par[:]
    if op == "derecha":            # hacia Q0: entra por Q(n−1)
        return [ser_d] + q[:-1]
    if op == "izquierda":          # hacia Q(n−1): entra por Q0
        return q[1:] + [ser_i]
    if op == "rotar_derecha":
        return [q[-1]] + q[:-1]
    return q[1:] + [q[0]]          # rotar_izquierda


@pytest.mark.parametrize("semilla", range(60))
def test_registro_contra_listas_de_python(semilla):
    rnd = random.Random(semilla)
    n = rnd.randint(1, 5)
    tipo = rnd.choice(["D", "T", "JK", "SR"])
    nc = rnd.randint(1, 3)
    ctr = [f"S{i}" for i in range(nc - 1, -1, -1)]
    combos = list(range(2 ** nc))
    rnd.shuffle(combos)
    dados = combos[: rnd.randint(1, len(combos))]
    ops = {format(c, f"0{nc}b"): rnd.choice(RD.OPERACIONES) for c in dados}
    d = RD.disenar_registro(n, ops, ctr, tipo)
    q = [rnd.randint(0, 1) for _ in range(n)]
    ini = "".join(map(str, q))
    pasos, esperado = [], []
    for _ in range(25):
        comb = rnd.choice(list(ops))
        r, l = rnd.randint(0, 1), rnd.randint(0, 1)
        par = [rnd.randint(0, 1) for _ in range(n)]
        p = {c: int(comb[i]) for i, c in enumerate(ctr)}
        p.update({"R": r, "L": l, "I": "".join(map(str, par))})
        if rnd.random() < 0.1:
            p["borrado"] = 1
            q = [0] * n
        else:
            q = _op_oraculo(ops[comb], q, r, l, par)
        pasos.append(p)
        esperado.append("".join(map(str, q)))
    got = RD.simular_registro(d, pasos, ini)
    assert [x.codigo for x in got] == esperado


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_registro_universal_igual_que_el_de_dl8(n):
    """Las ecuaciones D sintetizadas dan la misma tabla que ``registros.universal``."""
    d = RD.disenar_registro(n, {"00": "conservar", "01": "derecha", "10": "izquierda", "11": "cargar"},
                            ("S1", "S0"), "D")
    u = REG.universal(n)
    ent = u.entradas
    for codigo in range(2 ** n):
        for comb in range(2 ** len(ent)):
            env = {e: (comb >> (len(ent) - 1 - j)) & 1 for j, e in enumerate(ent)}
            par = "".join(str(env[f"I{k}"]) for k in range(n - 1, -1, -1))
            p = {"S1": env["S1"], "S0": env["S0"], "R": env["R"], "L": env["L"], "I": par}
            got = RD.simular_registro(d, [p], format(codigo, f"0{n}b"))[0].codigo
            assert int(got, 2) == C.paso(u, codigo, comb)[0]


def test_registro_solo_usa_las_variables_de_cada_bit():
    d = RD.disenar_registro(4, {"0": "conservar", "1": "derecha"}, ("S",), "D")
    assert set(d.variables["D2"]) == {"S", "Q2", "Q3"}
    assert set(d.variables["D3"]) == {"S", "Q3", "R"}
    assert d.entradas_usadas() == ("S", "R")


def test_registro_errores():
    for kw in ({"n": 0, "operaciones": {"0": "conservar"}}, {"n": 2, "operaciones": {}},
               {"n": 2, "operaciones": {"2": "conservar"}}, {"n": 2, "operaciones": {"0": "saltar"}},
               {"n": 2, "operaciones": {"0": "conservar"}, "controles": ("Q0",)},
               {"n": 2, "operaciones": {"0": "conservar"}, "controles": ("S", "S")}):
        kw.setdefault("controles", ("S",))
        with pytest.raises(ValidationError):
            RD.disenar_registro(**kw)
    d = RD.disenar_registro(2, {"0": "conservar", "1": "cargar"}, ("S",))
    for pasos in ([{"S": 1}], [{"S": 1, "I": "1"}], [{"S": 2}], [{}]):
        with pytest.raises(ValidationError):
            RD.simular_registro(d, pasos)
    with pytest.raises(ValidationError):
        RD.simular_registro(d, [], "0")
    # combinación no dada: la simulación sigue las ecuaciones y lo marca
    d2 = RD.disenar_registro(2, {"00": "conservar"}, ("S", "T"))
    assert RD.simular_registro(d2, [{"S": 1, "T": 1}], "10")[0].operacion is None


def test_registro_sr_nunca_recibe_s_y_r_a_la_vez():
    d = RD.disenar_registro(3, {"00": "conservar", "01": "complementar", "10": "rotar_izquierda",
                                "11": "poner"}, ("A", "B"), "SR")
    for codigo, comb in itertools.product(range(8), range(4)):
        env = {"Q2": codigo >> 2 & 1, "Q1": codigo >> 1 & 1, "Q0": codigo & 1, "A": comb >> 1, "B": comb & 1}
        for k in range(3):
            assert not (evaluate(d.ecuaciones[f"S{k}"], env) and evaluate(d.ecuaciones[f"R{k}"], env))


# -- aplicación e interfaz ----------------------------------------------------------------

def test_aplicacion_informes_en_los_dos_idiomas():
    pytest.importorskip("PySide6")
    from academic_core.application import digital_contadores as Q
    from academic_core.ui import textos_digital as TX
    informes = [Q.contador("0 1 3 7 6 4", "JK", salidas="Y=000,001,011").texto,
                Q.contador("00 01 10 11", "D", sentido="X").texto,
                Q.divisor(6, 0, "johnson")[0], Q.cadena("1.5 kHz", "10 6 2 5"),
                Q.modulo_decodificado(60, "10 10", 0, "sincrono"), Q.rizado(4, "JK", "desc", "asc", 10, "1", "", "6")[0],
                Q.rizado(3, "D", "asc", "desc", 6)[0],
                Q.registro(4, "00=hold 01=shift_right 10=shift_left 11=load", "S1 S0", "JK",
                           "S1=1 S0=1 I=1010\nS1=0 S0=1 R=1\nS1=0 S0=0 clear=1")[0]]
    es = [TX.mensaje(x) for x in informes]
    try:
        TX.usar("en")
        en = [TX.mensaje(x) for x in informes]
    finally:
        TX.usar("es")
    assert all(a != b for a, b in zip(es, en, strict=True))
    assert "Arranca solo: NO" in es[0] and "Self-starting: NO" in en[0]
    assert "Módulo 61" in es[4]
    assert "✘ no cuenta lo pedido" in es[6]
    assert "3: 0000 (borrado)" in es[7] and "3: 0000 (cleared)" in en[7]


def test_aplicacion_errores():
    from academic_core.application import digital_contadores as Q
    for fn in (lambda: Q.contador("7"), lambda: Q.contador("a b"), lambda: Q.contador("0 1", salidas="Y"),
               lambda: Q.cadena("1 kHz", "a"), lambda: Q.registro(2, "conservar"),
               lambda: Q.registro(2, "0=conservar 1=cargar", "S", "D", "S=1 I")):
        with pytest.raises(ValidationError):
            fn()


@pytest.fixture
def panel(qtbot):
    from academic_core.ui.digital_contadores_view import ContadoresPanel
    w = ContadoresPanel()
    qtbot.addWidget(w)
    w.resize(1100, 900)
    w.show()
    return w


def test_panel_diseno_dibuja_ilegales(panel):
    panel.d_sec.setText("0 1 3 7 6 4")
    panel.d_ff.setText("JK")
    panel.disenar()
    assert not panel.d_txt.toPlainText().startswith("✘")
    assert panel.d_diag.vista.ilegales == {"010", "101"}
    assert "010 101" in panel.d_diag.accessibleDescription()
    assert panel.d_crono.ciclos and panel.d_crono.ciclos[0][0] == "Q"
    panel.d_diag.grab()          # pinta sin errores
    panel.d_modo.setCurrentIndex(3)       # autoarranque con menos literales
    panel.disenar()
    assert panel.d_diag.vista.ilegales == set()
    panel.d_sec.setText("x")
    panel.disenar()
    assert panel.d_txt.toPlainText().startswith("✘")


def test_panel_division_rizado_registros(panel):
    panel.v_n.setValue(6)
    panel.v_cod.setCurrentIndex(1)
    panel.divisor()
    assert "✔" in panel.v_txt.toPlainText()
    panel.cadena()
    assert "2.5" in panel.v_txt.toPlainText() or "2,5" in panel.v_txt.toPlainText()
    panel.v_borrado.setCurrentIndex(1)
    panel.decodificado()
    assert "61" in panel.v_txt.toPlainText()
    panel.r_mod.setValue(10)
    panel.rizado()
    assert "1010" in panel.r_txt.toPlainText() and panel.r_crono.tiempos
    panel.registro()
    assert "(borrado)" in panel.g_txt.toPlainText() and panel.g_crono.ciclos
    panel.grab()


def test_panel_en_ingles(qtbot):
    from academic_core.ui import textos_digital as TX
    from academic_core.ui.digital_contadores_view import ContadoresPanel
    TX.usar("en")
    try:
        w = ContadoresPanel()
        qtbot.addWidget(w)
        w.registro()
        assert "(cleared)" in w.g_txt.toPlainText()
        assert w.hojas.tabText(0) == "Design"
    finally:
        TX.usar("es")


def test_la_vista_secuencial_tiene_la_pestana(qtbot):
    from academic_core.ui import textos_digital as TX
    from academic_core.ui.digital_seq_view import DigitalSeqView
    v = DigitalSeqView()
    qtbot.addWidget(v)
    nombres = [v.tabs.tabText(i) for i in range(v.tabs.count())]
    assert TX.t("seq.cnt.contadores") in nombres


# -- pruebas añadidas por la tanda de mutaciones ---------------------------------------------

def test_divisor_impar_por_defecto_altos_es_el_entero_inferior():
    """Por defecto la salida está a 1 en ⌊n/2⌋ ciclos (n = 5 → 2 de 5)."""
    for n in (3, 5, 7):
        assert DV.disenar_divisor(n).medida == DV.Division(n, n // 2)


def test_carga_sincrona_que_activa_el_decodificador_se_queda_quieta():
    """Si el código de carga ya activa el decodificador, con carga síncrona se vuelve a
    cargar en cada flanco: módulo 1 (con asíncrona es un error)."""
    r = DV.modulo_por_decodificacion(3, (16,), carga=7, borrado="sincrono")
    assert (r.secuencia, r.modulo) == ((7,), 1)
    with pytest.raises(ValidationError):
        DV.modulo_por_decodificacion(3, (16,), carga=7, borrado="asincrono")


def test_transitorio_decodificado_por_preset():
    """Un transitorio que dispara un PRE (no un CLR) también cuenta como decodificado."""
    bs = [A.biestable("Q1", "JK", "Q0", {"J": "1", "K": "1"}, "desc"),
          A.biestable("Q0", "JK", "CLK", {"J": "1", "K": "1"}, "desc", pre="Q1 Q0'")]
    a = RZ.analizar_rizado(bs)
    assert a.decodificados == ("10",)
