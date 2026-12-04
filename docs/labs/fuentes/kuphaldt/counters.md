# Extracto de «Counters» (worksheet), Tony R. Kuphaldt

Fuente: All About Circuits, https://www.allaboutcircuits.com/worksheets/counters/
Licencia del original: Creative Commons Attribution 1.0 (CC BY 1.0).
Descargado el 2026-12-03. Extracto literal de las preguntas que usa
tests/test_dl8_validacion_oficial.py (casos KUPH-*): solo texto; las figuras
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
