# SPDX-License-Identifier: MIT
"""DL-13: auditoría de los criterios de aceptación globales (§18.2 de DIGITAL_DESIGN_LAB.md).

Cada prueba ejercita un criterio por las **entradas públicas** (``application.digital_lab``,
``digital_design``, ``digital_calc``) y lo comprueba con un **oráculo propio de esta prueba**,
que no usa el motor:

- un evaluador de expresiones escrito aquí (``_evaluar``) para la equivalencia de cada paso
  y de cada resultado;
- un mínimo SOP/POS por fuerza bruta (implicantes primos y cobertura exacta) hasta 4
  variables;
- un circuito evaluado puerta a puerta a mano (``_simular``) para las tablas desde circuito.

Lo que **no** demuestra: corrección general. Valida las funciones sembradas que se generan
aquí (semillas fijas) y los casos citados; ver la matriz DL-13 §3.10.
"""

from __future__ import annotations

import itertools
import random
import re

import pytest

from academic_core.application import digital_lab as L

# -- oráculo: evaluador independiente de la notación de salida --------------------------

_TOKEN = re.compile(r"\s*(?:([A-Z][0-9]*)|([01])|(')|([+·⊕⊙()]))")


def _tokens(texto: str):
    pos, out = 0, []
    texto = texto.strip()
    while pos < len(texto):
        m = _TOKEN.match(texto, pos)
        assert m and m.end() > pos, f"no entiendo {texto[pos:]!r} en {texto!r}"
        var, const, neg, op = m.groups()
        out.append(("v", var) if var else ("c", int(const)) if const else ("'", None) if neg
                   else (op, None))
        pos = m.end()
    return out


def _evaluar(texto: str, valores: dict[str, int]) -> int:
    """Gramática: suma := xor ('+' xor)* ; xor := prod (('⊕'|'⊙') prod)* ;
    prod := neg ('·'? neg)* ; neg := átomo "'"* ; átomo := var | 0 | 1 | '(' suma ')'."""
    toks = _tokens(texto)
    i = 0

    def ver():
        return toks[i][0] if i < len(toks) else None

    def suma():
        nonlocal i
        v = xor()
        while ver() == "+":
            i += 1
            v = v | xor()
        return v

    def xor():
        nonlocal i
        v = prod()
        while ver() in ("⊕", "⊙"):
            op = ver()
            i += 1
            w = prod()
            v = (v ^ w) if op == "⊕" else 1 - (v ^ w)
        return v

    def prod():
        nonlocal i
        v = neg()
        while ver() in ("·", "v", "c", "("):
            if ver() == "·":
                i += 1
            v = v & neg()
        return v

    def neg():
        nonlocal i
        v = atomo()
        while ver() == "'":
            i += 1
            v = 1 - v
        return v

    def atomo():
        nonlocal i
        t, x = toks[i]
        i += 1
        if t == "v":
            return valores[x]
        if t == "c":
            return x
        assert t == "(", texto
        v = suma()
        assert ver() == ")", texto
        i += 1
        return v

    v = suma()
    assert i == len(toks), f"sobra texto en {texto!r}"
    return v


def _tabla(texto: str, nombres) -> tuple[int, ...]:
    return tuple(_evaluar(texto, dict(zip(nombres, bits, strict=True)))
                 for bits in itertools.product((0, 1), repeat=len(nombres)))


def _literales(texto: str) -> int:
    return len(re.findall(r"[A-Z][0-9]*", texto))


def _terminos(texto: str, forma: str) -> int:
    """Términos de primer nivel (sumandos de una SOP, factores de un POS); las constantes
    cuentan como QM: ``1`` en SOP y ``0`` en POS son un término vacío."""
    t = texto.strip()
    if t in ("0", "1"):
        return int(t == ("1" if forma == "sop" else "0"))
    partes, nivel, actual = [], 0, ""
    for ch in t:
        nivel += (ch == "(") - (ch == ")")
        corta = nivel == 0 and (ch == "+" if forma == "sop" else ch == "·")
        if corta:
            partes.append(actual)
            actual = ""
        else:
            actual += ch
    partes.append(actual)
    if forma == "pos" and len(partes) == 1:     # producto yuxtapuesto: A(B + C), AB'
        partes = re.findall(r"\([^()]*\)|[A-Z][0-9]*'?", t)
    return len([p for p in partes if p.strip()])


# -- oráculo: mínimo exacto por fuerza bruta (≤ 4 variables) ---------------------------

def _minimo_bruto(n: int, unos: set[int], forma: str) -> tuple[int, int]:
    """(literales, términos) del mínimo de dos niveles, sin indiferentes."""
    objetivo = unos if forma == "sop" else set(range(2 ** n)) - unos
    if not objetivo:
        return (0, 0)
    if len(objetivo) == 2 ** n:
        return (0, 1)
    cubos = []
    for c in itertools.product((0, 1, None), repeat=n):
        cubre = {m for m in range(2 ** n)
                 if all(b is None or ((m >> (n - 1 - k)) & 1) == b for k, b in enumerate(c))}
        if cubre <= objetivo:
            cubos.append((sum(b is not None for b in c), frozenset(cubre)))
    primos = [x for x in cubos if not any(y[1] > x[1] for y in cubos)]
    mejor = [(10 ** 9, 10 ** 9)]

    def buscar(faltan, elegidos, lits, terms):
        if (lits, terms) >= mejor[0]:
            return
        if not faltan:
            mejor[0] = (lits, terms)
            return
        m = min(faltan)
        for lit, cubre in primos:
            if m in cubre:
                buscar(faltan - cubre, elegidos + 1, lits + lit, terms + 1)

    buscar(frozenset(objetivo), 0, 0, 0)
    return mejor[0]


def _expresion_al_azar(rng: random.Random, nombres, profundidad=3) -> str:
    if profundidad == 0 or rng.random() < 0.25:
        v = rng.choice(nombres)
        return v + ("'" if rng.random() < 0.4 else "")
    op = rng.choice(["+", "·", "·"])
    partes = [_expresion_al_azar(rng, nombres, profundidad - 1) for _ in range(rng.randint(2, 3))]
    texto = f" {op} ".join(f"({p})" if (" + " in p and op == "·") else p for p in partes)
    return f"({texto})'" if rng.random() < 0.15 else texto


def _casos(semilla: int, cuantos: int, nmin: int, nmax: int):
    rng = random.Random(semilla)
    for _ in range(cuantos):
        n = rng.randint(nmin, nmax)
        nombres = "ABCDEF"[:n]
        yield _expresion_al_azar(rng, nombres), rng.choice(["sop", "pos"])


def test_el_oraculo_no_es_ciego():
    assert _tabla("AB + C'", "ABC") == (1, 0, 1, 0, 1, 0, 1, 1)
    assert _tabla("(A + B)·(A' + C)", "ABC") == (0, 0, 1, 1, 0, 1, 0, 1)
    assert _tabla("(AB)'", "AB") == (1, 1, 1, 0)
    assert _tabla("A ⊕ B", "AB") == (0, 1, 1, 0)
    assert _minimo_bruto(3, {3, 5, 6, 7}, "sop") == (6, 3)            # AB + AC + BC
    assert _minimo_bruto(3, {3, 5, 6, 7}, "pos") == (6, 3)
    assert _minimo_bruto(2, {1, 2}, "sop") == (4, 2)                  # A'B + AB'
    assert _terminos("A·(B' + C')", "pos") == 2 and _terminos("A(B + C)", "pos") == 2
    assert _terminos("(A + B)·(A' + C)", "pos") == 2 and _terminos("A + BC'", "sop") == 2
    assert _terminos("1", "sop") == 1 and _terminos("1", "pos") == 0


# -- criterios 1 y 2: hasta 6 variables, pasos comprobados y mínimo -------------------------

def _canonicas(semilla: int, cuantos: int):
    """Sumas de minitérminos (y productos de maxitérminos) escritas como expresión: el caso
    en el que el álgebra más a menudo no llega sola al mínimo."""
    rng = random.Random(semilla)
    for _ in range(cuantos):
        n = rng.randint(3, 5)
        nombres = "ABCDE"[:n]
        forma = rng.choice(["sop", "pos"])
        filas = rng.sample(range(2 ** n), rng.randint(2, 2 ** n - 2))
        def lit(i, k, neg, n=n, nombres=nombres):
            bit = (i >> (n - 1 - k)) & 1
            return nombres[k] + ("'" if bit == neg else "")
        if forma == "sop":
            texto = " + ".join("".join(lit(i, k, 0) for k in range(n)) for i in sorted(filas))
        else:
            texto = "·".join("(" + " + ".join(lit(i, k, 1) for k in range(n)) + ")"
                             for i in sorted(filas))
        yield texto, forma


CASOS_C1 = list(_casos(1820, 60, 2, 6)) + list(_canonicas(1821, 40))


@pytest.mark.parametrize(("texto", "forma"), CASOS_C1)
def test_c1_c2_reduccion_con_pasos_comprobados_y_minimo(texto, forma):
    r = L.reducir(texto, forma)
    nombres = tuple(sorted(set(re.findall(r"[A-Z]", texto))))
    t0 = _tabla(texto, nombres)
    # criterio 2: cada paso que se muestra es equivalente (oráculo propio) y lleva sello
    assert r.sello.startswith("✔ Verificado"), r.sello
    for p in r.pasos:
        assert _tabla(p.antes, nombres) == t0, (p.ley, p.antes)
        assert _tabla(p.despues, nombres) == t0, (p.ley, p.despues)
    assert _tabla(r.final, nombres) == t0
    # criterio 1: coincide con el mínimo o lo declara y da el mínimo para seguir
    aviso = " ".join(r.avisos)
    lits, terms = _literales(r.final), _terminos(r.final, forma)
    if "Mínima: coincide" in aviso:
        if len(nombres) <= 4:
            unos = {i for i, v in enumerate(t0) if v}
            assert (lits, terms) == _minimo_bruto(len(nombres), unos, forma), r.final
    else:
        m = re.search(r"Reducida, no mínima: .*?F = (.+?) \(el álgebra", aviso)
        assert m, f"ni mínima ni declarada: {aviso!r}"
        minimo = m.group(1)
        assert _tabla(minimo, nombres) == t0
        assert _literales(minimo) < lits or _terminos(minimo, forma) < terms


def test_c1_cuantas_veces_el_algebra_llega_al_minimo():
    """Recuento informativo (no un umbral): cuántas llegan al mínimo."""
    minimas = sum("Mínima: coincide" in " ".join(L.reducir(t, f).avisos) for t, f in CASOS_C1)
    print(f"\ncriterio 1: {minimas}/{len(CASOS_C1)} reducciones llegan al mínimo; el resto "
          "lo declara y da el mínimo")
    assert minimas > 0


# -- criterio 4: tabla desde expresión y desde circuito ----------------------------------

def _simular(diseno, valores: dict[str, int], salidas=()) -> dict[str, int]:
    """Evaluación propia, puerta a puerta, de un circuito combinacional de puertas."""
    els, cables = diseno.elements, diseno.wires
    entra = {}
    for w in cables:
        src, dst, pin = w[0], w[1], w[2]
        entra.setdefault(dst, {})[pin] = src
    memo = {}
    nombre = {eid: e.get("name", eid) for eid, e in els.items()}

    def val(eid):
        if eid in memo:
            return memo[eid]
        e = els[eid]
        t = e["type"]
        if t == "INPUT":
            v = valores[nombre[eid]]
        else:
            ins = [val(entra[eid][p]) for p in sorted(entra.get(eid, {}))]
            v = {"AND": lambda x: int(all(x)), "OR": lambda x: int(any(x)),
                 "NAND": lambda x: 1 - int(all(x)), "NOR": lambda x: 1 - int(any(x)),
                 "NOT": lambda x: 1 - x[0], "BUF": lambda x: x[0], "OUTPUT": lambda x: x[0],
                 "XOR": lambda x: sum(x) % 2, "XNOR": lambda x: 1 - sum(x) % 2}[t](ins)
        memo[eid] = v
        return v

    return {nombre[eid]: val(eid) for eid, e in els.items()
            if e["type"] == "OUTPUT" or eid in salidas}


@pytest.mark.parametrize("objetivo", ["and_or", "or_and", "nand", "nor"])
@pytest.mark.parametrize("semilla", range(6))
def test_c4_tabla_desde_expresion_y_desde_circuito_coinciden(objetivo, semilla):
    rng = random.Random(4000 + semilla)
    n = rng.randint(2, 4)
    nombres = "ABCD"[:n]
    unos = sorted(rng.sample(range(2 ** n), rng.randint(1, 2 ** n - 1)))
    texto = f"F({','.join(nombres)}) = Σm({','.join(map(str, unos))})"
    s = L.sintesis(texto, objetivo)
    assert s.diseno is not None, s.avisos
    d = s.diseno
    orden = [eid for eid, e in d.elements.items() if e["type"] == "INPUT"]
    assert sorted(orden) == list(nombres)
    tv = L.tabla(texto)                       # motor, desde la expresión
    desde_circuito = d.tabla_de_verdad()      # motor, desde el circuito
    (sal,) = desde_circuito.outputs
    propia = []                               # oráculo propio, puerta a puerta
    for bits in itertools.product((0, 1), repeat=n):
        out = _simular(d, dict(zip(nombres, bits, strict=True)), salidas=(sal,))
        propia.append(out[sal])
    esperada = [int(i in unos) for i in range(2 ** n)]
    assert propia == esperada
    assert [int(f[-1]) for f in tv.filas] == esperada
    assert desde_circuito.variables == tuple(nombres)
    assert sorted(desde_circuito.minterms()) == unos
    assert not desde_circuito.dont_care or desde_circuito.dont_care == (0,)


# -- criterio 3: un circuito de N puertas hasta el límite ----------------------------------

def _entradas(d, n):
    nombres = [f"X{i}" for i in range(n)]
    for i, nm in enumerate(nombres):
        d.rename(d.add_input(0, 3 * i), nm)
    return nombres


def _al_menos_dos(n_and: int):
    """12 entradas, ``n_and`` AND de pares de entradas, un árbol de OR y una salida: la
    función es «al menos dos entradas a 1»; elementos = 12 + 2·n_and."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("grande")
    nombres = _entradas(d, 12)
    pares = list(itertools.combinations(nombres, 2))
    capa = []
    for k in range(n_and):
        a, b = pares[k % len(pares)]
        g = d.add_gate("AND", 4, k)
        d.connect(a, g, 0)
        d.connect(b, g, 1)
        capa.append(g)
    x = 8
    while len(capa) > 1:
        nueva = []
        for k in range(0, len(capa) - 1, 2):
            g = d.add_gate("OR", x, k)
            d.connect(capa[k], g, 0)
            d.connect(capa[k + 1], g, 1)
            nueva.append(g)
        if len(capa) % 2:
            nueva.append(capa[-1])
        capa, x = nueva, x + 4
    o = d.add_output(x, 0)
    d.connect(capa[0], o, 0)
    return d, nombres, pares, o


def _simula_comprueba_explica(d, nombres, pares, o):
    rng = random.Random(3)
    for _ in range(40):
        v = {nm: rng.randint(0, 1) for nm in nombres}
        assert d.evaluar(v)[o] == int(sum(v.values()) >= 2)   # oráculo: recuento de unos
    expr = " + ".join(f"{a}·{b}" for a, b in pares)
    assert L.comprobar_circuito(d, expr).equivalentes is True
    mal = " + ".join(f"{a}·{b}" for a, b in pares[1:])
    assert L.comprobar_circuito(d, mal).equivalentes is False     # y ve una diferencia
    explicacion = L.por_que_comprobacion("equivalencia", d, origen="circuito", b=expr)
    assert explicacion and len(str(explicacion)) > 40


def test_c3_circuito_en_el_limite_del_motor_certificado():
    """1 024 redes (``MAX_NETS``, el límite del motor certificado): 506 AND y 505 OR. Se
    dibuja, se construye en el motor certificado, se simula con retardos (traza con digest),
    se evalúa en vivo, se comprueba frente a la expresión de los 66 pares y se explica."""
    from academic_core.domain.circuits.digital.core import MAX_NETS
    d, nombres, pares, o = _al_menos_dos(506)
    assert len(d.elements) == MAX_NETS
    assert not d.problems()
    d.build()
    sim = L.simular_con_retardos(d)
    assert any("digital-trace/2" in str(x) for x in vars(sim).values())
    _simula_comprueba_explica(d, nombres, pares, o)
    d.add_gate("AND", 0, 0)                                   # una red más: se avisa
    assert any(f"admite {MAX_NETS}" in p for p in d.problems())


def test_c3_circuito_en_el_limite_del_editor():
    """5 000 elementos (``MAX_ELEMENTS``, el límite del editor): 2 494 AND y 2 493 OR. Se
    dibuja, se evalúa en vivo, se comprueba frente a la expresión y se explica; el motor
    certificado **no** lo captura en el analizador (admite 1 024 redes, y el editor lo dice en
    sus problemas; ese motor no se toca: criterio 8); la simulación con retardos, sí.
    Es el alcance parcial del criterio 3 (matriz DL-13 §3.10)."""
    from academic_core.application.digital_design import MAX_ELEMENTS
    from academic_core.errors import ValidationError
    d, nombres, pares, o = _al_menos_dos(2494)
    assert len(d.elements) == MAX_ELEMENTS
    with pytest.raises(ValidationError):
        d.add_gate("AND", 0, 0)                               # el límite se aplica
    assert d.problems() == [("el circuito aplanado tiene 5000 redes y el motor certificado "
                             "admite 1024")]
    with pytest.raises(ValidationError, match="admite 1024"):
        d.build()
    sim = L.simular_con_retardos(d)                         # motor ampliado: hasta 8 192 redes
    assert "digital-trace/2" in sim.texto
    assert re.search(r"out\w* \(inicial U\): 1@[\d.]+, 0@[\d.]+", sim.texto), sim.texto
    _simula_comprueba_explica(d, nombres, pares, o)


def _cadena(n_not: int, n_ent: int = 1):
    """Una XOR de ``n_ent`` entradas (si hay más de una) seguida de ``n_not`` NOT."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("profundo")
    nombres = _entradas(d, n_ent)
    acc = nombres[0]
    for k, x in enumerate(nombres[1:]):
        g = d.add_gate("XOR", 2, k)
        d.connect(acc, g, 0)
        d.connect(x, g, 1)
        acc = g
    for k in range(n_not):
        g = d.add_gate("NOT", 4 + k, 0)
        d.connect(acc, g, 0)
        acc = g
    o = d.add_output(5000, 0)
    d.connect(acc, o, 0)
    return d, nombres, o


@pytest.mark.parametrize("n_not", [402, 403, 4000])
def test_c3_una_cadena_mas_honda_que_una_expresion_se_comprueba_por_tabla(n_not):
    """Corte 10: más de 400 niveles no caben en una expresión; la comprobación enumera la
    tabla evaluando el circuito puerta a puerta y lo dice en el detalle. Par de NOT: la
    función es la XOR de las entradas; impar: su negación."""
    d, nombres, o = _cadena(n_not, 3)
    xor = " ⊕ ".join(nombres)
    bien, mal = (xor, f"({xor})'") if n_not % 2 == 0 else (f"({xor})'", xor)
    for v in itertools.product((0, 1), repeat=3):                 # oráculo: paridad
        env = dict(zip(nombres, v, strict=True))
        assert d.evaluar(env)[o] == (sum(v) + n_not) % 2
    r = L.comprobar_circuito(d, bien)
    assert r.equivalentes is True and r.sello.startswith("✔"), r.sello
    assert "puerta a puerta" in r.detalle
    r = L.comprobar_circuito(d, mal)
    assert r.equivalentes is False and r.contraejemplo is not None
    env = r.contraejemplo
    assert (sum(env.values()) + n_not) % 2 != _evaluar(mal, env)  # el contraejemplo es real
    # y se explica: «Muéstrame por qué» con su oráculo independiente
    for texto, veredicto in ((bien, "✔ Verificado"), (mal, "✘ Difiere")):
        v = L.por_que_comprobacion("equivalencia", d, origen="circuito", b=texto)
        assert veredicto in v.texto and "puerta a puerta" in v.texto, v.texto
        assert "verificación PASS" in v.texto and "✘ enumeración" not in v.texto
    # con indiferentes: si todas las filas que difieren son indiferentes, equivalen
    r = L.comprobar_circuito(d, f"F({','.join(nombres)}) = Σm() + d(0,1,2,3,4,5,6,7)")
    assert r.equivalentes is True


def test_c3_hueco_demasiadas_entradas_para_enumerar_una_cadena_honda():
    """Límite que queda: más de ``MAX_ENTRADAS_PROFUNDO`` entradas y más de 400 niveles; la
    comprobación se niega con el error de profundidad (sin sello falso)."""
    from academic_core.errors import ValidationError
    d, nombres, _ = _cadena(402, L.MAX_ENTRADAS_PROFUNDO + 1)
    with pytest.raises(ValidationError, match="profundidad máxima"):
        L.comprobar_circuito(d, " ⊕ ".join(nombres))


_DIGESTS = """
import sys
from academic_core.application import digital_lab as L
from academic_core.domain.execution.digital_logica import explicar_simplificacion
k = L.karnaugh("F(A,B,C,D) = Σm(0,2,5,7,8,10,13,15) + d(1)")
print(explicar_simplificacion("A'BC + AB'C + ABC' + ABC").digest())
print(repr(k.soluciones), k.sello)
print(repr(L.reducir("(A + B')·(A' + C)·(B + C')", "pos")))
"""


def test_c6_resultados_deterministas_con_digest():
    """La misma entrada da la misma traza (digest SHA-256) y el mismo resultado, también en
    procesos distintos con distinta semilla de ``hash`` (el orden de conjuntos y diccionarios
    no se filtra al resultado)."""
    import os
    import subprocess
    import sys
    salidas = set()
    for semilla in ("0", "1", "12345"):
        r = subprocess.run([sys.executable, "-c", _DIGESTS], capture_output=True, text=True,
                           env={**os.environ, "PYTHONHASHSEED": semilla}, timeout=120,
                           check=True)
        salidas.add(r.stdout)
    assert len(salidas) == 1, salidas
    (digest,) = {s.splitlines()[0] for s in salidas}
    assert re.fullmatch(r"[0-9a-f]{64}", digest)


# -- criterio 7: calculadoras exactas y verificadas por un segundo método -------------------

def test_c7_cada_calculadora_con_su_ejemplo_se_verifica_por_otro_metodo():
    from academic_core.application import digital_calc as C
    verificadas, sin_segundo, otras = [], [], []
    for c in C.CALCULADORAS:
        if c.circuito:
            continue
        valores = {campo[0]: campo[3] for campo in c.campos}
        r = C.calcular(c.id, valores)
        sello = str(r.sello)
        assert "Discrepa" not in sello, (c.id, sello)
        if sello.startswith("✔ Verificado"):
            verificadas.append(c.id)
        elif "sin verificación independiente" in sello:
            sin_segundo.append(c.id)
        else:
            otras.append((c.id, sello))
    print(f"\ncriterio 7: {len(verificadas)} verificadas por otro método, "
          f"{len(sin_segundo)} sin segundo método ({sin_segundo}), otras: {otras}")
    assert not otras
    assert verificadas


@pytest.mark.parametrize(("texto", "forma", "final"), [
    ("D' + B' · C' + D' + D", "sop", "1"), ("A·A'", "pos", "0"),
    ("A·A'", "sop", "0"), ("A + A'", "pos", "1")])
def test_c1_una_constante_es_minima(texto, forma, final):
    """Hallado por esta auditoría: el álgebra contaba 0 términos en ``1`` y Quine-McCluskey 1,
    y un resultado constante se declaraba «Reducida, no mínima … F = 1»."""
    r = L.reducir(texto, forma)
    assert r.final == final
    assert any(a.startswith("Mínima: coincide") for a in r.avisos), r.avisos


# -- optimización del oráculo de «Muéstrame por qué» (DL-13 c10) -----------------------------

@pytest.mark.parametrize("semilla", range(40))
def test_el_oraculo_por_columnas_da_lo_mismo_que_fila_a_fila(semilla):
    """Diferencial: ``evaluar_plano_columnas`` (todas las filas a la vez, bit a bit) frente a
    ``evaluar_plano`` (fila a fila), en circuitos al azar con los siete tipos de puerta,
    constantes, aridades 2-4 y un fallo forzado (stuck-at) a veces."""
    from academic_core.domain.execution.digital_verif import (
        _columnas_de_variables,
        evaluar_plano,
        evaluar_plano_columnas,
    )
    rng = random.Random(9000 + semilla)
    n = rng.randint(1, 5)
    nombres = [f"i{k}" for k in range(n)]
    els = {v: {"type": "INPUT"} for v in nombres}
    els["c0"], els["c1"] = {"type": "CONST0"}, {"type": "CONST1"}
    wires, nodos = [], [*nombres, "c0", "c1"]
    for g in range(rng.randint(1, 30)):
        t = rng.choice(["AND", "OR", "NAND", "NOR", "XOR", "XNOR", "NOT"])
        k = 1 if t == "NOT" else rng.randint(2, 4)
        els[f"g{g}"] = {"type": t, "n": k}
        wires += [(rng.choice(nodos), f"g{g}", p) for p in range(k)]
        nodos.append(f"g{g}")
    els["o"] = {"type": "OUTPUT"}
    wires.append((nodos[-1], "o", 0))
    fallo = (rng.choice(nodos), rng.randint(0, 1)) if rng.random() < 0.4 else None
    cols, mascara = _columnas_de_variables(nombres)
    col = evaluar_plano_columnas(els, wires, cols, mascara, fallo)
    for i in range(1 << n):
        fila = evaluar_plano(els, wires, {v: (i >> (n - 1 - k)) & 1
                                          for k, v in enumerate(nombres)}, fallo)
        assert {e: (c >> i) & 1 for e, c in col.items()} == fila, (i, fallo)


def test_el_oraculo_por_columnas_ve_bucles_y_tipos_desconocidos():
    from academic_core.domain.execution.digital_verif import (
        OraculoNoAplicable,
        evaluar_plano_columnas,
    )
    bucle = {"a": {"type": "NOT"}, "b": {"type": "NOT"}}
    with pytest.raises(OraculoNoAplicable, match="bucle"):
        evaluar_plano_columnas(bucle, [("a", "b", 0), ("b", "a", 0)], {}, 0b11)
    with pytest.raises(OraculoNoAplicable, match="MUX"):
        evaluar_plano_columnas({"m": {"type": "MUX"}}, [], {}, 0b11)


def test_c3_el_motor_ampliado_se_niega_pasado_su_limite():
    from academic_core.domain.digital.digital2.motor import MAX_REDES, Circuito
    from academic_core.errors import AcademicCoreError
    c = Circuito()
    for k in range(MAX_REDES):
        c.red(f"r{k}")
    with pytest.raises(AcademicCoreError, match=f"NET_LIMIT: el circuito admite {MAX_REDES}"):
        c.red("una_mas")


# -- criterio 9: la imagen nunca simula sin confirmación y publica su exactitud -------------

def test_c9_lo_leido_solo_sale_de_la_pestana_al_confirmar():
    """Estructural (AST): en «Desde imagen», las señales que llevan lo leído a otra pestaña
    (álgebra, Karnaugh, editor) solo se emiten dentro de ``confirmar_*``, y esos métodos
    solo se conectan a un ``clicked`` de botón. El comportamiento (se envía lo corregido, no
    lo leído) lo prueba ``test_dl11_ui_desde_imagen.py::test_se_confirma_lo_corregido_no_lo_leido``."""
    import ast
    from pathlib import Path
    fuente = Path(__file__).parent.parent / "src/academic_core/ui/digital_desde_imagen_view.py"
    arbol = ast.parse(fuente.read_text(encoding="utf-8"))
    salen = {"enviar_expr", "enviar_karnaugh", "abrir_en_editor"}
    emisiones, conexiones = [], []
    for fn in ast.walk(arbol):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for n in ast.walk(fn):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                obj = n.func.value
                if n.func.attr == "emit" and isinstance(obj, ast.Attribute) and obj.attr in salen:
                    emisiones.append((fn.name, obj.attr))
                if n.func.attr == "connect" and n.args and isinstance(n.args[0], ast.Attribute) \
                        and n.args[0].attr.startswith("confirmar_"):
                    conexiones.append((ast.unparse(obj), n.args[0].attr))
    assert {s for _, s in emisiones} == salen
    assert all(f.startswith("confirmar_") for f, _ in emisiones), emisiones
    assert conexiones and all(o.endswith(".clicked") and ".btn_" in o for o, _ in conexiones), \
        conexiones


def test_c9_la_exactitud_medida_esta_publicada():
    from pathlib import Path
    raiz = Path(__file__).parent.parent / "docs/labs"
    guia = (raiz / "DIGITAL_GUIA_USUARIO.md").read_text(encoding="utf-8")
    matriz = (raiz / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    assert "**Exactitud medida**" in guia and "DIGITAL_DL11_MATRIX.md" in guia
    assert "31 exactas" in matriz and "**0 silenciosas**" in matriz
    oficiales = matriz[matriz.index("## 3. Validación oficial"):matriz.index("## 3.1")]
    assert oficiales.count("| coincide |") == 20
    assert oficiales.count("**discrepa**") == 2
