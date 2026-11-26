# SPDX-License-Identifier: MIT
"""CI-16 E6 (§19.2): el tope de muestras del Monte Carlo del GUM (GUM-S1), 1 000 000.

Antes, `simular_gum` con muestreo independiente aceptaba **cualquier** número de muestras (la
memoria crecía sin límite, unos 0,9 KB por muestra) y la interfaz no dejaba pasar de 10 000. Ahora
el dominio rechaza más de `MAX_MUESTRAS_GUM` antes de muestrear, y la interfaz llega a ese tope.

Qué comprueba:
- 1 000 001 se rechaza (INVALID) **antes** de generar una sola muestra; 1 000 000 pasa la
  validación (el generador llega a usarse); 2 es el mínimo; booleanos y no enteros se rechazan;
- la casilla «Muestras» del diálogo llega a `MAX_MUESTRAS_GUM`;
- con el motor real y el tope pedido, el plazo de la operación corta la simulación y el diálogo
  lo dice (sin congelarse: corre en otro hilo).

Qué **no** demuestra: que 1 000 000 de muestras quepa en los 60 s del plazo: medido en este
contenedor, ~0,5 ms por muestra con dos entradas, así que el plazo corta hacia las 100 000.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.application import plazo as P
from academic_core.domain.circuits.metrology import o7_montecarlo as O7
from academic_core.domain.circuits.metrology.errors import (
    MetrologyError,
    MetrologyStatus,
)


class _Usado(Exception):
    """El generador se llegó a crear: la validación ya había pasado."""


@pytest.fixture()
def modelo(qtbot):
    from academic_core.ui.metrology import MetrologyDialog
    dlg = MetrologyDialog()
    qtbot.addWidget(dlg)
    dlg.edit_magnitud.setText("R")
    dlg.edit_ecuacion.setText("V/I")
    dlg.edit_unidad.setText("ohm")
    dlg.anadir_entrada("V", "10", "0.05", "B", "rectangular", "", "V")
    dlg.anadir_entrada("I", "0.020", "0.0002", "B", "rectangular", "", "A")
    dlg.calcular()
    assert dlg.ultimo_resultado is not None, dlg.estado
    entradas, unidades = dlg._entradas()
    return dlg, dlg._modelo(entradas, unidades), entradas


def _generador_que_avisa(monkeypatch):
    def avisa(_semilla):
        raise _Usado
    monkeypatch.setattr(O7, "Generador", avisa)


def test_el_tope_es_el_del_spec():
    assert O7.MAX_MUESTRAS_GUM == 1_000_000


def test_por_encima_del_tope_se_rechaza_antes_de_muestrear(modelo, monkeypatch):
    dlg, m, e = modelo
    _generador_que_avisa(monkeypatch)
    with pytest.raises(MetrologyError) as exc:          # antes: _Usado (se ponía a muestrear)
        O7.simular_gum(m, e, semilla=1, muestras=O7.MAX_MUESTRAS_GUM + 1,
                       resultado=dlg.ultimo_resultado)
    assert exc.value.status is MetrologyStatus.INVALID and "1000000" in str(exc.value)


@pytest.mark.parametrize("n", [2, O7.MAX_MUESTRAS_GUM])
def test_dentro_del_tope_pasa_la_validacion(modelo, monkeypatch, n):
    dlg, m, e = modelo
    _generador_que_avisa(monkeypatch)
    with pytest.raises(_Usado):
        O7.simular_gum(m, e, semilla=1, muestras=n, resultado=dlg.ultimo_resultado)


@pytest.mark.parametrize("n", [1, 0, -5, True, 10.0, "100"])
def test_lo_que_no_es_un_numero_de_muestras_valido(modelo, n):
    dlg, m, e = modelo
    with pytest.raises(MetrologyError) as exc:
        O7.simular_gum(m, e, semilla=1, muestras=n, resultado=dlg.ultimo_resultado)
    assert exc.value.status is MetrologyStatus.INVALID


def test_la_casilla_del_dialogo_llega_al_tope(modelo):
    dlg, _m, _e = modelo
    assert dlg.caja_muestras.maximum() == O7.MAX_MUESTRAS_GUM      # antes: 10 000
    assert dlg.caja_muestras.minimum() == 2


def test_el_plazo_corta_el_tope_y_lo_dice(modelo, monkeypatch):
    dlg, _m, _e = modelo
    monkeypatch.setattr(P, "MAX_OPERACION_S", 0.5)
    dlg.caja_muestras.setValue(O7.MAX_MUESTRAS_GUM)
    dlg.edit_semilla.setText("7")
    dlg.simular()                                   # motor real: 1 000 000 no cabe en 0,5 s
    assert dlg.ultimo_montecarlo is None
    assert "0.5" in dlg.estado, dlg.estado
