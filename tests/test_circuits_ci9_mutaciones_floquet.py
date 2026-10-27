# SPDX-License-Identifier: MIT
"""Mutaciones del promediado del balance y de Floquet (gate CI9-50).

Cada mutante es el código fuente de `osciladores_rf_real` con un cambio de
texto, cargado como otro módulo del mismo paquete; la prueba exige que una
comprobación concreta lo detecte (fila de verificación falsa o veredicto
`None`). Entre ellas, la de ∂lnK/∂I, que hasta el CI9-49 no se detectaba
(movía el umbral un 0,07 %): ahora la ve la comprobación de las piezas con
la continua fija (I·∂lnK/∂I es del −4 % en el Hartley y del −1,6 % en el
Pierce, y c_v y c_x cambian en esa proporción).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_cristal

_FUENTE = Path(R.__file__)
_N = 0


def _mutante(viejo: str, nuevo: str):
    global _N
    texto = _FUENTE.read_text(encoding="utf-8")
    assert texto.count(viejo) == 1, (texto.count(viejo), viejo)
    _N += 1
    nombre = f"academic_core.domain.engineering.circuits._mutante_ci9_50_{_N}"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "academic_core.domain.engineering.circuits"
    sys.modules[nombre] = mod
    try:
        exec(compile(texto.replace(viejo, nuevo), str(_FUENTE), "exec"), mod.__dict__)
    finally:
        sys.modules.pop(nombre, None)
    return mod


def _pierce(mod, ce, modelo):
    with con_precision():
        cristal = disena_cristal("25e-3", "1e-12", "5e-12", "160")
    return mod.estabilidad_amplitud(cristal, "2000", "4e-5", ce, beta="1e5", r_base="1e6",
                                    temperatura="300.15", modelo=modelo,
                                    cristal=("100e-12", "100e-12", "160"))


def _filas(e):
    return {t: ok for t, ok, _d in e.verificacion}


_PIEZAS = "balance: c_v, c_x y ∂G son los de la continua fija (otra formulación)"
_FASE = "Floquet: el modo de fase es raíz (det(diag(1/H) − T) ∝ λ cerca de 0)"


# Sin mutar, las filas pasan: test_circuits_ci9_floquet (Pierce a 1e-8 en
# balance y a 3,6e-8 en Floquet).


@pytest.mark.parametrize("viejo, nuevo", [
    # sin el término ∂lnK/∂I de la rectificación (pendiente del CI9-49)
    ("den = _UNO - ie * dlnk_di", "den = _UNO"),
    # sin ∂γ/∂I en ∂G/∂I
    ("a_c = gam * DC(_UNO / vt, _CERO) + dgam_di * DC(ie / vt, _CERO)",
     "a_c = gam * DC(_UNO / vt, _CERO)"),
    # ∂lnK/∂x con el signo cambiado
    ("dlnk_dx = (kxp.ln() - kxm.ln()) / (_DOS * hx)",
     "dlnk_dx = (kxm.ln() - kxp.ln()) / (_DOS * hx)"),
])
def test_piezas_del_promediado(viejo, nuevo):
    e = _pierce(_mutante(viejo, nuevo), "1e-8", "balance")
    assert not _filas(e)[_PIEZAS]
    assert e.estable is None


# Mutantes equivalentes (no se prueban; no hay comprobación que pueda verlos):
# conjugar los g_n o trasponer la Toeplitz cambia T por Tᵀ (g es real:
# conj(g_n) = g_{−n}), y det(I − D·Tᵀ) = det(I − T·D) = det(I − D·T)
# (Sylvester). Lo mismo con H(λ − jkω): es la permutación inversa de k.
@pytest.mark.parametrize("viejo, nuevo", [
    # g_n del fasor (2·c_n) en vez del coeficiente de Fourier
    ("self.g[n], self.g[-n] = DC(re_, im_), DC(re_, -im_)",
     "f2 = _DOS if n else _UNO\n"
     "            self.g[n], self.g[-n] = DC(f2 * re_, f2 * im_), DC(f2 * re_, -f2 * im_)"),
    # g = ic/VT sin normalizar la media de la exponencial
    ("gt = [ie * ek / (media * nb.vt) for ek in e]", "gt = [ie * ek / nb.vt for ek in e]"),
    # H(−Re λ + j(Im λ + kω)): exponentes reflejados
    ("return [self.nb.h(DC(lam.re, lam.im + Decimal(k) * self.w), self.w)",
     "return [self.nb.h(DC(-lam.re, lam.im + Decimal(k) * self.w), self.w)"),
])
def test_floquet_mutado(viejo, nuevo):
    e = _pierce(_mutante(viejo, nuevo), "1e-8", "floquet")
    filas = _filas(e)
    assert e.estable is None
    assert not all(filas.values()), filas
