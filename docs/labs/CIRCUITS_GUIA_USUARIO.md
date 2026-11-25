# Circuitos electrónicos: guía de usuario

Esta guía explica cómo se usa el laboratorio de Circuitos de AcademicCore. La documentación técnica (arquitectura, motores, pruebas) está en `CIRCUITS_LAB_README.md` y el spec completo en `CIRCUITS_LAB.md`.

> **Cómo se mantiene al día.** La prueba `tests/test_circuits_ci16_guia_usuario.py` comprueba que cada control que esta guía cita entre comillas angulares («…») existe en la aplicación con ese nombre, y que cada número de la tabla de límites es el valor de la constante del código que se indica. Si cambia la interfaz o un límite, la prueba falla hasta que se actualiza la guía.

## 1. Las tres páginas

En la barra lateral, la sección «Circuitos electrónicos» tiene, entre otras (Lógica digital, Aeroespacial, Señales y Sistemas), las tres páginas de este laboratorio:

- **«Circuitos»**: proyectos, circuitos, el editor de esquemas y todos los cálculos con pasos.
- **«Análisis»**: simulaciones (punto de trabajo, transitorio, alterna en un punto y en barrido, barrido de continua y Monte Carlo) con su informe, el osciloscopio y el multímetro; se lanzan con «Ejecutar» y se pueden poner en cola con «Encolar».
- **«Laboratorio»**: sesiones de laboratorio virtual; una sesión empieza con «Nueva sesión», cada experimento se lanza con «Añadir y ejecutar» y queda en el registro, y la sesión se guarda y se abre con «Guardar…» y «Cargar…».

## 2. Empezar

La forma más rápida es el **tutorial**: en la página «Circuitos», abre el menú «Más acciones» (el botón «…» de la cabecera) y elige «Tutorial». Es un panel bajo la cabecera que no bloquea la página: te pide seis cosas (proyecto, circuito, una resistencia, una fuente a tierra, simular y cambiar de vista) y avanza solo cuando las haces. «Mostrar dónde» lleva el foco al control del paso; «Saltar paso» y «Cerrar tutorial» hacen lo que dicen.

A mano:

1. **Proyecto.** «Nuevo proyecto» (junto a la lista «Proyectos»), escribe el nombre e Intro, y elígelo en la lista.
2. **Circuito.** «Nuevo circuito» en la cabecera, nombre e Intro. Queda elegido en la lista «Circuitos».
3. **Componentes.** «Añadir componente»: primero el tipo (por ejemplo «R · Resistencia»), después la referencia, el **nodo** de cada terminal y el valor. El nodo `0` es la tierra. Los valores se escriben como en un papel: `4k7`, `4,7 kΩ`, `1R2`, `2u2F` y `4.7e3` son lo mismo.
4. **Resolver.** En el menú «Análisis», «Punto de trabajo…» da la tensión de cada nodo y la corriente de cada rama, exactas, con el veredicto de ngspice si está instalado (si no, lo dice y muestra igual la solución del motor).

## 3. El esquema

La vista «Esquema» dibuja el circuito. Con el ratón se colocan piezas desde la paleta, se arrastra para mover y para cablear. Con el teclado:

- **Tab** y **Mayús+Tab** recorren las piezas en orden topológico (desde tierra, por las conexiones); pasada la última, el foco sale del lienzo.
- **/** abre la **paleta de órdenes**: escribe el nombre de una pieza para colocarla (`r`, `c`, `l`, `d`, `q`, `m`, `v`, `i`, `gnd`…) o una orden de cableado:
  - `conectar R1.2 R2.1` une dos pines (también `cable R1.2 a R2.1`, `unir R1.2 con R2.1`);
  - `tierra R2.2` lleva un pin a tierra;
  - los pines se nombran por número o por nombre: `Q1.base`, `M1.drenador`, `M1.surtidor` (también `drain`, `gate`, `source`), `U1.salida`.
- **Supr** borra, **R** gira, **E** refleja y **Esc** vuelve a seleccionar.
- Atajos: **Ctrl+Z** deshacer, **Ctrl+Y** o **Ctrl+Mayús+Z** rehacer, **Ctrl+C**/**Ctrl+X**/**Ctrl+V** copiar, cortar y pegar, **Ctrl+Mayús+V** pegar en sitio, **Ctrl+D** duplicar, **Ctrl+A** seleccionar todo, **Ctrl+F** buscar en el esquema (por referencia, tipo, red o valor: «4k7» encuentra 4700 Ω) y **F5** calcular.

Con un lector de pantalla, el lienzo describe el circuito entero (componentes y conexiones de cada nodo) cuando no hay nada elegido, y la pieza elegida cuando la hay («Resistencia R2, 4,7 kΩ, entre n2 y GND»).

Encima del esquema están «Deshacer», «Rehacer», «Copiar», «Cortar» y «Pegar», y los menús:

- «Editar»: «Pegar en sitio», «Duplicar», «Agrupar» y «Desagrupar» (bloques jerárquicos), «Entrar» y «Salir» (editar un bloque por dentro), «Compartir» y «Traer» (biblioteca de bloques del proyecto).
- «Biblioteca»: «Biblioteca…», «Parámetros…» (`.param`), «Bloques de serie…», «Componentes…», «Importar componentes…», «Importar .lib…» y «Nuevo componente…».
- «Versiones»: «Guardar versión», «Versiones…» (comparar con la actual o restaurar) y «Exportar esquema…» (PNG o SVG).
- El menú de archivos del circuito: exportar e importar circuitos y proyectos, Touchstone y resultados de ngspice (`.raw`); duplicar, renombrar, mover y borrar circuitos (el borrado se puede recuperar); guardar un resultado y verificarlo más tarde; adjuntos.

## 4. Las vistas

Los botones de vista de la página cambian lo que se ve:

- «Esquema»: el dibujo.
- «Componentes»: la tabla de piezas con sus valores.
- «Netlist»: el circuito como texto SPICE. Se recorre con las flechas del teclado.
- «Transformar»: el circuito transformado paso a paso según el modo de análisis (continua, media banda, transitorio, pequeña señal, Thévenin, fasores, Laplace, dos puertos, diodo por tramos, conmutación), con reproducción y exportación de los pasos.
- «Control»: diagramas de bloques, lugar de las raíces, Bode, Nyquist y compensadores.

## 5. Calcular y analizar

- «Calcular…» (el botón principal de la cabecera, también con **F5**) resuelve una ecuación con los datos que das.
- El menú «Análisis» tiene los métodos con pasos sobre el circuito elegido: «Thévenin/Norton…», «Laplace…», «H(s)…», «H(jω)…», «Barrido…», «Salidas…», «Incertidumbre (GUM)…», «Punto de trabajo…», «Regla de Mason…», «Hipótesis…» y «Explicar…».
- El menú «Dispositivos» tiene las calculadoras de dispositivos y de electrónica analógica: «Curva I-V…», «Carta de Smith…», «Punto Q…», «Etapa…», «Parámetros S…», «Filtros…», «Osciladores…», «Ruido del circuito…», entre otras.
- El menú «Importar» trae circuitos de «Importar SPICE…», «Importar KiCad…», «Importar LTspice…» e «Importar Falstad…».
- En «Más acciones» («…») están «Ejercicios…» (ejercicios con corrector), «Estado de los motores» (qué motores y herramientas externas hay), «Tutorial» y «Módulos de circuitos…».

Cada resultado lleva un **sello**: «verificado» quiere decir que un segundo camino independiente dio lo mismo; si no se pudo comprobar, lo dice. Las fórmulas y los pasos son texto: se pueden copiar y leer con un lector de pantalla.

## 6. Límites y plazos

Ninguna operación se queda colgada: a los **60 s** se detiene sola, y mientras calcula hay un botón «Cancelar». Si un circuito supera un límite, se rechaza antes de calcular con un mensaje que dice cuál.

| Límite | Valor | Dónde está en el código |
|---|---|---|
| Tiempo máximo de una operación (s) | 60 | `application/plazo.py` `MAX_OPERACION_S` |
| Componentes de un circuito simulado | 2000 | `domain/circuits/mna/problem.py` `MAX_COMPONENTS` |
| Nodos de un circuito simulado | 2000 | `domain/circuits/mna/problem.py` `MAX_NODES` |
| Nodos en la resolución con pasos | 300 | `domain/circuits/mna/problem.py` `MAX_NODES_STEPS` |
| Componentes en el editor de esquemas | 5000 | `domain/circuits/circuits/formato.py` `MAX_COMPONENTES_ESQUEMA` |
| Pasos de un transitorio | 1000000 | `domain/circuits/mna/transient.py` `MAX_TRANSIENT_STEPS` |
| Muestras de un Monte Carlo | 100000 | `domain/circuits/mna/analysis.py` `MAX_MC_ITERATIONS` |
| Puntos de un barrido de alterna | 100000 | `domain/circuits/ac/response.py` `MAX_AC_SWEEP_POINTS` |
| Tamaño de un fichero importado (bytes) | 20971520 | `domain/circuits/circuits/formato.py` `MAX_CIRCUIT_FILE_BYTES` |
| Longitud de una expresión (caracteres) | 4096 | `domain/circuits/circuits/spice_expr.py` `MAX_LONGITUD` |
| Niveles de subcircuitos anidados | 16 | `domain/circuits/circuits/spice.py` `MAX_PROFUNDIDAD_SUBCKT` |

## 7. Accesibilidad

- Todo el recorrido principal (proyecto, circuito, piezas, punto de trabajo) se hace **solo con el teclado**: Tab y Mayús+Tab entre controles, Espacio o Intro para pulsar, flechas en las listas y menús, Escape para cerrar.
- En «Ajustes», panel «Apariencia»:
  - «Apariencia»: «Seguir el sistema», «Claro» u «Oscuro»;
  - «Alto contraste»: fondo blanco o negro puro y texto a 7:1 o más;
  - «Colores de las series»: «Aptos para daltonismo» cambia los colores de las gráficas por unos que se distinguen con protanopía, deuteranopía y tritanopía. Las series se distinguen además por el trazo y el marcador.
- Con el escalado de pantalla del sistema hasta el 200 %, el esquema y las gráficas se redibujan a la nueva resolución (no se pixelan).

## 8. Lo que conviene saber

- ngspice, KiCad y LTspice son **opcionales**: se usan para contrastar o importar si están instalados; sin ellos, el motor propio resuelve igual y lo dice.
- Un sello «verificado» valida ese resultado con un segundo camino; no prueba que el circuito sea el que querías.
- Esta guía no se ha revisado todavía con un lector de pantalla real ni en pantallas con escalas intermedias (125–175 %).
