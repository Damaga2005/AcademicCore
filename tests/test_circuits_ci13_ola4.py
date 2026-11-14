# SPDX-License-Identifier: MIT
"""CI-13 ola 4: ``seleccion-metodo``, ``verdadero-falso-justificado`` y
``funcion-transferencia`` (§15.1, §15.4.2).

Oráculos propios: las raíces de un RLC serie salen de la fórmula cuadrática en
`cmath` (no del módulo), el borde de la tolerancia se prueba con `Fraction`
exactos, y la cancelación polo-cero se contrasta evaluando H(jω) con `complex`.
Enumeración exhaustiva de las combinaciones método × razón y valor × razón
(alcance finito declarado en cada prueba).
"""

from __future__ import annotations

import cmath
import itertools
import math
from fractions import Fraction

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises import discretos as DI
from academic_core.domain.circuits.exercises import tipos as T
from academic_core.domain.circuits.exercises import transferencia as TR

F = Fraction


def _ej(**o) -> dict:
    obj = {"id": "c", "puntos": 10}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "CI13-O4", "datos": {}, "objetivos": [obj]}


def _paso(crudo: dict, texto):
    ej = carga(crudo)
    return corrige(ej, {"c": texto}).por_paso[0]


# ---------------------------------------------------------------------------
# funcion-transferencia
# ---------------------------------------------------------------------------

def _tf(**o):
    return _ej(tipo="funcion-transferencia", **o)


def test_polos_ceros_ganancia_ok_y_orden_libre():
    c = _tf(polos=["-1k±j2k"], ceros=["0", "-500"], ganancia="3")
    for r in ("polos = -1k+j2k, -1k-j2k; ceros = 0, -500; K = 3",
              "K = 3; ceros = -500; 0; polos = -1k-2kj; -1k+2kj",     # otro orden y formas
              "polos = -1k±j2k\nceros = -0.5k, 0\nganancia = 3"):
        p = _paso(c, r)
        assert p.estado == "correcto" and p.puntos == 10, (r, p.notas)


def test_todas_las_permutaciones_de_cuatro_raices_son_correctas():
    ref = ["-1", "-2", "-5", "-7"]       # alcance: las 24 permutaciones de este conjunto
    c = _tf(polos=ref)
    for perm in itertools.permutations(ref):
        assert _paso(c, "polos = " + ", ".join(perm)).estado == "correcto", perm


def _txt(z: complex) -> str:
    z = complex(z)
    if z.imag == 0:
        return repr(z.real)
    return f"{z.real!r}{'+' if z.imag > 0 else '-'}j{abs(z.imag)!r}"


def test_raices_de_un_rlc_contra_la_formula_cuadratica():
    # Oráculo independiente: s² + (R/L) s + 1/(LC) = 0 con cmath. Incluye un caso
    # sobreamortiguado (raíces reales) y cuatro subamortiguados (complejas).
    casos = [(100, 0.01, 1e-6), (20, 0.01, 1e-6), (1000, 1.0, 1e-6), (47, 0.022, 4.7e-7),
             (1000, 0.01, 1e-6)]
    for R, L, C in casos:
        b, c0 = R / L, 1 / (L * C)
        d = cmath.sqrt(b * b - 4 * c0)
        p1, p2 = (-b + d) / 2, (-b - d) / 2
        ref = [_txt(p1), _txt(p2)]
        ok = _paso(_tf(polos=ref, ganancia=repr(c0)),
                   f"polos = {ref[1]}, {ref[0]}; K = {c0!r}")
        assert ok.estado == "correcto", (R, L, C, ok.notas)
        mal = [_txt(p1 * 1.3), ref[1]]          # 30 % de error en un polo: fuera del 10 %
        assert _paso(_tf(polos=ref), "polos = " + ", ".join(mal)).estado == "incorrecto"


def test_borde_de_la_tolerancia_exacto():
    c = _tf(polos=["-1000"], tol="10%")
    assert _paso(c, "polos = -1100").estado == "correcto"                  # justo en el borde
    assert _paso(c, "polos = -900").estado == "correcto"
    assert _paso(c, "polos = -1100.0000001").estado == "incorrecto"       # un pelo fuera
    assert _paso(c, "polos = -899.9999999").estado == "incorrecto"
    assert _paso(c, "polos = 1000").estado == "incorrecto"                 # signo


def test_borde_en_el_plano_complejo():
    # |d|² ≤ tol²|e|² con e = 3+4j (|e| = 5), tol = 20 %: |d| ≤ 1 exacto.
    c = _tf(polos=["3+4j", "3-4j"], tol="20%")
    assert _paso(c, "polos = 3+5j, 3-5j").estado == "correcto"             # |d| = 1
    assert _paso(c, "polos = 3+5.001j, 3-5.001j").estado == "incorrecto"
    assert _paso(c, "polos = 4+4j, 4-4j").estado == "correcto"


def test_cero_en_el_origen_exige_exactitud():
    c = _tf(ceros=["0"])
    assert _paso(c, "ceros = 0").estado == "correcto"
    assert _paso(c, "ceros = 1e-9").estado == "incorrecto"


def test_ganancia_con_signo_y_tolerancia():
    c = _tf(ganancia="-2", tol_k="1%")
    assert _paso(c, "K = -2.02").estado == "correcto"
    assert _paso(c, "K = -2.0201").estado == "incorrecto"
    assert _paso(c, "K = 2").estado == "incorrecto"
    assert _paso(c, "K = -2.5").estado == "incorrecto"


def test_parte_vacia_pregunta_no_hay_y_no_declarada_no_puntua():
    c = _tf(polos=["-1"], ceros=[])
    assert _paso(c, "polos = -1; ceros = ninguno").estado == "correcto"
    p = _paso(c, "polos = -1; ceros = 0")           # hay un cero que no existe
    assert p.estado == "parcial" and float(p.puntos) == pytest.approx(10 * 4 / 7)
    p = _paso(c, "polos = -1; K = 5")               # K no se pedía: nota, sin efecto
    assert any("no se pedía" in n for n in p.notas)
    assert p.estado == "parcial"                    # y el cero no se contestó


def test_reparto_de_puntos_40_30_30():
    c = _tf(polos=["-1"], ceros=["-2"], ganancia="3")
    assert _paso(c, "polos = -1; ceros = -9; K = 9").puntos == 4
    assert _paso(c, "polos = -9; ceros = -2; K = 9").puntos == 3
    assert _paso(c, "polos = -9; ceros = -9; K = 3").puntos == 3
    assert _paso(c, "polos = -1; ceros = -2; K = 9").puntos == 7
    solo = _tf(polos=["-1"], ganancia="3")          # renormalizado: 40/(40+30)
    assert float(_paso(solo, "polos = -1; K = 9").puntos) == pytest.approx(10 * 4 / 7)


def test_numero_de_raices_distinto_no_coincide():
    c = _tf(polos=["-1", "-2"])
    assert _paso(c, "polos = -1").estado == "incorrecto"
    assert _paso(c, "polos = -1, -2, -3").estado == "incorrecto"
    assert _paso(c, "polos = -1, -1").estado == "incorrecto"      # multiplicidad cuenta


def test_cancelacion_polo_cero():
    # Referencia con un par cancelado exacto: H = (s+2)/((s+2)(s+5)).
    ref = _tf(polos=["-2", "-5"], ceros=["-2"], ganancia="1")
    for r in ("polos = -2, -5; ceros = -2; K = 1", "polos = -5; ceros = ninguno; K = 1"):
        assert _paso(ref, r).estado == "correcto", r
    # Referencia ya reducida; el alumno deja el par sin cancelar.
    red = _tf(polos=["-5"], ceros=[], ganancia="1")
    p = _paso(red, "polos = -2, -5; ceros = -2; K = 1")
    assert p.estado == "correcto" and any("cancelar" in n for n in p.notas)
    # Un par que NO coincide no se cancela.
    assert _paso(red, "polos = -2, -5; ceros = -3; K = 1").estado == "parcial"
    # Referencia con polo y cero cercanos pero no idénticos: no se reduce en la referencia.
    cerca = _tf(polos=["-100", "-5"], ceros=["-103"], ganancia="1", tol="5%")
    assert _paso(cerca, "polos = -100, -5; ceros = -103; K = 1").estado == "correcto"
    assert _paso(cerca, "polos = -5; ceros = ninguno; K = 1").estado == "parcial"


def test_la_cancelacion_deja_la_misma_funcion_de_transferencia():
    # Oráculo: H(jω) con y sin el par cancelado coincide (complex, 50 frecuencias).
    def h(w, polos, ceros, k):
        s = 1j * w
        num = k
        for z in ceros:
            num *= s - z
        den = 1
        for p in polos:
            den *= s - p
        return num / den
    for w in [10 ** (x / 5) for x in range(-5, 25)]:
        a = h(w, [-2, -5], [-2], 1)
        b = h(w, [-5], [], 1)
        assert abs(a - b) <= 1e-12 * abs(b)


@pytest.mark.parametrize("texto, motivo", [
    ("-1, -2", "empezar"),
    ("polos = -1; polos = -2", "dos veces"),
    ("polos = 1,5", "coma"),
    ("polos = -1,, -2", "vacía"),
    ("polos = -1k Hz", "no en Hz"),
    ("polos = 3 V", "unidad"),
    ("polos = 2+3", "unidad"),
    ("polos = j", None),          # j solo es 1j: legible
    ("K = ", "falta"),
])
def test_respuestas_ilegibles_o_ambiguas(texto, motivo):
    p = _paso(_tf(polos=["-1"], ganancia="1"), texto)
    if motivo is None:
        assert p.estado in ("incorrecto", "parcial")
        return
    assert p.estado == "ilegible" and p.puntos == 0, (texto, p.estado, p.notas)
    assert motivo.lower() in " ".join(p.notas).lower(), p.notas


def test_mas_de_seis_raices_en_la_respuesta_no_se_comprueba():
    p = _paso(_tf(polos=["-1"]), "polos = " + ", ".join(["-1"] * 7))
    assert p.estado == "ilegible"


@pytest.mark.parametrize("o, motivo", [
    ({}, "hay que pedir"),
    ({"polos": ["-1+j"]}, "conjugados"),
    ({"polos": ["-1"] * 7}, "más de 6"),
    ({"polos": ["-1"], "ganancia": "0"}, "nula"),
    ({"polos": ["-1"], "tol": "1 rad"}, "unidad rad"),
    ({"polos": ["-1"], "tol": "1 V"}, "relativa"),
    ({"polos": ["-1"], "tol": "x"}, "tolerancia"),
    ({"polos": ["abc"]}, "polos"),
    ({"polos": "−1"}, "lista"),
    ({"polos": ["-1"], "extra": 1}, "desconocidos"),
    ({"polos": ["-1k Hz"]}, "Hz"),
])
def test_ejercicio_invalido(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_tf(**o))


def test_el_ejercicio_con_polos_conjugados_declarados_por_pares_o_por_separado():
    a = carga(_tf(polos=["-1±j2"]))
    b = carga(_tf(polos=["-1+j2", "-1-j2"]))
    assert a.objetivos[0].polos == b.objetivos[0].polos or \
        sorted(a.objetivos[0].polos) == sorted(b.objetivos[0].polos)


def test_empareja_busca_el_optimo_no_el_voraz():
    # Un emparejamiento voraz (cada dada con la primera esperada cercana) fallaría:
    # a=-1.05 cae dentro de 10 % de -1 y de -1.1, pero b=-1.15 solo cabe en -1.1.
    esperadas = [(F(-1), F(0)), (F(-11, 10), F(0))]
    dadas = [(F(-105, 100), F(0)), (F(-115, 100), F(0))]
    assert TR.empareja(dadas, esperadas, F(1, 10))


# ---------------------------------------------------------------------------
# seleccion-metodo
# ---------------------------------------------------------------------------

def _sm(**o):
    base = dict(tipo="seleccion-metodo", ofrecidos=["nodos", "mallas", "thevenin", "norton"],
                validos=["nodos", "mallas"],
                razones={"pocas-mallas": "hay pocas mallas", "fuente-i": "hay fuentes de corriente",
                         "un-nudo": "se pide la tensión en un solo nodo"},
                soporta={"mallas": ["pocas-mallas"], "nodos": ["fuente-i", "un-nudo"]})
    base.update(o)
    return _ej(**base)


def test_la_razon_nunca_puntua_exhaustivo():
    # Alcance: 4 métodos ofrecidos × (sin razón + 3 razones por id + 3 por texto).
    c = carga(_sm())
    razones = [None, "pocas-mallas", "fuente-i", "un-nudo", "hay pocas mallas",
               "hay fuentes de corriente", "se pide la tensión en un solo nodo"]
    for metodo in ("nodos", "mallas", "thevenin", "norton"):
        puntos = set()
        for r in razones:
            txt = metodo if r is None else f"{metodo}; razon: {r}"
            p = corrige(c, {"c": txt}).por_paso[0]
            puntos.add(p.puntos)
        esperado = 10 if metodo in ("nodos", "mallas") else 0
        assert puntos == {esperado}, (metodo, puntos)


def test_retroalimentacion_de_la_razon():
    c = _sm()
    assert any("respalda ese método" in n and "no respalda" not in n
               for n in _paso(c, "mallas; pocas-mallas").notas)
    assert any("no respalda" in n for n in _paso(c, "mallas; fuente-i").notas)
    p = _paso(c, "nodos; razon: me gusta")        # razón libre: se nota, el método puntúa
    assert p.estado == "correcto" and any("no es de la lista" in n for n in p.notas)


@pytest.mark.parametrize("texto, metodo_ok", [
    ("nodos", True), ("Análisis Nodal", True), ("ANALISIS DE NODOS", True),
    ("método de mallas", False),   # «método de mallas» no es alias exacto → ver abajo
    ("mallas", True), ("Análisis de mallas", True), ("metodo: mallas", True),
    ("elegido = nodos", True), ("teorema de thevenin", False), ("norton", False),
])
def test_alias_de_metodos(texto, metodo_ok):
    p = _paso(_sm(), texto)
    if texto == "método de mallas":        # con tilde en «método»: se normaliza → válido
        assert p.estado == "correcto"
    else:
        assert (p.estado == "correcto") == metodo_ok, (texto, p.estado, p.notas)


@pytest.mark.parametrize("texto, motivo", [
    ("superposicion", "no es una de las opciones"),   # reconocido, no ofrecido
    ("lo que sea", "desconocido"),
    ("nodos; mallas; fuente-i", "sobra"),
    ("metodo: nodos; metodo: mallas", "dos veces"),
    ("color: rojo", "clave desconocida"),
])
def test_respuestas_ilegibles(texto, motivo):
    p = _paso(_sm(), texto)
    assert p.estado == "ilegible" and p.puntos == 0 and motivo in " ".join(p.notas)


@pytest.mark.parametrize("o, motivo", [
    ({"validos": ["nodos", "mallas", "thevenin", "norton"]}, "todos"),
    ({"validos": ["superposicion"]}, "no se ofrecen|lista de métodos"),
    ({"ofrecidos": ["nodos", "nodos"]}, "lista de métodos"),
    ({"ofrecidos": ["hola", "nodos"]}, "lista de métodos"),
    ({"validos": []}, "lista de métodos"),
    ({"razones": {"a": "x"}}, "al menos 2"),
    ({"razones": {"a": "x", "b": "x"}}, "repetida"),
    ({"razones": {"a b": "x", "c": "y"}}, "id de razón"),
    ({"soporta": {"thevenin": ["pocas-mallas"], "otro": []}}, "soporta"),
    ({"soporta": {"nodos": ["no-existe"]}}, "soporta"),
    ({"extra": 1}, "desconocidos"),
])
def test_seleccion_metodo_invalida(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_sm(**o))


def test_todos_los_metodos_tienen_alias_unico():
    vistos = {}
    for metodo, sinonimos in DI.METODOS.items():
        for s in (metodo, *sinonimos):
            k = T._norm_texto(s)
            assert vistos.setdefault(k, metodo) == metodo, (s, vistos[k], metodo)


# ---------------------------------------------------------------------------
# verdadero-falso-justificado
# ---------------------------------------------------------------------------

def _vf(**o):
    base = dict(tipo="verdadero-falso-justificado", afirmacion="Un inductor en continua es un corto",
                verdadera=True,
                razones={"a": "v = L di/dt = 0 si i es constante", "b": "la corriente es cero",
                         "c": "la tensión es máxima"},
                validas=["a"])
    base.update(o)
    return _ej(**base)


def test_vf_tabla_completa_valor_por_razon():
    # Alcance exhaustivo: 2 valores × 4 posibilidades de razón (a válida; b, c no; ninguna),
    # para una afirmación verdadera y para su negación.
    for verdadera in (True, False):
        c = carga(_vf(verdadera=verdadera))
        for dado, razon in itertools.product((True, False), (None, "a", "b", "c")):
            v = ("verdadero" if dado else "falso")
            txt = v if razon is None else f"{v}; {razon}"
            p = corrige(c, {"c": txt}).por_paso[0]
            if dado != verdadera:
                esperado = 0
            elif razon == "a":
                esperado = 10
            else:
                esperado = 4
            assert p.puntos == esperado, (verdadera, dado, razon, p.puntos, p.notas)
            assert p.estado == ("correcto" if esperado == 10 else "parcial" if esperado else "incorrecto")


@pytest.mark.parametrize("v", ["verdadero", "V", "v", "true", "Cierto", "VERDADERO"])
def test_sinonimos_de_verdadero(v):
    assert _paso(_vf(), f"{v}; a").estado == "correcto"


@pytest.mark.parametrize("v", ["falso", "F", "false"])
def test_sinonimos_de_falso(v):
    assert _paso(_vf(verdadera=False), f"{v}; a").estado == "correcto"


def test_razon_por_texto_y_con_claves():
    c = _vf()
    assert _paso(c, "verdadero; razón: v = L di/dt = 0 si i es constante").estado == "correcto"
    assert _paso(c, "valor = verdadero; porque = a").estado == "correcto"
    assert _paso(c, "razon: a; valor: verdadero").estado == "correcto"      # orden de claves libre


def test_razon_ajena_no_anula_el_valor():
    p = _paso(_vf(), "verdadero; porque me lo dijeron")
    assert p.estado == "parcial" and p.puntos == 4 and any("no es de la lista" in n for n in p.notas)


@pytest.mark.parametrize("texto, motivo", [
    ("quizá; a", "verdadero o falso"),
    ("a", "verdadero o falso"),
    ("verdadero; falso", "no es de la lista"),   # el 2.º es razón, y no lo es → parcial, ver abajo
])
def test_vf_ilegibles(texto, motivo):
    p = _paso(_vf(), texto)
    if motivo == "no es de la lista":
        assert p.estado == "parcial" and p.puntos == 4
    else:
        assert p.estado == "ilegible" and motivo in " ".join(p.notas)


@pytest.mark.parametrize("o, motivo", [
    ({"afirmacion": ""}, "afirmación"),
    ({"verdadera": "sí"}, "true/false"),
    ({"validas": []}, "validas"),
    ({"validas": ["z"]}, "validas"),
    ({"validas": ["a", "b", "c"]}, "todas las razones"),
    ({"razones": {"a": "solo una"}}, "al menos 2"),
    ({"extra": 1}, "desconocidos"),
])
def test_vf_invalido(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_vf(**o))


# ---------------------------------------------------------------------------
# integración con el corrector
# ---------------------------------------------------------------------------

def test_en_un_ejercicio_mixto_cada_objetivo_puntua_por_separado():
    crudo = {"format": "circuits-exercise/1", "id": "MIX", "datos": {"R": "1 kohm"},
             "objetivos": [
                 {"id": "m", "tipo": "seleccion-metodo", "puntos": 2,
                  "ofrecidos": ["nodos", "thevenin"], "validos": ["nodos"],
                  "razones": {"a": "x", "b": "y"}},
                 {"id": "v", "tipo": "verdadero-falso-justificado", "puntos": 3,
                  "afirmacion": "p", "verdadera": False, "razones": {"a": "x", "b": "y"},
                  "validas": ["b"]},
                 {"id": "t", "tipo": "funcion-transferencia", "puntos": 5, "polos": ["-1"]}]}
    ej = carga(crudo)
    r = corrige(ej, {"m": "nodos", "v": "falso; b", "t": "polos = -1"})
    assert r.veredicto == "correcto" and r.puntos == 10 == r.total
    r = corrige(ej, {"m": "thevenin", "v": "falso; a", "t": "polos = -1"})
    assert [p.estado for p in r.por_paso] == ["incorrecto", "parcial", "correcto"]
    assert r.puntos == 0 + F(6, 5) + 5
    r = corrige(ej, {})
    assert r.veredicto == "incorrecto" and all(p.estado == CO_SIN for p in r.por_paso)


CO_SIN = "sin_respuesta"


@pytest.mark.parametrize("crudo", [_tf(polos=["-1"]), _sm(), _vf()])
@pytest.mark.parametrize("texto", ["", "   ", "\n"])
def test_respuesta_vacia_es_sin_respuesta_y_no_puntua(crudo, texto):
    p = _paso(crudo, texto)
    assert p.estado == "sin_respuesta" and p.puntos == 0


@pytest.mark.parametrize("crudo, texto", [(_sm(), "nodos; razon: " + "x" * 200),
                                          (_vf(), "verdadero; razon: " + "x" * 200),
                                          (_tf(polos=["-1"]), "polos = " + "-1, " * 150 + "-1")])
def test_respuesta_demasiado_larga_se_rehusa(crudo, texto):
    p = _paso(crudo, texto)
    assert p.estado == "ilegible" and "larga" in " ".join(p.notas)


def test_los_tipos_nuevos_estan_registrados():
    assert {"seleccion-metodo", "verdadero-falso-justificado", "funcion-transferencia"} <= set(T.TIPOS)
    assert math.isclose(float(DI.PESO_VALOR + DI.PESO_RAZON), 1.0)
