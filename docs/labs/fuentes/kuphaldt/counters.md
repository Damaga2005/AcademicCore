# Extracto de «Counters» (worksheet), Tony R. Kuphaldt

Fuente: All About Circuits, https://www.allaboutcircuits.com/worksheets/counters/
Licencia del original: Creative Commons Attribution 1.0 (CC BY 1.0).
Descargado el 2026-12-03. Extracto literal de las preguntas que usa
tests/test_dl8_validacion_oficial.py (casos KUPH-*) y, desde DL-14 corte 4,
tests/test_dl14_validacion_contadores_reservado5.py (casos KUPH-CNT-*): solo texto; las figuras
se omiten ([IMG ]) y se quitan las notas para el profesor y la publicidad.
Cambios: solo espacios en blanco y esta cabecera.

## Question 10 (página 4: https://www.allaboutcircuits.com/worksheets/counters/4/)

Supposed we used J-K flip-flops with asynchronous inputs (Preset and Clear) to build a counter:
[IMG ]
With the asynchronous lines paralleled as such, what are we able to make the counter do now that we weren’t before we had asynchronous inputs available to us?
--- Respuesta (Reveal answer) ---
Now, we are able to force the counter to zero (0000) or full count (1111) at will.

## Question 18 (página 6: https://www.allaboutcircuits.com/worksheets/counters/6/)

Determine the modulus (MOD) of a four-bit binary counter. Determine the modulus of two four-bit binary counters cascaded to make an eight-bit binary counter.
--- Respuesta (Reveal answer) ---
Four bit counter modulus = 16.
Eight bit counter modulus = 256.
Follow-up question: is it possible for a four-bit counter to have a modulus equal to some value other than 16? Give an example!

## Question 19 (página 7: https://www.allaboutcircuits.com/worksheets/counters/7/)

Consider the following four-bit binary counter integrated circuit (IC). When clocked by the square wave signal generator, it counts from 0000 to 1111 in sixteen steps and then “recycles” back to 0000 again in a single step:
[IMG ]
There are many applications, though, where we do not wish the counter circuit to count all the way up to full count (1111), but rather recycle at some lesser terminal count value. Take for instance the application of BCD counting: from 0000 to 1001 and back again. Here is one way to truncate the counting sequence of a binary counter so that it becomes a BCD counter:
[IMG ]
Explain how the NAND gate forces this counter to recycle after an output of 1001 instead of counting all the way up to 1111. (Hint: the reset function of this IC is assumed to be asynchronous, meaning the counter output resets to 0000 immediately when the [RST] terminal goes low.)
Also, show how you would modify this circuit to do the same count sequence (BCD) assuming the IC has a synchronous reset function, meaning the counter resets to 0000 if [RST] is low and the clock input sees a pulse.
--- Respuesta (Reveal answer) ---
A timing diagram is probably the best way to answer this question! As for the synchronous-reset BCD counter circuit, the only change necessary is a simple wire move (from output Q1 to Q0):
[IMG ]

## Question 20 (página 7: https://www.allaboutcircuits.com/worksheets/counters/7/)

Suppose you had an astable multivibrator circuit that output a very precise 1 Hz square-wave signal, but you had an application which requires a pulse once every minute rather than once every second. Knowing that there are 60 seconds in a minute, can you think of a way to use digital counters to act as a “frequency divider” so that every 60 multivibrator pulses equates to 1 output pulse?
You don’t have a divide-by-60 counter available, but you do have several divide-by-10 (“decade”) counters at your disposal. Engineer a solution using these counter units:
[IMG ]
Note: assume these counter ICs have asynchronous resets.
--- Respuesta (Reveal answer) ---
Cascade two decade counters together, with a NAND gate to decode when the output is equal to 60:
[IMG ]
Follow-up question: why can’t we take the divide-by-60 pulse from the RCO output of the second counter, as we could with the divide-by-10 pulse from the first counter?
Challenge question: re-design this circuit so that the output is a square wave with a duty cycle of 50% (“high” for 30 seconds, then “low” for 30 seconds), rather than a narrow pulse every 60 seconds.


## Añadidos de DL-14 corte 4

Preguntas que usa tests/test_dl14_validacion_contadores_reservado5.py
(casos KUPH-CNT-*), descargadas el 2026-12-13. En las preguntas 13 y 20 se copian
también las notas, porque la respuesta que se compara está en ellas. Las figuras se
omiten ([IMG ]); los casos las leen de la imagen de la página (el nombre de cada figura
está en el docstring del test). Cambios: solo espacios en blanco.

## Question 3 (página 1: https://www.allaboutcircuits.com/worksheets/counters/)

Shown here is a simple two-bit binary counter circuit:
[IMG ]
The Q output of the first flip-flop constitutes the least significant bit (LSB), while the second flip-flop’s Q output constitutes the most significant bit (MSB). Based on a timing diagram analysis of this circuit, determine whether it counts in an up sequence (00, 01, 10, 11) or a down sequence (00, 11, 10, 01). Then, determine what would have to be altered to make it count in the other direction.
--- Respuesta (Reveal answer) ---
This counter circuit counts in the down direction. I’ll let you figure out how to alter its direction of count!

## Question 6 (página 2: https://www.allaboutcircuits.com/worksheets/counters/2/)

A student just learned how a two-bit synchronous binary counter works, and he is excited about building his own. He does so, and the circuit works perfectly.
[IMG ]
After that success, student tries to expand on their success by adding more flip-flops, following the same pattern as the two original flip-flops:
[IMG ]
Unfortunately, this circuit didn’t work. The sequence it generates is not a binary count. Determine what the counting sequence of this circuit is, and then try to figure out what modifications would be required to make it count in a proper binary sequence.
--- Respuesta (Reveal answer) ---
The errant count sequence is as such, with only eight unique states (there should be sixteen!): 0000, 0001, 0010, 0111, 1000, 1001, 1010, and 1111. A corrected up-counter circuit would look like this:
[IMG ]

## Question 7 (página 3: https://www.allaboutcircuits.com/worksheets/counters/3/)

Complete a timing diagram for this synchronous counter circuit, and identify the direction of its binary count:
[IMG ]

[IMG ]

--- Respuesta (Reveal answer) ---
This circuit counts down :
[IMG ]

## Question 12 (página 4: https://www.allaboutcircuits.com/worksheets/counters/4/)

Determine the output pulses for this counter circuit, known as a Johnson counter , assuming that all Q outputs begin in the low state:
[IMG ]

[IMG ]

--- Respuesta (Reveal answer) ---

[IMG ]
Follow-up question: if used as a frequency divider, what is the input:output ratio of this circuit? How difficult would it be to design a Johnson counter with a different division ratio?

## Question 13 (página 5: https://www.allaboutcircuits.com/worksheets/counters/5/)

The following circuit is known as a Johnson counter :
[IMG ]
Describe the output of this circuit, as measured from the Q output of the far right flip-flop, assuming that all flip-flops power up in the reset condition. Also, explain what this modified version of the above Johnson counter circuit will do, in each of the five selector switch positions:
[IMG ]

--- Respuesta (Reveal answer) ---
Johnson counters provide a divide-by-n frequency reduction. The second counter circuit shown has the ability to select different values for n.
--- Notas (Notes) ---
Strictly speaking, this circuit is a divide-by- 2n counter, because the frequency division ratio is equal to twice the number of flip-flops. The final (#5) switch position is interesting, and should be discussed among you and your students.

## Question 21 (página 7: https://www.allaboutcircuits.com/worksheets/counters/7/)

When counters are used as frequency dividers, they are often drawn as simple boxes with one input and one output each, like this:
[IMG ]
Calculate the four output frequencies (f out1 through f out4 ) given an input frequency of 1.5 kHz: f out1 = f out2 = f out3 = f out4 =
--- Respuesta (Reveal answer) ---
f out1 = 150 Hz f out2 = 25 Hz f out3 = 12.5 Hz f out4 = 2.5 Hz Follow-up question: if the clock frequency for this divider circuit is exactly 1.5 kHz, is it possible for the divided frequencies to vary from what is predicted by the modulus values (150 Hz, 25 Hz, 12.5 Hz, and 2.5 Hz)? Explain why or why not.

## Question 31 (página 11: https://www.allaboutcircuits.com/worksheets/counters/11/)

Complete a timing diagram for this circuit, and determine its direction of count, and also whether it is a synchronous counter or an asynchronous counter:
[IMG ]

[IMG ]

--- Respuesta (Reveal answer) ---
This is a synchronous “up” counter.
[IMG ]

## Question 32 (página 11: https://www.allaboutcircuits.com/worksheets/counters/11/)

Complete a timing diagram for this circuit, and determine its direction of count, and also whether it is a synchronous counter or an asynchronous counter:
[IMG ]

[IMG ]

--- Respuesta (Reveal answer) ---
This is an asynchronous “up” counter.
[IMG ]

## Question 33 (página 11: https://www.allaboutcircuits.com/worksheets/counters/11/)

Complete a timing diagram for this circuit, and determine its direction of count, and also whether it is a synchronous counter or an asynchronous counter:
[IMG ]

[IMG ]

--- Respuesta (Reveal answer) ---
This is an asynchronous “down” counter.

## Question 34 (página 12: https://www.allaboutcircuits.com/worksheets/counters/12/)

When counters are used as frequency dividers, they are often drawn as simple boxes with one input and one output each, like this:
[IMG ]
Calculate the four output frequencies (f out1 through f out4 ) given an input frequency of 25 kHz: f out1 = f out2 = f out3 = f out4 =
--- Respuesta (Reveal answer) ---
f out1 = 5 kHz f out2 = 625 Hz f out3 = 312.5 Hz f out4 = 31.25 Hz Follow-up question: if the clock frequency for this divider circuit is exactly 25 kHz, is it possible for the divided frequencies to vary from what is predicted by the modulus values (5 kHz, 625 Hz, 312.5 Hz, and 31.25 Hz)? Explain why or why not.

## Question 20, notas (página 7: https://www.allaboutcircuits.com/worksheets/counters/7/)

Tell your students that counter circuits are quite often used as frequency dividers. Discuss the challenge question with them, letting them propose and discuss multiple solutions to the problem. The “note” in the question about the asynchronous nature of the counter reset inputs is very important, as synchronous-reset counter ICs would not behave the same. Discuss this with your students, showing them how counters with synchronous reset inputs would yield a divide-by-61 ratio. Incidentally, a divide-by-60 counter circuit is precisely what we would need to arrive at a 1 Hz pulse waveform from a 60 Hz powerline frequency signal, which is a neat “trick” for obtaining a low-speed clock of relatively good accuracy without requiring a crystal-controlled local oscillator. (Where the “mains” power is 50 Hz instead of 60 Hz, you would need a divide-by-50 counter - I know, I know . . .) If time permits, ask your students to think of how they could condition the 60Hz sine-wave (120 volt!) standard powerline voltage into a 60 Hz square-wave pulse suitable for input into such a frequency divider/counter circuit.
