# Física: examen oficial de la UCM por la lectura de enunciados

Universidad Complutense de Madrid, prueba de acceso para mayores de 25 años, Física, modelo del año 2025, con soluciones publicadas:
<https://www.ucm.es/data/cont/docs/3-2022-11-05-FISICA%20nuevo.pdf> (consultado el 2026-12-25).

Prueba: `tests/test_physics_validacion_oficial_ucm_mayores25.py`. Se copia el enunciado tal cual y lo resuelve la app
(`physics_phrases` → `despeje_de_formulas`). Tolerancia del 1 % (constantes redondeadas en la solución); la fracción 0,28, a ±0,005.

| Apartado | Se pide | Respuesta oficial | Respuesta de la app | Resultado |
|---|---|---|---|---|
| A1a | masa del planeta y velocidad de escape | 3,77·10²³ kg; 4,78·10³ m/s | 3,771·10²³ kg; 4783 m/s | coincide |
| A1b | altura de la órbita y peso | 1,46·10⁷ m; 2080 N | 1,462·10⁷ m; 2080 N | coincide |
| A2a | velocidad máxima de un punto | 22,21 cm/s | 0,2221 m/s | coincide |
| A2b | periodo, longitud de onda y velocidad | √2 s; 40 cm; 28,28 cm/s | 1,414 s; 40 cm; 0,2828 m/s | coincide |
| A4a | frecuencia y longitud de onda en el medio | 7,5·10¹⁴ Hz; 3·10⁻⁷ m | 7,495·10¹⁴ Hz; 300 nm | coincide |
| A4b | índice y si hay reflexión total | 1,33; no | 1,333; no (el índice del medio es mayor que el del vacío) | coincide |
| A5a | trabajo de extracción | 1,68·10⁻¹⁹ J | 1,0424 eV | coincide |
| A5b | potencial de frenado | 2,5 V | 2,5 V | coincide |
| B2a | intensidad y nivel sonoro | 2,2·10⁻⁶ W/m²; 63,44 dB | 2,21·10⁻⁶ W/m²; 63,44 dB | coincide |
| B2b | nivel con 6 perros | 71,2 dB | 71,23 dB | coincide |
| B1a | energía potencial gravitatoria y trabajo al separar a 80 cm | −1,334·10⁻⁹ J; −6,67·10⁻¹⁰ J | −1,335·10⁻⁹ J; −6,674·10⁻¹⁰ J | coincide |
| B1b | punto de equilibrio gravitatorio entre m₁ y m₂ a 80 cm | 0,591 m de m₁ | 0,591 m de m₁ | coincide |
| B4a | tamaño de la imagen tras dos lentes convergentes iguales | 10 cm (0,10 m) | 0,10 m | coincide |
| B5a | constante, vida media y fracción a las 24 h | 5,25·10⁻² 1/h; 19 h; 0,28 | 1,459·10⁻⁵ 1/s; 19,04 h; 0,2836 | coincide |
| B5b | tiempo para la mitad y tanto por ciento | 13,2 h; 28 % | 13,2 h; 0,2836 | coincide |
| A3a, A3b, B3a, B3b, B4b | — | — | no propone nada | no soportado |

20 apartados: 15 coinciden, 0 parciales, 0 no coinciden, 5 no soportados por este camino (actualizado 2026-12-27; verificación local, CI remota no ejecutada). Otras piezas del laboratorio cubren partes de esos 5 (`pendulo_electrostatico` en `formulas_de_problemas_de_examen.py` y el trazado de rayos de `dos_lentes_iguales` en `physics_sketches_topics.py` para B4b), pero los enunciados A3a, A3b, B3a, B3b dependen de la figura impresa del examen. Que coincidan estos quince no valida otros enunciados.
