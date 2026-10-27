# SPDX-License-Identifier: MIT
"""Cierre de CI-9: cascadas reales con función de red de grado > 32.

`control.tf` limita el grado a 32 (Durand-Kerner). La lectura real de la
cascada no busca raíces (derivada logarítmica y bisección), así que
`filtros_opamp._funcion_de_red` representa `N/D` sin ese tope cuando hace
falta. Lo que certifica la función sigue siendo el contraste con el MNA
directo (1e-25) y la guarda densa.

- unidad: el tope de `make_tf` se respeta hasta 32 y por encima se usa la
  representación propia, que evalúa igual que Horner en `mpmath`;
- **ngspice**: Chebyshev II de orden 7 con el macromodelo completo (la
  cascada tiene más de 32 reactivos): antes declaraba; ahora el pico real de
  cada etapa coincide con el de ngspice.
"""

from __future__ import annotations

import shutil
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import filtros_opamp as FO
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.control.tf import TransferFunctionTF
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex

mpmath = pytest.importorskip("mpmath")
_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")


def test_hasta_grado_32_sigue_siendo_make_tf():
    den = tuple(Decimal(1) for _ in range(33))
    assert isinstance(FO._funcion_de_red((Decimal(1),), den), TransferFunctionTF)


def test_por_encima_de_32_evalua_como_horner():
    den = tuple(Decimal(k + 1) / Decimal(7) ** k for k in range(41))
    num = tuple(Decimal(-1) ** k * Decimal(k + 2) for k in range(20))
    tf = FO._funcion_de_red(num, den)
    assert not isinstance(tf, TransferFunctionTF)
    mpmath.mp.dps = 60
    s = mpmath.mpc("0.3", "1.7")
    p = lambda c: mpmath.polyval([mpmath.mpf(str(x)) for x in c], s)  # noqa: E731
    with con_precision():
        h = tf.evaluate(DecimalComplex(Decimal("0.3"), Decimal("1.7")))
    ref = p(num) / p(den)
    assert abs(mpmath.mpc(str(h.re), str(h.im)) - ref) < mpmath.mpf("1e-40") * abs(ref)


def test_por_encima_de_32_rechaza_impropias_y_no_finitas():
    den = tuple(Decimal(1) for _ in range(34))
    with pytest.raises(EntradaInvalida):
        FO._funcion_de_red(den + (Decimal(1),), den)
    with pytest.raises(EntradaInvalida):
        FO._funcion_de_red((Decimal("NaN"),), den)
    with pytest.raises(EntradaInvalida):
        FO._funcion_de_red((Decimal(1),), (Decimal(0),) + den)


def test_mezcla_de_radios_por_coeficiente():
    from academic_core.domain.engineering.circuits.filtros import (
        circuito_cascada,
        disena_filtro,
    )
    from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
    from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal

    modelo = OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"), Decimal("5000"),
                       Decimal("300"))
    filtro = disena_filtro("chebyshev2", "1000", "1", "4000", "40", n=4)
    with con_precision():
        mna = MnaS(circuito_cascada(filtro.etapas, modelo, fuentes=False, registro={},
                                    bias=False))
        salidas = ("s1", "out")
        lo, hi = Decimal(2) * FO.decimal_pi() * 10, Decimal(2) * FO.decimal_pi() * 40960
        # Un solo radio en tupla es lo mismo que el escalar.
        assert mna.funciones_de_red(salidas, "V1", (hi,)) == mna.funciones_de_red(
            salidas, "V1", hi)

        def peor(crudas):
            e = Decimal(0)
            for f in (Decimal(10) * Decimal(2) ** k for k in range(13)):
                s = FO._jw(f)
                x = mna.resuelve(s, {"V1": Decimal(1)})
                for sal in salidas:
                    tf = FO._funcion_de_red(*crudas[sal])
                    e = max(e, (tf.evaluate(s) - x[sal]).modulus()
                            / max(x[sal].modulus(), Decimal(1)))
            return e
        solo_lo = peor(mna.funciones_de_red(salidas, "V1", lo))
        mezcla = peor(mna.funciones_de_red(salidas, "V1", (lo, hi)))
    # El radio pequeño fija mal los coeficientes altos; la mezcla toma esos
    # del radio grande y queda por debajo de los dos.
    assert mezcla < Decimal("1e-40") and mezcla < solo_lo


@pytest.mark.external
@pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")
@pytest.mark.parametrize("tipo, n", [("chebyshev2", 7), ("chebyshev2", 11),
                                     ("chebyshev2", 12), ("eliptico", 10)])
def test_cascada_de_grado_alto_completo_contra_ngspice(tipo, n):
    # n = 11, 12 y el elíptico de 10 declaraban: un solo radio de la DFT
    # dejaba la función de red a ~1e-24 del MNA (50 cifras fijas de
    # DecimalComplex); la mezcla de radios por coeficiente la deja a ~1e-43.
    sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_ci9_ola41_filtros_real import _REJILLA, _pico_ngspice, _spice

    from academic_core.domain.engineering.circuits.filtros import (
        circuito_cascada,
        circuito_etapa,
        disena_filtro,
    )
    from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
    from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal

    modelo = OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"), Decimal("5000"),
                       Decimal("300"))
    filtro = disena_filtro(tipo, "1000", "1", "4000", "40", n=n)
    assert len(filtro.etapas) == (n + 1) // 2
    with con_precision():
        r = FO.analiza_opamps(filtro.etapas, circuito_etapa, _REJILLA, ajuste=Decimal(1),
                              vin_pico=Decimal(1), vos=None, ib=None, en=None,
                              opamp=modelo, circuito_cascada=circuito_cascada)
        c = circuito_cascada(filtro.etapas, modelo, fuentes=False, registro={}, bias=False)
        assert MnaS(c).reactivos > 32
    assert r.real_motivo == "", r.real_motivo
    assert len(r.excursion_real) == len(filtro.etapas)
    net = _spice(c, set(), [])
    nudos = [f"s{i + 1}" for i in range(len(filtro.etapas) - 1)] + ["out"]
    for (etapa, amp, _f), nudo in zip(r.excursion_real, nudos):
        pico = _pico_ngspice(net, nudo)
        assert abs(float(amp) / pico - 1) < 1e-6, (etapa, amp, pico)
