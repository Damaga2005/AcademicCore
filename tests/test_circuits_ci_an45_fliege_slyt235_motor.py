# SPDX-License-Identifier: MIT
"""CI-AN-45, regla 11: notch Fliege contra el ejemplo publicado de Texas Instruments, por el motor.

Fuente: B. Carter, «High-speed notch filters», *Analog Applications Journal* 1T 2006 (TI SLYT235),
figura 4, tabla 1 («Component values for the Fliege notch filter») y los dos cálculos de f₀ del
texto. Las ecuaciones de diseño (f₀ = 1/(2πR₀C₀), R_Q = 2·Q·R₀) están en TI SLOA096, §5.1. PDF
descargados de ti.com y leídos el 2026-11-16 (texto con ``pdftotext`` y figura 21 de SLOA096 en
imagen, para el esquema).

Qué entra al motor:

* **Diseño** (``calc_diseno_fliege``): la frecuencia objetivo de la columna (1 MHz, 100 kHz o
  10 kHz), el Q de la fila y el C₀ de la tabla (es una elección del diseñador, no un resultado),
  con ``serie="E96"``, que es la que dice usar el artículo para las resistencias. Se compara el R₀
  y el R_Q que da el motor con los impresos.
* **Análisis** (``calc_fliege``): los R₀ y C₀ que el texto usa para calcular f₀.

Tolerancia (fijada antes de comparar): resistencias, igualdad exacta con el valor E96 impreso
(1,58 kΩ, 15,8 kΩ, 3,16 kΩ, 31,6 kΩ, 316 kΩ). f₀, el resultado del motor redondeado (ROUND_HALF_UP)
a las cifras impresas (100,731 y 100,022 kHz).

Excluido, con su motivo: «a 3-MΩ RQ was used» (cambio hecho en el laboratorio al volver de 10 nF
X7R a 1 nF, no es un valor de diseño); las curvas medidas (957,9 kHz, 946,6 kHz…), que dependen
del op-amp real THS4032, fuera del modelo ideal.

Recuento: 20 cifras en alcance; ver ``test_catalogo_cuenta_honestamente``. Valida estas cifras,
no la corrección general del Fliege.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pytest

from academic_core.domain.circuits.circuits.diseno_banda import calc_diseno_fliege, calc_fliege

# (f0 objetivo, Q, C0 de la tabla) → (R0 impreso, RQ impreso), en Ω
TABLA1 = {
    ("1 MHz", "100", "100 pF"): ("1580", "316000"),
    ("1 MHz", "10", "100 pF"): ("1580", "31600"),
    ("1 MHz", "1", "100 pF"): ("1580", "3160"),
    ("100 kHz", "100", "1 nF"): ("1580", "316000"),
    ("100 kHz", "10", "1 nF"): ("1580", "31600"),
    ("100 kHz", "1", "1 nF"): ("1580", "3160"),
    ("10 kHz", "100", "10 nF"): ("1580", "316000"),
    ("10 kHz", "10", "1 nF"): ("15800", "316000"),
    ("10 kHz", "1", "1 nF"): ("15800", "31600"),
}
TEXTO_F0 = {("1.58 kohm", "1 nF"): "100.731", ("4.42 kohm", "360 pF"): "100.022"}   # kHz

CATALOGO = {}
for (f0, q, c0), (r0, rq) in TABLA1.items():
    CATALOGO[(f"tabla 1 {f0} Q={q}", "R0")] = (r0, "motor")
    CATALOGO[(f"tabla 1 {f0} Q={q}", "RQ")] = (rq, "motor")
for (r0, c0), f in TEXTO_F0.items():
    CATALOGO[(f"texto R0={r0} C0={c0}", "f0 (kHz)")] = (f, "motor")
CATALOGO[("texto, lab 10 kHz", "RQ = 3 MΩ")] = ("3e6", "EXCLUIDO: cambio de laboratorio, no de diseño")


@pytest.mark.parametrize("clave", list(TABLA1), ids=lambda k: f"{k[0]}-Q{k[1]}")
def test_diseno_e96_del_motor_es_la_tabla_1(clave):
    f0, q, c0 = clave
    r = calc_diseno_fliege(f0, q, c0, serie="E96")
    assert r.sello.veredicto == "verificado", r.sello.detalle
    r0, rq = TABLA1[clave]
    assert r.valor["R0"] == Decimal(r0)
    assert r.valor["RQ"] == Decimal(rq)
    # y el Q que da el análisis de los valores impresos es el de la fila (R_Q/(2R₀) exacto)
    assert r.valor["Q"] == Decimal(q)


@pytest.mark.parametrize("clave", list(TEXTO_F0), ids=lambda k: k[1])
def test_f0_del_analisis_del_motor_es_el_impreso(clave):
    r0, c0 = clave
    r = calc_fliege("100 kohm", "100 kohm", r0, r0, c0, c0)
    assert r.sello.veredicto == "verificado", r.sello.detalle
    impreso = Decimal(TEXTO_F0[clave])
    assert (r.valor["f0"] / 1000).quantize(Decimal("0.001"), ROUND_HALF_UP) == impreso


def test_catalogo_cuenta_honestamente():
    estados = [v[1] for v in CATALOGO.values()]
    en_alcance = [e for e in estados if not e.startswith("EXCLUIDO")]
    assert (len(en_alcance), estados.count("motor"), len(estados) - len(en_alcance)) == (20, 20, 1)
