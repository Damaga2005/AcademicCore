# SPDX-License-Identifier: MIT
"""Startup timing instrumentation: opt-in, side-effect-free when disabled."""

from __future__ import annotations

import io

import pytest

from academic_core import startup_profile as sp


@pytest.fixture(autouse=True)
def _restore_profile():
    yield
    sp.reset(False)


def test_desactivado_no_registra_ni_imprime():
    sp.reset(False)
    assert sp.enabled() is False
    sp.mark("inicio")
    sp.mark("fin")
    assert sp.lines() == []
    out = io.StringIO()
    sp.report(out)
    assert out.getvalue() == ""


def test_activado_registra_linea_de_tiempo():
    sp.reset(True)
    assert sp.enabled() is True
    sp.mark("inicio")
    sp.mark("fin")
    lineas = sp.lines()
    assert len(lineas) == 2
    assert "inicio" in lineas[0]
    assert "fin" in lineas[1]
    assert "ms" in lineas[0]
    out = io.StringIO()
    sp.report(out)
    texto = out.getvalue()
    assert "ACORE_STARTUP_PROFILE" in texto
    assert "inicio" in texto and "fin" in texto


def test_flag_de_entorno_activa_la_instrumentacion(monkeypatch):
    monkeypatch.setenv(sp.FLAG, "1")
    sp.reset()
    assert sp.enabled() is True
    monkeypatch.delenv(sp.FLAG)
    sp.reset()
    assert sp.enabled() is False
