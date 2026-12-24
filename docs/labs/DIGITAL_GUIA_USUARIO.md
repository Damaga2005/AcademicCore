# Diseño digital: guía de usuario

> Esta guía describe la página de la **ventana antigua**, que es la que abre el programa. La app nueva (QML) tiene más apartados y aún no tiene guía: ver [`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md), § 3.

Esta guía explica cómo se usa la página «Lógica digital» de AcademicCore. La documentación
técnica (alcance, motores, pruebas, lo que está y no está verificado) está en
`DIGITAL_DESIGN_LAB.md` y en las matrices `DIGITAL_DL*_MATRIX.md`.

> **Cómo se mantiene al día.** La prueba `tests/test_dl13_guia_usuario.py` comprueba tres cosas:
> - cada texto entre comillas angulares («…») de esta guía es el texto o el nombre accesible de
>   un control de la página;
> - cada número de la tabla de límites es el valor de la constante del código que se indica;
> - las teclas y atajos de §3 son los que registra el editor.
>
> Si cambia la interfaz o un límite, la prueba falla hasta que se actualiza la guía. Que los
> controles **existan** no demuestra que la explicación sea completa: esta guía no cubre cada
> calculadora ni cada opción.

## 1. La página y sus pestañas

En la barra lateral, «Lógica digital» abre la página del laboratorio. Tiene doce pestañas:

| Pestaña | Para qué sirve |
|---|---|
| «Captura» | Analizador lógico: elige un «Circuito», asigna sondas a nodos y pulsa «Capturar». La traza se guarda, se carga y se repite («Guardar traza…», «Cargar traza…», «Repetir traza», «Verificar repetición»). |
| «Editor de circuito» | Dibujar el circuito con puertas, biestables y bloques; probarlo en vivo (§3). |
| «Tabla de verdad» | Escribe una expresión o `F(A,B,C) = Σm(1,2,4,7) + d(0)` y pulsa «Generar». «Desde el circuito» la saca del editor. Un clic en la salida la cambia (0 → 1 → X → 0). |
| «Álgebra» | Simplificación con los pasos y la ley de cada uno (§4). |
| «Karnaugh y síntesis» | Mapa, todas las soluciones mínimas, tus grupos, síntesis en puertas y varias salidas a la vez (§5). |
| «Comprobación» | Subpestañas «Equivalencia», «Banco de pruebas», «Aserciones», «Testabilidad» y «Temporización». |
| «Paso a paso» | «Simular paso a paso» el circuito del editor y recorrer los eventos hacia delante y hacia atrás, con la causa de cada cambio. |
| «Calculadoras» | Bases, códigos, aritmética de enteros… con los pasos («Muéstrame por qué»); el resultado se puede «Enviar al circuito» o «Enviar al álgebra». |
| «Secuencial» | Diagramas de estados y subpestañas «Tabla», «Minimización», «Síntesis», «Simulación», «Equivalencia» y «Bloques». |
| «Importar / Exportar» | Leer BLIF, PLA o CSV («Vista previa», «Importar», «Al editor») y exportar el esquema (con el estilo de símbolos elegido en el editor, IEC o ANSI) y los informes. |
| «Desde imagen» | Leer una expresión, una tabla, un mapa de Karnaugh o un esquema de puertas de una imagen (§6). |
| «Ejercicios y proyectos» | Ejercicios generados o del banco, corrección con contraejemplo, y proyectos con versiones. |

Los errores de lectura («no entiendo esta expresión») se escriben en la línea de estado de cada
pestaña, en español; no salen ventanas emergentes.

## 2. Escribir funciones

Las pestañas que piden una función aceptan:
- una expresión: `A'BC + AB'C`, `A·B + C`, `(A+B)(A'+C)`; la negación con `'`;
- la forma de minitérminos: `F(A,B,C,D) = Σm(4,8,10,11,12,15) + d(9,14)`; `d(…)` son las
  indiferencias.

## 3. El editor de circuito

### Colocar y cablear

Con el ratón se colocan piezas, se arrastra para mover y se tira cable de pin a pin. Con el
teclado, cada herramienta tiene una tecla:

| Tecla | Herramienta |
|---|---|
| **V** | mover / seleccionar |
| **W** | cable |
| **I** | entrada |
| **Q** | salida |
| **A** | puerta AND |
| **O** | puerta OR |
| **N** | puerta NOT |
| **X** | puerta XOR |
| **L** | etiqueta |
| **T** | nota |

Solo con teclado:
- sin nada elegido, las flechas mueven un cursor de rejilla e **Intro** coloca allí la
  herramienta;
- **Tab** recorre los elementos;
- con la herramienta cable, **Intro** fija como origen el elemento elegido, y una cifra del
  **1** al **9** lo conecta a ese pin del elemento que elijas después.

Más teclas:
- **Supr** borra y **Esc** cancela; **R** gira y **M** voltea;
- las flechas mueven lo elegido (con **Mayús**, de cinco en cinco);
- **F** encaja el circuito en la ventana; **+** y **-** acercan y alejan.

Atajos:
- **Ctrl+Z** deshacer y **Ctrl+Y** rehacer;
- **Ctrl+C**, **Ctrl+X** y **Ctrl+V** copiar, cortar y pegar; **Ctrl+A** seleccionar todo;
- **F2** renombrar lo elegido;
- **/** buscar una pieza por nombre;
- **Ctrl+Mayús+D** abrir la descripción textual (más abajo).

Encima del lienzo están:
- «Rejilla» y el estilo de símbolos «IEC 60617» o «ANSI/IEEE»;
- la «Galería…» de ejemplos;
- «Abrir…» y «Guardar…»;
- «Usar en el analizador», que valida el circuito y lo añade a la lista «Circuito» de «Captura».

La pestaña lateral «Reglas» revisa el circuito (entradas al aire, salidas en conflicto…) y
muchos avisos se corrigen con «Arreglar».

### Probar en vivo

Pulsa «En vivo».
- Un clic en una entrada cambia su valor; **Mayús** + clic es un pulsador: cambia y vuelve solo.
- «Reiniciar» devuelve los biestables a su valor inicial.

Los cuatro valores se distinguen **sin depender del color**:

| Valor | Cómo se dibuja el cable |
|---|---|
| 1 | trazo grueso |
| 0 | trazo fino |
| X (desconocido) | raya y punto |
| Z (alta impedancia) | raya |

Además, el valor se escribe junto a cada pin.

### Descripción textual (lectores de pantalla)

La pestaña lateral «Descripción», o **Ctrl+Mayús+D**, da el circuito en texto: cada elemento
con sus entradas y de dónde vienen, y sus salidas. En vivo dice además lo que vale cada señal.
El lienzo tiene un resumen como descripción accesible.

## 4. Álgebra

1. Escribe la expresión, elige suma de productos o producto de sumas y pulsa «Simplificar».
2. Recorre los pasos con «Paso anterior» y «Paso siguiente»; cada paso dice qué ley se aplicó.
   «Muéstrame por qué» lo explica.
3. En «Comprueba tu paso» escribe tú la siguiente expresión (y, si quieres, la ley) y pulsa
   «Comprobar»: si no es equivalente, te da un contraejemplo.

**Cálculos largos.** Si el cálculo tarda más de 300 ms aparece «Calculando…» con el número de
pasos hechos y un botón «Cancelar». Mientras tanto la ventana sigue respondiendo.

**Límite conocido.** Con muchas variables (probado con 8) el álgebra termina en unos segundos,
pero el resultado es una expresión **reducida, no necesariamente mínima**. En un caso de prueba
quedan 374 literales cuando el mínimo es 297. Para el mínimo, usa «Karnaugh y síntesis».

## 5. Karnaugh y síntesis

1. Escribe la función, elige agrupar unos o ceros y el criterio de coste, y pulsa «Resolver».
   - Se dibuja el mapa con los grupos de una solución.
   - Se listan **todas** las soluciones mínimas.
   - Se explica el método (Quine-McCluskey y Petrick).
2. «Tus grupos»: escribe tus grupos, celdas separadas por comas y grupos por `;` (`0,1,4,5; 3,7`).
   Pulsa «Revisar mis grupos» y recibirás el diagnóstico de cada uno.
3. «Síntesis»: AND-OR, OR-AND, solo NAND o solo NOR, con fan-in opcional. Pulsa «Sintetizar» y
   después «Abrir en el editor».
4. «Multisalida»: varias funciones, una por línea y con las mismas variables. Pulsa
   «Minimizar juntas» para compartir términos.
5. «Otras realizaciones»: la función con multiplexores y otros bloques.

«Resolver», «Revisar mis grupos», «Sintetizar», «Minimizar juntas» y «Calcular» van en segundo plano, igual que el álgebra. Pasados
300 ms se ve el avance y aparece «Cancelar». Solo hay un cálculo a la vez.

**Límite conocido.** Hasta 12 variables se aceptan. Con 10 variables y muchos implicantes, la
búsqueda del mínimo puede tardar más de 10 s o pasar del presupuesto de nodos. En 8
funciones de 10 variables al azar que se midieron, 7 se certificaron (6 en 1-2 s y una en
unos 17 s) y 1 no (a los 7 s). Sin certificado, el resultado se da con este sello:
«Verificada · ⚠ no certificada como mínima».

Si tienes `scipy` instalado (`pip install scipy`), la aplicación usa además su solver de
programación lineal entera (HiGHS) para estos casos difíciles: en esas 8 funciones, todas
quedan certificadas en menos de 5 s. Cuando el mínimo lo demuestra HiGHS y no la búsqueda
propia, el sello lo dice y se lista una sola solución (puede haber más con el mismo coste).
Sin `scipy`, todo funciona como arriba.

## 6. Desde imagen

1. Abre, pega o arrastra una imagen y elige qué contiene: expresión, tabla de verdad, mapa de
   Karnaugh o esquema de puertas.
2. Si la foto está torcida, usa «Proponer esquinas» o «Esquinas», y después «Enderezar» y
   «Recortar».
3. Pulsa «Leer». Va en segundo plano y se puede «Cancelar».
4. El resultado es un **borrador** marcado «Reconocido automáticamente — revisa». Corrígelo si
   hace falta.
5. Opcionalmente, «Comparar» con el enunciado.
6. Envíalo con «Al Álgebra», «A Karnaugh» o «Al editor».

Todo se hace en el ordenador, sin enviar la imagen a ningún servicio. La lectura **puede
equivocarse**: revisa siempre el borrador.

Nada se simula ni se calcula con lo leído hasta que pulsas uno de esos tres botones: lo que se
envía es lo que hay en el borrador, con tus correcciones.

**Esquema de puertas.** Se leen dos estilos de símbolos:
- en **rectángulos** (norma IEC: `&`, `≥1`, `=1`, `1`, con la burbuja de negación a la
  salida) con las entradas y salidas con su nombre recuadrado, como los que exporta esta
  aplicación;
- de **forma distintiva** (norma ANSI, la de muchos libros: AND en «D», OR en escudo, XOR con
  el arco detrás, NOT en triángulo, burbuja a la salida), con los nombres sueltos al lado del
  extremo del cable. Un nombre con una raya encima (`Ā`) se lee como `NOT(A)` y se avisa.

Las puertas tienen que estar dibujadas de izquierda a derecha (entradas a la izquierda). Una
forma que no se entiende, o algo a la salida que podría ser una burbuja, hace fallar la
lectura con el motivo, en lugar de adivinar. El borrador es una lista, una puerta por línea y
después cada salida:

```
G1 = NAND(A, B)
Y = G1
```

Corrígela si hace falta (tipo de puerta, entradas, nombres). Con varias salidas, elige cuál
se envía al Álgebra o a Karnaugh. «Al editor» abre el circuito **con las mismas puertas**. Un
nombre leído con poca seguridad sale en ámbar; un nombre que no vale como variable
(`in1`) se cambia por una letra en la expresión y se avisa.

**Exactitud medida** (detalle en `DIGITAL_DL11_MATRIX.md` §1.2 y §3):
- en 40 expresiones impresas y fotografiadas de forma sintética, preparadas con las esquinas
  propuestas, 31 se leen exactas y 9 salen marcadas para revisar;
- las tablas de verdad fotografiadas casi nunca se leen bien (salen marcadas);
- en 240 lecturas sintéticas, ninguna salió equivocada sin marca;
- en ejercicios resueltos de MIT 6.004, 20 lecturas coinciden con lo impreso, 2 discrepan y
  6 no se leen;
- mapas de Karnaugh impresos: de 18 exámenes resueltos de UW CSE 369 (mapas de 4 variables
  con los nombres en corchetes), la primera vez, sin ajustar nada, 16 dieron la respuesta
  oficial y 2 fallaron con el motivo; después de arreglarlo, los 18 la dan. De los 8 mapas de
  MIT 6.004 y su guía, coinciden los 8 (2 de ellos solo en las celdas que cuentan: la misma
  función salvo donde la propia guía se contradice o hay indiferentes) (`DIGITAL_DL11_MATRIX.md`
  §3.2, §3.8);
- tablas de verdad con nombres de varias letras o con subíndice (`PS`, `In₁`): los nombres se
  cambian por letras (te lo dice el aviso) y la tabla sale para revisar; en 17 tablas de
  exámenes resueltos de UW CSE 369, la primera vez no se leyó ninguna (fallaron con el motivo);
  ajustada la lectura con ellas, las 17 dan la respuesta oficial (`DIGITAL_DL11_MATRIX.md` §3.9);
- exámenes resueltos de Georgia Tech ECE 2020 (otra universidad, cinco profesores): 25
  expresiones, 11 tablas y 6 mapas. La primera vez no coincidió ninguno; ajustada la lectura con
  ellos (el punto `·` del AND, barras pegadas a la letra, subíndices del nombre como `Out_X`,
  tablas sin marco de fuera, mapas rotulados con llaves `B̄`/`B`), 37 dan la respuesta oficial,
  3 la dan mal pero salen marcadas para revisar y 2 no se leen (`DIGITAL_DL11_MATRIX.md` §3.10).
  Un subíndice dentro de la expresión (`Gₙ₊₁`) no se lee. Con 4 casos nuevos que no se usaron
  para ajustar (otra vez Georgia Tech y la Universidad de Toronto), ninguno salió bien la
  primera vez: 3 no se leían (mapas con cabeceras `C̄D̄` o nombres en minúscula, un esquema) y
  1 salía mal pero marcado (§3.11); después se ajustó la lectura con ellos y ahora se leen los
  4. Con otros 12 casos nuevos sin ajustar (Georgia Tech, Toronto y UC San Diego), solo 1 sale
  bien: las funciones escritas como `Σm(…)`, el `⊕`, los decodificadores dibujados en un esquema
  y los mapas de Toronto 2006 no se leían (fallaban con el motivo) y una expresión con `⊕` salía
  mal pero marcada (§3.12). Después se ajustó la lectura con esos 12 y ahora se leen 9: se
  admiten las listas `F(A,B,C) = Σm(…) + d(…)` y `ΠM(…)` (aunque el OCR no lea el `Σ`), el `⊕`,
  mapas con rótulos `X₁X₂`, raya en diagonal en la esquina, un código `00/01/11/10` mal leído
  (se deduce el que falta) y mapas que solo escriben los unos (los huecos se toman como 0). Todo
  eso sale **marcado para revisar**, y no se ha medido todavía con exámenes nuevos. Siguen sin
  leerse los decodificadores en un esquema, y la `x` cursiva de los PDF hechos con LaTeX se lee
  mal (sale marcada). Con otros 12 casos nuevos sin ajustar (KFUPM y LSU), salen bien 2: la
  letra cursiva (LaTeX, Times), los mapas de rejilla muy fina o sin los números de filas y
  columnas y un esquema de trazo muy fino no se leen o salen mal, y **una expresión salió mal
  sin marcar** (una `c` cursiva leída `E`): fíjate sobre todo en que las letras leídas sean las
  de tu enunciado (§3.13). Después se ajustó la lectura con esos 12: ahora salen bien 8 y esa
  expresión sigue mal leída, pero ya sale marcada. Con 19 casos más de KTH IE1204 sin ajustar
  salían bien 2; tras ajustar con ellos se leen 16: mapas dibujados como tabla con `AB 00` en
  cada celda de cabecera, tablas y esquemas hechos con Logisim (el nombre de cada entrada va
  encima de su caja `x1`). Un **multiplexor de 2 entradas** dibujado como en Logisim (un
  trapecio con `MUX`) se lee como puertas suponiendo la entrada 0 arriba, y el aviso te pide
  comprobar ese orden; otros multiplexores y decodificadores no se leen: el aviso lo dice
  (§3.14). Las expresiones escritas con `∧ ∨ ¬` se leen por la forma de esos signos y siempre
  salen marcadas; un esquema sin nombre en la salida la llama `Y` y lo avisa. Con 31 casos más
  de otros tres cursos, sin ajustar, salían bien 5, **3 expresiones salieron mal sin marcar**
  y una imagen hizo fallar la lectura; tras ajustar con ellos salen bien 22 (§3.15). Desde el
  2026-12-12 un esquema también puede tener **latches** (puertas en lazo, por ejemplo dos NOR
  cruzadas), **biestables** D, T, JK o SR (una caja con `D`, `Q` y el triángulo del reloj, o con
  el nombre `DFF` como los exporta el editor) y **multiplexores de 4 u 8 entradas** con `MUX`:
  la lectura da las ecuaciones de estado siguiente (`Q⁺ = …`) y sale siempre marcada. Con
  memoria, la salida no es una función de las entradas: «Comparar», «Al Álgebra» y
  «A Karnaugh» te lo dicen con las ecuaciones; «Al editor» sí funciona (salvo el latch D por nivel,
  que el editor no tiene). Ojo: de 6 esquemas secuenciales resueltos de otros cursos **no se
  leyó ninguno** (cables cruzados en diagonal, una puerta girada, trazo muy fino; fallan con el
  motivo) (§3.16). Desde el mismo día el lector entiende también: entradas asíncronas de un
  biestable (PRE' y CLR', o SET y RESET, como cables que llegan a la caja por arriba o por
  abajo, con o sin burbuja), entradas fijas a «0» o «1», multiplexores sin la palabra `MUX`
  si llevan escritos los números de sus entradas, y decodificadores 1:2, 2:4 y 3:8 (sin
  habilitación). Cuando el dibujo dice el orden de los pines (números del multiplexor, `S0`/`S1`,
  la posición de cada nombre en la caja) lo usa y lo dice; si no, avisa de que supone el orden
  habitual. Si el esquema tiene un lazo de puertas, la lectura avisa además de carreras,
  oscilaciones y azares al cambiar una o dos entradas, suponiendo cualquier retardo en las
  puertas (no mide tiempos). De 6 ejercicios resueltos con estos bloques, buscados después, se
  lee bien 1, y solo tras ajustar el lector con él (§3.17). Cuenta con revisar lo leído;
- esquemas: en 30 esquemas exportados por la aplicación (sin el diseño incrustado), a su
  tamaño normal se leen bien los 30; a otros tamaños, entre un tercio y dos tercios, y los
  demás fallan o salen marcados. Con símbolos ANSI, a los distintos tamaños se leen bien
  entre 9 y 29 de 30. Ninguno salió equivocado sin marca. De los dos esquemas resueltos de
  MIT 6.004 (ANSI), uno coincide con la solución y el otro da la función buena pero lee mal el
  nombre de una entrada (sale marcado). De 18 exámenes resueltos de otra universidad (UW CSE
  369, ANSI), leídos de la página entera (la aplicación busca ella misma el dibujo), los 18
  coinciden con la solución; el lector se ajustó con ellos. De dos exámenes de otras dos
  universidades, que no se usaron para ajustar, ninguno se lee (fallan con el motivo). Si en
  la imagen hay más de un dibujo con puertas, recórtala: no se adivina cuál es. Cuatro fotos de circuitos dibujados a mano no se leyeron (fallan con el motivo). Se admiten burbujas en las entradas de una puerta (`DIGITAL_DL11_MATRIX.md`
  §1.4, §1.6, §3.3, §3.4, §3.5, §3.6).

## 7. Números y región

Los tiempos de «Captura» (eje, tabla de transiciones) y de la onda de cinco valores se escriben
con los separadores de la región del sistema: en español, «0,5» y «12.345». Se escriben exactos,
sin redondear.

En todas las calculadoras, el resultado, los pasos, los avisos y los mensajes de error salen
del catálogo y llevan los separadores de la región: `0,1000000014…`, `4,166666… ns`,
`65.536`. La notación no cambia: cifras en otra base (`0.0(0011)`), patrones, bits y
fracciones (`9/25`). Los pasos de la síntesis NAND/NOR del convertidor siguen en español.

Lo mismo en los informes de temporización de la pestaña «Bloques» (red de un reloj, con fases
y la del lienzo) y en sus errores: `Periodo mínimo: 7,75`. La probabilidad y el MTBF del
sincronizador de ese informe van en notación científica con la coma en la mantisa
(`6,1705E-6`), igual que en las calculadoras de MTBF, salidas posibles del sincronizador y
resolución en tiempo continuo. En las listas de instantes y de flancos, con la coma decimal
los números se separan con punto y coma (`Flancos en 12,5; 25,0; 37,5`), como se escriben al
entrar.

También los informes de la pestaña de máquinas de estados (diagnóstico del diagrama,
minimización, síntesis, simulación, equivalencia) y los de «Bloques» (contador asíncrono,
memorias, FIFO, tablas de biestables, maestro-esclavo), con sus errores: `tpd = 1,5`,
`16.777.216 palabras`. Las filas de las tablas (estados, códigos, bits) son notación y no
cambian; sus cabeceras sí salen del catálogo.

Los mensajes del resto de la página (álgebra, Karnaugh, comprobación del esquema y del
diseño, MSI, lectura de imágenes, ejercicios) también salen del catálogo; sus números van con
la región cuando el motor los da como número (no cuando son un valor que escribiste o un
código).

Las explicaciones de «Muéstrame por qué» también, con el nombre de la ley de cada paso del
álgebra (también cuando va dentro de la frase del paso) y sus notas; las líneas que son
notación (sumas en columna, Gray, BCD) no cambian. También la explicación de la captura del
analizador lógico, con los instantes escritos con la región.

Los informes (Markdown, LaTeX, PDF) y la exportación del paso a paso se guardan en el idioma en
uso y con la coma de la región. VCD, BLIF y PLA son formatos de otras herramientas y no llevan
texto para leer: no cambian. Los valores que escribiste entre comillas se muestran
tal como los escribiste.

**En inglés.** En Ajustes generales, elige English en el idioma de la página digital y vuelve a
abrir la aplicación. También se puede con la variable de entorno `ACORE_IDIOMA_DIGITAL=en`,
que manda sobre el ajuste. Salen en inglés las pestañas, botones, mensajes de los motores, explicaciones
de «Muéstrame por qué», informes y la ayuda de los componentes MSI. Lo que escribes tú y lo que leen los motores
no cambia: la sintaxis de las listas y opciones (`sí`/`no`, `asc`/`desc`, `subida`/`bajada`,
`par`/`impar`) y los nombres de los campos JSON siguen en español. El nombre de la página en
la barra lateral, el título del estado y el botón de más acciones también cambian de idioma.
Los mensajes de error
técnicos que guarda una captura del analizador para otros programas siguen en inglés en los
dos idiomas; la página los muestra traducidos. Sin elegir nada, la página sale en español.

«Copiar» y «Copiar historial» de las calculadoras copian lo que se ve, con la coma de la
región. Pegado en un campo de un número, vale igual (la coma se acepta al escribir).

Al **escribir** un número, en los campos de un solo valor vale tanto la coma de la región
como el punto: «0,5» y «0.5». Ejemplos: inicio y fin de la captura, periodo, retardos.

- En las calculadoras vale en los campos de un valor (valor IEEE 754, coma fija, tiempos y
  frecuencias, también con la unidad pegada, como 3,5ns).
- En las listas de pares `NOMBRE=valor` (retardos por puerta o por tipo, fases, límites)
  vale la coma justo tras `=` o `/`: `AND=2,5 OR=3`. La coma que separa pares sigue
  valiendo: `and1=2, not1=3`.
- En las listas de números (instantes de cambio del sincronizador) la coma solo es decimal si
  separas con `;`: `9,9; 30,5`. Sin `;`, la coma separa: `1,2` son los instantes 1 y 2.
- En los conjuntos de minitérminos y en los bits la coma siempre separa.

## 8. Límites

| Qué | Valor | Dónde |
|---|---|---|
| Variables de una tabla de verdad | 20 | `domain/digital/boolean/truth.py` `MAX_VARIABLES` |
| Variables en Karnaugh / Quine-McCluskey | 12 | `domain/digital/boolean/qm.py` `MAX_VARIABLES_QM` |
| Implicantes primos | 4000 | `domain/digital/boolean/qm.py` `MAX_PRIMOS` |
| Nodos de la búsqueda del mínimo antes de renunciar al certificado | 600000 | `domain/digital/boolean/qm.py` `MAX_NODOS` |
| … con los criterios de literales o de términos (cota lagrangiana, nodos más caros) | 40000 | `domain/digital/boolean/qm.py` `MAX_NODOS_LAG` |
| Salidas en «Multisalida» | 4 | `domain/digital/boolean/qm.py` `MAX_SALIDAS` |
| Caracteres de una expresión escrita | 4096 | `domain/digital/boolean/parse.py` `MAX_TEXT` |
| Elementos en el editor | 5000 | `application/digital_design.py` `MAX_ELEMENTS` |
| Redes de un diseño que se captura en el analizador (motor certificado; más allá, el editor lo avisa) | 1024 | `domain/circuits/digital/core.py` `MAX_NETS` |
| Redes de una simulación con retardos | 8192 | `domain/digital/digital2/motor.py` `MAX_REDES` |
| Niveles de un circuito para compararlo con una expresión | 400 | `domain/digital/boolean/expr.py` `MAX_EXPR_DEPTH` |
| Puertas de una síntesis que se abre en el editor | 60 | `domain/digital/boolean/synth.py` `MAX_PUERTAS_EDITOR` |
| Anchura de un bus | 32 | `domain/digital/esquema.py` `MAX_BUS` |
| Niveles de subcircuitos anidados | 6 | `domain/digital/esquema.py` `MAX_ANIDADO` |
| Estados de una máquina de estados | 4096 | `domain/digital/seq/fsm.py` `MAX_ESTADOS` |
| Entradas de una máquina de estados | 12 | `domain/digital/seq/fsm.py` `MAX_ENTRADAS` |
| Bits de palabra en las calculadoras de enteros | 256 | `domain/digital/calc/comun.py` `MAX_BITS` |
| Vectores de un banco de pruebas | 65536 | `domain/digital/testbench.py` `MAX_VECTORES` |
| Variables de un ejercicio generado | 10 | `domain/digital/ejercicios.py` `MAX_VARIABLES` |
| Espera antes de mostrar «Calculando…» (ms) | 300 | `ui/digital_karnaugh_view.py` `DigitalKarnaughView.ESPERA_MS` |

Pasado un límite, el motor rechaza el cálculo con un aviso en la línea de estado. Hay una excepción: la búsqueda del
mínimo da un resultado verificado pero **sin certificado de mínimo** (§5).

## 9. Lo que la aplicación aún no hace

- El inglés (§7) no lo ha revisado ningún hablante nativo ni un profesor: es una traducción
  revisada a mano, por muestreo y con comprobaciones automáticas de términos. El cambio de
  idioma se aplica al volver a abrir la aplicación. No hay más idiomas. La página de inicio
  sigue diciendo «Lógica digital».
- La coma decimal vale en los campos de un número y en las listas según las reglas de §7.
- La lectura desde imagen es un borrador: no está certificada. Los esquemas, con símbolos IEC
  o ANSI dibujados de izquierda a derecha; ni a mano, ni fotos, ni girados, ni con cables en
  diagonal. Latches y biestables solo se han leído bien en dibujos de prueba, no en ejercicios
  de otros.
- El álgebra con muchas variables no garantiza el mínimo (§4). Karnaugh con 10 variables puede
  quedarse sin certificado si no tienes `scipy` (§5).
