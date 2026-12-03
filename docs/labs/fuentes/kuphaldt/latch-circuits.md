# Extracto de «Latch Circuits» (worksheet), Tony R. Kuphaldt

Fuente: All About Circuits, https://www.allaboutcircuits.com/worksheets/latch-circuits/
Licencia del original: Creative Commons Attribution 1.0 (CC BY 1.0).
Descargado el 2026-12-03. Extracto literal de las preguntas que usa
tests/test_dl8_validacion_oficial.py (casos KUPH-*): solo texto; las figuras
se omiten ([IMG ]) y se quitan las notas para el profesor y la publicidad.
Cambios: solo espacios en blanco y esta cabecera.

## Question 10 (página 4: https://www.allaboutcircuits.com/worksheets/latch-circuits/4/)

A student builds this simple S-R latch for their lab experiment:
[IMG ]
When the student powers up this circuit, she notices something strange. Sometimes the latch powers up in the set state (Q high and [Q] low), and other times it powers up in the reset state (Q low and [Q] high). The power-up state of their circuit seems to be unpredictable.
What state should their circuit power up in? Did the student make an error building the latch circuit?
--- Respuesta (Reveal answer) ---
The circuit is fine, and working properly. The normal power-up state of a latch circuit is unpredictable, so long as both the inputs are inactive.

## Question 11 (página 4: https://www.allaboutcircuits.com/worksheets/latch-circuits/4/)

The circuit shown here is a gated S-R latch. Write the truth table for this latch circuit, and explain the function of the “Enable” (E) input:
[IMG ]
--- Respuesta (Reveal answer) ---
When the Enable input is low (0), the circuit ignores the Set and Reset inputs:
[IMG ]

## Question 17 (página 6: https://www.allaboutcircuits.com/worksheets/latch-circuits/6/)

An analog-to-digital converter is a circuit that inputs a variable (analog) voltage or current and outputs multiple bits of binary data corresponding to the magnitude of that measured voltage or current. In the circuit shown here, an ADC inputs a voltage signal from a potentiometer, and outputs an 8-bit binary “word,” which may then be read by a computer, transmitted digitally over a communications network, or stored on digital media:
[IMG ]
As the input voltage changes, the binary number output by the ADC will change as well. Suppose, though, that we want to have sample-and-hold capability added to this data acquisition circuit, to allow us to “freeze” the output of the ADC at will. Explain how using eight D latch circuits will give us this capability:
[IMG ]
--- Respuesta (Reveal answer) ---
When the Sample/Hold switch is in the “low” position, the D latches all fall into the “latch” state, holding that last valid input states on their Q outputs.

## Question 26 (página 9: https://www.allaboutcircuits.com/worksheets/latch-circuits/9/)

Latch circuits such as the S-R latch and the D latch are often referred to as transparent digital devices. Explain what this term means, and why latches are classified as such.
--- Respuesta (Reveal answer) ---
A “transparent” digital device is one whose outputs immediately and asynchronously (transparently) follow the input signal(s) when enabled. By contrast, many other digital devices are synchronous, meaning their outputs follow the inputs only at specified times (at the command of a “clock” signal).
