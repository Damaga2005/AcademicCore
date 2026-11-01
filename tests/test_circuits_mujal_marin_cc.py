# SPDX-License-Identifier: MIT
"""Mujal y Marín, *Teoría de circuitos. Problemas* (UPC, 2016), capítulos 1–6 (continua).

Fuente: R. Mujal Roses, M. Marín Genescà, *Teoría de circuitos. Problemas*,
Iniciativa Digital Politècnica / UPC, 1.ª ed. 2016, ISBN 978-84-9880-580-2,
UPCommons, bitstream 32d85aa0-c7b2-4d50-b716-85e7be5aba9c, PDF de 274 páginas,
SHA-256 ``3bf82bb9cc823467944c6ffdc99344e342c766eef12202de18a990c79ffccf7a``.
No está en el repositorio («todos los derechos reservados»): se transcriben los
datos de cada figura y la solución impresa. El usuario aceptó estas soluciones
publicadas como evidencia del criterio (b) (2026-11-01).

Alcance: los 120 problemas de los capítulos 1–6 (15 + 10 + 25 + 20 + 20 + 30).
Están todos aquí salvo el 2.8 (``FUERA``). Los capítulos 7–15 (alterna,
trifásica, transitorios, distribución) no están en este fichero.

Cómo se comprueba cada problema (ninguna comprobación usa el procedimiento del libro):

* ``resolver_dc`` en modo automático **y** forzando cada método que acepta el
  circuito (``NODAL``, ``MALLAS``, ``MNA``, ``SERIE_PARALELO``, ``MILLMAN``,
  ``SUPERPOSICION``): todos dan las mismas tensiones. Con fuentes dependientes
  solo aplica MNA, y entonces el segundo camino es el balance de potencias.
* Tellegen: la suma de potencias absorbidas por todos los elementos es cero.
* Thévenin/Norton: ``objetivo="THEVENIN"`` y ``"NORTON"`` por separado
  (circuito abierto y cortocircuito), ``In·Rth = Vth``, y, cuando hay carga,
  se resuelve el circuito **completo** con la carga y se compara con
  ``Vth·Rc/(Rth + Rc)``.
* El valor impreso se compara con el redondeo a sus cifras; si el libro da un
  entero, se exige igualdad exacta. Lo que el libro trunca, redondea mal o
  calcula mal está en ``DISCREPANCIAS`` con el valor exacto.
* Sensibilidad: en cada caso, duplicar alguna resistencia hace fallar alguna
  comprobación (las comprobaciones no aprueban cualquier circuito).

Límites: la transcripción de las figuras es manual (130–300 ppp). Las lecturas
dudosas están en ``LECTURAS``; en una (1.13) se eligió la lectura del cruce que
reproduce la solución, y se dice. Que el motor reproduzca el libro prueba esos
119 circuitos, no la continua en general.
"""

from __future__ import annotations

import random
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits import solver as S
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from tests.test_circuits_examenes_tc_resueltos import _redondeo, _trunca, red

METODOS = ("NODAL", "MALLAS", "MNA", "SERIE_PARALELO", "MILLMAN", "SUPERPOSICION")

# ---------------------------------------------------------------------------
# Casos: netlist SPICE (nudo «0» = referencia) y comprobaciones
#   ("Req", oficial)                 V(a)/(−I(V1)), vista desde la fuente V1
#   ("V", a, b, oficial[, modo])     V(a) − V(b)
#   ("I", "±elem", oficial[, modo])  corriente n1→n2 del elemento, con signo
#   ("Pent", elem, oficial[, modo])  potencia entregada por el elemento
#   ("Pgen", oficial[, modo])        suma de lo que entregan los que entregan
# modo: "r" redondeo (por defecto; entero ⇒ exacto), "t" truncado, "abs" solo
# magnitud (signo en DISCREPANCIAS), ("x", exacto) el libro se equivoca.
# ---------------------------------------------------------------------------

CASOS = {
    # --- 1. Asociación de resistencias (Req vista desde el generador) --------
    "1.1": ("V1 a 0 20\nR1 a b 4\nR2 b c 2\nR3 c 0 3\nR4 c d 5\nR5 d 0 6\n", [("Req", "8.36")]),
    "1.2": ("V1 a 0 20\nR1 a b 4\nR2 b c 2\nR3 b c 6\nR4 c 0 1\nR5 c 0 3\n", [("Req", "6.25")]),
    "1.3": ("V1 a 0 20\nR1 a b 2\nR3 b 0 6\nR4 b 0 8\n", [("Req", "5.43")]),
    "1.4": ("V1 a 0 20\nR1 a b 4\nR2 b c 6\nR3 b c 2\nR4 c 0 5\nR5 c 0 3\n", [("Req", "7.38")]),
    "1.5": ("V1 a 0 20\nR1 a b 4\nR2 b c 6\nR3 c 0 1\nR4 c 0 5\nR5 b d 2\nR6 d 0 8\n", [("Req", "8.06")]),
    "1.6": ("V1 a 0 20\nR1 a 0 2\nR2 a x 3\nR3 a x 3\nR4 0 x 1\nR5 0 x 1\n", [("Req", "1")]),
    "1.7": ("V1 a 0 20\nR1 a m1 9\nR2 m1 e 3\nR3 a m2 9\nR4 m2 e 3\nR5 m1 0 9\nR6 m2 0 9\nR7 e 0 3\n",
            [("Req", "6.75")]),
    "1.8": ("V1 a 0 20\nR1 a b {1/3}\nR2 b c 3\nR3 b m 3\nR4 m n 1\nR5 c n 1\nR6 m bb 3\n"
            "R7 n cc 1\nR8 0 bb {1/3}\nR9 bb cc 3\nR10 c cc 6\n", [("Req", "4")]),
    "1.9": ("V1 a 0 20\nR1 a b 4\nR2 b t 4\nR3 b w 8\nR4 t w 8\nR5 t w 8\nR6 w 0 2\nR7 t r 8\nR8 t r 12\n",
            [("Req", "10")]),
    "1.10": ("V1 a 0 20\nR1 a b 20\nR2 b c 200\nR3 0 c 30\nR4 c b 100\nR5 b e 50\nR6 b e 100\n"
             "R7 b f 60\nR8 f g 40\nR9 b g 100\nR10 e g 50\nR11 c e 175\n", [("Req", "100")]),
    "1.11": ("V1 a 0 20\nR1 a m 12\nR2 a m 15\nR3 a c 4\nR4 c m 24\nR5 c m 8\nR6 m 0 5\n", [("Req", "9")]),
    "1.12": ("V1 a 0 20\nR1 a 0 12\nR2 a c 6\nR3 c d 2\nR4 a d 3\nR5 0 d 20\n", [("Req", "7.79")]),
    "1.13": ("V1 a 0 20\nR1 a b 72\nR2 a b 9\nR3 a 0 36\nR4 0 b 10\n", [("Req", "12")]),
    "1.14": ("V1 a 0 20\nR1 a b 2\nR2 b c 12\nR3 b m 4\nR4 m c 3\nR5 m c 6\nR6 0 c 4\n", [("Req", "10")]),
    "1.15": ("V1 a 0 20\nR1 a b 2\nR2 b 0 4\nR3 b c 2\nR4 c d 10\nR5 d e 1\nR6 b g 6\nR7 c g 6\n"
             "R8 d g 6\nR9 0 g 9\nR10 g e 2\n", [("Req", "5")]),
    # --- 2. Asociación y transformación de fuentes ---------------------------
    "2.3": ("V1 a 0 6\nR1 a c 12\nR2 d 0 4\nR3 d e 2\nI1 e 0 2\nR4 e c 18\nR5 c 0 8\nI2 0 c 2\n",
            [("I", "+R5", "1")]),
    "2.5": ("V1 a p 24\nR1 p 0 4\nR2 a q 12\nV2 0 q 12\nV3 a r 5\nR3 r 0 2\n",
            [("I", "+R3", "2"), ("Pent", "R3", "-8")]),
    "2.6": ("V1 a 0 10\nR1 a b 3\nR2 b 0 6\nR3 b c 8\nI1 b c 2\nR4 c 0 4\n", [("I", "+R1", "2.19")]),
    "2.7": ("I1 0 a 6m\nR1 a 0 1400\nR2 a b 600\nV1 b c 1.4\nR3 c 0 3000\nI2 c 0 1m\n",
            [("V", "c", "0", "3")]),
    "2.9": ("R1 t w 1\nR2 w p 1\nV2 p s 2\nR3 s 0 2\nI1 0 s 1\nR4 t u 1\nR5 u v 1\nV20 v 0 20\n"
            "I5 t 0 5\nR6 t 0 4\nR7 t x 2\nR8 x 0 3\n", [("I", "+R7", "1")]),
    "2.10": ("I4 a 0 4\nR1 a 0 6\nR2 a k 1\nV5 m k 5\nR3 0 m 2\nR4 a r 2\nV10 m r 10\n",
             [("I", "-R1", "2")]),
    # --- 3. Diferencia de potencial y balance de potencias -------------------
    "3.1": ("R1 0 A 5\nR2 A m 1\nR3 m B 6\nR4 B 0 6\nV1 m p 30\nR5 q p 3\nR6 q 0 3\n",
            [("V", "A", "B", "4"), ("I", "+R5", "3")]),
    "3.2": ("V1 0 e 80\nV2 C e 100\nR1 C f 80\nR2 f g 40\nR3 g e 40\nR4 g h 25\nV3 k h 35\n"
            "R5 T k 15\nR6 k U 5\nR7 T B 10\nR8 B D 5\nR9 D U 5\nI1 U T 2\n",
            [("V", "0", "B", "15"), ("V", "D", "C", "-40"), ("I", "+R1", "0.63")]),
    "3.3": ("R1 0 A 10\nI1 A 0 3\nR2 0 A 2\nR3 A B 2\nR4 0 B 6\nI2 0 B 16\nR5 0 B 12\n",
            [("V", "A", "0", "10"), ("V", "B", "0", "28")]),
    "3.4": ("V1 A m 12\nR1 A 0 1\nR2 m D 4\nR3 m 0 10\nR4 D r 6\nR5 r C 6\nR6 D C 4\nR7 0 C 3\n",
            [("V", "A", "0", "2"), ("V", "C", "D", "3")]),
    "3.5": ("V1 a 0 12\nR1 a A 1\nR2 A 0 4\nR3 A c 10\nR4 c d 2\nR5 d 0 6\nR6 A 0 6\nR7 c 0 4\nR8 d 0 3\n",
            [("V", "A", "0", "8"), ("I", "-V1", "4")]),
    "3.6": ("R1 t 0 4\nR2 t A 4\nR3 A B 2\nR4 B r 1\nR5 r 0 2\nI1 0 A 9\nR6 B 0 6\n",
            [("V", "A", "B", "12"), ("V", "A", "0", "24"), ("I", "+R6", "2")]),
    "3.7": ("R1 t 0 10\nR2 t a 12\nI1 0 a 3\nR3 a b 2\nR4 b 0 3\nR5 b c 8\nR6 c 0 4\n",
            [("V", "c", "0", "2"), ("I", "+R5", "0.5")]),
    "3.8": ("R1 T A 12\nR2 A 0 2\nR3 A B 12\nR4 T B 12\nR5 B 0 8\nI1 T 0 9\n",
            [("V", "A", "B", "12"), ("I", "-R2", "6"), ("I", "-R1", "5")]),
    "3.9": ("V1 a 0 36\nR1 a b 2\nR2 a c 9\nR3 0 b 12\nR4 0 c 18\nR5 b c 12\nR6 b e 3\nR7 e f 4\nR8 f c 5\n",
            [("I", "+R1", "3")]),
    "3.10": ("R1 p 0 4\nR2 p m 6\nR3 p q 12\nR4 q m 18\nR5 q 0 6\nI1 0 m 12\n", [("I", "+R5", "4")]),
    "3.11": ("V1 a 0 12\nVs a a1 0\nR1 a1 b 3\nH1 c b Vs 2\nR2 c 0 5\n",
             [("V", "c", "0", "10"), ("I", "+R1", "2")]),
    "3.12": ("R1 A 0 6\nR2 A x 8\nR3 x 0 4\nI1 0 A 5\nG1 A 0 x 0 3\n",
             [("V", "A", "0", "4"), ("I", "+R1", "0.67")]),
    "3.13": ("V1 a 0 0.25\nR1 a b 1000\nVs b b1 0\nR2 b1 0 250\nF1 r 0 Vs 110\nR3 r 0 4000\nR4 r 0 400\n",
             [("I", "+R4", "-0.020")]),
    "3.14": ("V1 a 0 0.25\nR1 a b 100\nR2 b 0 5000\nVs b b1 0\nR3 b1 0 500\nH1 0 r Vs 3.5e5\n"
             "R4 r o 5000\nR5 o 0 300\n", [("V", "o", "0", "-8.12")]),
    "3.15": ("I1 0 T 5\nVs T T1 0\nR1 T1 0 2\nF1 T 0 Vs 2\nR2 T 0 1\n", [("V", "T", "0", "2")]),
    "3.16": ("I1 0 B 10\nV1 C B 10\nR1 C 0 10\n",
             [("V", "B", "0", "90"), ("V", "C", "0", "100"), ("Pgen", "1000")]),
    "3.17": ("I1 A 0 10\nV1 C 0 10\nR1 C A 10\n",
             [("V", "A", "0", "-90"), ("V", "C", "0", "10"), ("Pgen", "1000")]),
    "3.18": ("I1 A B 10\nV1 0 B 10\nR1 0 A 10\n",
             [("V", "A", "0", "-100"), ("V", "B", "0", "-10"), ("Pgen", "1000")]),
    "3.19": ("I1 0 B 10\nV1 B C 10\nR1 C 0 10\n",
             [("V", "B", "0", "110"), ("V", "C", "0", "100"), ("Pgen", "1100")]),
    "3.20": ("I1 A 0 10\nV1 0 C 10\nR1 C A 10\n",
             [("V", "A", "0", "-110"), ("V", "C", "0", "-10"), ("Pgen", "1100")]),
    "3.21": ("I1 A B 10\nV1 B 0 10\nR1 0 A 10\n",
             [("V", "A", "0", "-100"), ("V", "B", "0", "10"), ("Pgen", "1100")]),
    "3.22": ("V1 B 0 10\nI1 0 B 10\nR1 B 0 10\n", [("V", "B", "0", "10"), ("Pgen", "100")]),
    "3.23": ("V1 0 A 10\nI1 A 0 10\nR1 0 A 10\n", [("V", "A", "0", "-10"), ("Pgen", "100")]),
    "3.24": ("V1 B 0 10\nI1 B 0 10\nR1 B 0 10\n", [("V", "B", "0", "10"), ("Pgen", "110")]),
    "3.25": ("V1 0 A 10\nI1 0 A 10\nR1 0 A 10\n", [("V", "A", "0", "-10"), ("Pgen", "110")]),
    # --- 4. Kirchhoff, mallas y nudos (mallas: la rama propia de cada una) ---
    "4.1": ("V1 a 0 8\nR1 a A 1\nR2 A c 3\nR3 A 0 2\nV2 0 c 13\n",
            [("I", "+R1", "6"), ("I", "+R2", "5"), ("I", "+R3", "1"), ("V", "A", "0", "2")]),
    "4.2": ("V1 A 0 2\nR1 A t 4\nV2 C t 20\nR2 A p 2\nV3 B p 5\nV4 B q 8\nR3 q C 3\nR4 B 0 1\nV5 C 0 10\n",
            [("I", "+R1", "3"), ("I", "+R2", "0.91"), ("I", "-R3", "4.27"), ("I", "+V1", "-3.91"),
             ("I", "+R4", "5.18"), ("I", "-V5", "1.27"), ("I", "-V1", "3.91"), ("I", "+V5", "-1.27"),
             ("V", "A", "0", "2"), ("V", "B", "0", "5.18"), ("V", "C", "0", "10")]),
    "4.3": ("V1 s 0 7\nR1 s t 2\nR2 t A 1\nR3 0 A 2\nI1 A r 10\nR4 A r 3\nR5 r 0 4\n",
            [("I", "+R1", "3"), ("I", "+R5", "4"), ("I", "+R3", "1"), ("V", "A", "0", "-2"),
             ("Pgen", "141", ("x", F(201)))]),
    "4.4": ("V1 s 0 7\nR1 s t 2\nR2 t A 1\nR3 0 A 2\nI1 A r 10\nR4 A r 3\nR5 r 0 4\n",
            [("I", "+R1", "3"), ("I", "-R4", "6"), ("I", "+R5", "4"), ("I", "+R3", "0.996", ("x", F(1))),
             ("V", "A", "0", "-2"), ("V", "r", "0", "16")]),
    "4.5": ("V1 A B 24\nR1 B 0 6\nR2 C A 6\nI1 0 C 1\nV2 A D 12\nR3 D 0 12\n",
            [("I", "+R2", "1"), ("I", "-V1", "0"), ("I", "+V2", "1"), ("V", "A", "0", "24"),
             ("V", "B", "0", "0"), ("V", "C", "0", "30"), ("V", "D", "0", "12"), ("Pent", "I1", "30")]),
    "4.6": ("V1 A 0 28\nR1 A B 1\nR2 B C 2\nI1 C A 5\nI2 B 0 1\nR3 C 0 3\n",
            [("I", "-I1", "-5"), ("I", "-V1", "3"), ("I", "+R3", "2"),
             ("V", "A", "0", "28"), ("V", "B", "0", "20"), ("V", "C", "0", "6")]),
    "4.7": ("V1 A 0 16\nR1 A C 20\nR2 A B 1\nI1 C B 5\nR3 B 0 2\nR4 C 0 1\n",
            [("I", "+R1", "1"), ("I", "-V1", "3"), ("I", "+R2", "2"), ("I", "+I1", "5"), ("I", "-R4", "4"),
             ("I", "+R3", "7"), ("I", "+R4", "-4"), ("V", "A", "0", "16"), ("V", "B", "0", "14"),
             ("V", "C", "0", "-4")]),
    "4.8": ("V1 B 0 4\nR1 B A 4\nV2 A C 52\nV3 B m 54\nR2 m C 1\nR3 C 0 5\nR4 A n 2\nV4 n 0 20\n",
            [("I", "-R1", "2"), ("I", "-R4", "4"), ("I", "-R2", "10"), ("I", "-R3", "8"), ("I", "+V2", "2"),
             ("I", "+V1", "12"), ("V", "A", "0", "12"), ("V", "B", "0", "4"), ("V", "C", "0", "-40"),
             ("Pgen", "620")]),
    "4.9": ("V1 A C 12\nR1 A B 2\nR2 A D 2\nR3 B C 1\nR4 C D 1\nR5 C 0 2\nV2 0 B 6\nV3 D 0 12\n",
            [("I", "+R1", "8.57"), ("I", "-R2", "0.43"), ("I", "-R3", "5.14"), ("I", "-R4", "12.85", "t"),
             ("I", "-R5", "0.43"), ("I", "-V1", "8.14"), ("I", "-V2", "13.71"), ("I", "-V3", "13.28", "t"),
             ("V", "A", "0", "11.14"), ("V", "B", "0", "-6"), ("V", "C", "0", "-0.86"), ("V", "D", "0", "12"),
             ("Pgen", "339.24", ("x", F(2376, 7)))]),
    "4.10": ("V1 A bl 12\nR1 bl 0 2\nR2 A r 5\nR3 r 0 1\nR4 A 0 20\n",
             [("I", "-R1", "1.81"), ("I", "+R2", "1.4"), ("I", "+R4", "0.42"), ("V", "A", "0", "8.37")]),
    "4.11": ("V1 A m 12\nR1 m C 6\nR2 A 0 6\nR3 A B 2\nR4 B C 2\nR5 B 0 2\nI1 0 C 2\n",
             [("I", "-R1", "1.75"), ("I", "+R3", "1"), ("I", "+R2", "0.75"), ("I", "-R4", "0.25"),
              ("I", "+R5", "1.25"), ("I", "+I1", "2"), ("V", "A", "0", "4.5"), ("V", "B", "0", "2.5"),
              ("V", "C", "0", "3")]),
    "4.12": ("R1 t 0 2\nR2 t C 4\nV1 A C 6\nR3 C m 2\nV2 m 0 3\nR4 A 0 6\n",
             [("I", "+R1", "0.1"), ("I", "-R3", "1.2"), ("I", "+R4", "1.1"), ("V", "A", "0", "6.6"),
              ("V", "C", "0", "0.6")]),
    "4.13": ("I1 A C 4\nI2 A 0 2\nR1 C B 2\nR2 C s 6\nV1 0 s 3\nR3 A B 4\nR4 B 0 4\n",
             [("I", "+I1", "4"), ("I", "+R1", "3.75"), ("I", "+R2", "0.25"), ("I", "+I2", "2"),
              ("I", "-R4", "2.25"), ("I", "-R3", "6"), ("V", "A", "0", "-33"), ("V", "B", "0", "-9"),
              ("V", "C", "0", "-1.5")]),
    "4.14": ("R1 A 0 1\nI1 0 A 5\nR2 A m 1\nR3 m r 2\nR4 m 0 1\nV1 r s 20\nR5 s 0 2\nR6 r 0 2\nI2 A r 2\n",
             [("Pent", "I2", "12"), ("V", "A", "0", "3"), ("I", "-V1", "5.5")]),
    "4.15": ("V1 t A 6\nR1 t B 4\nR2 B C 2\nVs B b1 0\nR3 b1 0 1\nH1 A C Vs 4\nV2 C 0 5\nI1 u A 2\nV3 u 0 10\n",
             [("I", "+R1", "8"), ("I", "+R2", "1"), ("I", "+R3", "7"), ("I", "-H1", "6"), ("I", "+I1", "2"),
              ("I", "-V2", "5"), ("V", "A", "0", "33"), ("V", "B", "0", "7"), ("V", "C", "0", "5")]),
    "4.16": ("V1 A 0 28\nR1 A B 1\nR2 B C 2\nI1 C A 5\nI2 B 0 1\nR3 C 0 3\n",
             [("I", "+I1", "5"), ("I", "+R1", "8"), ("I", "-V1", "3"), ("I", "+I2", "1"), ("I", "+R2", "7"),
              ("I", "+R3", "2")]),
    "4.17": ("V1 A 0 16\nR1 A C 20\nR2 A B 1\nI1 C B 5\nR3 B 0 2\nR4 C 0 1\n",
             [("I", "+R1", "1"), ("I", "+R2", "2"), ("I", "+R3", "7"), ("I", "+I1", "5"), ("I", "-V1", "3"),
              ("I", "-R4", "4")]),
    "4.18": ("I1 T 0 10\nVs T t1 0\nV1 0 t1 20\nF1 R T Vs 10\nV2 T R 25\nV3 W R 5\nR1 0 p 2\nV4 p W 10\nR2 R W 5\n",
             [("Pent", "F1", "1250")]),
    "4.19": ("I1 0 T 3\nR1 T r 1\nR2 T m 1\nR3 r s 1\nV1 r m 1\nR4 m s 1\nR5 m 0 0.5\nI2 s m 1\nR6 0 s 0.5\n",
             [("Pent", "I1", "9"), ("Pent", "V1", "0.5"), ("Pent", "I2", "0.5")]),
    "4.20": ("R1 L 0 1\nV1 k L 1\nR2 k n 2\nV2 q n 2\nR3 q n 5\nI1 0 n 1\nR4 q 0 4\nI2 0 q 2\n",
             [("V", "L", "0", "1.29"), ("I", "+R3", "0.4")]),
    # --- 5. Teoremas ---------------------------------------------------------
    "5.1": ("V1 a 0 22\nR1 a A 1\nR2 A B 4\nR3 B 0 3\nR4 A c 2\nR5 B d 2\nR6 c d 2\nR7 c e 1\nR8 e f 1\nR9 d f 2\n",
            [("I", "+R8", "0.5"), ("V", "A", "B", "8"), ("I", "-V1", "3.5")]),
    "5.2": ("V1 a 0 6\nR1 a A 2\nR2 A B 3\nR3 B 0 2\nR4 A c 2\nR5 B d 2\nR6 c d 3\nR7 c e 2\nR8 e f 3\nR9 d f 2\n",
            [("I", "+R8", "0.099"), ("V", "A", "B", "2", "r"), ("I", "-V1", "0.998")]),
    "5.3": ("V1 a 0 6\nR1 a b 2k\nR2 b 0 2k\nR3 b c 2k\nR4 c 0 2k\nR5 c 0 2k\n", [("V", "c", "0", "0.75")]),
    "5.4": ("V1 a 0 64\nR1 a b 2\nR2 b 0 6\nR3 b c 3\nR4 c 0 6\nR5 c 0 2\n", [("I", "+R4", "2")]),
    "5.5": ("R1 t 0 8k\nR2 t m 4k\nR3 m p 6k\nV1 p 0 12\nR4 m o 6k\nR5 o 0 2k\n", [("V", "o", "0", "1.33")]),
    "5.6": ("V1 a 0 20\nR1 a m 3\nR2 0 n 1\nR3 n m 4\nR4 m r 2\nV2 s r 40\nR5 n s 6\n",
            [("I", "-V1", "5"), ("I", "+R3", "0"), ("I", "-V2", "5")]),
    "5.7": ("V1 t 0 32\nR1 t r 20\nR2 r 0 30\nR3 r w 20\nV2 w 0 64\nI1 w r 4\n",
            [("I", "+V1", "1.7"), ("I", "+R2", "2.2"), ("I", "+R3", "0.1"), ("I", "-V2", "3.9"), ("I", "+I1", "4")]),
    "5.8": ("V1 m t 12\nR1 m k 3\nH1 k 0 Vs 2\nVs 0 z 0\nR2 z t 1\nI1 0 m 6\n",
            [("I", "+R2", "-1"), ("I", "+R1", "5"), ("I", "+I1", "6")]),
    "5.9": ("I1 0 T 9\nR1 T 0 1\nH1 T 0 Vs 3\nR2 T m 1\nR3 m 0 1\nR4 m r 1\nVs 0 z 0\nV1 r z 6\n",
            [("I", "+R3", "4")]),
    "5.10": ("V1 t 0 24\nR1 t r 8\nR2 t m 6\nR3 m 0 3\nR4 m n 4\nV2 r n 30\nI1 n 0 7\n", [("I", "+R4", "5")]),
    "5.11": ("E1 t 0 m n 3\nR1 t m 2\nI1 m 0 4\nR2 m n 3\nR3 n 0 5\nV1 n b 10\nR4 b 0 5\n",
             [("V", "m", "n", "-1.85", ("x", F(26)))]),
    "5.12": ("I1 0 t 2\nR1 t q 2\nV1 q r 6\nR2 q 0 2\nR3 t p 2\nV2 p r 12\nR4 r 0 2\n", [("I", "+R1", "2.5")]),
    "5.13": ("V1 t 0 1\nI1 r t 2\nR1 t m 1\nVs m m1 0\nR2 m1 0 3\nR3 m r 2\nF1 0 r Vs 6\n",
             [("I", "+R2", "0.5"), ("I", "+R3", "-4", ("x", F(-1)))]),
    "5.14": ("Vs T t1 0\nR1 t1 N 3\nH1 T 0 Vs 4\nI1 0 N 8\nV1 S N 10\nR2 0 S 2\nI2 S T 2\n",
             [("V", "0", "S", "-8")]),
    "5.15a": ("V1 a 0 40\nR1 a b 40\nR2 b c 60\nV2 b p 20\nR3 p 0 90\nR4 c 0 120\n",
              [("I", "-V1", "0.27"), ("I", "+R3", "0.16", ("x", F(14, 135))),
               ("I", "+R4", "0.11", ("x", F(22, 135))), ("V", "c", "0", "19.6")]),
    "5.15b": ("V1 a 0 40\nR1 a b 40\nR2 b c 60\nV2 b p 20\nR3 p 0 90\nV3 c 0 19.6\n",
              [("I", "-V1", "0.27"), ("I", "+V3", "0.11", ("x", F(463, 2850)))]),
    "5.16a": ("V1 s 0 2\nR1 s t 0.5\nR2 t r 2\nR3 t m 1\nR4 m r 1\nI1 0 m 1\nR5 m 0 0.5\nR6 r 0 1\n",
              [("I", "+R2", "0.43"), ("I", "+R1", "1.11"), ("I", "+R6", "0.59")]),
    "5.16b": ("V1 s 0 2\nR1 s t 0.5\nR2 t r 2\nR3 t m 1\nR4 m r 1\nI1 0 m 1\nR5 m 0 0.5\nV2 r 0 0.5925\n",
              [("I", "+R2", "0.43"), ("I", "+R1", "1.11"), ("I", "+V2", "0.59")]),
    "5.17a": ("V1 a 0 100\nR1 a b 1\nR2 0 bb 1\nR3 b bb 4\nR4 b c 1\nR5 bb cc 1\nR6 c cc 4\nR7 c d 1\n"
              "R8 dd cc 1\nR9 d dd 2\n", [("I", "+R8", "6.25"), ("V", "d", "dd", "12.5")]),
    "5.17b": ("V1 e 0 100\nR1 e c 3\nR2 c b 1\nR3 b bb 4\nR4 b bb 2\nR5 c cc 4\nR6 bb cc 1\nR7 cc 0 1\n",
              [("I", "+R4", "6.25"), ("V", "b", "bb", "12.5")]),
    "5.18a": ("V1 a 0 300\nR1 a b 40\nR2 b c 60\nR3 b 0 90\nR4 c d 40\nR5 0 d 80\n",
              [("I", "-R5", "1"), ("V", "c", "d", "40")]),
    "5.18b": ("R1 t u 40\nR2 t 0 90\nVs u 0 0\nR3 t r 60\nR4 r s 40\nV1 s x 300\nR5 x 0 80\n",
              [("I", "+R1", "1"), ("V", "t", "u", "40")]),
    "5.19": ("V1 A p 10\nR1 p 0 2\nR2 A q 1\nV2 0 q 2\nV3 A s 5\nR3 s 0 5\nR4 0 A 10\n",
             [("V", "A", "0", "2.22"), ("I", "+R4", "0.22", "abs")]),
    "5.20": ("V1 0 p 10\nR1 p A 10\nV2 A q 20\nR2 q 0 10\nI1 A r 1\nR3 r 0 20\nI2 0 s 0.5\nR4 s A 15\n"
             "R5 A 0 10\nR6 0 y 2\nR7 y A 2\n", [("V", "A", "0", "0.91"), ("I", "+R7", "0.23", "abs")]),
}

# Thévenin/Norton (cap. 6 y equivalentes de 2.2, 4.3, 4.4). Puerto (a, b):
# Vth = V(a) − V(b) en vacío. ``carga``: (Rc, {"Vc"|"Ic"|"P": oficial}) con
# Vc = V(a) − V(b) e Ic de a hacia b por Rc; ``Pmax`` = Vth²/(4·Rth).
TH = {
    "2.2": ("I1 w A 1\nR1 A w 2\nR2 A u 2\nV1 u w 4\nR3 w s 3\nV2 0 s 6\nR4 w x 1\nV3 x 0 3\n",
            "A", "0", {"Vth": "3.75", "Rth": "1.75", "In": "2.14"}, None),
    "4.3": ("V1 s 0 7\nR1 s t 2\nR2 t A 1\nI1 A r 10\nR4 A r 3\nR5 r 0 4\n",
            "0", "A", {"Vth": "4.1", "Rth": "2.1"}, ("2", {"Ic": "1"})),
    "4.4": ("V1 s 0 7\nR1 s t 2\nR2 t A 1\nR3 0 A 2\nI1 A r 10\nR4 A r 3\n",
            "r", "0", {"Vth": "32.8", "Rth": "4.2"}, ("4", {"Ic": "4"})),
    "6.1": ("V1 a 0 50\nR1 a b 5\nR2 b A 4\nR3 b 0 20\n", "A", "0", {"Vth": "40", "Rth": "8"}, ("10", {})),
    "6.2": ("V1 a 0 10\nR1 a b 10\nR2 b 0 40\nI1 b 0 2\nR3 b A 4\n", "A", "0",
            {"Vth": "-8", "Rth": "12"}, ("10", {"P": "1.32"})),
    "6.3": ("V1 a 0 20\nR1 a b 6\nH1 c b Vs 2\nVs c c1 0\nR2 c1 0 6\nR3 c A 10\n", "A", "0",
            {"Vth": "12", "Rth": "13.6"}, ("10", {"P": "2.59"})),
    "6.4": ("V1 a 0 5\nR1 a b 2\nG1 0 b A 0 0.25\nR2 b A 3\n", "A", "0",
            {"Vth": "10", "Rth": "10"}, ("10", {"P": "2.5"})),
    "6.5": ("H1 t 0 Vs 2\nR1 t A 5\nVs A a1 0\nR2 a1 0 10\n", "A", "0",
            {"Vth": "0", "Rth": "3.85"}, ("10", {"P": "0"})),
    "6.6": ("V1 0 t 20\nR1 t b 2\nR2 b A 6\nR3 b 0 8\n", "A", "0", {"Vth": "-16", "Rth": "7.6"}, None),
    "6.7": ("V1 a 0 48\nVs a a1 0\nR1 a1 b 10\nH1 b A Vs 6\nR2 A 0 8\n", "A", "0",
            {"Vth": "16", "Rth": "5.33"}, None),
    "6.8": ("R1 t 0 4\nG1 A t A 0 2\nR2 A 0 2\n", "A", "0", {"Vth": "0", "Rth": "0.4"}, None),
    "6.9": ("I1 L T 2\nR1 T M 1\nI2 A T 1\nR2 L M 1\nR3 M A 1\nR4 L 0 1\nI3 0 M 1\n", "A", "0",
            {"Vth": "3", "Rth": "3"}, ("1", {"Vc": "0.75"})),
    "6.10": ("I1 L T 4\nR1 T M 2\nI2 A T 2\nR2 L M 1\nR3 M A 1\nR4 L 0 1\nI3 0 M 1\n", "A", "0",
             {"Vth": "4", "Rth": "3"}, ("2", {"Vc": "1.6"})),
    "6.11": ("V1 a 0 6\nR1 a A 4\nR2 A 0 2\nV2 c 0 12\nR3 c B 4\nG1 B 0 A 0 1\n", "A", "B",
             {"Vth": "-2", "Rth": "10.67", "In": "-0.19"}, ("2", {"Vc": "-0.32"})),
    "6.12": ("R1 T 0 1\nF1 0 T Vs 2\nVs T t1 0\nR2 t1 p 2\nV1 A p 6\nR3 A 0 1\n", "A", "0",
             {"Vth": "3", "Rth": "0.5", "In": "6"}, None),
    "6.13": ("E1 t 0 n 0 2\nR1 t m 2\nR2 m 0 1\nV1 n m 12\nR3 n 0 2\nR4 n A 2\nR5 A 0 2\n", "A", "0",
             {"Vth": "7.2", "Rth": "1.2", "In": "6"}, None),
    "6.14": ("V1 0 t 3\nR1 t m 6\nVs m m1 0\nR2 m1 0 2\nH1 n m Vs 1\nI1 0 n 1\nR3 n A 1\nR4 A 0 2\n", "A", "0",
             {"Vth": "0.43", "Rth": ("1.23", "t"), "In": "0.35"}, None),
    "6.15": ("F1 T 0 Vs 2\nR1 T 0 1\nV1 m T 12\nVs m m1 0\nR2 m1 0 1\nR3 m A 1\nR4 A 0 1\n", "A", "0",
             {"Vth": "1.33", "Rth": "0.56", "In": "2.4"}, None),
    "6.16": ("V1 A s 10\nR1 s 0 4\nR2 A 0 4\nI1 0 B 8\nR3 B 0 2\n", "A", "B",
             {"Vth": "-11", "Rth": "4"}, ("7", {"Vc": ("7", "abs"), "Ic": ("1", "abs")})),
    "6.17": ("V1 t 0 32\nR1 t B 20\nR3 B w 20\nV2 w 0 64\nI1 w B 4\n", "0", "B",
             {"Vth": "-88", "Rth": "10"}, ("30", {"Vc": ("66", "abs"), "Ic": ("2.2", "abs")})),
    "6.18": ("Vs T t1 0\nR1 t1 0 1\nI1 0 T 6\nH1 A T Vs 3\n", "A", "0",
             {"Vth": "24", "Rth": "4", "In": "6"}, ("10", {})),
    "6.19": ("H1 T 0 Vs 2\nVs T T1 0\nR1 T1 A 2\nR2 T m 2\nR3 m q 1\nV1 q A 5\nR4 m 0 2\nV2 0 z 10\nR5 z B 1\n",
             "A", "B", {"Vth": "10", "Rth": "1", "In": "10", "Pmax": "25"}, ("4", {})),
    "6.20": ("R1 L T 9\nR2 T R 6\nR3 L D 3\nR4 D R 8\nV1 0 R 100\nR6 T D 6\nI1 D T 15\n", "L", "0",
             {"Vth": "-115", "Rth": "6", "Pmax": ("551", "r")}, ("10", {})),
    "6.21": ("I1 0 T 5\nR1 T 0 4\nR2 T N 2\nE1 N T T 0 2\nR3 N 0 6\nR4 N A 2\n", "A", "0",
             {"Vth": "20", "Rth": "6", "In": "3.33"}, None),
    "6.22": ("V1 a 0 15\nR1 a A 8k\nR2 A B 6k\nR3 0 B 4k\n", "A", "B", {"In": "0.00125", "Rth": "4000"}, None),
    "6.23": ("V1 a 0 24\nR1 a A 4\nI1 0 A 3\nR2 A 0 12\n", "A", "0", {"In": "9", "Rth": "3"}, None),
    "6.24": ("V1 a z 5\nVs 0 z 0\nR1 a b 500\nE1 b 0 A 0 1\nF1 A 0 Vs 10\nR2 A 0 25\n", "A", "0",
             {"In": "-0.1", "Rth": "50"}, None),
    "6.25": ("I1 0 tl 9\nR1 tl 0 12\nR2 tl A 2\nR3 A B 9\nR4 0 B 4\n", "A", "B", {"In": "6", "Rth": "6"}, None),
    "6.26": ("V1 a z 12\nVs 0 z 0\nR1 a b 805\nE1 b 0 A 0 2\nF1 A 0 Vs 10\nR2 A 0 40\n", "A", "0",
             {"In": "-0.15", "Rth": "6440"}, None),
    "6.27": ("V1 a 0 6\nR1 a b 6\nE1 A b A 0 2\nR2 A 0 4\n", "A", "0", {"Rth": "12", "Pmax": "3"}, None),
    "6.28": ("I1 0 t 5.6\nR1 t 0 30\nR2 t 0 150\nR3 t A 3\n", "A", "0", {"Rth": "28", "Pmax": "175"}, None),
    "6.29": ("I1 L T 6\nR1 T M 4\nR2 L M 8\nR3 M N 24\nV1 L 0 12\nI2 0 M 2\nR4 N 0 4\n", "T", "N",
             {"Vth": "74.67", "Rth": "12"}, None),
    "6.30": ("H1 T 0 Vs 2\nVs T T1 0\nR1 T1 A 2\nR2 T m 2\nR3 m q 1\nV1 q A 5\nR4 m 0 2\nV2 0 z 10\nR5 z B 1\n",
             "A", "B", {"Vth": "10", "Rth": "1"}, ("4", {"P": "16"})),
}

DISCREPANCIAS = {
    "2.1": "la expresión de V_AB,eq es V_A − V_B (cuadra), pero el equivalente dibujado pone el + hacia B",
    "2.4": "imprime (R₂+R_L)/(R₁+R_L) donde va R₂·R_L/(R₂+R_L)⁻¹…: la expresión impresa no es "
           "adimensional; la correcta es (α − (R₁+R_g)(R₂+R_L)/(β·R₂·R_L))⁻¹",
    "4.3": "P = 141 W: los generadores entregan 21 W (7 V) + 180 W (10 A) = 201 W = lo absorbido",
    "4.4": "I₄ = 0,996 A: por la 1.ª ley en A es exactamente 10 − 3 − 6 = 1 A",
    "4.9": "trunca I₄ = 90/7 (12,857) a 12,85 e I₈ = 93/7 a 13,28; P_T = 339,24 W, exacto 2376/7 = 339,43 W",
    "5.11": "V_x = −1,85 V; con la figura (releída a 250 ppp) V_x = 26 V (a mano y por MNA)",
    "5.13": "I₀ = −4 A con I₁ = 0,5 A es incompatible con la 1.ª ley en m: V_m = 3·I₁ = 1,5 V, "
            "la rama de 1 Ω lleva (1 − 1,5)/1 = −0,5 A = I₁ + I₀ ⇒ I₀ = −1 A",
    "5.15": "I₂ e I₃ intercambiadas: I₂ (90 Ω) = 14/135 = 0,104 A e I₃ (120 Ω) = 22/135 = 0,163 A; en b) "
            "I₄ = 463/2850 = 0,162 A (imprime 0,11). V_c = 176/9 = 19,56 V sí cuadra con los 19,6 V de b)",
    "5.19": "I₀ = +0,22 A con V_AB > 0: la flecha dibujada va de B a A, así que con ese sentido es −0,22 A",
    "5.20": "ídem: I₀ = +0,23 A con V_AB > 0 y la flecha de B hacia A (es −0,23 A)",
    "6.14": "R_th = 26/21 = 1,238 Ω: imprime 1,23 (trunca)",
    "6.16": "V_c = 7 V e I_c = 1 A: con V_th = −11 V (A respecto de B) es V_c = −7 V (da magnitudes)",
    "6.17": "V_c = 66 V e I_c = 2,2 A: con V_th = −88 V es V_c = −66 V (da magnitudes)",
}

FUERA = {
    "2.8": "pide V₀ y la solución impresa es «R_eq = 4 Ω», que no responde a lo pedido",
}

LECTURAS = {
    "1.3": "la 4 Ω queda cortocircuitada por el cable vertical; la rama derecha va a la referencia",
    "1.4": "la 1 Ω une dos puntos del mismo nudo (cortocircuitada)",
    "1.6": "la 3 Ω derecha está entre dos puntos unidos por cables (no conduce)",
    "1.9": "la diagonal es un cable; 8 Ω y 12 Ω de arriba a la derecha quedan colgando",
    "1.10": "el tramo superior une b con el nudo de la 100 Ω vertical",
    "1.11": "30 Ω cortocircuitada; nudo central único",
    "1.13": "el cable de la 30 Ω cruza el de la 72 Ω sin punto: se lee como unión (así da el libro, "
            "12 Ω); la lectura sin unión da 12,03 Ω",
    "3.1": "la 10 Ω queda cortocircuitada por el cable inferior derecho",
    "3.8": "«5 A» es una anotación de la corriente del tramo superior, no una fuente (y se comprueba)",
    "3.9": "las diagonales a–9 Ω–c y 0–12 Ω–b son rectas que se cruzan sin unirse (colineales)",
    "4.19": "el cable derecho entre 1 Ω y la esquina inferior existe (comprobado por píxeles)",
    "5.16": "el extremo derecho de la 2 Ω baja a la fila de 1 Ω (mismo nudo que k₁ y k₂)",
    "6.20": "la 10 Ω dibujada entre A y B se trata como la carga (se quita): así lo hace el libro",
}

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _resuelve(net: str):
    """Automático + cada método que acepta: mismas tensiones. Devuelve la automática."""
    base = S.resolver_dc(red(net))
    assert base.sello is not None and base.sello.ok, base.sello
    vistos = {base.metodo}
    for m in METODOS:
        try:
            i = S.resolver_dc(red(net), metodo=m)
        except EntradaInvalida:
            continue
        assert i.sello.ok and i.metodo == m
        vistos.add(m)
        for n, v in base.solucion.tensiones.items():
            a, b = F(i.solucion.tensiones[n]), F(v)
            assert abs(a - b) <= F(1, 10 ** 18) * (1 + abs(b)), (m, n, float(a), float(b))
    return base.solucion, vistos


def _v(s, a, b="0"):
    va = F(0) if a == "0" else F(s.tensiones[a])
    vb = F(0) if b == "0" else F(s.tensiones[b])
    return va - vb


def _elementos(net):
    return [ln.split() for ln in net.strip().splitlines()]


def _absorbidas(net, s):
    p = {}
    for t in _elementos(net):
        if t[0] in s.corrientes:
            p[t[0]] = _v(s, t[1], t[2]) * F(s.corrientes[t[0]])
        else:  # sensor de 0 V: no informa corriente, y su tensión es nula
            assert _v(s, t[1], t[2]) == 0, t[0]
    return p


def _valor(net, s, chk):
    tipo = chk[0]
    if tipo == "Req":
        return _v(s, "a") / -F(s.corrientes["V1"]), chk[1], chk[2:]
    if tipo == "V":
        return _v(s, chk[1], chk[2]), chk[3], chk[4:]
    if tipo == "I":
        sg = -1 if chk[1][0] == "-" else 1
        return sg * F(s.corrientes[chk[1][1:]]), chk[2], chk[3:]
    if tipo == "Pent":
        return -_absorbidas(net, s)[chk[1]], chk[2], chk[3:]
    if tipo == "Pgen":
        p = _absorbidas(net, s)
        gen = sum((-x for k, x in p.items() if k[0] in "VIEFGH" and x < 0), F(0))
        return gen, chk[1], chk[2:]
    raise AssertionError(tipo)


def _cuadra(valor, oficial: str, modo=None) -> None:
    valor = F(valor)
    if isinstance(modo, tuple) and modo[0] == "x":
        assert abs(valor - modo[1]) <= F(1, 10 ** 18) * (1 + abs(modo[1])), (float(valor), modo[1])
        with pytest.raises(AssertionError):
            _cuadra(valor, oficial)
        return
    if modo == "abs":
        valor = abs(valor)
        oficial = oficial.lstrip("-")
    if modo == "t":
        _trunca(valor, oficial)
    elif "." in oficial or modo == "r":
        _redondeo(valor, oficial)
    else:
        assert abs(valor - F(oficial)) <= F(1, 10 ** 18) * (1 + abs(F(oficial))), \
            f"motor {float(valor)} frente a oficial entero {oficial}"


def _comprueba(net, s, checks) -> None:
    for chk in checks:
        valor, oficial, resto = _valor(net, s, chk)
        _cuadra(valor, oficial, resto[0] if resto else None)


# ---------------------------------------------------------------------------
# Pruebas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("pid", list(CASOS))
def test_problema_cc(pid):
    net, checks = CASOS[pid]
    s, metodos = _resuelve(net)
    # Tellegen: la potencia absorbida suma cero
    total = sum(_absorbidas(net, s).values(), F(0))
    escala = sum((abs(x) for x in _absorbidas(net, s).values()), F(0)) + 1
    assert abs(total) <= F(1, 10 ** 18) * escala, float(total)
    _comprueba(net, s, checks)
    assert "MNA" in metodos or len(metodos) >= 2


@pytest.mark.parametrize("pid", list(CASOS))
def test_las_comprobaciones_discriminan(pid):
    """Duplicar algún valor (R, V o I) hace fallar alguna comprobación del caso."""
    net, checks = CASOS[pid]
    lineas = net.strip().splitlines()
    for i, ln in enumerate(lineas):
        t = ln.split()
        if t[0][0] not in "RVI" or t[3] in ("0", "{0}"):
            continue
        v = t[3]
        doble = f"{2 * int(v[:-1])}k" if v.endswith("k") else "{2*(" + v.strip("{}") + ")}"
        mut = lineas[:]
        mut[i] = f"{t[0]} {t[1]} {t[2]} {doble}"
        mnet = "\n".join(mut) + "\n"
        s = S.resolver_dc(red(mnet)).solucion
        try:
            _comprueba(mnet, s, checks)
        except AssertionError:
            return
    pytest.fail(f"{pid}: ningún valor duplicado cambia lo comprobado")


def _th(net, a, b):
    t = S.resolver_dc(red(net), objetivo="THEVENIN", puerto=(a, b))
    n = S.resolver_dc(red(net), objetivo="NORTON", puerto=(a, b))
    assert t.sello.ok and n.sello.ok
    vth, rth = F(t.equivalente["Vth"]), F(t.equivalente["Rth"])
    inn, rn = F(n.equivalente["In"]), F(n.equivalente["Rn"])
    assert abs(rn - rth) <= F(1, 10 ** 18) * (1 + rth)
    assert abs(inn * rth - vth) <= F(1, 10 ** 18) * (1 + abs(vth))   # dos caminos: vacío y corto
    return vth, rth, inn


@pytest.mark.parametrize("pid", list(TH))
def test_thevenin_norton(pid):
    net, a, b, esperado, carga = TH[pid]
    vth, rth, inn = _th(net, a, b)
    got = {"Vth": vth, "Rth": rth, "In": inn}
    if rth:
        got["Pmax"] = vth * vth / (4 * rth)
    for k, of in esperado.items():
        of, modo = of if isinstance(of, tuple) else (of, None)
        _cuadra(got[k], of, modo)
    if carga is None:
        return
    rc, pedido = carga
    # el teorema contra el circuito completo con la carga (resuelto aparte)
    s, _ = _resuelve(net + f"R99 {a} {b} {rc}\n")
    vc, ic = _v(s, a, b), F(s.corrientes["R99"])
    assert abs(vc - vth * F(rc) / (rth + F(rc))) <= F(1, 10 ** 18) * (1 + abs(vc))
    medidos = {"Vc": vc, "Ic": ic, "P": vc * ic}
    for k, of in pedido.items():
        of, modo = of if isinstance(of, tuple) else (of, None)
        _cuadra(medidos[k], of, modo)


def test_2_1_formula_simbolica_con_valores_aleatorios():
    rnd = random.Random(21)
    for _ in range(6):
        R1, R2, E1, E2, I1, I2 = (F(rnd.randint(1, 30), rnd.randint(1, 5)) for _ in range(6))
        net = (f"R1 0 p {{{R1}}}\nV1 q p {{{E1}}}\nI1 q A {{{I1}}}\nR2 q r {{{R2}}}\n"
               f"V2 r A {{{E2}}}\nI2 A 0 {{{I2}}}\n")
        vth, rth, _ = _th(net, "A", "0")
        libro = ((E1 + R2 * (I1 - E2 / R2)) / (R1 + R2) - I2) * (R1 + R2)
        assert abs(vth - libro) <= F(1, 10 ** 18) * (1 + abs(libro))
        assert abs(rth - (R1 + R2)) <= F(1, 10 ** 18) * (1 + rth)


def test_2_4_la_formula_impresa_falla_y_la_corregida_cuadra():
    rnd = random.Random(24)
    for _ in range(6):
        a, b = F(rnd.randint(1, 9), 10), F(rnd.randint(2, 50))
        R1, Rg, R2, RL = (F(rnd.randint(1, 20)) for _ in range(4))
        net = (f"Vg n2 n1 1\nRg n1 0 {Rg}\nVs n2 n2x 0\nR1 n2x n3 {R1}\nE1 n3 0 A 0 {{{a}}}\n"
               f"F1 A 0 Vs {b}\nR2 A 0 {R2}\nRL A 0 {RL}\n")
        s, _ = _resuelve(net)
        g = _v(s, "A")                                   # V_AB / V_g con V_g = 1
        corregida = 1 / (a - (R1 + Rg) / b * (R2 + RL) / (R2 * RL))
        impresa = 1 / (a - (R1 + Rg) / b * (R2 + RL) / (R1 + RL))
        assert abs(g - corregida) <= F(1, 10 ** 18) * (1 + abs(g))
        assert g != impresa


def test_inventario():
    """Los 120 problemas de los cap. 1–6 están: en CASOS, en TH, simbólicos (2.1, 2.4) o FUERA."""
    ids = {k.rstrip("ab") for k in CASOS} | set(TH) | {"2.1", "2.4"} | set(FUERA)
    esperados = {f"{c}.{i}" for c, n in ((1, 15), (2, 10), (3, 25), (4, 20), (5, 20), (6, 30))
                 for i in range(1, n + 1)}
    assert ids == esperados, sorted(esperados ^ ids)
    assert len(esperados) == 120 and len(FUERA) == 1
    assert len(DISCREPANCIAS) == 13


# ---------------------------------------------------------------------------
# Defecto hallado con 4.5 y 4.14 (2026-11-01): forzando SUPERPOSICION, una
# corriente exactamente nula salía −2·10⁻²⁸ (suma de aportes MNA en Decimal) y
# el segundo camino (NODAL, exacto: 0) la rechazaba por error *relativo* frente
# a cero: InvarianteRota sobre una solución correcta. Ahora hay un suelo
# absoluto de 10⁻²⁰ × la mayor magnitud de su clase.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("pid,rama", [("4.5", "R1"), ("4.14", "R2")])
def test_superposicion_con_corriente_nula_ya_no_se_rechaza(pid, rama):
    inf = S.resolver_dc(red(CASOS[pid][0]), metodo="SUPERPOSICION")
    assert inf.sello.ok and inf.metodo == "SUPERPOSICION"
    assert abs(F(inf.solucion.corrientes[rama])) <= F(1, 10 ** 20)


def test_el_suelo_absoluto_no_oculta_diferencias_reales():
    from academic_core.domain.circuits.circuits import verificacion as VF
    escala = F(30)
    assert not VF._difiere(F(-2, 10 ** 28), F(0), escala)      # ruido Decimal
    assert VF._difiere(F(1, 10 ** 15), F(0), escala)           # diferencia real frente a 0
    assert VF._difiere(F(1), F(1) + F(1, 10 ** 8), escala)     # relativa > 1e-9
    assert not VF._difiere(F(1), F(1) + F(1, 10 ** 12), escala)
    assert VF._difiere(F(1), None, escala)                     # falta en el segundo camino
    assert not VF._difiere(F(0), F(0), F(0))
    assert VF._difiere(F(1, 10 ** 30), F(0), F(0))             # sin escala: exige igualdad relativa
