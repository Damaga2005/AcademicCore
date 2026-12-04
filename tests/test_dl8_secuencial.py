# SPDX-License-Identifier: MIT
"""DL-8: lógica secuencial contra oráculos independientes.

- biestables: la tabla de excitación escrita a mano contra la inversión por fuerza bruta de
  la característica;
- minimización: particiones frente a tabla de implicación frente a fuerza bruta (todas las
  secuencias de longitud ≤ n − 1, que bastan por el teorema de Moore);
- ``distinguir``: el contraejemplo distingue de verdad y no hay otro más corto;
- síntesis: el circuito de las ecuaciones simulado con secuencias al azar frente a la FSM;
  recuperación de códigos no usados por el palomar (secuencias de longitud = nº de no usados);
- bloques: contador = k mod 2^n; Johnson 2n y anillo n; LFSR = orden de x módulo p(x) para
  todo p irreducible de grado ≤ 7 (aritmética de polinomios en enteros);
- temporización: enumeración de todos los caminos (DFS) frente a la programación dinámica.
"""

from __future__ import annotations

import random
from decimal import Decimal as D
from itertools import product

import pytest

from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import bloques as BL
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq import temporizacion as T
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

# --- biestables ---------------------------------------------------------------------


@pytest.mark.parametrize("tipo", B.TIPOS)
def test_excitacion_es_la_inversa_de_la_caracteristica(tipo):
    pines = B.PINES[tipo]
    for q, qs in product((0, 1), repeat=2):
        validas = set()
        for vals in product((0, 1), repeat=len(pines)):
            if B.caracteristica(tipo, q, dict(zip(pines, vals, strict=True))) == qs:
                validas.add(vals)
        exc = B.excitacion(tipo, q, qs)
        cubiertas = {vals for vals in product((0, 1), repeat=len(pines))
                     if all(exc[p] is None or exc[p] == v for p, v in zip(pines, vals, strict=True))}
        assert cubiertas == validas, (tipo, q, qs)


def test_caracteristicas_y_latches():
    assert [B.caracteristica("JK", q, {"J": 1, "K": 1}) for q in (0, 1)] == [1, 0]
    assert B.caracteristica("SR", 0, {"S": 1, "R": 1}) is None
    assert len(B.tabla_caracteristica("JK")) == 8 and len(B.tabla_excitacion("T")) == 4
    assert B.latch_sr_nor(1, 1, 0) == (0, 0, True) and B.latch_sr_nor(0, 0, 1) == (1, 0, False)
    assert B.latch_sr_nand(0, 0, 0) == (1, 1, True) and B.latch_sr_nand(1, 0, 1) == (0, 1, False)
    assert B.latch_d(0, 1, 0) == 0 and B.latch_d(1, 1, 0) == 1
    with pytest.raises(ValidationError):
        B.caracteristica("XY", 0, {})
    with pytest.raises(ValidationError):
        B.caracteristica("D", 2, {"D": 0})
    with pytest.raises(ValidationError):
        B.caracteristica("JK", 0, {"J": 1})


# --- FSM al azar --------------------------------------------------------------------

def fsm_azar(rng, tipo=None, n_est=None, n_in=None, n_out=1):
    tipo = tipo or rng.choice(F.TIPOS)
    n_est = n_est or rng.randint(1, 7)
    n_in = rng.randint(0, 2) if n_in is None else n_in
    est = [f"S{i}" for i in range(n_est)]
    nc = 1 << n_in
    sig = {e: [rng.choice(est) for _ in range(nc)] for e in est}
    bits = lambda: "".join(rng.choice("01") for _ in range(n_out))
    sal = {e: bits() for e in est} if tipo == "moore" else {e: [bits() for _ in range(nc)] for e in est}
    return F.desde_tabla(tipo, [f"X{i}" for i in range(n_in)], [f"Z{i}" for i in range(n_out)],
                         est, est[0], sig, sal)


def salidas_de(m, e, seq):
    pasos, fin = F.simular(m, seq, e)
    out = tuple(p.salida for p in pasos)
    return out + ((m.salida[fin],) if m.tipo == "moore" else ())


def distinguibles_fuerza_bruta(m, a, b):
    n = len(m.estados)
    for L in range(max(n, 1)):
        for seq in product(range(m.n_comb), repeat=L):
            if salidas_de(m, a, seq) != salidas_de(m, b, seq):
                return True
    return False


def test_minimizacion_tres_caminos():
    rng = random.Random(8)
    for _ in range(250):
        m = fsm_azar(rng)
        part = F.minimizar(m).clases
        tab = F.tabla_implicacion(m)
        assert F.clases_desde_pares(m.estados, tab.equivalentes) == part
        pares_eq = {(a, b) for blk in part for a in blk for b in blk if a != b}
        for a, b in product(m.estados, repeat=2):
            if a != b:
                assert ((a, b) in pares_eq) == (not distinguibles_fuerza_bruta(m, a, b))
        red = F.minimizar(m).reducida
        assert F.equivalentes(m, red)
        assert len(F.minimizar(red).clases) == len(red.estados)   # ya es mínima


def test_distinguir_es_correcto_y_minimo():
    rng = random.Random(9)
    vistos = 0
    for _ in range(300):
        tipo = rng.choice(F.TIPOS)
        n_in = rng.randint(0, 2)
        a, b = fsm_azar(rng, tipo, n_in=n_in), fsm_azar(rng, tipo, n_in=n_in)
        cx = F.distinguir(a, b)
        if cx is None:
            # ninguna secuencia de longitud ≤ |a|·|b| las distingue (bastan)
            L = len(a.estados) * len(b.estados)
            for k in range(min(L, 6) + 1):
                for seq in product(range(a.n_comb), repeat=k):
                    assert salidas_de(a, a.inicial, seq) == salidas_de(b, b.inicial, seq)
            continue
        vistos += 1
        assert salidas_de(a, a.inicial, cx) != salidas_de(b, b.inicial, cx)
        for k in range(len(cx)):
            for seq in product(range(a.n_comb), repeat=k):
                assert salidas_de(a, a.inicial, seq) == salidas_de(b, b.inicial, seq)
    assert vistos > 100


def _equivalentes_por_particiones(a, b):
    """Oráculo sin recorte de longitud: refinamiento de Moore sobre la unión disjunta.

    No recorre la máquina producto (que es lo que hace ``distinguir``): parte los estados de
    las dos máquinas por su salida (Moore) o por su fila de salidas (Mealy) y refina por el
    bloque de los siguientes hasta que el número de bloques no cambia. Los iniciales son
    equivalentes si y solo si acaban en el mismo bloque."""
    estados = [("a", e) for e in a.estados] + [("b", e) for e in b.estados]
    maq = {"a": a, "b": b}

    def sal(s):
        m = maq[s[0]]
        if m.tipo == "moore":
            return m.salida[s[1]]
        return tuple(m.sal(s[1], c) for c in range(m.n_comb))

    def renumerar(clave):
        ids = {}
        return {s: ids.setdefault(clave[s], len(ids)) for s in estados}

    bloque = renumerar({s: sal(s) for s in estados})
    while True:
        nuevo = renumerar({s: (bloque[s], tuple(bloque[(s[0], maq[s[0]].siguiente[(s[1], c)])]
                                                for c in range(a.n_comb))) for s in estados})
        if len(set(nuevo.values())) == len(set(bloque.values())):
            break
        bloque = nuevo
    return bloque[("a", a.inicial)] == bloque[("b", b.inicial)]


def _distingue_hasta(a, b, longitud):
    """¿Alguna secuencia de ``longitud`` entradas o menos distingue los iniciales?
    Recorrido en profundidad de **todas** las secuencias (sin conjunto de visitados)."""
    def rec(x, y, k):
        if a.tipo == "moore" and a.salida[x] != b.salida[y]:
            return True
        if k == longitud:
            return False
        for c in range(a.n_comb):
            if a.tipo == "mealy" and a.sal(x, c) != b.sal(y, c):
                return True
            if rec(a.siguiente[(x, c)], b.siguiente[(y, c)], k + 1):
                return True
        return False
    return rec(a.inicial, b.inicial, 0)


def test_distinguir_sin_recorte_de_longitud():
    """Cierra el recorte en longitud 6 de la prueba anterior.

    - Contra el refinamiento por particiones de la unión disjunta (sin longitud máxima), en
      600 pares de 1–7 estados y 0–2 entradas.
    - Contra la enumeración de **todas** las secuencias hasta la cota teórica
      |a| + |b| − 1 (dos estados distinguibles de una máquina de n estados se distinguen con
      una secuencia de longitud ≤ n − 1, teorema de Moore; aquí n = |a| + |b|, la unión), en
      los pares en que esa enumeración cabe (≤ 2^16 secuencias de la longitud máxima)."""
    rng = random.Random(91)
    iguales = enumerados_iguales = 0
    for _ in range(600):
        tipo = rng.choice(F.TIPOS)
        n_in = rng.randint(0, 2)
        a = fsm_azar(rng, tipo, n_in=n_in)
        # la mitad de las veces, b es a con los estados renombrados y uno duplicado: así hay
        # muchos pares equivalentes que no son la misma tabla
        if rng.random() < 0.5:
            b = _copia_con_duplicado(rng, a)
        else:
            b = fsm_azar(rng, tipo, n_in=n_in)
        cx = F.distinguir(a, b)
        assert (cx is None) == _equivalentes_por_particiones(a, b)
        cota = len(a.estados) + len(b.estados) - 1
        if a.n_comb ** cota <= 1 << 16:
            assert _distingue_hasta(a, b, cota) == (cx is not None)
            if cx is not None:
                assert len(cx) <= cota
            else:
                enumerados_iguales += 1
        iguales += cx is None
    assert iguales > 150 and enumerados_iguales > 100


def _anillo(tipo, n, marca, con_entrada):
    """Contador en anillo de n estados con salida 1 solo en ``marca`` (Mealy: al salir de
    ella). Con entrada, X = 0 lo detiene. Dos anillos de longitudes distintas solo se
    distinguen tras muchos pasos: son los contraejemplos largos que el azar no da."""
    est = [f"S{i}" for i in range(n)]
    nc = 2 if con_entrada else 1
    sig = {e: ([e, est[(i + 1) % n]] if con_entrada else [est[(i + 1) % n]])
           for i, e in enumerate(est)}
    if tipo == "moore":
        sal = {e: "1" if i == marca else "0" for i, e in enumerate(est)}
    else:
        sal = {e: ["1" if i == marca else "0"] * nc for i, e in enumerate(est)}
    return F.desde_tabla(tipo, ["X"] if con_entrada else [], ["Z"], est, est[0], sig, sal)


def test_distinguir_contraejemplos_largos():
    """Anillos de 1–7 estados: la secuencia más corta llega a 11 pasos, por encima
    del recorte 6 de la primera prueba (un `distinguir` que se rindiera antes de 11 pasos
    falla aquí). Se compara con la enumeración completa hasta la cota
    y la longitud exacta del contraejemplo con la primera longitud que distingue."""
    largos = 0
    for tipo in F.TIPOS:
        for con_entrada in (False, True):
            for na in range(1, 8):
                for nb in range(1, 8):
                    for ma in range(min(na, nb)):
                        # la misma marca: la primera diferencia llega en ma + mín(na, nb)
                        a = _anillo(tipo, na, ma, con_entrada)
                        b = _anillo(tipo, nb, ma, con_entrada)
                        cx = F.distinguir(a, b)
                        assert (cx is None) == _equivalentes_por_particiones(a, b)
                        cota = na + nb - 1
                        if a.n_comb ** cota > 1 << 16:
                            continue
                        assert _distingue_hasta(a, b, cota) == (cx is not None)
                        if cx is not None:
                            assert salidas_de(a, a.inicial, cx) != salidas_de(b, b.inicial, cx)
                            assert not _distingue_hasta(a, b, len(cx) - 1) if cx else True
                            largos += len(cx) > 6
    assert largos > 20


def _copia_con_duplicado(rng, m):
    """La misma máquina con los estados renombrados y un estado duplicado (equivalente)."""
    nombre = {e: f"T{i}" for i, e in enumerate(m.estados)}
    dup = rng.choice(m.estados)
    est = [nombre[e] for e in m.estados] + ["D"]
    rng.shuffle(est)
    sig, sal = {}, {}
    for e in m.estados:
        fila = [nombre[m.siguiente[(e, c)]] for c in range(m.n_comb)]
        # algunas transiciones hacia el estado duplicado van a su copia
        fila = [("D" if (t == nombre[dup] and rng.random() < 0.5) else t) for t in fila]
        sig[nombre[e]] = fila
        sal[nombre[e]] = (m.salida[e] if m.tipo == "moore"
                          else [m.sal(e, c) for c in range(m.n_comb)])
    sig["D"] = list(sig[nombre[dup]])
    sal["D"] = sal[nombre[dup]]
    return F.desde_tabla(m.tipo, list(m.entradas), list(m.salidas), est, nombre[m.inicial],
                         sig, sal)


def test_diagnostico_de_buena_forma():
    arcos = [F.Arco("A", "1-", "B"), F.Arco("A", "-1", "A"), F.Arco("B", "--", "A")]
    d = F.diagnosticar("moore", ["X", "Y"], ["Z"], ["A", "B", "C"], "A", arcos,
                       {"A": "0", "B": "1"})
    assert not d.bien_formada
    assert {(e, c) for e, c in d.faltan} == {("A", 0), ("C", 0), ("C", 1), ("C", 2), ("C", 3)}
    assert [(e, c) for e, c, _ in d.solapes] == [("A", 3)]
    assert ("C", None) in d.sin_salida_definida
    with pytest.raises(ValidationError, match="mal formado"):
        F.desde_arcos("moore", ["X", "Y"], ["Z"], ["A", "B", "C"], "A", arcos, {"A": "0", "B": "1"})
    ok = F.diagnosticar("mealy", ["X"], ["Z"], ["A", "B"], "A",
                        [F.Arco("A", "-", "A", "0"), F.Arco("B", "-", "A", "1")])
    assert ok.bien_formada and ok.inalcanzables == ("B",)
    sin = F.diagnosticar("mealy", ["X"], ["Z"], ["A"], "A", [F.Arco("A", "-", "A")])
    assert not sin.bien_formada


def test_diagnostico_contra_fuerza_bruta():
    rng = random.Random(10)
    for _ in range(200):
        n_in = rng.randint(1, 3)
        est = ["A", "B", "C"]
        arcos = [F.Arco(rng.choice(est), "".join(rng.choice("01-") for _ in range(n_in)),
                        rng.choice(est)) for _ in range(rng.randint(1, 7))]
        d = F.diagnosticar("moore", [f"X{i}" for i in range(n_in)], ["Z"], est, "A", arcos,
                           dict.fromkeys(est, "0"))
        for e in est:
            for c in range(1 << n_in):
                bits = format(c, f"0{n_in}b")
                n = sum(1 for a in arcos if a.origen == e
                        and all(p in ("-", b) for p, b in zip(a.condicion, bits, strict=True)))
                assert ((e, c) in d.faltan) == (n == 0)
                assert any(x[:2] == (e, c) for x in d.solapes) == (n > 1)


def test_entradas_invalidas_fsm():
    with pytest.raises(ValidationError):
        F.desde_tabla("otro", [], ["Z"], ["A"], "A", {"A": ["A"]}, {"A": "0"})
    with pytest.raises(ValidationError):
        F.desde_tabla("moore", [], ["Z"], ["A"], "B", {"A": ["A"]}, {"A": "0"})
    with pytest.raises(ValidationError):
        F.desde_tabla("moore", [], ["Z"], ["A", "A"], "A", {"A": ["A"]}, {"A": "0"})
    with pytest.raises(ValidationError):
        F.desde_tabla("moore", ["X"], ["Z"], ["A"], "A", {"A": ["A"]}, {"A": "0"})
    with pytest.raises(ValidationError):
        F.desde_tabla("moore", [], ["Z"], ["A"], "A", {"A": ["A"]}, {"A": "2"})
    with pytest.raises(ValidationError):
        F.desde_tabla("moore", [], ["Z"], ["a b"], "a b", {"a b": ["a b"]}, {"a b": "0"})
    m = F.desde_tabla("moore", ["X"], ["Z"], ["A"], "A", {"A": ["A", "A"]}, {"A": "0"})
    with pytest.raises(ValidationError):
        F.simular(m, [2])
    with pytest.raises(ValidationError):
        F.simular(m, ["11"])
    with pytest.raises(ValidationError):
        F.bits_estado(0)
    with pytest.raises(ValidationError):
        F.cota_estados([])
    assert F.bits_estado(1) == 0 and F.bits_estado(2) == 1 and F.bits_estado(5) == 3
    assert F.tamano_rom(2, 1, 1) == (8, 3, 24)


def test_serie_coincide_con_las_dos_simulaciones():
    rng = random.Random(11)
    for _ in range(80):
        a = fsm_azar(rng, n_in=1, n_out=1)
        b = fsm_azar(rng, n_in=1, n_out=1)
        s = F.serie(a, b)
        assert len(s.estados) <= len(a.estados) * len(b.estados)
        for _ in range(5):
            seq = [rng.randint(0, 1) for _ in range(8)]
            ea, eb, out = a.inicial, b.inicial, []
            for x in seq:
                oa = int(a.sal(ea, x), 2)
                out.append(b.sal(eb, oa))
                ea, eb = a.siguiente[(ea, x)], b.siguiente[(eb, oa)]
            pasos, _ = F.simular(s, seq)
            assert [p.salida for p in pasos] == out


def test_preguntas_de_diagrama():
    m = F.desde_tabla("moore", ["B"], ["U"], ["a", "b"], "a", {"a": ["a", "b"], "b": ["a", "b"]},
                      {"a": "0", "b": "1"})
    assert F.secuencias_desde_cualquier_estado(m, 1, "1") == ["1"]
    assert F.estados_previos(m, ["1"], "1") == ("a", "b")
    me = F.desde_tabla("mealy", ["B"], ["U"], ["a"], "a", {"a": ["a", "a"]}, {"a": ["0", "1"]})
    with pytest.raises(ValidationError):
        F.secuencias_desde_cualquier_estado(me, 1, "1")
    with pytest.raises(ValidationError):
        F.estados_previos(me, [], "1")
    assert F.estados_previos(me, ["1"], "1") == ("a",)


# --- síntesis -----------------------------------------------------------------------

@pytest.mark.parametrize("biestable", B.TIPOS)
def test_sintesis_simulada_contra_la_fsm(biestable):
    rng = random.Random(B.TIPOS.index(biestable) + 100)
    for _ in range(40):
        m = fsm_azar(rng, n_est=rng.randint(2, 6), n_in=rng.randint(0, 2))
        for cod in ("binario", "gray", "one-hot"):
            for nu in S.NO_USADOS:
                if cod == "one-hot" and len(m.estados) + len(m.entradas) > S.MAX_VARIABLES:
                    continue
                s = S.sintetizar(m, cod, biestable, nu)
                assert S.verificar(s).ok
                c = S.a_circuito(s)
                for _ in range(4):
                    seq = [rng.randrange(m.n_comb) for _ in range(10)]
                    pasos_c = C.simular(c, seq)
                    pasos_f, _ = F.simular(m, seq)
                    assert [o for _, _, o, _ in pasos_c] == [p.salida for p in pasos_f]
                    k = len(s.bits)
                    assert [format(x, f"0{k}b") for _, _, _, x in pasos_c] == \
                        [s.codigos[p.siguiente] for p in pasos_f]


def test_recuperacion_por_el_palomar():
    rng = random.Random(12)
    vistos = {True: 0, False: 0}
    for _ in range(120):
        m = fsm_azar(rng, n_est=rng.choice([3, 5, 6]), n_in=1)
        s = S.sintetizar(m, rng.choice(["binario", "gray"]), rng.choice(["D", "T", "JK"]))
        c = S.a_circuito(s)
        rec = S.recuperacion(s)
        usados = {int(v, 2) for v in s.codigos.values()}
        L = (1 << len(s.bits)) - len(usados)
        for r in rec:
            queda_fuera = False
            for seq in product((0, 1), repeat=L):
                x, fuera = int(r.codigo, 2), True
                for b in seq:
                    x = C.paso(c, x, b)[0]
                    if x in usados:
                        fuera = False
                        break
                if fuera:
                    queda_fuera = True
                    break
            assert r.alcanza_usado == (not queda_fuera)
            vistos[r.alcanza_usado] += 1
        s2 = S.sintetizar(m, "binario", "D", "inicial")
        assert all(r.alcanza_usado for r in S.recuperacion(s2))
    assert vistos[True] and vistos[False]


def test_codificaciones_y_errores_de_sintesis():
    assert S.codificar(["a", "b", "c"], "gray") == {"a": "00", "b": "01", "c": "11"}
    assert S.codificar(["a", "b", "c"], "one-hot") == {"a": "100", "b": "010", "c": "001"}
    assert S.codificar(["a"], "binario") == {"a": "0"}
    with pytest.raises(ValidationError):
        S.codificar(["a", "b"], {"a": "0", "b": "0"})
    with pytest.raises(ValidationError):
        S.codificar(["a", "b"], {"a": "0", "b": "10"})
    with pytest.raises(ValidationError):
        S.codificar(["a"], "otro")
    m = F.desde_tabla("moore", ["X"], ["Z"], ["a", "b"], "a", {"a": ["a", "b"], "b": ["b", "a"]},
                      {"a": "0", "b": "1"})
    with pytest.raises(ValidationError):
        S.sintetizar(m, no_usados="otro")
    with pytest.raises(ValidationError):
        S.sintetizar(m, nombres_bits=["X"])
    with pytest.raises(ValidationError):
        S.sintetizar(m, nombres_bits=["A", "B"])
    big = F.desde_tabla("moore", ["X"], ["Z"], [f"s{i}" for i in range(10)], "s0",
                        {f"s{i}": [f"s{i}", f"s{(i + 1) % 10}"] for i in range(10)},
                        {f"s{i}": "0" for i in range(10)})
    with pytest.raises(ValidationError, match="demasiadas variables"):
        S.sintetizar(big, "one-hot")
    mal = F.desde_tabla("mealy", ["IN"], ["Z"], ["a"], "a", {"a": ["a", "a"]}, {"a": ["0", "1"]})
    with pytest.raises(ValidationError):
        S.sintetizar(mal)


def test_verificar_detecta_ecuaciones_falseadas():
    m = F.desde_tabla("moore", ["X"], ["Z"], ["a", "b", "c"], "a",
                      {"a": ["a", "b"], "b": ["c", "a"], "c": ["b", "c"]},
                      {"a": "0", "b": "1", "c": "0"})
    s = S.sintetizar(m)
    from academic_core.domain.digital.boolean.expr import Not
    s.ecuaciones["D0"] = Not(s.ecuaciones["D0"])
    v = S.verificar(s)
    assert not v.ok and v.discrepancias and v.contraejemplo is not None


# --- circuitos y bloques ------------------------------------------------------------

def test_analisis_y_errores_de_circuito():
    c = C.crear(["X"], [("A", "JK", {"J": "X", "K": "X"}), ("B", "D", {"D": "A^B"})],
                {"Z": "A*X"})
    m = C.analizar(c)
    assert m.tipo == "mealy" and len(m.estados) == 4
    for code, x in product(range(4), (0, 1)):
        a, b = code >> 1, code & 1
        na = (x & (1 - a)) | ((1 - x) & a)
        assert m.siguiente[(format(code, "02b"), x)] == f"{na}{a ^ b}"
    with pytest.raises(ValidationError):
        C.crear(["X"], [("A", "D", {"J": "X"})], {})
    with pytest.raises(ValidationError):
        C.crear(["X"], [("A", "D", {"D": "Y"})], {})
    with pytest.raises(ValidationError):
        C.crear(["X"], [("X", "D", {"D": "X"})], {})
    with pytest.raises(ValidationError):
        C.crear(["X"], [], {})
    with pytest.raises(ValidationError):
        C.crear(["X"], [("A", "D", {"D": "X+"})], {})
    sr = C.crear(["X"], [("A", "SR", {"S": "X", "R": "X"})], {})
    with pytest.raises(DomainError, match="FORBIDDEN"):
        C.analizar(sr)


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
def test_contador_t_cuenta_en_binario(n):
    c = BL.contador_t(n)
    pasos = C.simular(c, [0] * (3 << n))
    assert [cod for cod, _, _, _ in pasos] == [k % (1 << n) for k in range(3 << n)]


@pytest.mark.parametrize("n", [2, 3, 4, 6])
def test_johnson_y_anillo(n):
    assert BL.periodo(BL.johnson(n)) == 2 * n
    assert BL.periodo(BL.anillo(n)) == n
    pasos = C.simular(BL.anillo(n), [0] * n)
    assert all(cod.bit_count() == 1 for cod, _, _, _ in pasos)


@pytest.mark.parametrize("modulo", [2, 3, 5, 10, 12])
@pytest.mark.parametrize("sentido", ["asc", "desc"])
def test_contador_modulo_sintetizado(modulo, sentido):
    m = BL.fsm_contador(modulo, sentido, habilitacion=modulo % 2 == 0)
    for ff in B.TIPOS:
        s = S.sintetizar(m, "binario", ff)
        assert S.verificar(s).ok
    pasos, _ = F.simular(m, ["1"] * (2 * modulo) if m.entradas else [0] * (2 * modulo))
    paso = 1 if sentido == "asc" else -1
    assert [int(p.salida, 2) for p in pasos] == [(paso * k) % modulo for k in range(2 * modulo)]


def _mulmod(a, b, p):
    r = 0
    while b:
        if b & 1:
            r ^= a
        b >>= 1
        a <<= 1
        if a >> (p.bit_length() - 1) & 1:
            a ^= p
    return r


def _irreducible(p):
    g = p.bit_length() - 1
    for d in range(2, 1 << (g // 2 + 1)):
        # división polinómica entera en GF(2)
        r = p
        while r.bit_length() >= d.bit_length():
            r ^= d << (r.bit_length() - d.bit_length())
        if r == 0 and d.bit_length() > 1:
            return False
    return True


def _orden_x(p):
    x, k = 2, 1
    while x != 1:
        x = _mulmod(x, 2, p)
        k += 1
        if k > 1 << 12:
            return None
    return k


@pytest.mark.parametrize("n", [2, 3, 4, 5, 6, 7])
def test_lfsr_periodo_igual_al_orden_de_x(n):
    probados = 0
    for cola in range(1 << (n - 1)):
        coef = [1] + [(cola >> i) & 1 for i in range(n - 1)]
        p = (1 << n) | sum(c << i for i, c in enumerate(coef))
        if not _irreducible(p):
            continue
        orden = _orden_x(p)
        for semilla in ("1" + "0" * (n - 1), "0" * (n - 1) + "1", "1" * n):
            assert BL.periodo(BL.lfsr(coef, semilla)) == orden, (bin(p), semilla)
        probados += 1
    assert probados >= 1


def test_lfsr_y_bloques_rechazan_entradas_invalidas():
    with pytest.raises(ValidationError):
        BL.lfsr([0, 1, 1], "100")
    with pytest.raises(ValidationError):
        BL.lfsr([1, 1, 0], "000")
    with pytest.raises(ValidationError):
        BL.lfsr([1, 1], "1")
    with pytest.raises(ValidationError):
        BL.desplazamiento(0)
    with pytest.raises(ValidationError):
        BL.fsm_contador(1)
    with pytest.raises(ValidationError):
        BL.fsm_contador(4, "otro")
    assert BL.secuencia_salida(BL.lfsr([1, 1, 0], "100"), 7) == "1001011"


# --- temporización ------------------------------------------------------------------

def red_azar(rng):
    n_reg, n_comb = rng.randint(1, 4), rng.randint(0, 6)
    regs = [T.registro(f"R{i}", (a := rng.randint(0, 3)), a + rng.randint(0, 3), rng.randint(0, 3),
                       rng.randint(-1, 3), rng.choice([0, 0, 1, -1])) for i in range(n_reg)]
    combs = [T.combinacional(f"C{i}", (a := rng.randint(0, 3)), a + rng.randint(0, 4))
             for i in range(n_comb)]
    cons = []
    fuentes = ["IN"] + [r.nombre for r in regs]
    for i, c in enumerate(combs):   # acíclico: C_i solo recibe de fuentes o de C_j con j < i
        cand = fuentes + [f"C{j}" for j in range(i)]
        for o in rng.sample(cand, rng.randint(1, min(3, len(cand)))):
            cons.append((o, c.nombre))
    cand = fuentes + [c.nombre for c in combs]
    for r in regs:
        for o in rng.sample(cand, rng.randint(1, min(2, len(cand)))):
            cons.append((o, r.nombre))
    for o in rng.sample(cand, rng.randint(1, 2)):
        cons.append((o, "OUT"))
    return T.crear_red(regs + combs, ["IN"], ["OUT"], cons), regs, combs, cons


def _caminos(cons, comps, desde, hasta):
    """Todos los caminos combinacionales desde → hasta (DFS): lista de listas de comb."""
    sucs = {}
    for o, d in cons:
        sucs.setdefault(o, []).append(d)
    out = []

    def dfs(n, cam):
        for d in sucs.get(n, []):
            if d == hasta:
                out.append(cam)
            elif d in comps and comps[d].tipo == "comb":
                dfs(d, cam + [d])
    dfs(desde, [])
    return out


def test_temporizacion_contra_enumeracion_de_caminos():
    rng = random.Random(13)
    for _ in range(300):
        red, regs, _, cons = red_azar(rng)
        comps = red.componentes
        inf = T.analizar(red)
        setup, hold, su_in, ho_in = [], [], [], []
        for r in regs:
            for f in ["IN"] + [x.nombre for x in regs]:
                for cam in _caminos(cons, comps, f, r.nombre):
                    L = sum(comps[c].tpd for c in cam)
                    S_ = sum(comps[c].tcd for c in cam)
                    if f == "IN":
                        su_in.append(L + r.ts - r.reloj)
                        ho_in.append(r.th + r.reloj - S_)
                    else:
                        o = comps[f]
                        setup.append(o.reloj + o.tpd + L + r.ts - r.reloj)
                        hold.append(o.reloj + o.tcd + S_ - r.th - r.reloj)
        assert inf.hold_ok == all(h >= 0 for h in hold)
        if not inf.hold_ok:
            assert inf.periodo_minimo is None
        elif setup:
            assert inf.periodo_minimo == max(setup)
        else:
            assert inf.periodo_minimo is None
        assert inf.setup_entrada == (max(su_in) if su_in else None)
        assert inf.hold_entrada == (max(ho_in) if ho_in else None)
        tp = [comps[f].reloj + comps[f].tpd + sum(comps[c].tpd for c in cam)
              for f in [x.nombre for x in regs] for cam in _caminos(cons, comps, f, "OUT")]
        assert inf.tpd_salida.get("OUT") == (max(tp) if tp else None)


def test_tcd_minimo_es_la_frontera():
    rng = random.Random(14)
    vistos = 0
    for _ in range(300):
        red, regs, combs, _ = red_azar(rng)
        nombre = rng.choice([c.nombre for c in regs + combs])
        x = T.tcd_minimo(red, nombre)
        if x is None:
            # falla un hold que no pasa por el componente: ni con un tcd enorme se arregla
            assert not T.analizar(red, {nombre: D(10 ** 6)}).hold_ok
            continue
        assert T.analizar(red, {nombre: x}).hold_ok
        if x > 0:
            vistos += 1
            assert not T.analizar(red, {nombre: x - D("0.5")}).hold_ok
    assert vistos > 20


def test_temporizacion_entradas_invalidas():
    with pytest.raises(ValidationError):
        T.registro("R", 1.0, 2, 1, 1)
    with pytest.raises(ValidationError):
        T.registro("R", 3, 2, 1, 1)
    with pytest.raises(ValidationError):
        T.combinacional("C", -1, 2)
    with pytest.raises(ValidationError):
        T.combinacional("C", "x", 2)
    a, b = T.combinacional("A", 1, 2), T.combinacional("B", 1, 2)
    with pytest.raises(ValidationError, match="bucle combinacional"):
        T.crear_red([a, b, T.registro("R", 0, 1, 1, 0)], ["I"], [],
                    [("I", "A"), ("B", "A"), ("A", "B"), ("A", "R")])
    with pytest.raises(ValidationError):
        T.crear_red([a], ["I"], [], [("Z", "A")])
    with pytest.raises(ValidationError):
        T.crear_red([a], ["I"], [], [])
    with pytest.raises(ValidationError):
        T.tcd_minimo(T.crear_red([a], ["I"], [], [("I", "A")]), "Q")
    sin = T.analizar(T.crear_red([T.registro("R", 0, 1, 1, 0)], ["I"], ["O"],
                                 [("I", "R"), ("R", "O")]))
    assert sin.periodo_minimo is None and "no hay caminos" in sin.motivo


# --- pruebas añadidas tras las mutaciones (cada una mata un mutante que sobrevivía) ---

def test_secuencias_desde_cualquier_estado_contra_fuerza_bruta():
    rng = random.Random(15)
    for _ in range(150):
        m = fsm_azar(rng, "moore", n_est=rng.randint(1, 5), n_in=1)
        for L in (1, 2, 3):
            esperado = []
            for seq in product((0, 1), repeat=L):
                fines = {F.simular(m, seq, e)[1] for e in m.estados}
                if all(m.salida[f] == "1" for f in fines):
                    esperado.append(" ".join(map(str, seq)))
            assert F.secuencias_desde_cualquier_estado(m, L, "1") == esperado


def test_codigos_no_usados_son_indiferentes_o_van_al_inicial():
    m = F.desde_tabla("moore", ["X"], ["Z"], ["a", "b", "c"], "b",
                      {"a": ["a", "b"], "b": ["c", "a"], "c": ["b", "c"]},
                      {"a": "0", "b": "1", "c": "0"})
    s = S.sintetizar(m, "binario", "D")            # a = 00, b = 01, c = 10; 11 no usado
    for f in ("D1", "D0"):
        assert {6, 7} <= s.indiferentes[f] and not ({6, 7} & s.unos[f])
    assert 3 in s.indiferentes["Z"] and 3 not in s.unos["Z"]
    s2 = S.sintetizar(m, "binario", "D", "inicial")
    (r,) = S.recuperacion(s2)
    assert r.codigo == "11" and set(r.destinos.values()) == {"01"}   # el código de b
    filas = [f for f in s2.filas if f.codigo == "11"]
    assert len(filas) == 2 and all(f.siguiente == "01" and f.salida == "0" for f in filas)


def test_verificar_detecta_salida_falseada():
    m = F.desde_tabla("moore", ["X"], ["Z"], ["a", "b", "c"], "a",
                      {"a": ["a", "b"], "b": ["c", "a"], "c": ["b", "c"]},
                      {"a": "0", "b": "1", "c": "0"})
    s = S.sintetizar(m)
    from academic_core.domain.digital.boolean.expr import Not
    s.ecuaciones["Z"] = Not(s.ecuaciones["Z"])
    v = S.verificar(s)
    assert not v.ok and v.discrepancias


def test_tcd_de_salida_contra_enumeracion():
    rng = random.Random(16)
    for _ in range(200):
        red, regs, _, cons = red_azar(rng)
        comps = red.componentes
        tc = [comps[f].reloj + comps[f].tcd + sum(comps[c].tcd for c in cam)
              for f in [x.nombre for x in regs] for cam in _caminos(cons, comps, f, "OUT")]
        assert T.analizar(red).tcd_salida.get("OUT") == (min(tc) if tc else None)


def test_certificado_de_distinguir():
    """``distinguir`` comprueba cada respuesta con ``verificar_distincion`` (2026-12-04).

    El comprobador tiene que rechazar respuestas falsas: un conjunto de pares sin cerrar o
    sin el par de partida, una secuencia que no distingue y una que distingue pero no es la
    más corta; y aceptar las verdaderas (que da la búsqueda en anchura)."""
    rng = random.Random(92)
    rechazos = {"sin_cerrar": 0, "no_distingue": 0, "no_minima": 0}
    for _ in range(400):
        tipo = rng.choice(F.TIPOS)
        n_in = rng.randint(0, 2)
        a = fsm_azar(rng, tipo, n_in=n_in)
        b = _copia_con_duplicado(rng, a) if rng.random() < 0.5 else fsm_azar(rng, tipo, n_in=n_in)
        cx, pares = F._distinguir_bfs(a, b, None, None)
        ea, eb = a.inicial, b.inicial
        assert F.verificar_distincion(a, b, ea, eb, cx, pares)
        if cx is None:
            # quitar cualquier par rompe el cierre (o quita el de partida)
            for par in pares:
                assert not F.verificar_distincion(a, b, ea, eb, None, pares - {par})
            rechazos["sin_cerrar"] += 1
            # y ninguna secuencia corta pasa por contraejemplo
            for k in range(3):
                for seq in product(range(a.n_comb), repeat=k):
                    assert not F.verificar_distincion(a, b, ea, eb, list(seq), None)
        else:
            assert not F.verificar_distincion(a, b, ea, eb, None, frozenset({(ea, eb)}))
            # alargarla con una entrada: distingue igual (Moore no siempre) pero no es mínima
            larga = cx + [0] if a.n_comb else cx
            if larga != cx:
                assert not F.verificar_distincion(a, b, ea, eb, larga, None)
                rechazos["no_minima"] += 1
            if cx:
                for k in range(len(cx)):
                    for seq in product(range(a.n_comb), repeat=k):
                        assert not F.verificar_distincion(a, b, ea, eb, list(seq), None)
                rechazos["no_distingue"] += 1
    assert all(v > 50 for v in rechazos.values()), rechazos


def test_distinguir_falla_cerrado_si_la_busqueda_miente(monkeypatch):
    a = _anillo("moore", 3, 0, False)
    b = _anillo("moore", 4, 0, False)
    assert F.distinguir(a, b) == [0, 0, 0]
    monkeypatch.setattr(F, "_distinguir_bfs", lambda *_: (None, frozenset({("S0", "S0")})))
    with pytest.raises(ValidationError, match="no se confirma"):
        F.distinguir(a, b)
    monkeypatch.setattr(F, "_distinguir_bfs", lambda *_: ([0, 0, 0, 0], None))
    with pytest.raises(ValidationError, match="no se confirma"):
        F.distinguir(a, b)
