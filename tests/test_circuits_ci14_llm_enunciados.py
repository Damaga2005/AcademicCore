# SPDX-License-Identifier: MIT
"""CI-14 (2026-11-28, §16.5): formato de la respuesta del modelo y variantes de enunciado.

Hallazgo que motiva la primera parte: ``OllamaProvider`` le pide al modelo «a single JSON object
matching schema …», pero el tutor de Circuitos trataba la respuesta como texto plano, así que con
Ollama real el alumno habría visto el JSON (o un texto descartado). Ahora el tutor pide y lee
``{"texto": "…"}`` (y sigue admitiendo texto plano de otros proveedores).

**No** es una prueba con un modelo real: los proveedores son falsos. Ejecutar Ollama en este
entorno quedó bloqueado (ver el gate).
"""

from __future__ import annotations

import json

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.application.circuits_tutor import (
    ESQUEMA_TEXTO, CircuitTutorService, texto_del_modelo,
)
from academic_core.domain.circuits.tutor import enunciados as EN
from academic_core.errors import ValidationError
from academic_core.infrastructure.llm import LLMResponse, OllamaProvider, ProviderMetadata

NET = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n"
ENUNCIADO = ("Un divisor de tensión R1–R2 alimentado con Vs se carga con R_L en paralelo con R2. "
             "Calcula Vo sin carga, la resistencia paralelo, Vo con carga y el error relativo de carga.")
DATOS = {"Vs": "5 V", "R1": "100 ohm", "R2": "100 ohm", "RL": "470 ohm"}


class FakeLLM:
    def __init__(self, texto, disponible=True):
        self.texto, self.disponible, self.llamadas = texto, disponible, []

    def metadata(self):
        return ProviderMetadata("fake", "m", self.disponible)

    def generate(self, request):
        self.llamadas.append(request)
        t = self.texto(request) if callable(self.texto) else self.texto
        return LLMResponse(t, "fake", "m", 0, self.disponible, "" if self.disponible else "LLM_UNAVAILABLE")


@pytest.mark.parametrize("raw, esperado", [
    ('{"texto": "V(OUT) vale 6.667 V"}', "V(OUT) vale 6.667 V"),
    ("```json\n{\"texto\": \"hola\"}\n```", "hola"),
    ("texto plano", "texto plano"),
    ("12 V en la entrada", "12 V en la entrada"),
    ('{"answer": "x"}', None), ('{"texto": ""}', None), ('{"texto": 3}', None),
    ("[1, 2]", None), ('"solo una cadena"', None), ("{roto", None), ("", None), ("   ", None),
])
def test_texto_del_modelo(raw, esperado):
    assert texto_del_modelo(raw) == esperado


def test_el_tutor_lee_el_json_que_pide_ollama():
    svc = CircuitTutorService(proveedor=FakeLLM('{"texto": "La tensión de salida es V(OUT) = 6.667 V."}'))
    r = svc.pregunta(svc.resuelve_dc(NET), "¿qué significa todo esto?")
    assert r["origen"] == "llm" and r["texto"] == "La tensión de salida es V(OUT) = 6.667 V."
    req = svc.proveedor.llamadas[0]
    assert req.schema_version == ESQUEMA_TEXTO and '{"texto"' in req.system_policy


def test_json_sin_la_clave_se_descarta_y_no_se_muestra():
    svc = CircuitTutorService(proveedor=FakeLLM('{"respuesta": "V(OUT) = 6.667 V"}'))
    r = svc.pregunta(svc.resuelve_dc(NET), "¿qué significa todo esto?")
    assert r["origen"] == "llm-descartado" and "formato pedido" in r["texto"] and "6.667" not in r["texto"]


def test_json_con_una_cifra_inventada_sigue_descartado():
    svc = CircuitTutorService(proveedor=FakeLLM('{"texto": "V(OUT) = 7.5 V"}'))
    r = svc.pregunta(svc.resuelve_dc(NET), "¿qué significa todo esto?")
    assert r["origen"] == "llm-descartado" and "7.5" in r["texto"]


def test_el_proveedor_ollama_pide_json():
    """El prompt que de verdad envía ``OllamaProvider`` (sin red: se intercepta el backend)."""
    p = OllamaProvider(model="x")
    vistos = []

    def gen(context, prompt, timeout):
        vistos.append(prompt)
        return json.dumps({"texto": "V(OUT) = 6.667 V"})
    p._backend.generate = gen
    svc = CircuitTutorService(proveedor=p)
    r = svc.pregunta(svc.resuelve_dc(NET), "¿qué significa todo esto?")
    assert "single JSON object" in vistos[0] and ESQUEMA_TEXTO in vistos[0]
    assert r["origen"] == "llm" and r["texto"] == "V(OUT) = 6.667 V"


# -- variantes de enunciado -----------------------------------------------------------------

@pytest.mark.parametrize("texto, ok, motivo", [
    ("Se alimenta con Vs = 5 V un divisor de R1 = 100 Ω y R2 = 100 Ω; R2 se carga con RL = 470 Ω. "
     "Halla Vo con y sin carga.", True, ""),
    ("Con Vs = 5 V, R1 = R2 = 100 Ω y RL = 0,47 kΩ, halla Vo.", True, ""),          # otro prefijo
    ("Con Vs = 5 V, R1 = 100 Ω, R2 = 100 Ω y RL = 500 Ω, halla Vo.", False, "500"),  # redondeo
    ("Con Vs = 5 V, R1 = 100 Ω, R2 = 100 Ω y RL = 0,5 kΩ, halla Vo.", False, "0,5"),
    ("Con Vs = 5 V, R1 = R2 = 100 Ω y RL = 470 Ω; la solución es Vo = 2.5 V.", False, "2.5"),
    ("Con Vs = 5 V, R1 = R2 = 100 Ω y RL = 470 Ω, la respuesta es sencilla.", False, "resultados"),
    ("Con Vs = 5 V, R1 = R2 = R7 = 100 Ω y RL = 470 Ω.", False, "R7"),
    ("Con Vs = 5 V y R1 = 100 Ω, halla Vo.", False, "RL"),
    ("Con Vs = 5 V, R1 = R2 = 100 Ω y RL = 470 Ω, elige la carga óptima.", False, "óptimo"),
    ("", False, "vacío"),
])
def test_revisa_variante(texto, ok, motivo):
    r = EN.revisa(texto, ENUNCIADO, DATOS)
    assert r.ok is ok and motivo in r.motivo


def test_sin_modelo_se_usa_la_plantilla():
    r = CircuitTutorService().variante_enunciado(ENUNCIADO, DATOS)
    assert r["origen"] == "plantilla" and "sin modelo" in r["motivo"]
    assert r["texto"].endswith("Datos: Vs = 5 V; R1 = 100 ohm; R2 = 100 ohm; RL = 470 ohm.")


def test_variante_buena_y_variante_con_numero_nuevo():
    buena = "Un divisor R1–R2 de 100 Ω cada una, con Vs = 5 V, se carga con RL = 470 Ω en R2. Halla Vo."
    r = CircuitTutorService(proveedor=FakeLLM(json.dumps({"texto": buena}))).variante_enunciado(ENUNCIADO, DATOS)
    assert r == {"origen": "llm", "texto": buena, "motivo": ""}
    mala = buena.replace("470", "560")
    r = CircuitTutorService(proveedor=FakeLLM(json.dumps({"texto": mala}))).variante_enunciado(ENUNCIADO, DATOS)
    assert r["origen"] == "plantilla" and "560" in r["motivo"] and "560" not in r["texto"]


def test_modelo_caido_o_respuesta_mal_formada():
    r = CircuitTutorService(proveedor=FakeLLM("", disponible=False)).variante_enunciado(ENUNCIADO, DATOS)
    assert r["origen"] == "plantilla"
    r = CircuitTutorService(proveedor=FakeLLM('{"otra": 1}')).variante_enunciado(ENUNCIADO, DATOS)
    assert r["origen"] == "plantilla" and "formato" in r["motivo"]


def test_entradas_invalidas():
    svc = CircuitTutorService()
    for enu, dat in (("", DATOS), (ENUNCIADO, {}), (ENUNCIADO, {"R1": "cien"}), (ENUNCIADO, "R1=1k"),
                     ("x" * 5000, DATOS)):
        with pytest.raises(ValidationError):
            svc.variante_enunciado(enu, dat)


def test_el_contexto_del_modelo_no_lleva_la_solucion_del_generador():
    llm = FakeLLM(lambda req: json.dumps({"texto": "nada"}))
    gen = CircuitExercisesService().genera("divisor-cargado", 7)["ejercicio"]
    CircuitTutorService(proveedor=llm).variante_enunciado(gen["enunciado"], gen["datos"])
    ctx = json.loads(llm.llamadas[0].context)
    assert set(ctx) == {"enunciado", "datos"} and "formula" not in llm.llamadas[0].context


PLANTILLAS = [p["id"] for p in CircuitExercisesService().plantillas()]


@pytest.mark.parametrize("plantilla", PLANTILLAS)
def test_con_cada_plantilla_del_generador_un_eco_fiel_pasa_y_un_dato_cambiado_no(plantilla):
    """Barrido: las 16 plantillas × 5 semillas. Un «modelo» que devuelve los datos tal cual (eco)
    tiene que pasar (las cifras del enunciado del motor, «2.º orden», «t = 0», también son del motor);
    el mismo eco con un dato multiplicado por 1,1 tiene que fallar. «bode-sintesis» no tiene
    ``datos`` y la variante se rehúsa."""
    svc = CircuitExercisesService()
    pasan, sin_datos = 0, 0
    for semilla in range(5):
        g = svc.genera(plantilla, semilla)["ejercicio"]
        datos = g.get("datos") or {}
        if not datos:
            # «bode-sintesis» da sus datos dentro del enunciado y en los objetivos, no en
            # ``datos``: no hay datos que conservar y la variante se rehúsa (no se adivina)
            with pytest.raises(ValidationError):
                CircuitTutorService().variante_enunciado(g["enunciado"], datos)
            sin_datos += 1
            continue
        eco = "; ".join(f"{k} = {v}" for k, v in datos.items()) + ". " + g["enunciado"]
        r = EN.revisa(eco, g["enunciado"], datos)
        assert r.ok, (plantilla, semilla, r.motivo)
        pasan += 1
        k0, v0 = next(iter(datos.items()))
        base = EN.normaliza_datos({k0: v0})[k0]
        if base != 0:
            otro = dict(datos)
            otro[k0] = str(base * 11 / 10)
            mal = "; ".join(f"{k} = {v}" for k, v in otro.items()) + ". " + g["enunciado"]
            assert not EN.revisa(mal, g["enunciado"], datos).ok
    assert pasan + sin_datos == 5
    assert sin_datos in (0, 5) and (sin_datos == 5) == (plantilla == "bode-sintesis")
