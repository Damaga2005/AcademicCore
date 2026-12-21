# Extracto de «Memory Devices» (worksheet), Tony R. Kuphaldt

Fuente: All About Circuits, https://www.allaboutcircuits.com/worksheets/memory-devices/
Licencia del original: Creative Commons Attribution 1.0 (CC BY 1.0).
Descargado el 2026-12-03. Extracto literal de las preguntas que usa
tests/test_dl8_validacion_oficial.py (casos KUPH-*): solo texto; las figuras
se omiten ([IMG ]) y se quitan las notas para el profesor y la publicidad.
Cambios: solo espacios en blanco y esta cabecera.

## Question 9 (página 3: https://www.allaboutcircuits.com/worksheets/memory-devices/3/)

A ROM memory chip is rated at 4k × 8 bits. What, exactly, does this designation mean? How many addresses are there inside this memory chip? How many bits of storage are there, total, in this memory chip? How many address bits are there, and how many data bits are there?
--- Respuesta (Reveal answer) ---
There are 4096 addresses inside this ROM chip, for a total of 32768 bits of data storage. This chip will have twelve address bits and eight data bits.

## Question 10 (página 4: https://www.allaboutcircuits.com/worksheets/memory-devices/4/)

Suppose you need to store a text message in digital memory, consisting of 7500 ASCII characters. What is the most logical memory organization (addresses × data lines) to do this? How many address bits would be needed to store these 7500 characters?
--- Respuesta (Reveal answer) ---
Ideal memory organization: 8k × 8, thirteen address bits required.

## Question 13 (página 5: https://www.allaboutcircuits.com/worksheets/memory-devices/5/)

Suppose you need a memory array with 4k × 4 organization, but all you have on hand are 1k × 4 memory chips. Explain how you could build a memory array of this size using multiple 1k × 4 chips.
--- Respuesta (Reveal answer) ---
Use four memory chips: parallel the ten address lines from each 1k × 4 memory chip, then connect the [CS] line of each chip to the output of a 2-line to 4-line decoder. The two decoder input lines will then become address lines A10 and A11 of the 4k × 4 memory array.

## Question 14 (página 5: https://www.allaboutcircuits.com/worksheets/memory-devices/5/)

Dynamic RAM chips often contain more addresses than they have address lines to select them with. For example, the MCM516100 DRAM chip has an organization of 16M × 1, yet it only has twelve address lines.
Explain how it is possible to select one out of 16 million unique addresses while using only twelve address lines. Hint: the technique is known as address multiplexing. Be sure to refer to one or more dynamic RAM datasheets when doing your research!
--- Respuesta (Reveal answer) ---
With address multiplexing, the address lines going in to the memory chip are used twice to select any arbitrary address, bringing in 12 bits worth of the 24-bit address at a time.
Follow-up question: explain how the memory chip “knows” which 12 bits of the address are being read at any given time.
