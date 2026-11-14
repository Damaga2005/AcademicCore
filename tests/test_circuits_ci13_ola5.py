# SPDX-License-Identifier: MIT
"""CI-13 ola 5: ``grafica-asintotica``, ``grafica``, ``trazado`` y
``etiquetado-de-esquema`` (§15.1, §15.4.4).

Oráculos propios: pendientes del Bode contadas a mano (20·(ceros−polos) por
tramo), tolerancia logarítmica con `math.log10` frente a la comparación exacta,
la respuesta de un RC con `math.exp` para el trazado, y el subconjunto de
aciertos/fallos enumerado a mano para el etiquetado.
"""

from __future__ import annotations

import itertools
import math
import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises import graficas as G
from academic_core.domain.circuits.exercises import tipos as T

F = Fraction


def _ej(**o) -> dict:
    obj = {"id": "c", "puntos": 12}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "CI13-O5", "datos": {}, "objetivos": [obj]}


def _paso(crudo, texto):
    return corrige(carga(crudo), {"c": texto}).por_paso[0]


# ---------------------------------------------------------------------------
# grafica-asintotica
# ---------------------------------------------------------------------------

def _asint(**o):
    return _ej(tipo="grafica-asintotica", **o)


BASE = dict(quiebros=["1k", "100k"], pendientes=[0, -20, -40])


def test_asintotica_correcta_y_formas():
    c = _asint(**BASE)
    for r in ("quiebros = 1k, 100k; pendientes = 0, -20, -40",
              "pendientes = 0 dB/dec, -20 dB/dec, -40 dB/dec\nquiebros = 1 kHz; 100 kHz",
              "quiebros = 100k, 1k; pendientes = 0, -20, -40",          # reordena y lo dice
              "quiebros = 1.2k, 90k; pendientes = 0, −20, −40"):        # dentro de 1/3 de década
        p = _paso(c, r)
        assert p.estado == "correcto" and p.puntos == 12, (r, p.notas)


def test_pendientes_contra_el_conteo_de_polos_y_ceros():
    # Oráculo: en cada tramo, 20·(ceros pasados − polos pasados), sin tocar el módulo.
    rng = random.Random(13)
    for _ in range(40):
        n = rng.randint(1, 5)
        fr = sorted(rng.sample([10 ** k for k in range(1, 9)], n))
        tipos = []
        pend = [0]
        for i in range(n):
            # evita dos cambios que dejen la misma pendiente: alterna el signo si hace falta
            t = rng.choice((-1, 1))
            tipos.append(t)
            pend.append(pend[-1] + 20 * t)
        crudo = _asint(quiebros=[str(f) for f in fr], pendientes=pend)
        txt = "quiebros = " + ", ".join(str(f) for f in fr) + "; pendientes = " + \
              ", ".join(str(p) for p in pend)
        assert _paso(crudo, txt).estado == "correcto"
        mal = list(pend)
        mal[rng.randrange(len(mal))] += 20
        p = _paso(crudo, "quiebros = " + ", ".join(str(f) for f in fr) +
                  "; pendientes = " + ", ".join(str(x) for x in mal))
        assert p.estado == "parcial"
        assert float(p.puntos) == pytest.approx(12 * (0.5 + 0.5 * n / (n + 1)))


def test_tolerancia_logaritmica_contra_log10():
    # Alcance: 2000 razones aleatorias; se descartan las que caen a < 1e-9 del borde.
    rng = random.Random(7)
    t = F(1, 3)
    vistas = 0
    for _ in range(2000):
        a = F(rng.randint(1, 10 ** 6), rng.randint(1, 10 ** 6))
        e = F(1)
        d = abs(math.log10(a))
        if abs(d - 1 / 3) < 1e-9:
            continue
        assert G.en_decadas(a, e, t) == (d <= 1 / 3), a
        vistas += 1
    assert vistas > 1900


def test_borde_de_la_tolerancia_logaritmica():
    # 10^(1/3) = 2.15443469003…: 2.1544346 dentro, 2.1544347 fuera (exacto, sin floats).
    assert G.en_decadas(F("2.1544346"), F(1), F(1, 3))
    assert not G.en_decadas(F("2.1544347"), F(1), F(1, 3))
    assert G.en_decadas(F(1) / F("2.1544346"), F(1), F(1, 3))
    assert not G.en_decadas(F(1) / F("2.1544347"), F(1), F(1, 3))
    assert G.en_decadas(F(10), F(1), F(1))
    assert not G.en_decadas(F(0), F(1), F(1, 3)) and not G.en_decadas(F(-1), F(1), F(1, 3))


def test_credito_por_elemento_y_recuentos():
    c = _asint(**BASE)
    p = _paso(c, "quiebros = 1k, 5M; pendientes = 0, -20, -40")
    assert p.estado == "parcial" and p.puntos == 12 * (F(1, 2) + F(1, 4))
    p = _paso(c, "quiebros = 1k; pendientes = 0, -20")           # faltan quiebro y tramo
    assert p.estado == "incorrecto" and p.puntos == 0
    p = _paso(c, "quiebros = 1k, 100k; pendientes = 0, -40, -20")
    assert p.puntos == 12 * (F(1, 2) + F(1, 2) * F(1, 3))
    p = _paso(c, "quiebros = 1k, 100k; pendientes = 0, -15, -40")
    assert any("múltiplos de 20" in n for n in p.notas)


@pytest.mark.parametrize("texto, motivo", [
    ("quiebros = 1k", "hacen falta"),
    ("pendientes = 0", "hacen falta"),
    ("1k, 2k", "empezar"),
    ("quiebros = 1k; quiebros = 2k; pendientes = 0", "dos veces"),
    ("quiebros = 1,5k, 2k; pendientes = 0", "coma"),
    ("quiebros = 1k,, 2k; pendientes = 0", "vacío"),
    ("quiebros = 1k rad/s, 100k; pendientes = 0, -20, -40", "no en rad/s"),
    ("quiebros = -1k; pendientes = 0, -20", "no positiva"),
    ("quiebros = 1k; pendientes = 0, -20.5", "pendiente ilegible"),
    ("quiebros = 1k V; pendientes = 0, -20", "unidad"),
])
def test_asintotica_ilegible(texto, motivo):
    p = _paso(_asint(**BASE), texto)
    assert p.estado == "ilegible" and p.puntos == 0 and motivo in " ".join(p.notas), p.notas


@pytest.mark.parametrize("o, motivo", [
    ({"quiebros": ["1k"], "pendientes": [0]}, "hacen falta 2"),
    ({"quiebros": ["2k", "1k"], "pendientes": [0, -20, -40]}, "crecientes"),
    ({"quiebros": ["1k"], "pendientes": [0, -30]}, "múltiplos"),
    ({"quiebros": ["1k"], "pendientes": [-20, -20]}, "misma pendiente"),
    ({"quiebros": ["1k"], "pendientes": [0, -20], "unidad": "Mach"}, "Hz o rad/s"),
    ({"quiebros": ["1k"], "pendientes": [0, -20], "tol": "0"}, "décadas"),
    ({"quiebros": ["1k"], "pendientes": [0, -20], "tol": "1/13"}, "décadas"),
    ({"quiebros": ["1k"], "pendientes": [0, -20], "tol": "x"}, "ilegible"),
    ({"quiebros": ["1k"] * 2, "pendientes": [0, -20, -40]}, "crecientes"),
    ({"quiebros": "1k", "pendientes": [0, -20]}, "listas"),
    ({"quiebros": ["1k"], "pendientes": [0, -20], "x": 1}, "desconocidos"),
])
def test_asintotica_invalida(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_asint(**o))


def test_asintotica_sin_quiebros_solo_pendiente():
    c = _asint(quiebros=[], pendientes=[0])
    assert _paso(c, "quiebros = ; pendientes = 0").estado == "correcto"


def test_tolerancia_en_decadas_configurable():
    c = _asint(quiebros=["1k"], pendientes=[0, -20], tol="1/10")
    assert _paso(c, "quiebros = 1.25k; pendientes = 0, -20").estado == "correcto"   # 0.0969 dec
    assert _paso(c, "quiebros = 1.26k; pendientes = 0, -20").estado == "parcial"    # 0.1004 dec


# ---------------------------------------------------------------------------
# grafica
# ---------------------------------------------------------------------------

def test_grafica_bode_zona_de_acierto():
    c = _ej(tipo="grafica", plano="bode", esperado={"x": "1k", "y": "-3"})
    assert _paso(c, "f = 1.05k; y = -3.5 dB").estado == "correcto"       # 5 % y 0,5 dB: bordes
    assert _paso(c, "f = 1.0501k; y = -3").estado == "incorrecto"
    assert _paso(c, "f = 1k; y = -3.5001").estado == "incorrecto"
    p = _paso(c, "f = 2k; y = -3")
    assert p.estado == "incorrecto" and any("frecuencia" in n for n in p.notas)
    p = _paso(c, "f = 1k; y = 0 dB")
    assert any("valor" in n for n in p.notas)
    assert _paso(c, "y = -3; f = 1 kHz").estado == "correcto"


def test_grafica_bode_fase_envuelve_en_grados():
    c = _ej(tipo="grafica", plano="bode", esperado={"x": "100", "y": "179°"}, unidad_y="°")
    assert _paso(c, "f = 100; y = -179°").estado == "correcto"           # 2° por el otro lado
    assert _paso(c, "f = 100; y = 176°").estado == "incorrecto"           # 3° (tol 2°)
    assert _paso(c, "f = 100; y = 3 dB").estado == "ilegible"


def test_grafica_smith_zona_circular_exacta():
    # Triángulo 3-4-5: z0 = 3+4j, radio = 20 % de escala 5 = 1 exacto.
    c = _ej(tipo="grafica", plano="complejo", esperado="3+4j", radio="20%", escala=5)
    assert _paso(c, "3+5j").estado == "correcto"
    assert _paso(c, "4+4j").estado == "correcto"
    assert _paso(c, "3+5.0001j").estado == "incorrecto"
    assert _paso(c, "3.6+4.8j").estado == "correcto"                      # |d| = 1
    assert _paso(c, "3.61+4.8j").estado == "incorrecto"
    assert _paso(c, "3-4j").estado == "incorrecto"


@pytest.mark.parametrize("o, motivo", [
    ({"plano": "polar", "esperado": "1"}, "plano"),
    ({"plano": "bode", "esperado": "1"}, "esperado"),
    ({"plano": "bode", "esperado": {"x": "1k", "y": "-3"}, "tol_x": "1 Hz"}, "relativa"),
    ({"plano": "bode", "esperado": {"x": "1k", "y": "-3"}, "unidad_y": "V"}, "unidad_y"),
    ({"plano": "bode", "esperado": {"x": "1k", "y": "-3"}, "radio": "5%"}, "complejo"),
    ({"plano": "bode", "esperado": {"x": "-1k", "y": "-3"}}, "no positiva"),
    ({"plano": "complejo", "esperado": "1±j"}, "único"),
    ({"plano": "complejo", "esperado": "1+j", "tol_x": "5%"}, "bode"),
    ({"plano": "complejo", "esperado": "1+j", "radio": "1 V"}, "relativo"),
    ({"plano": "complejo", "esperado": "1+j", "escala": 0}, "escala"),
])
def test_grafica_invalida(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_ej(tipo="grafica", **o))


# ---------------------------------------------------------------------------
# trazado
# ---------------------------------------------------------------------------

def _rc_step(V, tau, t):
    return V * (1 - math.exp(-t / tau))


def _trz(**o):
    base = dict(tipo="trazado", unidad_t="s", unidad_v="V",
                inicial={"t": "0", "v": "0", "tol": "50 mV"},
                final={"t": "5 ms", "v": "5 V"}, tol="3%")
    base.update(o)
    return _ej(**base)


def test_trazado_del_rc_contra_la_exponencial():
    V, tau = 5.0, 1e-3
    ctrl = [{"t": f"{t} s", "v": f"{_rc_step(V, tau, t):.6f} V"} for t in (1e-3, 2e-3, 3e-3)]
    crudo = _trz(puntos_control=ctrl, final={"t": "5 ms", "v": f"{_rc_step(V, tau, 5e-3):.6f} V"})
    denso = "; ".join(f"{t * 1e-4:.6f} s:{_rc_step(V, tau, t * 1e-4):.6f} V" for t in range(0, 51))
    p = _paso(crudo, denso)
    assert p.estado == "correcto", p.notas
    grueso = "0:0; 5ms:4.9663 V"                      # una recta: no sigue la curva
    p = _paso(crudo, grueso)
    assert p.estado == "parcial" and 0 < p.puntos < 12


def test_trazado_puntos_fuera_o_sin_cubrir():
    c = _trz(puntos_control=[{"t": "1 ms", "v": "3.16 V"}])
    p = _paso(c, "0:0; 1ms:3.16V; 4ms:5V")
    assert p.estado == "parcial" and any("no cubre" in n for n in p.notas)     # el final
    p = _paso(c, "1ms:3.16V; 5ms:5V")
    assert any("inicial: la curva no cubre" in n for n in p.notas)
    p = _paso(c, "0:0; 1ms:3.16V; 5ms:5V; 9ms:5V")                    # de más: no estorba
    assert p.estado == "correcto"


def test_trazado_borde_exacto_del_valor():
    c = _trz(puntos_control=[{"t": "1 ms", "v": "2 V", "tol": "0.1 V"}])
    ok = "0:0; 1ms:2.1V; 5ms:5V"
    assert _paso(c, ok).puntos == 12
    assert _paso(c, "0:0; 1ms:2.1001V; 5ms:5V").puntos < 12


def test_trazado_unidades_y_ceros():
    c = _trz(unidad_t="ms", unidad_v="mV", inicial={"t": "0", "v": "0", "tol": "5 mV"},
             final={"t": "5", "v": "5000"})
    assert _paso(c, "0:0; 5:5000").estado == "correcto"                  # sin unidad: las declaradas
    assert _paso(c, "0 s:0 V; 5 ms:5 V").estado == "correcto"
    assert _paso(c, "0:0; 5 A:5").estado == "ilegible"


@pytest.mark.parametrize("texto, motivo", [
    ("0:0", "al menos 2"),
    ("0:0; 0:1; 5ms:5", "crecientes"),
    ("5ms:5; 0:0", "crecientes"),
    ("0:0; 1ms 3V; 5ms:5V", "t:valor"),
    ("0:0:1; 5ms:5V", "t:valor"),
    ("1,000.5:0; 5ms:5V", "ambiguo"),
    ("0 V:0; 5ms:5V", "se espera"),
    (";".join(f"{i}:0" for i in range(300)), "200 puntos"),
])
def test_trazado_ilegible(texto, motivo):
    p = _paso(_trz(), texto)
    assert p.estado == "ilegible" and p.puntos == 0
    import re
    assert re.search(motivo, " ".join(p.notas)), p.notas


@pytest.mark.parametrize("o, motivo", [
    ({"unidad_t": "V"}, "tiempo"),
    ({"unidad_v": None}, "tiempo|unidad"),
    ({"inicial": {"t": "0"}}, "inicial"),
    ({"inicial": None}, "falta inicial"),
    ({"final": {"t": "0", "v": "5 V"}}, "mismo instante"),
    ({"final": {"t": "-1 ms", "v": "5 V"}}, "anterior"),
    ({"puntos_control": [{"t": "1 ms", "v": "0 V"}]}, "nulo"),
    ({"puntos_control": [{"t": "9 ms", "v": "1 V"}]}, "entre el inicial y el final"),
    ({"puntos_control": [{"t": "1 ms", "v": "1 V"}, {"t": "1 ms", "v": "2 V"}]}, "mismo instante"),
    ({"puntos_control": [{"t": "1 ms", "v": "1 V", "tol": "1 A"}]}, "dimensión"),
    ({"tol": "5 mA"}, "dimensión"),
    ({"puntos_control": "x"}, "lista"),
    ({"extra": 1}, "desconocidos"),
])
def test_trazado_invalido(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_trz(**o))


def test_interpola_contra_numpy_sin_numpy():
    # Oráculo: la fórmula de la recta con floats, en 500 puntos de una poligonal fija.
    poli = [(F(0), F(0)), (F(1), F(3)), (F(3), F(-1)), (F(4), F(-1))]
    for k in range(0, 401):
        t = F(k, 100)
        got = G.interpola(poli, t)
        for (t0, v0), (t1, v1) in zip(poli, poli[1:]):
            if t0 <= t <= t1:
                esp = float(v0) + (float(v1) - float(v0)) * (float(t) - float(t0)) / (float(t1) - float(t0))
                break
        assert float(got) == pytest.approx(esp, abs=1e-12)
    assert G.interpola(poli, F(-1, 100)) is None and G.interpola(poli, F(401, 100)) is None


# ---------------------------------------------------------------------------
# etiquetado-de-esquema
# ---------------------------------------------------------------------------

def test_etiquetado_uno():
    c = _ej(tipo="etiquetado-de-esquema", universo=["R1", "R2", "C1", "N1"],
            correctos=["R2", "C1"], modo="uno")
    assert _paso(c, "r2").estado == "correcto" and _paso(c, "C1").estado == "correcto"
    assert _paso(c, "R1").estado == "incorrecto"
    assert _paso(c, "R2, C1").estado == "ilegible"       # se pide uno
    assert _paso(c, "L9").estado == "ilegible"           # no está en el esquema


def test_etiquetado_todos_enumerando_los_16_subconjuntos():
    universo = ["R1", "R2", "C1", "N1"]
    correctos = {"R2", "C1"}
    c = _ej(tipo="etiquetado-de-esquema", universo=universo, correctos=sorted(correctos),
            modo="todos")
    n = 0
    for k in range(1, 5):                                 # las respuestas vacías son «sin respuesta»
        for sub in itertools.combinations(universo, k):
            hits = len(set(sub) & correctos)
            wrong = k - hits
            esp = max(0, (hits - wrong)) * 12 / 2
            p = _paso(c, ", ".join(sub))
            assert p.puntos == esp, (sub, p.puntos, esp)
            n += 1
    assert n == 15


@pytest.mark.parametrize("texto", ["R1 R1", "R!", "x" * 130, "a" * 17])
def test_etiquetado_ilegible(texto):
    c = _ej(tipo="etiquetado-de-esquema", universo=["R1", "R2"], correctos=["R2"], modo="todos")
    assert _paso(c, texto).estado == "ilegible"


@pytest.mark.parametrize("o, motivo", [
    ({"correctos": ["R9"], "universo": ["R1"]}, "universo"),
    ({"correctos": ["R1", "R2"], "universo": ["R1", "R2"]}, "nada que señalar"),
    ({"correctos": [], "universo": ["R1"]}, "lista de referencias"),
    ({"correctos": ["R1", "r1"]}, "repetidas"),
    ({"correctos": ["R 1"]}, "lista de referencias"),
    ({"correctos": ["R1"], "modo": "varios"}, "modo"),
    ({"correctos": ["R1"], "extra": 1}, "desconocidos"),
])
def test_etiquetado_invalido(o, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_ej(tipo="etiquetado-de-esquema", **o))


def test_etiquetado_sin_universo_no_comprueba_existencia():
    c = _ej(tipo="etiquetado-de-esquema", correctos=["R2"])
    assert _paso(c, "R7").estado == "incorrecto"


# ---------------------------------------------------------------------------
# numerico-multiple: vector de magnitudes = varios objetivos numéricos
# ---------------------------------------------------------------------------

def test_numerico_multiple_es_un_ejercicio_con_varios_objetivos_con_credito_parcial():
    crudo = {"format": "circuits-exercise/1", "id": "VEC", "datos": {"R1": "1 kohm", "R2": "1 kohm",
                                                                       "Vs": "10 V"},
             "objetivos": [
                 {"id": "v1", "magnitud": "V1", "unidad": "V", "puntos": 2, "formula": "V1 = Vs*R2/(R1+R2)"},
                 {"id": "i", "magnitud": "I", "unidad": "mA", "puntos": 2, "formula": "I = Vs/(R1+R2)"},
                 {"id": "p", "magnitud": "P", "unidad": "mW", "puntos": 2, "formula": "P = V1*I"}]}
    ej = carga(crudo)
    r = corrige(ej, {"v1": "5 V", "i": "5 mA", "p": "25 mW"})
    assert r.veredicto == "correcto" and r.puntos == 6
    r = corrige(ej, {"v1": "5 V", "i": "9 mA", "p": "45 mW"})     # arrastre no activado: parcial
    assert r.veredicto == "parcial" and r.puntos == 2


def test_tipos_registrados():
    assert {"grafica-asintotica", "grafica", "trazado", "etiquetado-de-esquema"} <= set(T.TIPOS)


def test_pendiente_de_signo_contrario_no_vale():
    c = _asint(**BASE)
    p = _paso(c, "quiebros = 1k, 100k; pendientes = 0, 20, -40")
    assert p.estado == "parcial" and float(p.puntos) == pytest.approx(12 * (0.5 + 0.5 * 2 / 3))


def test_trazado_con_valor_de_referencia_negativo_y_tolerancia_relativa():
    c = _trz(final={"t": "5 ms", "v": "-5 V"}, inicial={"t": "0", "v": "0", "tol": "50 mV"})
    assert _paso(c, "0:0; 5ms:-5V").estado == "correcto"
    assert _paso(c, "0:0; 5ms:-5.15V").estado == "correcto"      # 3 % de 5
    assert _paso(c, "0:0; 5ms:-5.16V").estado == "parcial"


# ---------------------------------------------------------------------------
# region-de-trabajo: consistencia de la clave con el motor de diodos
# ---------------------------------------------------------------------------

def _reg(est, v, clase="diodo", modelos=None, extra=""):
    net = f"t\nV1 IN 0 {v}\nR1 IN A 1k\nD1 A 0 DM\n.MODEL DM D\n{extra}"
    o = {"id": "r", "tipo": "region-de-trabajo", "puntos": 1, "circuito": net,
         "dispositivos": {"D1": {"clase": clase, "estado": est}}}
    if modelos:
        o["modelos"] = modelos
    return {"format": "circuits-exercise/1", "id": "REG", "datos": {}, "objetivos": [o]}


def test_clave_de_region_contra_la_regla_de_un_diodo_en_serie():
    # Oráculo a mano: diodo de Vγ = 0,7 V en serie con R conduce si V − 0,7 > 0.
    for v in (-50, -5, -0.5, 0.1, 0.69, 0.71, 1, 5, 50):
        bueno = "on" if v - 0.7 > 0 else "off"
        malo = "off" if bueno == "on" else "on"
        carga(_reg(bueno, v))
        with pytest.raises(EjercicioInvalido, match="el motor da"):
            carga(_reg(malo, v))


def test_clave_con_modelo_propio_y_zener():
    carga(_reg("off", 1, modelos={"D1": {"kind": "VGAMMA", "vgamma": "1.5"}}))
    with pytest.raises(EjercicioInvalido, match="el motor da"):
        carga(_reg("on", 1, modelos={"D1": {"kind": "VGAMMA", "vgamma": "1.5"}}))
    carga(_reg("ruptura", -10, clase="zener", modelos={"D1": {"kind": "ZENER", "vz": "5.1"}}))
    carga(_reg("off", -3, clase="zener", modelos={"D1": {"kind": "ZENER", "vz": "5.1"}}))
    with pytest.raises(EjercicioInvalido, match="el motor da"):
        carga(_reg("off", -10, clase="zener", modelos={"D1": {"kind": "ZENER", "vz": "5.1"}}))


@pytest.mark.parametrize("cambio, motivo", [
    ({"clase": "bjt"}, "solo existe para diodos"),
])
def test_region_con_motor_rehusa_lo_que_no_conoce(cambio, motivo):
    e = _reg("activa", 5)
    e["objetivos"][0]["dispositivos"]["D1"].update(cambio)
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(e)


def test_region_con_motor_otras_invalideces():
    e = _reg("on", 5)
    e["objetivos"][0]["modelos"] = {"D9": {}}
    with pytest.raises(EjercicioInvalido, match="modelos de dispositivos"):
        carga(e)
    e = _reg("on", 5)
    e["objetivos"][0]["circuito"] = ""
    with pytest.raises(EjercicioInvalido, match="red SPICE"):
        carga(e)
    e = _reg("on", 5)
    del e["objetivos"][0]["circuito"]
    e["objetivos"][0]["modelos"] = {}
    with pytest.raises(EjercicioInvalido, match="modelos sin circuito"):
        carga(e)
    e = _reg("on", 5)
    e["objetivos"][0]["modelos"] = {"D1": {"kind": "VGAMMA", "color": "x"}}
    with pytest.raises(EjercicioInvalido, match="campos desconocidos"):
        carga(e)
    e = _reg("on", 5)
    e["objetivos"][0]["dispositivos"] = {"D9": {"clase": "diodo", "estado": "on"}}
    with pytest.raises(EjercicioInvalido, match="no resuelve"):        # D9 no está en la red
        carga(e)


def test_region_con_estado_no_unico_se_rehusa():
    # D1 y D2 en cascada con la tensión justa: el motor ve más de un estado consistente.
    net = "t\nV1 IN 0 5\nR1 IN A 1k\nD1 A 0 DM\nD2 A B DM\nR2 B 0 1k\n.MODEL DM D\n"
    e = {"format": "circuits-exercise/1", "id": "R2", "datos": {}, "objetivos": [
        {"id": "r", "tipo": "region-de-trabajo", "puntos": 1, "circuito": net,
         "dispositivos": {"D1": {"clase": "diodo", "estado": "on"},
                          "D2": {"clase": "diodo", "estado": "off"}}}]}
    with pytest.raises(EjercicioInvalido, match="no es única"):
        carga(e)
