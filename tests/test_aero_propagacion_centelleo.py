"""AE-A03 centelleo: P.618-14 §2.4.1 contra los ejemplos de validación de la UIT.

Regla 11: se transcriben las columnas «Input values» de la hoja
«P.618-14 A_Scint» (f, θ, D, η, p, Nwet mediano de P.453) y la respuesta
oficial A(p); el motor hace los pasos 3-9. Nwet sale de un mapa de P.453
que el motor no implementa: es dato.

Fuente: «Validation examples for Study Group 3», v8.3.0 (2024-02-12)
(fila = número de fila de la hoja). Tolerancia 1E-12 relativo.

Nota de dominio: el texto pide 0,01 % < p, pero la hoja evalúa p = 0,01 %;
el motor admite ese borde (documentado en el módulo y en el catálogo).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.propagation import scintillation_fade_depth

REL_TOL = D("1E-12")

# (fila, f GHz, θ °, D m, η, p %, Nwet, A(p) oficial dB)
P618_A_SCINT = (
    (21, 14.25, 31.076991235657, 1, 0.65, 1, 50.3892622222222, 0.261931888971004),
    (22, 14.25, 40.2320359963616, 1, 0.65, 1, 61.2189004444445, 0.224052194804805),
    (23, 14.25, 46.3596926118634, 1, 0.65, 1, 80.1401596444444, 0.23279941972057),
    (24, 14.25, 31.076991235657, 1, 0.65, 0.1, 50.3892622222222, 0.422845379428857),
    (25, 14.25, 40.2320359963616, 1, 0.65, 0.1, 61.2189004444445, 0.36169492647989),
    (26, 14.25, 46.3596926118634, 1, 0.65, 0.1, 80.1401596444444, 0.375815863235573),
    (27, 14.25, 31.076991235657, 1, 0.65, 0.01, 50.3892622222222, 0.628287291011781),
    (28, 14.25, 40.2320359963616, 1, 0.65, 0.01, 61.2189004444445, 0.537426531271792),
    (29, 14.25, 46.3596926118634, 1, 0.65, 0.01, 80.1401596444444, 0.558408208103073),
    (30, 20, 31.076991235657, 1, 0.65, 1, 50.3892622222222, 0.316526337653611),
    (31, 20, 40.2320359963616, 1, 0.65, 1, 61.2189004444445, 0.270357535365229),
    (32, 20, 46.3596926118634, 1, 0.65, 1, 80.1401596444444, 0.280679921764322),
    (33, 20, 31.076991235657, 1, 0.65, 0.1, 50.3892622222222, 0.510979017752146),
    (34, 20, 40.2320359963616, 1, 0.65, 0.1, 61.2189004444445, 0.436447181257934),
    (35, 20, 46.3596926118634, 1, 0.65, 0.1, 80.1401596444444, 0.453110953701538),
    (36, 20, 31.076991235657, 1, 0.65, 0.01, 50.3892622222222, 0.759241175251794),
    (37, 20, 40.2320359963616, 1, 0.65, 0.01, 61.2189004444445, 0.648497608162728),
    (38, 20, 46.3596926118634, 1, 0.65, 0.01, 80.1401596444444, 0.673257572338688),
    (39, 14.25, 22.2783346840557, 1, 0.65, 1, 104.358474666667, 0.620097436074396),
    (40, 14.25, 52.6789848590306, 1, 0.65, 1, 113.2738672, 0.266474933645413),
    (41, 14.25, 22.2783346840557, 1, 0.65, 0.1, 104.358474666667, 1.00104396096943),
    (42, 14.25, 52.6789848590306, 1, 0.65, 0.1, 113.2738672, 0.430179367881579),
    (43, 14.25, 22.2783346840557, 1, 0.65, 0.01, 104.358474666667, 1.48740704999712),
    (44, 14.25, 52.6789848590306, 1, 0.65, 0.01, 113.2738672, 0.639184540837464),
    (45, 20, 22.2783346840557, 1, 0.65, 1, 104.358474666667, 0.750596809110413),
    (46, 20, 52.6789848590306, 1, 0.65, 1, 113.2738672, 0.321044785033016),
    (47, 20, 22.2783346840557, 1, 0.65, 0.1, 104.358474666667, 1.21171344884058),
    (48, 20, 52.6789848590306, 1, 0.65, 0.1, 113.2738672, 0.518273297971632),
    (49, 20, 22.2783346840557, 1, 0.65, 0.01, 104.358474666667, 1.80043154611951),
    (50, 20, 52.6789848590306, 1, 0.65, 0.01, 113.2738672, 0.770079424365861),
    (51, 14.25, 48.2411705405115, 1, 0.65, 1, 75.6601354666667, 0.215641260468414),
    (52, 14.25, 85.8045956575008, 1, 0.65, 1, 128.140800266667, 0.221671285226398),
    (53, 14.25, 20.1433580862612, 1, 0.65, 1, 61.7315733333333, 0.485339887394634),
    (54, 14.25, 48.2411705405115, 1, 0.65, 0.1, 75.6601354666667, 0.348116874816176),
    (55, 14.25, 85.8045956575008, 1, 0.65, 0.1, 128.140800266667, 0.357851344783815),
    (56, 14.25, 20.1433580862612, 1, 0.65, 0.1, 61.7315733333333, 0.783500358217404),
    (57, 14.25, 48.2411705405115, 1, 0.65, 0.01, 75.6601354666667, 0.517251503443568),
    (58, 14.25, 85.8045956575008, 1, 0.65, 0.01, 128.140800266667, 0.53171552282972),
    (59, 14.25, 20.1433580862612, 1, 0.65, 0.01, 61.7315733333333, 1.16416860989726),
    (60, 20, 48.2411705405115, 1, 0.65, 1, 75.6601354666667, 0.259932532395325),
    (61, 20, 85.8045956575008, 1, 0.65, 1, 128.140800266667, 0.26653911927021),
    (62, 20, 20.1433580862612, 1, 0.65, 1, 61.7315733333333, 0.587744646101907),
    (63, 20, 48.2411705405115, 1, 0.65, 0.1, 75.6601354666667, 0.419617751463519),
    (64, 20, 85.8045956575008, 1, 0.65, 0.1, 128.140800266667, 0.430282984875208),
    (65, 20, 20.1433580862612, 1, 0.65, 0.1, 61.7315733333333, 0.948815773690511),
    (66, 20, 48.2411705405115, 1, 0.65, 0.01, 75.6601354666667, 0.623491501038919),
    (67, 20, 85.8045956575008, 1, 0.65, 0.01, 128.140800266667, 0.639338500756143),
    (68, 20, 20.1433580862612, 1, 0.65, 0.01, 61.7315733333333, 1.40980349111644),
)


def _rel(a, b):
    return abs(a - b) / abs(b)


def _d(x):
    return x if isinstance(x, D) else D(repr(x))


def _run(f, th, d, eta, p, nw):
    return scintillation_fade_depth(frequency_ghz=_d(f), elevation_deg=_d(th),
                                    antenna_diameter_m=_d(d), antenna_efficiency=_d(eta),
                                    percentage=_d(p), n_wet=_d(nw))


def test_count():
    assert len(P618_A_SCINT) == 48


@pytest.mark.parametrize("row", P618_A_SCINT, ids=lambda r: f"fila{r[0]}")
def test_validation_examples(row):
    _, f, th, d, eta, p, nw, a = row
    assert _rel(_run(f, th, d, eta, p, nw).fade_depth_db, D(repr(a))) <= REL_TOL


def test_large_antenna_gives_zero():
    """x ≥ ~7: el argumento de la raíz es negativo y el centelleo es nulo."""
    r = _run(30, 10, 60, 1, 1, 50)
    assert r.fade_depth_db == 0 and r.x > 7 and "x" in r.zero_reason


def test_a_of_p_at_one_percent_is_three():
    """a(1 %) = 3,0 exactamente (log10 1 = 0 en la ec. 48)."""
    assert _run(12, 30, 1, D("0.5"), 1, 50).a_p == 3


def test_monotonic_in_p_and_frequency():
    ps = [D("0.01"), D("0.1"), D(1), D(10), D(50)]
    a = [_run(12, 30, 1, D("0.5"), p, 50).fade_depth_db for p in ps]
    assert all(x > y for x, y in zip(a, a[1:]))
    assert _run(20, 30, 1, D("0.5"), 1, 50).sigma_db > _run(12, 30, 1, D("0.5"), 1, 50).sigma_db


def test_sigma_scales_with_frequency_power():
    """Sin promediado (x → 0 apenas cambia g), σ ∝ f^(7/12)·g: se comprueba el cociente."""
    a = _run(10, 30, D("0.1"), 1, 1, 50)
    b = _run(40, 30, D("0.1"), 1, 1, 50)
    assert _rel(b.sigma_db / a.sigma_db, D(4) ** (D(7) / D(12)) * b.g / a.g) < D("1E-40")


@pytest.mark.parametrize("kw,status", [
    (dict(f=D("3.9")), ControlStatus.UNSUPPORTED),
    (dict(f=D(56)), ControlStatus.UNSUPPORTED),
    (dict(th=D("4.9")), ControlStatus.UNSUPPORTED),
    (dict(p=D("0.009")), ControlStatus.UNSUPPORTED),
    (dict(p=D(51)), ControlStatus.UNSUPPORTED),
    (dict(th=D(91)), ControlStatus.INVALID),
    (dict(d=D(0)), ControlStatus.INVALID),
    (dict(eta=D("1.1")), ControlStatus.INVALID),
    (dict(nw=D(-1)), ControlStatus.INVALID),
])
def test_rejections(kw, status):
    args = dict(f=D(12), th=D(30), d=D(1), eta=D("0.5"), p=D(1), nw=D(50))
    args.update(kw)
    with pytest.raises(ControlError) as e:
        scintillation_fade_depth(frequency_ghz=args["f"], elevation_deg=args["th"],
                                 antenna_diameter_m=args["d"], antenna_efficiency=args["eta"],
                                 percentage=args["p"], n_wet=args["nw"])
    assert e.value.status == status
