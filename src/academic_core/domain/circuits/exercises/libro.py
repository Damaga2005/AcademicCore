# SPDX-License-Identifier: MIT
"""CI-13 ola 10: ejemplos «de libro» como pruebas doradas (§15.9).

Siete ejemplos clásicos como ejercicios B.2. Cada objetivo lleva **dos caminos**:
la ``formula`` y un ``esperado`` literal calculado a mano (cifras de libro), y
`carga` rehúsa el ejercicio si no coinciden (1 %). Cubren **7 bloques**, uno cada
uno: **no** cumplen el «≥ 3 por bloque» de §15.9 (son 7 de los bloques de CI-*).
"""

from __future__ import annotations

EJEMPLOS = (
    {"format": "circuits-exercise/1", "id": "libro/divisor-cargado", "bloque": "CI-FE-DIV",
     "origen": "ejemplo clásico: divisor 1k/1k cargado con 1k",
     "datos": {"Vs": "10 V", "R1": "1 kohm", "R2": "1 kohm", "RL": "1 kohm"},
     "objetivos": [{"id": "vo", "magnitud": "Vo", "unidad": "V", "puntos": 1,
                    "formula": "Vo = Vs*(R2*RL/(R2+RL))/(R1+R2*RL/(R2+RL))", "esperado": "3.3333 V"}]},
    {"format": "circuits-exercise/1", "id": "libro/wheatstone", "bloque": "CI-FE-PUENTE",
     "origen": "ejemplo clásico: puente de Wheatstone con R4 desequilibrada un 10 %",
     "datos": {"Vs": "10 V", "R1": "100 ohm", "R2": "100 ohm", "R3": "100 ohm", "R4": "110 ohm"},
     "objetivos": [{"id": "vg", "magnitud": "Vg", "unidad": "mV", "puntos": 1, "tol": "1%",
                    "formula": "Vg = Vs*(R4/(R3+R4)-R2/(R1+R2))", "esperado": "238.095 mV"}]},
    {"format": "circuits-exercise/1", "id": "libro/rlc-critico", "bloque": "CI-FE-RLC",
     "origen": "ejemplo clásico: RLC serie críticamente amortiguado, L = 1 mH, C = 1 µF",
     "datos": {"L": "1 mH", "C": "1 uF"},
     "objetivos": [{"id": "rc", "magnitud": "Rc", "unidad": "ohm", "puntos": 1,
                    "formula": "Rc = 2*sqrt(L/C)", "esperado": "63.2456 ohm"},
                   {"id": "f0", "magnitud": "f0", "unidad": "Hz", "puntos": 1,
                    "formula": "f0 = 1/(2*pi*sqrt(L*C))", "esperado": "5032.92 Hz"}]},
    {"format": "circuits-exercise/1", "id": "libro/emisor-comun", "bloque": "CI-AN-CE",
     "origen": "ejemplo clásico: emisor común con IC = 1 mA, RC = 4,7 kΩ, β = 100, sin carga",
     "datos": {"IC": "1 mA", "VT": "25 mV", "RC": "4.7 kohm", "beta": "100"},
     "objetivos": [{"id": "gm", "magnitud": "gm", "unidad": "mS", "puntos": 1,
                    "formula": "gm = IC/VT", "esperado": "40 mS"},
                   {"id": "rpi", "magnitud": "rpi", "unidad": "kohm", "puntos": 1,
                    "formula": "rpi = beta/gm", "esperado": "2.5 kohm"},
                   {"id": "av", "magnitud": "Av", "unidad": "1", "puntos": 2, "tipo_magnitud": "modelo",
                    "formula": "Av = -gm*RC", "esperado": "-188"}]},
    {"format": "circuits-exercise/1", "id": "libro/sallen-key", "bloque": "CI-AN-SK",
     "origen": "ejemplo clásico: Sallen-Key paso bajo Butterworth, R = 10 kΩ, C1 = 22 nF, C2 = 11 nF",
     "datos": {"R": "10 kohm", "C1": "22 nF", "C2": "11 nF"},
     "objetivos": [{"id": "fc", "magnitud": "fc", "unidad": "Hz", "puntos": 1,
                    "formula": "fc = 1/(2*pi*R*sqrt(C1*C2))", "esperado": "1023.15 Hz"},
                   {"id": "q", "magnitud": "Q", "unidad": "1", "puntos": 1,
                    "formula": "Q = 0.5*sqrt(C1/C2)", "esperado": "0.70711"}]},
    {"format": "circuits-exercise/1", "id": "libro/lambda-cuarto", "bloque": "CI-AF-LINEA",
     "origen": "ejemplo clásico: transformador λ/4 que adapta 50 Ω a 100 Ω",
     "datos": {"Z0": "50 ohm", "RL": "100 ohm"},
     "objetivos": [{"id": "zt", "magnitud": "Zt", "unidad": "ohm", "puntos": 1,
                    "formula": "Zt = sqrt(Z0*RL)", "esperado": "70.7107 ohm"}]},
    {"format": "circuits-exercise/1", "id": "libro/buck-12-5", "bloque": "CI-EP-BUCK",
     "origen": "ejemplo clásico: buck 12 V → 5 V, L = 100 µH, fs = 100 kHz",
     "datos": {"Vin": "12 V", "Vo": "5 V", "L": "100 uH", "fs": "100 kHz"},
     "objetivos": [{"id": "d", "magnitud": "D", "unidad": "1", "puntos": 1,
                    "formula": "D = Vo/Vin", "esperado": "0.41667"},
                   {"id": "dil", "magnitud": "dIL", "unidad": "mA", "puntos": 1,
                    "formula": "dIL = Vo*(1-D)/(L*fs)", "esperado": "291.667 mA"}]},
)
