# SPDX-License-Identifier: MIT
"""Un dato imposible se rechaza antes de calcular; antes salía, por ejemplo, una varianza de −3 con el sello de verificado."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

import academic_core.resources
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import datos_posibles as DP
from academic_core.errors import AcademicCoreError

_EJEMPLOS = json.loads((Path(academic_core.resources.__file__).parent / "math_examples.json").read_text(encoding="utf-8"))


def _ejemplo(op, clave):
    return next(deepcopy(e) for _n, e in _EJEMPLOS[op] if isinstance(e, dict) and str(e.get("calculo") or e.get("tipo") or "") == clave)


_CASOS = [(op, clave, campo, menos) for tabla, menos in ((DP._MAYORES, 0), (DP._NO_MENORES, -1)) for (op, clave), campos in tabla.items() for campo in campos.split()]


@pytest.mark.parametrize("op, clave, campo, malo", _CASOS)
def test_cada_dato_de_la_tabla_existe_y_se_rechaza(op, clave, campo, malo):
    e = _ejemplo(op, clave)
    e[campo] = malo
    with pytest.raises(AcademicCoreError, match=campo):
        solve(op, e)


@pytest.mark.parametrize("op, clave", DP._COVARIANZAS)
def test_una_covarianza_tiene_que_serlo(op, clave):
    campo = DP._COVARIANZAS[op, clave]
    assert solve(op, _ejemplo(op, clave)).rows              # la del ejemplo vale
    for mala in ([[1, 2], [2, 1]], [[1, "1/2"], ["1/3", 1]], [[-1, 0], [0, 1]]):
        with pytest.raises(AcademicCoreError, match="covarianzas"):
            solve(op, _ejemplo(op, clave) | {campo: mala})


def test_los_bloques_se_miran_juntos():
    """Cada bloque vale por separado, pero entre los tres no: |cov(X, Y)|² no puede pasar de var X · var Y."""
    with pytest.raises(AcademicCoreError, match="covarianzas"):
        solve("deteccion", _ejemplo("deteccion", "gauss_conjunto") | {"K_tx": [[2, 0]]})
    with pytest.raises(AcademicCoreError, match="covarianzas"):
        solve("probabilidad", _ejemplo("probabilidad", "lmmse") | {"cov_xy": [3, 1]})


def test_autocorrelacion_tramos_y_masa():
    for op, e in (("deteccion", {"calculo": "psd", "r": [1, 3, "1/4"], "n": 128}), ("impuestos", {"base": 30000, "tramos": [[12450, 19], [None, -24]]}),
                  ("impuestos", {"base": 30000, "tramos": [[20200, 19], [12450, 24], [None, 30]]}),
                  ("fisica", {"calculo": "equilibrio", "potencial": {"tipo": "poli", "coef": [0, -3, 0, 1], "m": -1}, "x0": -10, "x1": 10})):
        with pytest.raises(AcademicCoreError):
            solve(op, e)


def test_lo_que_si_tiene_sentido_sigue_pasando():
    """Un interés negativo, una covarianza singular y un dato con letras no son errores."""
    assert solve("finanzas", _ejemplo("finanzas", "futuro") | {"r": "-0.01"}).rows
    DP.covarianza([[1, 1], [1, 1]], "cov")
    DP.covarianza([["s", 0], [0, "s"]], "cov")
    DP.revisa("contraste", {"tipo": "media", "s": "sigma"})


@pytest.mark.parametrize("densidad, desde, hasta", [("x+y", "0", "-1"), ("x-y", "0", "1"), ("2", "1", "y")])
def test_esperanza_condicional_con_una_densidad_que_no_lo_es(densidad, desde, hasta):
    """Con el intervalo del revés no se comprobaba nada y salía «E[X|Y=1/2] = -1/12/0» verificado."""
    with pytest.raises(AcademicCoreError, match="BAD_INPUT"):
        solve("probabilidad", {"calculo": "esperanza_condicional", "densidad": densidad, "desde": desde, "hasta": hasta, "y": "1/2"})
