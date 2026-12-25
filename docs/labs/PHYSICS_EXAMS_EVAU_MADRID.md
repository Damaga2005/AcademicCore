# Física: cuatro exámenes de acceso de Madrid por la lectura de enunciados

Universidades Públicas de la Comunidad de Madrid, prueba de acceso, Física, con soluciones publicadas por la UCM (consultados el
2026-12-25): [2019-20](https://www.ucm.es/file/fisica-2), [2020-21](https://www.ucm.es/file/fisica-5),
[2022-23](https://www.ucm.es/file/fisica-12) y [2024-25](https://www.ucm.es/file/fisica-18).

Prueba: `tests/test_physics_validacion_oficial_evau_madrid.py`. Se copia el enunciado tal cual y lo resuelve la app (`physics_phrases` →
`despeje_de_formulas`, `ecuacion_de_onda` y `potencial_sistema_carregues_puntuals`). Tolerancia del 1 % (soluciones a tres cifras y constantes redondeadas); en 2020-21 A5a, del 2 % para la energía
cinética, porque la solución resta dos números ya redondeados.

## Cuántos leía antes de tocar nada y cuántos lee ahora

| Curso | Apartados | Primera pasada | Ahora: coinciden | Parciales | No coinciden | No soportados |
|---|---|---|---|---|---|---|
| 2019-20 | 20 | 0 | 15 | 1 | 0 | 4 |
| 2020-21 | 20 | 0 bien, **1 mal** | 9 | 0 | 0 | 11 |
| 2022-23 | 20 | 1 bien, **3 mal** | 11 | 0 | 0 | 9 |
| 2024-25 | 15 | 0 | 7 | 0 | 0 | 8 |
| Total | 75 | 1 bien, 4 mal | 42 | 1 | 0 | 32 |

La primera pasada de cada examen se hizo con la app ya ampliada con los exámenes anteriores a él (los dos últimos, a la vez; sus enunciados
ya se habían leído al ampliarla con el segundo, aunque no se usaron). **Es el número
que dice cómo iría un examen nuevo: casi nada.** La columna «ahora» no lo dice, porque las reglas se ampliaron mirando estos enunciados.

Las cuatro respuestas equivocadas venían de leer una cantidad como otra cosa (la distancia a la pantalla como distancia a la lente; el radio
de una trayectoria como longitud de onda) o de contestar algo que no se preguntaba. Ahora se contesta bien, y si junto a lo que se entiende se
pide algo que la regla no conoce, no se contesta.

## Los que coinciden

| Curso | Apartado | Se pide | Respuesta oficial | Respuesta de la app |
|---|---|---|---|---|
| 2019-20 | A1a | masa del planeta; gravedad en la superficie | 1,070·10²³ kg; 1,23 m/s² | 1,073·10²³ kg; 1,233 m/s² |
| 2019-20 | A1b | energía cinética; energía mecánica | 3,580·10³⁰ J; −3,580·10³⁰ J | 3,584·10³⁰ J; −3,584·10³⁰ J |
| 2019-20 | A2b | nivel de intensidad | 71,74 dB | 71,74 dB |
| 2019-20 | A5b | tiempo | 1,740·10⁶ s | 1,745·10⁶ s |
| 2019-20 | B1a | periodo; velocidad orbital | 6780 s; 3410 m/s | 6776 s; 3412 m/s |
| 2019-20 | B1b | energía que falta para escapar | 6,000·10⁹ J | 6,002·10⁹ J |
| 2019-20 | B2a | velocidad de la onda; amplitud | 1500 m/s; 0,0159 m | 1500 m/s; 0,01592 m |
| 2019-20 | B3b | flujo por espira en ese tiempo; fuerza electromotriz en ese tiempo | 8,260·10⁻⁵ Wb; 0,00221 V | 8,261·10⁻⁵ Wb; 0,002214 V |
| 2019-20 | B4a | distancia del objeto a la lente; distancia de la imagen | 0,2 m; −0,4 m | 0,2 m; −0,4 m |
| 2019-20 | B4b | distancia del objeto a la lente; distancia de la imagen | 1,2 m; 0,6 m | 1,2 m; 0,6 m |
| 2020-21 | A1a | periodo | 1,240·10⁶ s | 1,241·10⁶ s |
| 2020-21 | A1b | energía que falta para escapar | 2,800·10⁻¹⁴ J | 2,803·10⁻¹⁴ J |
| 2020-21 | A4a | distancia de la imagen final a la segunda lente; tamaño de la imagen final | −0,175 m; −0,028 m | −0,175 m; −0,028 m |
| 2020-21 | A5a | energía cinética máxima; longitud de onda umbral | 0,69 eV; 6,910·10⁻⁷ m | 0,6797 eV; 6,888·10⁻⁷ m |
| 2020-21 | A5b | longitud de onda de de broglie de esos electrones | 1,480·10⁻⁹ m | 1,488·10⁻⁹ m |
| 2020-21 | B3a | corriente | 2,53 A | 2,533 A |
| 2020-21 | B4a | índice de refracción | 1,33 | 1,33 |
| 2022-23 | A1a | energía potencial; energía cinética | −7,890·10⁹ J; 3,950·10⁹ J | −7,895·10⁹ J; 3,948·10⁹ J |
| 2022-23 | A1b | energía para ponerlo en órbita desde la superficie | 5,440·10⁹ J | 5,435·10⁹ J |
| 2022-23 | A2a | pulsación; velocidad de la onda | 1571 rad/s; 62,5 m/s | 1571 rad/s; 62,5 m/s |
| 2022-23 | A4a | distancia focal; tamaño de la imagen | 0,03 m; −0,0054 m | 0,02998 m; −0,005352 m |
| 2022-23 | A5a | cantidad que queda | 3,9 | 3,905 |
| 2022-23 | B1a | velocidad orbital; periodo | 7070 m/s; 7083 s | 7071 m/s; 7082 s |
| 2022-23 | B2a | intensidad; potencia de la fuente | 1,990·10⁻⁷ W/m²; 2,250·10⁻⁵ W | 1,995·10⁻⁷ W/m²; 2,257·10⁻⁵ W |
| 2022-23 | B5a | constante de planck que sale de esas medidas | 6,660·10⁻³⁴ J·s | 6,678·10⁻³⁴ J·s |
| 2024-25 | 1a | masa del planeta; gravedad en la superficie | 1,660·10²² kg; 0,82 m/s² | 1,656·10²² kg; 0,8143 m/s² |
| 2024-25 | 2Ba | corriente máxima | 0,0236 A | 0,02356 A |
| 2024-25 | 2Bb | corriente máxima | 0,0471 A | 0,04712 A |
| 2024-25 | 3Aa | distancia que recorre la onda | 120 m | 120 m |
| 2024-25 | 4Aa | energía del fotón | 4,78 eV | 4,769 eV |
| 2024-25 | 4Ab | potencia de la fuente; energía en ese tiempo | 1,990·10⁻⁴ W; 0,358 J | 1,986·10⁻⁴ W; 0,3576 J |
| 2019-20 | A3a | potencial; campo | 0; 5,62·10⁴ N/C hacia +x | 0; 5,617·10⁴ N/C hacia +x |
| 2019-20 | A3b | potencial; campo | 0; 2,88·10⁴ N/C hacia +x | 0; 2,876·10⁴ N/C hacia +x |
| 2019-20 | A4a | ángulo con que sale; tiempo | 48,6°; 1,44·10⁻¹⁰ s | 48,59°; 1,444·10⁻¹⁰ s |
| 2019-20 | A4b | si el rayo sale | no, reflexión total | no, reflexión total |
| 2019-20 | B2b | fase inicial y ecuación | −3,09 rad; 0,0159·sen(6283t − 4,19x − 3,09) | −3,091 rad; 0,01592·sen(2000πt − 4πx/3 − 3,091) |
| 2020-21 | A2a | fase inicial y ecuación | −π/2; 0,02·sen(πt/2 − πx/4 − π/2) | la misma |
| 2020-21 | A2b | velocidad del punto | 0,022 m/s | 0,02221 m/s |
| 2022-23 | A2b | fase inicial y ecuación | 5π/6; 3·10⁻³·sen(500πt − 8πx + 5π/6) | la misma |
| 2022-23 | B4a | ángulos α y β | 27,48°; arcsen 0,892 | 27,48°; 63,17° |
| 2022-23 | B4b | ángulo a partir del cual sale | 40,39° | 40,35° |
| 2024-25 | 2Aa | campo | 1,73·10⁷ N/C hacia +y | 1,728·10⁷ N/C hacia +y |
| 2019-20 | A2a (parcial) | longitud de onda | 0,487 m | 0,4871 m |

En 2022-23 B4 el ángulo del prisma (60º) solo está en el dibujo: se ha escrito en el enunciado copiado, y es el único dato añadido.
En el parcial falta decir si la onda es longitudinal o transversal.

## Los que no sabe hacer desde el enunciado

- 2019-20: A5a, B3a, B5a, B5b.
- 2020-21: A3a, A3b, A4b, B1a, B1b, B2a, B2b, B3b, B4b, B5a, B5b.
- 2022-23: A3a, A3b, A4b, A5b, B1b, B2b, B3a, B3b, B5b.
- 2024-25: 1b, 2Ab, 3Ab, 3Ba, 3Bb, 3Bc, 4Ba, 4Bb.

Son sobre todo cargas colocadas en una figura o con letras, dos focos o dos órbitas que se comparan,
dibujos, demostraciones y datos que solo están en la figura. Que coincidan los de arriba no valida otros enunciados.
