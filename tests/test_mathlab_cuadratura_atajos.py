"""Los atajos de la cuadratura anidada (niveles constantes, integrando fijo) no cambian el valor."""

import pytest

from academic_core.domain.circuits.mathlab import multiple_cuadratura, mvexpr_parser

P = mvexpr_parser.parse


def _integral(f, *limites):
    return multiple_cuadratura.numerica(P(f), [(v, P(a), P(b)) for v, a, b in limites])


@pytest.mark.parametrize("f, limites, exacto", [
    ("6*x", [("x", "0", "2"), ("y", "0", "2"), ("z", "0", "2")], 48.0),   # niveles interiores constantes
    ("y", [("x", "0", "1"), ("y", "0", "3")], 4.5),                       # no usa la variable interior
    ("x*y", [("x", "0", "y"), ("y", "0", "1")], 0.125),                   # el límite depende de la exterior
    ("x*z", [("x", "0", "1"), ("y", "0", "2"), ("z", "0", "3")], 4.5),    # depende de la más exterior
])
def test_valor_exacto(f, limites, exacto):
    assert _integral(f, *limites) == pytest.approx(exacto, rel=1e-12)


def test_un_error_de_dominio_en_el_nivel_interior_sigue_siendo_un_rechazo():
    with pytest.raises(Exception, match="no se puede evaluar"):
        _integral("ln(y)", ("x", "0", "1"), ("y", "-1", "0"))
