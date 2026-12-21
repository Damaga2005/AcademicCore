# SPDX-License-Identifier: MIT
"""Regla 11: motores RF nuevos (``rf.attenuators`` y S generalizada) frente a problemas resueltos publicados.

El test solo transcribe el enunciado (atenuación en dB, impedancia del sistema, matriz S dada y referencias)
y la respuesta impresa; el motor resuelve por sus entradas públicas
(``circuits.rf.attenuators.resistive_pad``, ``signals.s_parameters.design_t_attenuator`` y
``SMatrix.renormalized``, que pasa por ``rf.sparams.s_generalized_to_abcd`` / ``abcd_to_s``).

Tolerancia: media unidad de la última cifra impresa (la fuente redondea; el motor es exacto en Decimal).

Fuentes (consultadas el 2026-12-20):

- **Steer**, *Fundamentals of Microwave and RF Design*, §9.4 «Terminations and Attenuators», Example 1
  «Pad Design»: «Design an unbalanced 20 dB pad in a 75 Ω system». Se elige el Tee. Impreso:
  R1 = R2 = 61.4 Ω (serie), R3 = 15.2 Ω (derivación).
  https://eng.libretexts.org/Bookshelves/Electrical_Engineering/Electronics/Fundamentals_of_Microwave_and_RF_Design_(Steer)/09%3A_Passive_Components/9.04%3A_Terminations_and_Attenuators
- **Lessons in Electric Circuits** (Design Science License), *Semiconductors*, cap. 1 «Attenuators»:
  T de 10 dB para fuente y carga de 50 Ω. Impreso en el texto: R1 = 25.97 (serie), R2 = 35.14 (derivación).
  https://www.allaboutcircuits.com/textbook/semiconductors/chpt-1/attenuators/
- **Steer**, *Microwave and RF Design III — Networks*, §2.4 «Generalized Scattering Parameters»,
  Example 2 «Change of Reference Impedance»: atenuador con S = [[0, 0.3162], [0.3162, 0]] en 50 Ω;
  se pide S en 75 Ω. Impreso (ec. 32): [[−0.18, 0.3036], [0.3036, −0.18]].
  https://eng.libretexts.org/Bookshelves/Electrical_Engineering/Electronics/Microwave_and_RF_Design_III_-_Networks_(Steer)/02%3A_Chapter_2/2.4%3A_Generalized_Scattering_Parameters

**Discrepancia (``xfail`` estricto):** S21 = 0.3036 de Steer §2.4 Ej. 2. La matriz intermedia impresa
[[1, 0.06324], [0.06324, 1]] es la adjunta de (U − Γ·S), no su inversa: falta el factor
1/det = 1/(1 − 0.2²·0.3162²) = 1.0040. Con él, 0.96·0.3162/0.996 = 0.30477, que es lo que da el motor;
S11 = −0.18 coincide con ambas (−0.1807 redondea a −0.18). Se registra como discrepancia de la fuente,
no se ajusta el motor.

**Excluidos (motivo):** Steer §2.4 Ej. 1 (pasante con Z01 ≠ Z02) solo tiene respuesta simbólica; poner números
sustituiría la respuesta simbólica (regla 11). El π de Lessons in Electric Circuits está solo en una imagen
sin valores en texto: sin respuesta transcribible. No hay caso oficial del atenuador en π: queda sin validar
por regla 11 (solo fórmula cerrada y análisis de circuito, tests/test_signals_lab_boundaries.py).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.rf.attenuators import resistive_pad
from academic_core.domain.signals.s_parameters import SMatrix, design_t_attenuator

#: caso → (fuente, respuesta oficial, respuesta del motor observada el 2026-12-20, estado)
CATALOGO = {
    "Steer F §9.4 Ej.1 T 20 dB 75 Ω": ("Steer, Fundamentals §9.4 Example 1", "R1 = R2 = 61.4 Ω, R3 = 15.2 Ω",
                                       "R1 = 61.364 Ω, R3 = 15.152 Ω", "coincide"),
    "LEC Semic. cap.1 T 10 dB 50 Ω": ("Lessons in Electric Circuits, Semiconductors ch.1", "R1 = 25.97, R2 = 35.14",
                                      "R1 = 25.9747, R2 = 35.1364", "coincide"),
    "Steer III §2.4 Ej.2 S11 en 75 Ω": ("Steer, Networks §2.4 Example 2", "S11 = S22 = −0.18",
                                        "S11 = S22 = −0.18073", "coincide"),
    "Steer III §2.4 Ej.2 S21 en 75 Ω": ("Steer, Networks §2.4 Example 2", "S21 = S12 = 0.3036",
                                        "S21 = S12 = 0.30477", "discrepa (errata: falta 1/det)"),
    "Steer III §2.4 Ej.1 pasante": ("Steer, Networks §2.4 Example 1", "simbólica", "—", "excluido: respuesta simbólica"),
    "LEC Semic. cap.1 π 10 dB 50 Ω": ("Lessons in Electric Circuits, Semiconductors ch.1", "solo en imagen", "—",
                                      "excluido: sin respuesta en texto"),
}


def _tol(printed: str) -> D:
    return D(5).scaleb(D(printed).as_tuple().exponent - 1)


def _close(value, printed: str) -> bool:
    return abs(D(value) - D(printed)) <= _tol(printed)


@pytest.mark.parametrize("which,printed", [("r1", "61.4"), ("r3", "15.2")])
def test_steer_pad_design_20db_75ohm_canonical(which, printed):
    pad = resistive_pad("T", D("20"), D("75"))
    assert _close(getattr(pad, which), printed)


@pytest.mark.parametrize("idx,printed", [(0, "61.4"), (1, "15.2")])
def test_steer_pad_design_20db_75ohm_signals_adapter(idx, printed):
    assert _close(repr(design_t_attenuator(20.0, 75.0)[idx]), printed)


@pytest.mark.parametrize("which,printed", [("r1", "25.97"), ("r3", "35.14")])
def test_lessons_in_electric_circuits_t_10db_50ohm(which, printed):
    pad = resistive_pad("T", D("10"), D("50"))
    assert _close(getattr(pad, which), printed)


def _steer_renormalized() -> SMatrix:
    given = SMatrix(s11=0j, s21=complex(0.3162), s12=complex(0.3162), s22=0j, z0=50.0)
    return given.renormalized(75.0)


@pytest.mark.parametrize("name", ["s11", "s22"])
def test_steer_change_of_reference_s11(name):
    v = getattr(_steer_renormalized(), name)
    assert abs(v.imag) == 0.0 and _close(repr(v.real), "-0.18")


ERRATA = pytest.mark.xfail(strict=True, reason="Steer §2.4 Ej.2 imprime la adjunta sin 1/det: 0.3036 por 0.3048")


@pytest.mark.parametrize("name", [pytest.param("s21", marks=ERRATA), pytest.param("s12", marks=ERRATA)])
def test_steer_change_of_reference_s21(name):
    v = getattr(_steer_renormalized(), name)
    assert abs(v.imag) == 0.0 and _close(repr(v.real), "0.3036")


def test_catalogue_counts():
    estados = [e for *_, e in CATALOGO.values()]
    assert len(CATALOGO) == 6
    assert sum(e == "coincide" for e in estados) == 3
    assert sum(e.startswith("discrepa") for e in estados) == 1
    assert sum(e.startswith("excluido") for e in estados) == 2
