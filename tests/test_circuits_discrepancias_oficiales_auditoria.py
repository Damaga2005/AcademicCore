# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Auditoría de los ejercicios oficiales en los que el motor discrepa de la cifra impresa (2026-12-11).

Las discrepancias siguen siendo `xfail` estrictos en sus ficheros de regla 11. No se ajusta
nada para que coincidan, y esta auditoría **no** las cuenta como resueltas.

Lo que hace es dar evidencia independiente, en aritmética exacta (`Fraction`) o en `mpmath`,
y sin usar el motor como oráculo, de dos cosas:

1. el valor del motor es la cuenta correcta con los datos del enunciado;
2. la cifra oficial sale de un desliz concreto (redondeo intermedio, fila copiada, resta o
   producto mal hechos), **cuando lo hay**. Reproducir la cifra con un desliz es una
   hipótesis apoyada por los números, no una prueba de lo que hizo el autor.

| Caso | Motor | Oficial | Explicación de la cifra oficial |
|---|---|---|---|
| EHU-DIO-13 I0 | 142,2 pA | 100 pA | **ninguna encontrada**: con m exacta I0 no depende de VT; con m redondeada a 1,67 haría falta VT = 24,39 mV |
| EHU-FET-01 RS | 312,4 Ω | 320 Ω | √½ ≈ 0,7: 8·0,3/7,5 mA = 320 Ω exactos (antes se suponía lectura de gráfica) |
| EHU-BJT-06 β | 179,75 | 180,94 | α = γ·α_T con γ y α_T ya redondeados a 4 decimales |
| EHU-SEM-02 n(251 K) | 0,005444 | 0,0055 | repite el valor de la fila del 99 % |
| UMA-DE3-10 P(MN) | 0,432 mW | 3,44 mW | 0,88 V × 0,491 mA = 0,432 mW; 3,44 mW es 7 V × 0,4916 mA (la potencia de VDD) |
| UMA-DE3-10 IDD | −0,49156 mA | −0,491 mA | truncado (redondeado sería −0,492) |
| UMA-DE3-11 P(vi) | 10,8 µW | 9,9 µW | 0,041 − 0,029 = 0,012 mA, no 0,011 (mismo factor 0,9 V en ambos) |
| UMA-DE3-02 VBEon | 0,622 V | 0,662 V | la propia solución dice VBEon = VIL y su tabla da VIL = 0,622 V (no se re-verifica aquí: requiere el PDF) |

Fuentes: las de cada fichero de regla 11 (`test_circuits_dispositivos_inversos_oficial.py`,
`test_circuits_ehu_de_oficial.py`, `test_circuits_mos_tramos_oficial.py`,
`test_circuits_inverso_oficial.py`).
"""

from __future__ import annotations

from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P

mp.mp.dps = 40


def _motor(r, k):
    return mp.mpf(str(r.valor[k]))


# ------------------------------------------------------------ EHU-DIO-13 ---

def test_dio13_i0_del_motor_es_la_cuenta_y_100_pa_no_sale_de_ningun_redondeo():
    i1, v1, i2, v2 = mp.mpf("0.25e-3"), mp.mpf("0.6"), mp.mpf("0.1"), mp.mpf("0.85")
    # Shockley con su «−1»: a = m·VT resuelve (e^(V2/a) − 1)/(e^(V1/a) − 1) = I2/I1 e
    # I0 = I1/(e^(V1/a) − 1). Solo entra a = m·VT: con m exacta, I0 no depende de VT
    a = mp.findroot(lambda x: (mp.e ** (v2 / x) - 1) / (mp.e ** (v1 / x) - 1) - i2 / i1,
                    (v2 - v1) / mp.log(i2 / i1))
    i0 = i1 / (mp.e ** (v1 / a) - 1)
    res_dio = D.calc_diodo_ajuste("0.25 mA", "0.6 V", "100 mA", "0.85 V", "25 mV")
    assert res_dio.sello.ok  # CI-8 (§25 gate evidencia): segundo camino de CI-CALC-diodo-ajuste
    motor = _motor(res_dio, "I0")
    assert abs(motor / i0 - 1) < mp.mpf("1e-12")
    assert abs(i0 - mp.mpf("142.23e-12")) < mp.mpf("0.01e-12")
    # m redondeada a 2 decimales en [1,60; 1,70] y VT ∈ {25; 25,85; 26} mV, desde cualquiera de
    # los dos puntos: ninguna combinación da 100 pA ± 0,5 % (rejilla finita, enumerada entera)
    for k in range(160, 171):
        m = mp.mpf(k) / 100
        for vt in (mp.mpf("0.025"), mp.mpf("0.02585"), mp.mpf("0.026")):
            for ii, vv in ((i1, v1), (i2, v2)):
                assert abs(ii / mp.e ** (vv / (m * vt)) / mp.mpf("1e-10") - 1) > mp.mpf("0.005")
    # con m = 1,67, 100 pA pediría VT = 24,39 mV, que no es ningún valor de los enunciados
    vt_necesaria = v1 / (mp.mpf("1.67") * mp.log(i1 / mp.mpf("1e-10")))
    assert abs(vt_necesaria - mp.mpf("0.024389")) < mp.mpf("1e-6")


# ------------------------------------------------------------ EHU-FET-01 ---

def test_fet01_rs_del_motor_y_320_ohm_con_raiz_de_un_medio_igual_a_0_7():
    res_fet = D.calc_jfet_diseno("15 mA", "-8 V", "12 V", "9 V", fraccion_idss="1/2")
    assert res_fet.sello.ok  # CI-8 (§25 gate evidencia): segundo camino de CI-CALC-jfet-diseno
    motor = _motor(res_fet, "RS")
    rs = 8 * (1 - mp.sqrt(mp.mpf("0.5"))) / mp.mpf("7.5e-3")
    assert abs(motor / rs - 1) < mp.mpf("1e-12") and abs(rs - mp.mpf("312.42")) < mp.mpf("0.01")
    assert 8 * (1 - F(7, 10)) / F(75, 10000) == 320            # exacto


# ------------------------------------------------------------ EHU-BJT-06 ---

def test_bjt06_beta_oficial_sale_de_gamma_y_alfa_t_redondeados():
    r = P.calc_bjt_componentes("pnp", "1e18 cm-3", "1e15 cm-3", "1e16 cm-3", "3 um", "2 um", "200 um",
                               "5 cm2/s", "7 cm2/s", "6 cm2/s", "0.3 um", "50 um", "20 um",
                               ni="1.5e10 cm-3", vt="25 mV")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-bjt-componentes
    a = _motor(r, "alfa")
    assert abs(_motor(r, "beta") - a / (1 - a)) < mp.mpf("1e-9")      # β = α/(1 − α) del motor
    a_red = F("0.9953") * F("0.9992")                              # γ y α_T oficiales, redondeados
    beta_red = a_red / (1 - a_red)
    assert abs(float(beta_red) - 180.94) < 0.005
    assert abs(float(_motor(r, "beta")) - 180.94) > 1                # el motor no redondea antes


# ------------------------------------------------------------ EHU-SEM-02 ---

def test_sem02_fila_251_k_repite_la_del_99_por_ciento():
    def n(ion):
        return _motor(D.calc_portadores_ionizacion("1e17 cm^-3", "1e18 cm^-3", "7e7 cm^-3", ion), "n_cm3")
    assert abs(n("100 %") - F(49 * 10**14, 9 * 10**17)) < mp.mpf("1e-12")  # ni²/p
    assert abs(n("100 %") - mp.mpf("0.0055")) / mp.mpf("0.0055") > mp.mpf("0.01")
    assert abs(n("99 %") - mp.mpf("0.0055")) / mp.mpf("0.0055") < mp.mpf("0.01")


# ------------------------------------------------- UMA-DE3-10 / UMA-DE3-11 ---

@pytest.mark.parametrize("escrito, real, oficial", [
    # DE3-10 P(MN): «0,88 V × 0,491 mA = 3,44 mW»
    (F("0.88") * F("0.491e-3"), F("0.43208e-3"), F("3.44e-3")),
    # DE3-11: «0,041 − 0,029 = 0,011» mA
    (F("0.041e-3") - F("0.029e-3"), F("0.012e-3"), F("0.011e-3")),
])
def test_aritmetica_escrita_en_la_solucion(escrito, real, oficial):
    assert escrito == real and escrito != oficial


def test_de3_10_3_44_mw_es_la_potencia_de_vdd_y_de3_11_comparte_el_factor():
    assert round(7 * F("0.4916e-3"), 5) == F("3.44e-3")
    # DE3-11: 9,9 µW / 0,011 mA = 10,8 µW / 0,012 mA = 0,9 V: solo cambia la resta
    assert F("9.9e-6") / F("0.011e-3") == F("10.8e-6") / F("0.012e-3") == F("0.9")
    # DE3-10 IDD: −0,49156 mA truncado a 3 decimales es −0,491; redondeado, −0,492
    assert int(F("0.49156") * 1000) == 491 and round(F("0.49156"), 3) == F("0.492")
