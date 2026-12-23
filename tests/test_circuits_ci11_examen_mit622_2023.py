# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""§21.3 (b) PW — MIT 6.622 Power Electronics (Spring 2023), Assessments #5 y #7.

Fuente oficial: MIT OpenCourseWare 6.622 (ocw.mit.edu), recursos «Exams, Exam Solutions»
(Assessment #5 = térmica del MOSFET Cree C3M0016120D; Assessment #7 = inversor trifásico SPWM).
El motor produce la respuesta; el test solo transcribe enunciado y clave oficial.

Assessment #5 (clave manuscrita): RθJC=0.27 °C/W (datasheet, Fig.1), pad con
Rθ·A=4.0 °C·cm²/W sobre 2.5 cm² → 1.6 °C/W, RθSA=10 °C/W (natural, <8 W),
Pdiss=6 W, TA=70 °C → TJ = 141.22 °C (ΣRθ=11.87 °C/W).

Assessment #7 (clave manuscrita): Vdc=600 V, m=1 (sine-triangle), P=75 kW, kθ=0.9.
(a) pico fundamental línea-neutro = Vdc/2 = 300 V; (b) rms ≈ 212 V.
La portadora mf no aparece en el enunciado: la fundamental no depende de mf
(comprobado en scratch con mf=15 y mf=21: Vo1=300 V en ambos).
El apartado (c), corriente ≈131 A, no se aserta aquí: exigiría P/(3·V·kθ) en el test
y el motor no tiene entrada de potencia trifásica de inversor que lo produzca.
"""
import math

from academic_core.domain.circuits.circuits.calc_dispositivos import calc_red_termica
from academic_core.domain.circuits.circuits.potencia_ac import calc_spwm


def test_mit622_a5_temperatura_union():
    r = calc_red_termica(
        "6 W", ta="70",
        etapas=[("union-carcasa", "0.27"), ("carcasa-disipador", "1.6"),
                ("disipador-ambiente", "10")],
    )
    assert abs(float(r.valor["Rth_total"]) - 11.87) < 0.01
    assert abs(float(r.valor["Tj"]) - 141.22) < 0.01


def test_mit622_a7_fundamental_spwm():
    # La fundamental de polo del medio puente (m·Vdc/2) es la línea-neutro del Y trifásico.
    r = calc_spwm("medio_puente", "600 V", "1", "21")
    vo1 = float(r.valor["Vo1"])
    assert abs(vo1 - 300.0) < 0.01
    assert abs(vo1 / math.sqrt(2) - 212.0) / 212.0 < 0.005
