# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""§21.3 (b) RF — UCSB ECE145A/ECE218A Mid-Term 12-nov-2014 (soluciones del profesor).

Fuente oficial: https://web.ece.ucsb.edu/Faculty/rodwell/Classes/ECE218a/exam_solutions/2014_MT_solution.pdf
(Dominio oficial de UC Santa Barbara; PDF escaneado, leído página a página.)

Casos (el motor produce la respuesta; el test solo transcribe enunciado y clave oficial):
- P1 (circuitos b/c de las figuras): línea Z0, τ=250 ps, RL=150 Ω.
  Clave: (b) Z0=29 Ω → Γ(1 GHz)=−0.8; (c) Z0=50 Ω → Γ(1 GHz)=−0.5 (normalización 50 Ω).
- P3a/b/c: microstrip L=3 cm, W=5 mm, H=1 mm, εr=1.0 sin fringing.
  Clave 3a: Z0=75.4 Ω, τ=100 ps, C=1.333 pF, L=7.54 nH (totales oficiales, usados en 3b/c).
  Clave 3b: RL=1 Ω, Zin(100 MHz) ≈ 1+j4.74 Ω. Clave 3c: Zin(2.5 GHz) ≈ 5.74 kΩ (λ/4).
  El examen declara «5% accuracy is fine».
- P4: ZA normalizada ≈2+j2.3 (ZA=100+j115 Ω) a 1 GHz → adaptar a 50 Ω.
  Clave: soluciones con Cs=1.59 pF en serie (1ª) o Ls=15.9 nH en serie (2ª),
  leídas de la carta. El motor da los dos elementos serie a <5% (lectura de carta).
"""
import math
from decimal import Decimal as D

from academic_core.domain.circuits.rf.lines import (
    DecimalComplex,
    LineRLGC,
    LineZGamma,
    Load,
    PropagationConstant,
    input_impedance,
)
from academic_core.domain.circuits.rf.matching import lc_match


def _dc(re, im=0):
    return DecimalComplex(D(str(re)), D(str(im)))


def _gamma(zin, z0=50.0):
    z = complex(float(zin.re), float(zin.im))
    return (z - z0) / (z + z0)


def _zin_linea(z0v, tau_ps, rl, f):
    vp = 3e8
    length = vp * tau_ps * 1e-12
    beta = 2 * math.pi * f / vp
    line = LineZGamma(_dc(z0v), PropagationConstant(D("0"), D(str(beta))), D(str(length)))
    return input_impedance(line, Load("impedance", _dc(rl))).value


def test_ucsb2014_p1b_gamma_menos_0_8():
    assert abs(_gamma(_zin_linea(29, 250, 150, 0.0)) - 0.5) < 0.01
    assert abs(_gamma(_zin_linea(29, 250, 150, 1e9)) - (-0.8)) < 0.01


def test_ucsb2014_p1c_gamma_menos_0_5():
    assert abs(_gamma(_zin_linea(50, 250, 150, 0.0)) - 0.5) < 0.01
    assert abs(_gamma(_zin_linea(50, 250, 150, 1e9)) - (-0.5)) < 0.01


def _zin_microstrip(f):
    line = LineRLGC(D("0"), D("7.54e-9") / D("0.03"), D("0"),
                    D("1.333e-12") / D("0.03"), D("0.03"), D(str(f)))
    return input_impedance(line, Load("impedance", _dc(1))).value


def test_ucsb2014_p3b_zin_100mhz():
    zin = _zin_microstrip(100e6)
    assert abs(float(zin.re) - 1.0) < 0.05
    assert abs(float(zin.im) - 4.74) < 0.24  # 5% sobre la clave manuscrita


def test_ucsb2014_p3c_zin_2ghz5_lambda_cuarto():
    # Con vp=3e8 exacta la línea es λ/4 a 2.5 GHz: Zin=Z0²/RL con Z0=75.4 oficial.
    z0 = D("75.4"); vp = D("300000000")
    line = LineRLGC(D("0"), z0 / vp, D("0"), 1 / (z0 * vp), D("0.03"), D("2500000000"))
    zin = input_impedance(line, Load("impedance", _dc(1))).value
    assert abs(float(zin.re) - 5740.0) / 5740.0 < 0.02  # clave manuscrita 5.74 kΩ
    assert abs(float(zin.im)) < 1.0


def test_ucsb2014_p4_elementos_serie_de_adaptacion():
    w = 2 * math.pi * 1e9
    sols = lc_match(_dc(100, 115), D("50"))
    caps = [1 / (w * abs(float(s.series_reactance))) * 1e12
            for s in sols if float(s.series_reactance) < 0]
    ind = [float(s.series_reactance) / w * 1e9
           for s in sols if float(s.series_reactance) > 0]
    assert caps and abs(caps[0] - 1.59) / 1.59 < 0.05   # Cs oficial (lectura de carta)
    assert ind and abs(ind[0] - 15.9) / 15.9 < 0.05     # Ls oficial (lectura de carta)
