# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""ME — presupuesto de incertidumbre de la Tabla 1 del ejemplo práctico de Sevilla.

Clase de evidencia (declarada, no es examen): artículo-ejemplo publicado en el repositorio
oficial de la Universidad de Sevilla (idUS):
https://idus.us.es/server/api/core/bitstreams/39a6c5dc-bd5f-4f74-9708-a02152e11740/content
(Díaz-Montaña et al., IJARCS 5(1), 2018: determinación espectrofotométrica de pKa).

Subcaso cerrado verificado (Tabla 1): preparación del patrón C = 1000·P·m/(M·V),
M=151.17 g/mol (sin incertidumbre), P=0.99 (u=5.77e-3), m=3.82e-2 g (u=5e-5),
V=100 mL (u combinada oficial 6.65e-2, de Vcal/Vtemp/Vrep).
Clave oficial: C=2.5e-3 M, u(C)=1.5e-5 M. El motor GUM da C=2.5017e-3, uc=1.5036e-5.
"""
from decimal import Decimal as D

from academic_core.domain.circuits.gum import InputQuantity
from academic_core.domain.circuits.metrology import build_model, evaluate_budget


def test_sevilla_tabla1_presupuesto_concentracion():
    inputs = {
        "P": InputQuantity("P", D("0.99"), standard_uncertainty=D("0.00577")),
        "m": InputQuantity("m", D("0.0382"), standard_uncertainty=D("0.00005")),
        "V": InputQuantity("V", D("100"), standard_uncertainty=D("0.0665")),
    }
    model = build_model("C", equation="1000*P*m/(151.17*V)", input_names=("P", "m", "V"))
    r = evaluate_budget(model, inputs)
    assert abs(float(r.measurand_value) - 2.5e-3) / 2.5e-3 < 0.01
    assert abs(float(r.combined_standard_uncertainty) - 1.5e-5) / 1.5e-5 < 0.01
