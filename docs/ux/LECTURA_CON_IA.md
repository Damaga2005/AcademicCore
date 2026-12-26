# Segunda lectura de los enunciados, con la IA de este equipo

Estado a 2026-12-26: en la rama `ui/qml-base`, en Física, Matemáticas y Circuitos. Sin Ollama instalado la app no cambia en nada.

## Qué hace

- **Lee lo que la app no entiende.** Si las reglas (`physics_phrases*`, `statement_tools`, `circuit_told`) no reconocen un enunciado, lo intenta el modelo.
  Lo que sale se marca como leído por la IA y se pide que se compruebe.
- **Comprueba lo que sí entiende** (en Física y en Matemáticas). El modelo lee el enunciado sin ver la primera lectura y se comparan los resultados: «llega a lo mismo»,
  «entiende otra cosa» (y se puede ver la suya) o «no lo lee con seguridad». La respuesta de la app no espera a la IA ni cambia por ella.

## Qué no hace

**El modelo no calcula.** En Física y en Circuitos tampoco escribe números: elige dos veces de una lista cerrada:

1. el tema o la calculadora, entre los que tienen sitio, por sus unidades, para todas las cantidades del enunciado (14 como mucho);
2. qué variable o casilla es cada cantidad, cuáles dice el enunciado que valen cero y qué se pregunta.

Las cantidades las saca la app del texto y la cuenta la hace el motor, que la rechaza si faltan datos o no casan. Después lo lee otra vez con las listas en orden
contrario: si no coincide consigo mismo, no dice nada. Acertar por casualidad sigue siendo posible.

**En Matemáticas escribe la ecuación**, porque no hay lista de la que elegir. Por eso se revisa antes de resolverla: solo números, letras, sumas, productos, cuadrados y
cubos; ningún número que no esté en el enunciado (salvo palabras como «doble» y datos sabidos, como las 4 patas o los 180° de un triángulo); ningún dato sin usar; y la incógnita sin
despejar. Se pide dos veces, con una letra y con dos, y si no dan lo mismo no se dice nada. La ecuación la resuelve el motor.

## Piezas

| Qué | Dónde |
|---|---|
| Leer y comparar, sin red | `application/statement_ai.py` (Física), `application/statement_ai_tools.py` (las 214 calculadoras que se rellenan casilla a casilla), `application/statement_ai_equations.py` (Matemáticas) |
| Hablar con Ollama | `LocalReader`, en `infrastructure/llm.py`; solo con `127.0.0.1` o `localhost`: a otro equipo no se le manda nada |
| Esperar, cancelar y avisar | `ui/qml_second_reading.py`, `SecondNote.qml`, `BenchCircuit.qml` |
| Apagarla | Ajustes › Enunciados (`ai_read`), o `ACORE_AI_PROVIDER=none` |

Para usarla: instalar Ollama y `ollama pull qwen3:4b` (2,5 GB de descarga; con la app en marcha ocupó 5,8 GB de memoria). Otro modelo, con `ACORE_MODEL`.

## Medido

El 2026-12-26, con `qwen3:4b` en Ollama 0.40.26, en el contenedor de trabajo (4 núcleos). Los enunciados están escritos para esto, con respuesta hecha a mano; **no son
de exámenes oficiales** y son pocos: dicen por dónde va, no qué porcentaje acertará con los de cada uno.

| Qué se le da | Con respuesta | Bien | Mal | Calla | Sin respuesta posible |
|---|---|---|---|---|---|
| Física, enunciados no usados para ajustar nada, una lectura | 29 | 22 | 1 | 6 | 10 de 10 callados |
| Los mismos, exigiendo dos lecturas iguales (lo que hace la app) | 29 | 21 | 0 | 8 | (son menos que con una) |
| Electrónica, una lectura | 24 | 10 | 2 | 12 | 5 de 5 callados |
| Los mismos, dos lecturas iguales | 24 | 8 | 1 | 15 | 5 de 5 callados |
| Matemáticas, primera tanda, un planteamiento | 24 | 22 | 1 | 1 | 4 de 4 callados |
| Los mismos, dos planteamientos iguales (lo que hace la app) | 24 | 18 | 0 | 6 | 4 de 4 callados |
| Matemáticas, segunda tanda, dos planteamientos iguales | 23 medidos de 25 | 13 | 0 | 10 | **sin medir** (7) |

- El fallo que queda en electrónica: se pregunta por los huecos de un silicio con donadores y da los electrones, las dos veces.
- Matemáticas: la segunda tanda se cortó antes de acabar (el modelo dejó de contestar a tiempo con la máquina cargada): faltan 2 con respuesta y los 7 sin respuesta posible.
  De las dos tandas, las reglas de la app sin IA leían 4 de 24 y 6 de 25 cuando se escribieron. Unos 34 s de media por enunciado, con otras pruebas en marcha.
- Cada lectura doble tarda unos 43 s sin nada más en marcha en el equipo. Con tarjeta gráfica debería bajar mucho; no está probado.
- Un primer prototipo, con 44 enunciados que la app no entendía: de 28 con respuesta, 21 bien, 0 mal y 6 callados, más uno sin respuesta posible que contestó
  («una resistencia de 100 Ω con un condensador a 12 V»: 0,12 A). Se retocó mirando tres de ellos, así que no vale como medida limpia.
- El lector general sin IA que se probó antes y se descartó daba 142 mal de 780.
- `qwen3:8b` no cupo en 15 GB junto a otros modelos. Los demás modelos están sin medir.

Los programas de medida no están en el repositorio. Lo que sí: pruebas de todo lo que rodea al modelo, con uno falso (`tests/test_statement_ai.py`,
`tests/test_statement_ai_tools.py`, `tests/test_statement_ai_equations.py`, `tests/test_qml_second_reading.py`). Una prueba en verde ahí no dice nada de si un modelo real acierta.

## Falta

- Lógica digital y Señales: no la usan.
- Matemáticas: acabar la segunda tanda, y problemas que no son una ecuación (probabilidad, geometría con figura).
- En Circuitos solo lee lo que no se entiende; no comprueba lo que sí.
- Medirla con enunciados de exámenes oficiales, en Windows y con tarjeta gráfica.
- No sirve para problemas de varios pasos: elige un tema, no encadena dos.
