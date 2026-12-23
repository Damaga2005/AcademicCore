# SPDX-License-Identifier: MIT
"""Verifier of the media profiles inventory (SIG-GAP-06, 2026-12-20).

It checks that every profile and every evidence dimension is classified, that each
public name of the media modules (found by AST) has existing tests, and that the
Wallace rule-11 cases computed by the engine match the official answers.  It also
checks that the generated document is up to date, and that the verifier is not
vacuous."""
import copy
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("signals_media_profiles", RAIZ / "tools" / "signals_media_profiles.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_inventory_has_no_problems():
    assert _mod().problemas() == []


def test_counts_are_not_trivial():
    m = _mod()
    assert len(m.PROFILES) == 6 and len(m.descubrir()) >= 33 and len(m.casos_wallace()) == 8
    assert all(c[5] for c in m.casos_wallace())


def test_document_is_up_to_date():
    m = _mod()
    assert m.DOC.read_text(encoding="utf-8") == m.informe(), "regenerar con tools/signals_media_profiles.py --write"


def test_verifier_is_not_vacuous(monkeypatch):
    m = _mod()
    mat = copy.deepcopy(m.MATRIZ)
    mat["speech.lpc"]["rechazos"] = ("✘", "falta")
    monkeypatch.setattr(m, "MATRIZ", mat)
    assert any("falta" in p for p in m.problemas())
    mat = copy.deepcopy(m.MATRIZ)
    mat["speech.lpc"]["rechazos"] = ("✔", ["test_signals_media_profiles.py::no_existe"])
    mat["speech.lpc"]["métricas objetivas"] = ("n/a", " ")
    del mat["audio.wav-pcm"]
    monkeypatch.setattr(m, "MATRIZ", mat)
    probs = m.problemas()
    assert any("no_existe" in p for p in probs) and any("sin motivo" in p for p in probs)
    assert any("sin clasificar: audio.wav-pcm" in p for p in probs)
    inv = dict(m.INVENTARIO)
    del inv["motion_compensation.compensate"]
    inv["jpeg_baseline.fantasma"] = ["x"]
    monkeypatch.setattr(m, "INVENTARIO", inv)
    probs = m.problemas()
    assert any("sin clasificar: motion_compensation.compensate" in p for p in probs)
    assert any("fantasma" in p for p in probs)


def test_a_wrong_engine_answer_fails_the_wallace_check(monkeypatch):
    m = _mod()
    real = m.jb.code_block

    def wrong(*a, **k):
        r = real(*a, **k)
        r.quantized[0][0] += 1
        return r

    monkeypatch.setattr(m.jb, "code_block", wrong)
    assert any("Wallace no coincide" in p for p in m.problemas())
