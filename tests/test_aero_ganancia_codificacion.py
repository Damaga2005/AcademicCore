"""AE-A06: ganancia de codificación (``synthesis.coding_gain_db``), regla 11 con un ejemplo publicado.

Fuente: Charan Langton, «Link Budgets», tutorial de complextoreal.com (© 1998 y 2002), apartado
«Coding gain», figura 10 y tabla que la sigue (pp. 20-21 del PDF `linkbud.pdf`). Es un tutorial
publicado con la respuesta en el texto, **no** un examen ni una norma.

Enunciado transcrito: BER deseada 1E-5, QPSK sin codificar; el código 1 necesita Eb/N0 = 4,4 dB y el
código 2 3,4 dB (leídos de las curvas del código: dato). Respuesta oficial: sin codificar 9,6 dB;
ganancias 5,2 dB y 6,2 dB. El motor calcula la Eb/N0 sin codificar (inversión de la BER exacta de QPSK)
y la resta; el test solo compara.

Tolerancia: 0,05 dB, la mitad de la última cifra publicada (el texto redondea a 0,1 dB).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from mpmath import erfc, erfinv, log10, mp, mpf, sqrt

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.synthesis import coding_gain_db

TOL_DB = D("0.05")

# (código, Eb/N0 codificado dB, Eb/N0 sin codificar oficial dB, ganancia oficial dB)
LANGTON = (
    ("Code 1", "4.4", "9.6", "5.2"),
    ("Code 2", "3.4", "9.6", "6.2"),
)


@pytest.mark.parametrize("case", LANGTON, ids=lambda c: c[0])
def test_langton_ganancia_de_codificacion(case):
    _, coded, uncoded, gain = case
    r = coding_gain_db(scheme="qpsk", target_ber=D("1E-5"), coded_ebno_db=D(coded))
    assert abs(r.uncoded_ebno_db - D(uncoded)) <= TOL_DB
    assert abs(r.coding_gain_db - D(gain)) <= TOL_DB


def test_oraculo_independiente_qpsk():
    """BER_QPSK = ½·erfc(√(Eb/N0)): se invierte en forma cerrada con erfinv de mpmath (otro método)."""
    mp.dps = 40
    for ber in ("1E-3", "1E-5", "1E-8", "1E-11"):
        x = erfinv(1 - 2 * mpf(ber)) ** 2                      # Eb/N0 = erfc⁻¹(2·BER)²
        assert abs(erfc(sqrt(x)) / 2 - mpf(ber)) < mpf(ber) * mpf("1E-30")
        ref = 10 * log10(x)
        r = coding_gain_db(scheme="qpsk", target_ber=D(ber), coded_ebno_db=D(0))
        assert abs(float(r.uncoded_ebno_db) - float(ref)) < 1e-9
        assert r.coding_gain_db == r.uncoded_ebno_db          # con 0 dB codificado, la ganancia es el total


def test_bpsk_igual_que_qpsk_por_bit_y_ganancia_negativa_no_se_oculta():
    a = coding_gain_db(scheme="bpsk", target_ber=D("1E-5"), coded_ebno_db=D("4.4"))
    b = coding_gain_db(scheme="qpsk", target_ber=D("1E-5"), coded_ebno_db=D("4.4"))
    assert abs(a.coding_gain_db - b.coding_gain_db) < D("1E-9")
    worse = coding_gain_db(scheme="qpsk", target_ber=D("1E-5"), coded_ebno_db=D(12))
    assert worse.coding_gain_db < 0
    # BER más exigente → más Eb/N0 sin codificar → más ganancia con el mismo código
    assert coding_gain_db(scheme="qpsk", target_ber=D("1E-6"), coded_ebno_db=D("4.4")).coding_gain_db > b.coding_gain_db


@pytest.mark.parametrize("kw,status", [
    (dict(scheme="qpsk", target_ber=D("1E-5"), coded_ebno_db=4.4), ControlStatus.INVALID),
    (dict(scheme="qpsk", target_ber=D("1E-5"), coded_ebno_db=D("NaN")), ControlStatus.INVALID),
    (dict(scheme="16qam", target_ber=D("1E-5"), coded_ebno_db=D(4)), ControlStatus.UNSUPPORTED),
    (dict(scheme="qpsk", target_ber=D("0.6"), coded_ebno_db=D(4)), ControlStatus.UNSUPPORTED),
    (dict(scheme="qpsk", target_ber=D(0), coded_ebno_db=D(4)), ControlStatus.INVALID),
])
def test_entradas(kw, status):
    with pytest.raises(ControlError) as exc:
        coding_gain_db(**kw)
    assert exc.value.status is status
