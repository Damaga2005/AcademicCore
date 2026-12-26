# SPDX-License-Identifier: MIT
"""La segunda lectura de un enunciado. El modelo es falso: aquí se prueba lo que la app hace con lo que elige, no si elige bien (eso, medido con modelos
reales, está en docs/ux/LECTURA_CON_IA.md). Los resultados esperados están hechos a mano."""

from __future__ import annotations

import json
import urllib.error

import pytest

from academic_core.application import physics_detect as D
from academic_core.application import statement_ai as A
from academic_core.infrastructure.llm import LocalReader

FALL = "Se me ha escurrido una maceta y se estampa 1,2 s después. ¿De qué altura venía?"


class Fake:
    """Contesta lo que se le diga y guarda lo que se le pregunta."""

    def __init__(self, *answers: dict):
        self.answers, self.asked = list(answers), []

    def __call__(self, system: str, message: str, schema: dict) -> dict:
        self.asked.append((message, schema))
        return self.answers.pop(0)


def _fall(**more) -> Fake:
    return Fake({"se_pregunta": "altura", "tema": "caida"}, {"dato_1": "Tiempo", "valen_cero": ["Velocidad inicial, hacia abajo"], "se_pide": "Altura que cae"} | more)


def test_the_engine_does_the_sum_with_the_amounts_of_the_statement():
    r = A.read(_fall(), FALL)
    assert r.case == "caida" and A.result(r)[0] == pytest.approx(9.8 * 1.2**2 / 2)
    assert {t.path: t.text for t in r.taken}["tiempo_s"] == "1,2 s" and r.entry["gravedad_m_s2"] == 9.8


def test_it_only_chooses_from_closed_lists_and_every_amount_fits():
    fake = _fall()
    A.read(fake, FALL)
    (_m, topics), (_m, places) = fake.asked
    names = topics["properties"]["tema"]["enum"]
    assert "caida" in names and names[-1] == "ninguno" and len(names) <= A.MENU + 1
    assert "Tiempo" in places["properties"]["dato_1"]["enum"] and "Altura que cae" not in places["properties"]["dato_1"]["enum"]


@pytest.mark.parametrize("bad", [
    {"dato_1": "no es de este tema"}, {"dato_1": "Altura que cae"}, {"dato_1": 7}, {"se_pide": "otra cosa"}, {"se_pide": "Tiempo"}, {"se_pide": None}])
def test_what_does_not_fit_is_not_an_answer(bad):
    """Un dato sin sitio, uno que no cabe por su unidad, preguntar por lo que ya se da: nada."""
    assert A.read(_fall(**bad), FALL) is None


@pytest.mark.parametrize("answer", [{}, {"tema": "ninguno"}, {"tema": "inventado"}, {"tema": ["caida"]}])
def test_a_topic_out_of_the_list_is_not_an_answer(answer):
    assert A.read(Fake(answer), FALL) is None


def test_two_zeros_that_contradict_the_data_are_tried_apart():
    """Un modelo real dijo que al caer son cero la velocidad de salida y la de llegada: el motor lo rechaza y se prueba cada una."""
    r = A.read(_fall(valen_cero=["Velocidad inicial, hacia abajo", "Velocidad final"]), FALL)
    assert A.result(r)[0] == pytest.approx(7.056)


def test_without_amounts_nobody_is_asked():
    assert A.read(Fake(), "¿Qué es la inercia?") is None


def test_the_second_reading_compares_results():
    text = "Un gato se cae de un balcón y llega a la acera 1,2 s después. ¿A qué altura estaba el balcón?"
    first = D.detect(text)[0]
    fake = _fall()
    same = A.second(fake, text, first)
    assert len(fake.asked) == 2                             # coincide a la primera: no hace falta que lea otra vez
    assert same.state == "same" and same.value == "7,056 m"
    # con velocidad inicial cero solo al final: sale lo mismo hacia arriba; con el tema de lanzarlo hacia arriba, otra cosa
    up = ({"tema": "subida"}, {"dato_1": "Tiempo en volver al punto de partida", "valen_cero": [], "se_pide": "Altura que sube"})
    other = A.second(Fake(*up, *up), text, first)
    assert other.state == "other" and A.result(other.reading)[0] == pytest.approx(9.8 * 0.6**2 / 2)
    assert A.second(Fake({}), text, first).state == "none"
    assert A.second(Fake(*up, {}), text, first).state == "none"                                # lo lee de dos maneras: no hay de qué avisar
    assert A.second(Fake(*up, *_fall().answers), text, first).state == "same"


def test_it_has_to_read_the_same_twice():
    fake = Fake(*_fall().answers, *_fall().answers)
    assert A.result(A.agreed(fake, FALL))[0] == pytest.approx(7.056)
    straight, back = (schema["properties"]["tema"]["enum"] for _m, schema in fake.asked[::2])
    assert back[:-1] == straight[-2::-1]                    # la segunda vez, con las listas al revés
    assert A.agreed(Fake(*_fall().answers, *_fall(se_pide="Velocidad final").answers), FALL) is None
    assert A.agreed(Fake(*_fall().answers, {}), FALL) is None


# -- Ollama, sin red ------------------------------------------------------------------------------------
class _Net:
    def __init__(self, monkeypatch, reply):
        self.calls = []

        def urlopen(req, timeout=0):
            url = req if isinstance(req, str) else req.full_url
            self.calls.append((url, None if isinstance(req, str) else json.loads(req.data)))
            out = reply(url)
            if isinstance(out, Exception):
                raise out
            return _Body(out)
        monkeypatch.setattr("urllib.request.urlopen", urlopen)


class _Body:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_without_ollama_there_is_no_reader(monkeypatch):
    _Net(monkeypatch, lambda url: urllib.error.URLError("no hay nadie"))
    r = LocalReader()
    assert r.ready() == ""
    with pytest.raises(OSError):                            # no contesta: no es lo mismo que no entenderlo
        r.choose("", "", {})


@pytest.mark.parametrize("names, wanted, got", [(["llava:7b", "qwen3:4b"], "", "qwen3:4b"), (["llava:7b"], "", ""), (["mio:latest"], "mio", "mio"), (["qwen3:4b"], "otro", "")])
def test_which_model(monkeypatch, names, wanted, got):
    _Net(monkeypatch, lambda url: json.dumps({"models": [{"name": n} for n in names]}).encode())
    assert LocalReader(model=wanted).ready() == got


@pytest.mark.parametrize("host, url", [("127.0.0.1:11434", "http://127.0.0.1:11434"), ("0.0.0.0:9", "http://127.0.0.1:9"), ("http://localhost:11434/", "http://localhost:11434")])
def test_the_host_as_ollama_writes_it(monkeypatch, host, url):
    net = _Net(monkeypatch, lambda url: json.dumps({"models": [{"name": "qwen3:4b"}]}).encode())
    assert LocalReader(host).ready() and net.calls[0][0] == url + "/api/tags"


def test_another_computer_is_never_asked(monkeypatch):
    """Ajustes dice que el enunciado no sale del equipo."""
    net = _Net(monkeypatch, lambda url: b"{}")
    assert LocalReader("http://192.168.1.20:11434").ready() == "" and net.calls == []


def test_a_choice_is_asked_with_its_schema_and_broken_answers_are_nothing(monkeypatch):
    said = ['{"tema": "caida"}']
    net = _Net(monkeypatch, lambda url: json.dumps({"message": {"content": said[0]}}).encode())
    r = LocalReader()
    assert r.choose("s", "m", {"type": "object"}) == {"tema": "caida"}
    body = net.calls[0][1]
    assert body["format"] == {"type": "object"} and body["think"] is False and body["options"]["temperature"] == 0
    for said[0] in ("no es json", "[1]", ""):
        assert r.choose("s", "m", {}) == {}
