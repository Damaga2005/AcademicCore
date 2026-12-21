# Extracto de «Flip-Flop Circuits» (worksheet), Tony R. Kuphaldt

Fuente: All About Circuits, https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/
Licencia del original: Creative Commons Attribution 1.0 (CC BY 1.0).
Descargado el 2026-12-03. Extracto literal de las preguntas que usa
tests/test_dl8_validacion_oficial.py (casos KUPH-*): solo texto; las figuras
se omiten ([IMG ]) y se quitan las notas para el profesor y la publicidad.
Cambios: solo espacios en blanco y esta cabecera.

## Question 10 (página 4: https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/4/)

Plain S-R latch circuits are “set” by activating the S input and de-activating the R input. Conversely, they are “reset” by activating the R input and de-activating the S input. Gated latches and flip-flops, however, are a little more complex:
[IMG ]
Describe what input conditions have to be present to force each of these multivibrator circuits to set and to reset.
For the S-R gated latch:
Set by . . .
Reset by . . .
For the S-R flip-flop:
Set by . . .
Reset by . . .
--- Respuesta (Reveal answer) ---
For the S-R gated latch:
Set by making S high, R low, and E high.
Reset by making R high, S low, and E high.
For the S-R flip-flop:
Set by making S high, R low, and C transition from low to high.
Reset by making R high, S low, and C transition from low to high.

## Question 13 (página 5: https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/5/)

Determine what input conditions are necessary to set, reset, and toggle these two J-K flip-flops:
[IMG ]
For the J-K flip-flop with active-high inputs:
Set by . . .
Reset by . . .
Toggle by . . .
For the J-K flip-flop with active-low inputs:
Set by . . .
Reset by . . .
Toggle by . . .
--- Respuesta (Reveal answer) ---
In either case, you cause the flip-flop to go into these three modes by doing the following:
Set by activating J, deactivating K, and clocking C.
Reset by activating K, deactivating J, and clocking C.
Toggle by activating J and K simultaneously, and clocking C.
Specifically, though, here is what you would need to do to each flip-flop, stated in terms of “high” and “low” logic states:
For the J-K flip-flop with active-high inputs:
Set by making J high, K low, and C transition from low to high.
Reset by making K high, J low, and C transition from low to high.
Toggle by making J high, K high, and C transition from low to high.
For the J-K flip-flop with active-low inputs:
Set by making K high, J low, and C transition from high to low.
Reset by making J high, K low, and C transition from high to low.
Toggle by making J low, K low, and C transition from high to low.

## Question 21 (página 7: https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/7/)

If the clock frequency driving this flip-flop is 240 Hz, what is the frequency of the flip-flop’s output signals (either Q or [Q])?
[IMG ]
--- Respuesta (Reveal answer) ---
fout = 120 Hz
Follow-up question: how could you use another flip-flop to obtain a square-wave signal of 60 Hz from this circuit?

## Question 22 (página 8: https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/8/)

The flip-flop circuit shown here is classified as synchronous because both flip-flops receive clock pulses at the exact same time:
[IMG ]
Define the following parameters:
Set-up time
Hold time
Propagation delay time
Minimum clock pulse duration
Then, explain how each of these parameters is relevant in the circuit shown.
--- Respuesta (Reveal answer) ---
The clock frequency must be slow enough that there is adequate set-up time before the next clock pulse. The propagation delay time of FF1 must also be larger than the hold time of FF2. And, of course, the pulse width of the clock signal must be long enough for both flip-flops to reliably “clock.”

## Question 24 (página 8: https://www.allaboutcircuits.com/worksheets/flip-flop-circuits/8/)

Although the toggle function of the J-K flip-flop is one of its most popular uses, this is not the only type of flip-flop capable of performing a toggle function. Behold the surprisingly versatile D-type flip-flop configured to do the same thing:
[IMG ]
Explain how this circuit performs the “toggle” function more commonly associated with J-K flip-flops.
--- Respuesta (Reveal answer) ---
At each clock pulse, the flip-flop must switch to the opposite state because D receives inverted feedback from [Q].
