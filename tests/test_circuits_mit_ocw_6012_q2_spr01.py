# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005 en OCW): Quiz 2 de primavera 2001 (del Alamo), solucion manuscrita ``q2_spr01_soln.pdf``.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (solucion ``..._q2_spr01_soln.pdf``, enunciado ``..._q2_spr01.pdf``).
Solucion escaneada sin texto: leida como imagen a 75 dpi.

Alcance y limites (AGENTS.md):
- Probado: P1 (inversor CMOS: Wp/Wn, anchos para tp = 1 ns, ganancia en VM y margenes de ruido), P4 (NMOS con carga resistiva mal
  conectado), P5 (diodo pn de base corta). Oraculo propio: modelo cuadratico con lambda resuelto numericamente (la ganancia se
  obtiene por derivacion implicita de la curva de transferencia, NO con la formula impresa gm/go).
- NO probado: P2 (leer I-V de dos graficas), P3 (dispositivo de dos terminales: modelo de pequena senal, es un dibujo), P1(d) (croquis).
- Nota de definicion: NML y NMH impresos usan NML = VM - (VDD - VM)/|Av| y NMH = VDD - VM (1 + 1/|Av|) (formulas del curso);
  se prueba la aritmetica de ESAS definiciones, no la definicion estandar por puntos de ganancia unidad.
"""

from __future__ import annotations

import math

import pytest

INVENTARIO = {
    "P1(a)(b)(c)": "probado", "P1(d)": "no probado: croquis", "P2": "no probado: graficas", "P3": "no probado: modelo dibujado",
    "P4(a)(b)": "probado", "P5(a)-(d)": "probado",
}
EOX, TOX, VDD, VTN, VTP, LAM = 3.45e-13, 10e-7, 5.0, 0.5, -1.0, 0.1
MUN, MUP = 400.0, 200.0
COX = EOX / TOX
Q, VT = 1.6e-19, 0.025


def _vout(vin, wp_wn, wn=1e-4):
    """Resuelve Idn = Idp (ambos saturados, con lambda) por biseccion. Ln = Lp = 1 um."""
    kn = MUN * COX * wn / 1e-4
    kp = MUP * COX * wp_wn * wn / 1e-4
    f = lambda vo: 0.5 * kn * (vin - VTN) ** 2 * (1 + LAM * vo) - 0.5 * kp * (VDD - vin + VTP) ** 2 * (1 + LAM * (VDD - vo))
    lo, hi = 0.0, VDD
    return 0.5 * (lo + hi) if f(lo) * f(hi) > 0 else _biseccion(f, lo, hi)


def _vm(wp_wn):
    """VM: Idn = Idp con vout = vin = VM."""
    kn, kp = MUN * COX, MUP * COX * wp_wn
    g = lambda v: 0.5 * kn * (v - VTN) ** 2 * (1 + LAM * v) - 0.5 * kp * (VDD - v + VTP) ** 2 * (1 + LAM * (VDD - v))
    return _biseccion(g, VTN + 1e-9, VDD + VTP - 1e-9)


def _biseccion(f, lo, hi):
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def test_p1a_relacion_de_anchos_para_vm_2_5_v():
    """kp/kn = ((VM - VTn)/(VDD - VM + VTp))^2 = (2/1,5)^2 = 1,78 ≈ 1,8; Wp/Wn = (kp/kn)(mu_n/mu_p) = 3,6 (impreso)."""
    kr = ((2.5 - VTN) / (VDD - 2.5 + VTP)) ** 2
    assert kr == pytest.approx(16 / 9) and abs(kr - 1.8) < 0.03
    wr = kr * MUN / MUP
    assert wr == pytest.approx(3.556, abs=1e-3) and abs(wr - 3.6) < 0.06
    # oraculo independiente: VM es la entrada en que Idn = Idp con vout = vin (ambos saturados)
    assert _vm(wr) == pytest.approx(2.5, abs=1e-6)
    assert abs(_vm(3.6) - 2.5) < 0.01                                          # con el 3,6 impreso VM sigue en 2,5 V (±10 mV)
    # contraejemplo: con Wp = Wn el punto de conmutacion se desplaza por debajo de 2,5 V
    assert _vm(1.0) < 2.2


def test_p1b_anchos_para_retardo_medio_de_1_ns():
    """tp = (CL VDD Ln/(2 Cox Wp)) [ (Wp/Wn)/(mu_n (VDD-VTn)^2) + 1/(mu_p (VDD+VTp)^2) ] = 1 ns, CL = 1 pF -> Wp = 5,4 um, Wn = 1,5 um (impreso)."""
    cl, tp, ln = 1e-12, 1e-9, 1e-4
    wr = 3.6                                                                   # el impreso usa 3,6
    corchete = wr / (MUN * (VDD - VTN) ** 2) + 1 / (MUP * (VDD + VTP) ** 2)
    wp = cl * VDD * ln / (2 * COX * tp) * corchete
    assert wp * 1e4 == pytest.approx(5.4, abs=0.15)
    assert wp / wr * 1e4 == pytest.approx(1.5, abs=0.05)
    # comprobacion inversa: con esos anchos se recupera tp = (tpHL + tpLH)/2 = 1 ns
    wn = wp / wr
    tphl = cl * VDD / ((MUN * COX * wn / ln) * (VDD - VTN) ** 2)                # CL (VDD/2) / [ (k/2)(VDD-VT)^2 ]
    tplh = cl * VDD / ((MUP * COX * wp / ln) * (VDD + VTP) ** 2)
    assert (tphl + tplh) / 2 == pytest.approx(1e-9, rel=1e-6)


def test_p1c_ganancia_en_vm_y_margenes_de_ruido():
    """|Av(VM)| = (2/lambda)[(VM-VTn) + 1,8 (VM+VTp)]/[(VM-VTn)^2 + 1,8 (VM+VTp)^2] = 11,7; NML = VM - (VDD-VM)/|Av| = 2,3 V; NMH = VDD - VM (1 + 1/|Av|) = 2,3 V (impresos)."""
    kr = 1.8
    av_formula = 2 / LAM * ((2.5 - VTN) + kr * (2.5 + VTP)) / ((2.5 - VTN) ** 2 + kr * (2.5 + VTP) ** 2)
    assert av_formula == pytest.approx(11.7, abs=0.05)
    # oraculo independiente: pendiente de la curva de transferencia por derivacion numerica (kp/kn exacto para VM = 2,5 V)
    wr = 16 / 9 * MUN / MUP
    h = 1e-4
    vm = _vm(wr)
    av_num = (_vout(vm + h, wr) - _vout(vm - h, wr)) / (2 * h)
    assert av_num < 0                                                           # inversor
    # HALLAZGO: la formula impresa toma go = lambda Id y omite el factor (1 + lambda Vds) de la corriente; con el modelo completo
    # |Av| = 14,6, es decir 1/(1 + lambda Vds) = 0,8 veces el impreso. Se documenta, no se corrige el PDF.
    assert abs(av_num) == pytest.approx(11.7 * (1 + LAM * 2.5), rel=0.01)
    assert abs(av_num) == pytest.approx(14.6, abs=0.1) and abs(abs(av_num) - 11.7) / 11.7 > 0.2
    nml = 2.5 - (VDD - 2.5) / 11.7
    nmh = VDD - 2.5 * (1 + 1 / 11.7)
    assert nml == pytest.approx(2.29, abs=0.01) and nmh == pytest.approx(2.29, abs=0.01) and abs(nml - 2.3) < 0.02
    # con la ganancia del modelo completo los margenes cambian poco (2,33 V): el impreso es una buena aproximacion de los margenes
    assert abs((2.5 - 2.5 / abs(av_num)) - nml) < 0.05


def test_p4_nmos_con_carga_resistiva_mal_conectado():
    """VIN = 0: corte, VOUT = 0. VIN = 5 V: Id = (K/2)(VIN - VOUT - VT)^2 con K = 250 uA/V^2 = (VOUT/R): VOUT^2 - 16 VOUT + 16 = 0 -> VOUT = 1,07 V (impreso 1,1 V), saturado."""
    k, vt, vin, r = 50e-6 * 5, 1.0, 5.0, 1e3
    assert not (0 - 0 > vt)                                                     # VGS = 0 < VT: corte
    # raiz fisica: la que cumple VGS = vin - vout > VT
    vout = 8 - math.sqrt(48)
    assert vout == pytest.approx(1.07, abs=0.005) and abs(vout - 1.1) < 0.05
    ids = k / 2 * (vin - vout - vt) ** 2
    assert ids == pytest.approx(vout / r, rel=1e-12)
    assert (vin - vout) > (vin - vout - vt)                                      # VDS > VGS - VT: saturacion
    # la otra raiz (14,9 V) viola VOUT < VDD: se descarta
    assert 8 + math.sqrt(48) > vin


def test_p5_diodo_de_base_corta_a_100_ua():
    """Ip = q A Dp p(xn)/(wn-xn): p(xn) = 6,3e16 cm^-3; v = Ip/(q A p) = 1e5 cm/s (= Dp/(wn-xn)); flujo en la superficie = Ip/(q A) = 6,3e21 cm^-2 s^-1;
    tau = (wn-xn)^2/(2 Dp) = 5e-10 s, Qp = tau Ip = 5e-14 C, Cdif = Qp/(kT/q) = 2e-12 F (impresos)."""
    ip, a, dp, w = 100e-6, 10e-8, 10.0, 1e-4
    p = ip * w / (Q * a * dp)
    assert p == pytest.approx(6.25e16, rel=1e-9) and abs(p - 6.3e16) / 6.3e16 < 0.01
    v = ip / (Q * a * p)
    assert v == pytest.approx(dp / w, rel=1e-12) == pytest.approx(1e5, rel=1e-12)          # identidad independiente: v = Dp/w
    flujo = ip / (Q * a)
    assert flujo == pytest.approx(6.25e21, rel=1e-9) and abs(flujo - 6.3e21) / 6.3e21 < 0.01
    tau = w ** 2 / (2 * dp)
    qp = tau * ip
    assert tau == pytest.approx(5e-10) and qp == pytest.approx(5e-14)
    assert qp / VT == pytest.approx(2e-12, rel=1e-9)
