# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""§21.3 (b) CT — Portland State ECE317 Final Exam (Bode question), soluciones del profesor.

Fuente oficial: http://web.cecs.pdx.edu/~tymerski/ece317/ (ECE 317 FINAL EXAM_final_Bode_Q.pdf
y _soln.pdf, dominio oficial de Portland State University).

Enunciado (Q22–25): planta G(s)=G0/(1+s/(Qω0)+(s/ω0)^2), G0=50, Q=1.66, ω0=2π·1000 rad/s,
H(s)=1/2, Gc compensador proporcional. Claves manuscritas del profesor:
- Q22 fc sin compensar: 5 kHz (opción d), lectura asintótica de Bode.
- Q23 PM sin compensar: −180° en fc → PM=0° (opción d), asintótico.
- Q24 Kp para fc=1500 Hz: Kp=0.0619 (opción c), fórmula exacta en módulo.
- Q25 PM con ese Kp: fase(1500 Hz)=−144.1372° → PM=35.86° (opción a).
El motor da los valores exactos (no asintóticos): fc=5.08 kHz y PM=7.03° sin compensar
(misma opción múltiple); con Kp=0.0619, fc=1502 Hz y PM=35.78°.
"""
import math
from decimal import Decimal as D

from academic_core.domain.circuits.control import TransferFunctionTF
from academic_core.domain.circuits.control.margins import margins
from academic_core.domain.circuits.control.poly import Polynomial

_W0 = 2 * math.pi * 1000
_Q = 1.66
_DEN = Polynomial(coeffs=(D(str(1 / _W0**2)), D(str(1 / (_Q * _W0))), D("1")))


def _margenes(kp):
    loop = TransferFunctionTF(Polynomial(coeffs=(D(str(25 * kp)),)), _DEN)
    r = margins(loop)
    return float(r.omega_gc) / (2 * math.pi), float(r.phase_margin_deg)


def test_psu_ece317_q22_q23_sin_compensar():
    fc, pm = _margenes(1.0)
    assert 4500 < fc < 5500        # opción d (5 kHz asintótica; exacta 5080 Hz)
    assert abs(pm) < 10            # opción d (0° asintótico; exacta 7.03°)


def test_psu_ece317_q24_q25_kp_oficial():
    fc, pm = _margenes(0.0619)
    assert abs(fc - 1500) / 1500 < 0.02
    assert abs(pm - 35.86) < 1.0
