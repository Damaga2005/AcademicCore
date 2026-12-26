# Física: seis exámenes de acceso de Madrid por la lectura de enunciados

Universidades Públicas de la Comunidad de Madrid, prueba de acceso, Física, con soluciones publicadas por la UCM (consultados el
2026-12-25): [2019-20](https://www.ucm.es/file/fisica-2), [2020-21](https://www.ucm.es/file/fisica-5),
[2022-23](https://www.ucm.es/file/fisica-12), [2024-25](https://www.ucm.es/file/fisica-18), y otro de cada uno de esos dos cursos,
[2022-23 bis](https://www.ucm.es/file/fisica-9) y [2024-25 bis](https://www.ucm.es/file/fisica-19).

Pruebas: `tests/test_physics_validacion_oficial_evau_madrid.py` y, los dos últimos, `tests/test_physics_validacion_oficial_evau_madrid_23_25.py`. Se copia el enunciado tal cual y lo resuelve la app (`physics_phrases` →
`despeje_de_formulas`, `ecuacion_de_onda`, `potencial_sistema_carregues_puntuals` y `cuerpos_en_el_plano`). Tolerancia del 1 % (soluciones a tres cifras y constantes redondeadas); en 2020-21 A5a y 2022-23 bis A5a, del 2 % para la energía
cinética, porque la solución resta dos números ya redondeados.

## Cuántos leía antes de tocar nada y cuántos lee ahora

| Curso | Apartados | Primera pasada | Ahora: coinciden | Parciales | No coinciden | No soportados |
|---|---|---|---|---|---|---|
| 2019-20 | 20 | 0 | 19 | 1 | 0 | 0 |
| 2020-21 | 20 | 0 bien, **1 mal** | 15 | 0 | 0 | 5 |
| 2022-23 | 20 | 1 bien, **3 mal** | 14 | 0 | 0 | 6 |
| 2024-25 | 15 | 0 | 11 | 0 | 0 | 4 |
| 2022-23 bis | 20 | 1 bien, y en 2 se decía «no hay solución» sin ser verdad | 15 | 2 | 0 | 3 |
| 2024-25 bis | 19 | 0 bien, **1 mal** | 14 | 0 | 0 | 5 |
| Total | 114 | 2 bien, 5 mal, 2 falsos «no hay solución» | 88 | 3 | 0 | 23 |

La primera pasada de cada examen se hizo con la app ya ampliada con los exámenes anteriores a él (2022-23 y 2024-25, a la vez; sus enunciados
ya se habían leído al ampliarla con el segundo, aunque no se usaron; los dos «bis», también a la vez y sin leerlos antes). **Es el número
que dice cómo iría un examen nuevo: casi nada.** La columna «ahora» no lo dice, porque las reglas se ampliaron mirando estos enunciados.

Las cinco respuestas equivocadas venían de leer una cantidad como otra cosa (la distancia a la pantalla como distancia a la lente; el radio
de una trayectoria como longitud de onda; el lado de una espira cuadrada como su radio) o de contestar algo que no se preguntaba. Ahora se contesta bien, y si junto a lo que se entiende se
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
| 2019-20 | A5a | constante radiactiva; masa del isótopo | 2,64·10⁻⁶ 1/s; 8,54·10⁻¹² kg | 2,639·10⁻⁶ 1/s; 8,537·10⁻¹² kg |
| 2020-21 | B2a | número de fuentes iguales; cuántas hacen falta para llegar a ese nivel | 100; 100 | 100; 100 |
| 2022-23 | B1b | distancia al primero | 3,46·10⁸ m | 3,456·10⁸ m |
| 2022-23 | B2b | distancia de todas al otro sitio | 291,3 m | 291,5 m |
| 2022-23 | B3a | aceleración | 2,41·10¹⁰ m/s² | 2,412·10¹⁰ m/s² |
| 2019-20 | A2a (parcial) | longitud de onda | 0,487 m | 0,4871 m |

| 2019-20 | B3a | flujo; fuerza electromotriz | 1,66·10⁻⁶ Wb; −4,75·10⁻⁴ V | 1,663·10⁻⁶ Wb; −4,75·10⁻⁴ V |
| 2019-20 | B5a | frecuencia y longitud de onda del fotón | 6,66·10¹⁴ Hz; 450 nm | 6,674·10¹⁴ Hz; 449,2 nm |
| 2019-20 | B5b | longitud de onda; potencia del láser | 600 nm; 6,62·10⁻³ W | 599 nm; 6,633·10⁻³ W |
| 2020-21 | B1a | masa de la otra estrella | 2,39·10³⁰ kg | 2,389·10³⁰ kg |
| 2020-21 | B1b | energía mecánica del exoplaneta | −9,85·10³⁸ J | −9,851·10³⁸ J |
| 2020-21 | B3b | fuerza electromotriz en la espira de dentro | 1,59·10⁻³ V | 1,6·10⁻³ V |
| 2020-21 | B4b | radio del objeto opaco | 3,42 m | 3,421 m |
| 2020-21 | B5b | energía que recibe la persona | 5760 J | 5571 J |
| 2024-25 | 1b | energía mecánica; velocidad en el perihelio | −1,11·10²⁹ J; 6,1·10³ m/s | −1,114·10²⁹ J; 6102 m/s |
| 2024-25 | 3Ab | potencia; nivel en el barco B | 0,543 W; 56,17 dB | 0,5429 W; 56,17 dB |
| 2024-25 | 4Ba | actividad | 2,53·10⁶ Bq | 2,532·10⁶ Bq |
| 2024-25 | 4Bb | edad de los sedimentos | 7,31·10¹² s | 7,315·10¹² s |

En 2020-21 B5b la tolerancia es del 4 %: la solución resta 2,66·10¹⁸ − 2,648·10¹⁸, ya redondeados, y sigue con 1,2·10¹⁶
desintegraciones; sin redondear son 1,16·10¹⁶.

En 2022-23 B4 el ángulo del prisma (60º) solo está en el dibujo: se ha escrito en el enunciado copiado, y es el único dato añadido.
En el parcial falta decir si la onda es longitudinal o transversal.

### Los dos exámenes «bis»

| Curso | Apartado | Se pide | Respuesta oficial | Respuesta de la app |
|---|---|---|---|---|
| 2022-23 | A1a | altura sobre la superficie | 5,01·10⁵ m | 5,025·10⁵ m |
| 2022-23 | A1b | masa del satélite | 6186 kg | 6183 kg |
| 2022-23 | A2a | longitud de onda; fase inicial | 4 m; π/4 con el coseno, que es 3π/4 con el seno | 4 m; 2,356 rad |
| 2022-23 | A2b | velocidad máxima de un punto; aceleración máxima de un punto | 0,79 m/s; 24,67 m/s² | 0,7854 m/s; 24,67 m/s² |
| 2022-23 | A3a | lado, si la espira es cuadrada; flujo por espira según el tiempo | 0,2 m; 1,6·10⁻²·cos(4πt) Wb | 0,2 m; Φ(t) = 0,016·cos(4π·t) Wb |
| 2022-23 | A3b | fuerza electromotriz según el tiempo; fuerza electromotriz en ese tiempo | 0,2·sen(4πt) V; 0 V | ε(t) = 0,2011·sen(4π·t) V; 0 V |
| 2022-23 | A5a | energía cinética máxima | 0,47 eV | 0,4783 eV |
| 2022-23 | A5b | frecuencia de la luz | 1,37·10¹⁵ Hz | 1,365·10¹⁵ Hz |
| 2022-23 | B1a | campo gravitatorio en el punto | (0,0002; 0,000267; 0) m/s² | (0,000200229; 0,000266972; 0) m/s² |
| 2022-23 | B1b | distancia máxima | 0,16 m | 0,1599 m |
| 2022-23 | B2a | potencia de cada una | 0,0126 W | 0,01257 W |
| 2022-23 | B2b | distancia de todas al otro sitio | 4 m | 4,014 m |
| 2022-23 | B3a | trabajo que hace el campo | 0,00975 J | 0,009736 J |
| 2022-23 | B5a | constante radiactiva; actividad | 2,1·10⁻⁶ 1/s; 5,69·10¹² Bq | 2,1·10⁻⁶ 1/s; 5,697·10¹² Bq |
| 2022-23 | B5b | masa del isótopo | 1,05·10⁻¹⁵ kg | 1,053·10⁻¹⁵ kg |
| 2024-25 | 1a | periodo de semidesintegración; actividad al principio | 1,497·10⁴ s; 7,05·10¹³ Bq | 1,497·10⁴ s; 7,05·10¹³ Bq |
| 2024-25 | 1b | masa del isótopo al principio | 2,5·10⁻⁷ kg | 2,501·10⁻⁷ kg |
| 2024-25 | 2Ba | campo gravitatorio en el punto | (−2,8·10⁻¹⁰; 0; 0) m/s² | (−2,80321·10⁻¹⁰; 0; 0) m/s² |
| 2024-25 | 2Bb | punto donde se compensan | (2; 0; 0) m | (2; 0; 0) m |
| 2024-25 | 2Bc | trabajo que hace el campo | −1·10⁻¹¹ J | −1,001·10⁻¹¹ J |
| 2024-25 | 3Aa | carga que falta | −3,95·10⁻⁶ C | −3,953·10⁻⁶ C |
| 2024-25 | 3Ba | flujo a través de toda la bobina; fuerza electromotriz en ese tiempo; corriente en ese tiempo | 0,00677 Wb; 6,77 V; 0,34 A | 0,006767 Wb; 6,767 V; 0,3383 A |
| 2024-25 | 3Bb | velocidad angular, si se pone a girar con el campo que queda | 40,17 rad/s | 40,17 rad/s |
| 2024-25 | 4Aa | potencia de la fuente | 0,00283 W | 0,002827 W |
| 2024-25 | 4Ab | potencia que llega a esa superficie | 2·10⁻¹⁴ W | 2·10⁻¹⁴ W |
| 2024-25 | 4Ac | número de fuentes iguales; cuántas caben enteras sin pasar de ese nivel | 3,5; 3 | 3,514; 3 |
| 2024-25 | 4Ba | longitud de onda en el medio del que viene; longitud de onda en la lámina | 322,2 nm; 276,5 nm | 322 nm; 276,3 nm |
| 2024-25 | 4Bb | espesor de la lámina; tiempo que tarda en cruzarla | 0,0302 m; 1,88·10⁻¹⁰ s | 0,03025 m; 1,875·10⁻¹⁰ s |
| 2024-25 | 4Bc | ángulo de incidencia desde el que ya no sale | 48,75 ° | 48,75 ° |
| 2022-23 | A4a (parcial) | distancia focal, positiva si es convergente | 0,09 m | 0,09 m |
| 2022-23 | A4b (parcial) | aumento en el segundo sitio | −1 | −1 |

En los dos parciales la solución dibuja además la marcha de los rayos, y la app no la dibuja.

## Los que no sabe hacer desde el enunciado

- 2020-21: A3a, A3b, A4b, B2b, B5a. En B2b se dejan de oír «las fuentes», que son las 100 que salen en el apartado a): el apartado b) no lo dice.
- 2022-23: A3a, A3b, A4b, A5b, B3b, B5b.
- 2024-25: 2Ab, 3Ba, 3Bb, 3Bc.
- 2022-23 bis: B3b, B4a, B4b.
- 2024-25 bis: 3Ab, 3Ac, y los tres de 2A. En 2A el periodo que da el enunciado (3,43 h) no es el que tiene esa órbita con los otros datos
  (unas 6,07 h); la solución no lo usa. La app dice que los datos se contradicen y cuáles, pero no contesta: cuentan como no resueltos.

Son sobre todo cargas colocadas en una figura o con letras, dos focos o dos órbitas que se comparan,
dibujos, demostraciones y datos que solo están en la figura. Que coincidan los de arriba no valida otros enunciados.
