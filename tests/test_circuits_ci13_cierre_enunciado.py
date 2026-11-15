# SPDX-License-Identifier: MIT
"""CI-13 cierre: asistente de enunciado en texto (§15.7). Determinista; no inventa la solución."""

from __future__ import annotations

import random
import time

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import carga, corrige
from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.domain.circuits.units import parse_quantity
from academic_core.errors import ValidationError

TEXTO = ("En el circuito, una fuente de 10 V alimenta un divisor con R1 = 4,7 kΩ y R2 de 3,3 kΩ. "
         "La fuente es Vs = 12 V. Calcula V_o y la potencia disipada en R2. "
         "Halla también I1, I2 y la corriente por R1.")


def test_datos_y_peticiones_del_ejemplo():
    b = EN.analiza(TEXTO)
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kΩ", "R2": "3.3 kΩ", "Vs": "12 V"}
    assert [(p.magnitud, p.unidad, p.descriptiva) for p in b.pide] == [
        ("V_o", "V", False), ("P_R2", "W", True), ("I1", "A", False), ("I2", "A", False),
        ("I_R1", "A", True)]
    assert any("10 V" in a and "sin nombre" in a for a in b.avisos)     # la fuente sin nombre se avisa
    assert b.listo and not b.conflictos
    assert len(b.avisos) == 1            # lo reconocido con nombre no se vuelve a avisar como «sin nombre»


def test_simbolos_en_minusculas_conocidos_se_reconocen():
    b = EN.analiza("Con vcc = 5 V y tau = 2 ms, calcula I.")
    assert {d.nombre: d.texto for d in b.datos} == {"vcc": "5 V", "tau": "2 ms"}
    assert EN.analiza("La fuente de 5 V").datos == ()               # «fuente» es una palabra


def test_objetivo_que_no_es_objeto_se_rehusa_con_error_del_asistente():
    b = EN.analiza("Con Vs = 12 V y R1 = 1 kΩ, calcula I.")
    for malo in ([5], ["x"], [None], [[]]):
        with pytest.raises(EN.EnunciadoInvalido):
            EN.construye(b, "x", malo)


def test_una_palabra_no_es_un_dato_y_un_valor_no_leido_se_avisa():
    b = EN.analiza("La resistencia R1 = 3 foo y la fuente de 5 V. Calcula I.")
    assert b.datos == () and any("R1" in a for a in b.avisos)
    assert not b.listo


def test_conflicto_no_se_resuelve_solo():
    b = EN.analiza("Con Vs = 5 V: R1 = 1 kΩ en el apartado a y R1 = 2 kΩ en el b. Calcula I1.")
    assert b.conflictos == (("R1", ("1 kΩ", "2 kΩ")),) and [d.nombre for d in b.datos] == ["Vs"] and not b.listo
    obj = [{"id": "i", "magnitud": "I1", "unidad": "mA", "formula": "I1 = Vs/R1"}]
    with pytest.raises(EN.EnunciadoInvalido, match="dos valores distintos"):
        EN.construye(b, "x", obj)
    with pytest.raises(EN.EnunciadoInvalido, match="no está resuelto"):
        EN.construye(b, "x", obj, datos={"Vs": "5 V"})
    crudo = EN.construye(b, "x", [{"id": "i", "magnitud": "I1", "unidad": "mA",
                                   "formula": "I1 = Vs/R1"}], datos={"Vs": "5 V", "R1": "1 kohm"})
    assert corrige(carga(crudo), {"i": "5 mA"}).veredicto == "correcto"


def test_mismo_valor_repetido_no_es_conflicto():
    b = EN.analiza("R1 = 1 kΩ. Se sabe que R1 vale 1 kΩ. Calcula I.")
    assert [d.nombre for d in b.datos] == ["R1"] and not b.conflictos


def test_no_inventa_la_solucion():
    b = EN.analiza(TEXTO)
    with pytest.raises(EN.EnunciadoInvalido, match="no inventa la solución"):
        EN.construye(b, "x", [{"id": "vo", "magnitud": "Vo", "unidad": "V"}])
    with pytest.raises(EN.EnunciadoInvalido, match="hacen falta objetivos"):
        EN.construye(b, "x", [])


def test_construye_valida_con_carga_y_corrige_con_el_corrector_de_siempre():
    b = EN.analiza("Con Vs = 12 V, R1 = 4,7 kΩ y R2 = 3,3 kΩ, calcula V_o.")
    crudo = EN.construye(b, "asist/1", [{"id": "vo", "magnitud": "Vo", "unidad": "V",
                                         "formula": "Vo = Vs*R2/(R1+R2)", "esperado": "4.95 V"}],
                         bloque="CI-FE-DIV")
    ej = carga(crudo)
    assert corrige(ej, {"vo": "4.95 V"}).veredicto == "correcto"
    assert corrige(ej, {"vo": "7 V"}).veredicto == "incorrecto"
    assert crudo["enunciado"].startswith("Con Vs") and "asistente" in crudo["origen"]
    # una fórmula que no valida (símbolo sin dato) se rehúsa
    with pytest.raises(EN.EnunciadoInvalido, match="no valida"):
        EN.construye(b, "asist/2", [{"id": "vo", "magnitud": "Vo", "unidad": "V",
                                     "formula": "Vo = Vs*R9/(R1+R2)"}])


@pytest.mark.parametrize("texto", ["", "   ", None, 5])
def test_entradas_invalidas(texto):
    with pytest.raises(EN.EnunciadoInvalido):
        EN.analiza(texto)


def test_limites_y_tiempo_con_texto_hostil():
    with pytest.raises(EN.EnunciadoInvalido, match="pasa de"):
        EN.analiza("R1 = 1 k" * 5000)
    for hostil in ("1" * 15000, "R" * 15000, "R1 = " + "9" * 5000 + " V", "1,1," * 4000,
                   "(" * 10000, "Calcula " + "V_o, " * 3000):
        t0 = time.perf_counter()
        EN.analiza(hostil)
        assert time.perf_counter() - t0 < 5, hostil[:20]


def test_ida_y_vuelta_con_formatos_variados():
    """Datos conocidos escritos de muchas formas deben recuperarse con el mismo valor físico."""
    rng = random.Random(20261115)
    nombres = ["R1", "R2", "R_L", "Vs", "Vcc", "C1", "L", "fc", "Is"]
    unidades = {"R": ["Ω", "kΩ", "ohm", "kohm"], "V": ["V", "mV"], "C": ["nF", "uF", "µF", "pF"],
                "L": ["mH", "uH", "H"], "f": ["Hz", "kHz", "MHz"], "I": ["mA", "uA", "A"]}
    sep = [" = ", ": ", " vale ", " de ", " es de "]
    n = 0
    for _ in range(400):
        nom = rng.choice(nombres)
        u = rng.choice(unidades[nom[0]])
        mantisa = rng.choice(["4,7", "4.7", "100", "0,5", "22", "3.3"])
        s = rng.choice(sep)
        txt = f"Dato {nom}{s}{mantisa} {u}. Calcula X."
        b = EN.analiza(txt)
        got = {d.nombre: d.texto for d in b.datos}
        assert list(got) == [nom], (txt, got)
        esperado = parse_quantity(f"{mantisa.replace(',', '.')} {u}".replace("ohm", "ohm"))
        assert parse_quantity(got[nom]) == esperado, (txt, got)
        n += 1
    assert n == 400


def test_servicio_expone_el_asistente():
    svc = CircuitExercisesService()
    r = svc.analiza_enunciado(TEXTO)
    assert r["listo"] and {d["nombre"] for d in r["datos"]} == {"R1", "R2", "Vs"}
    assert r["pide"][0] == {"magnitud": "V_o", "unidad_sugerida": "V", "descriptiva": False,
                            "fragmento": "V_o"}
    crudo = svc.desde_enunciado("Con Vs = 12 V, R1 = 4,7 kΩ y R2 = 3,3 kΩ, calcula V_o.", "a/1",
                                [{"id": "vo", "magnitud": "Vo", "unidad": "V",
                                  "formula": "Vo = Vs*R2/(R1+R2)"}])
    assert svc.corrige(crudo, {"vo": "4.95 V"})["veredicto"] == "correcto"
    with pytest.raises(ValidationError):
        svc.analiza_enunciado("")
    with pytest.raises(ValidationError):
        svc.desde_enunciado(TEXTO, "a/2", [{"id": "x", "magnitud": "V", "unidad": "V"}])
