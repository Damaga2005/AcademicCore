# Gate — Circuitos, olas 50–51: comparación lado a lado con flecha de correspondencia; serie de pasos y GIF

Fecha: 2026-11-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.8.2 (comparación `M0 | Mx`) y §6.12 (exportación) ·
Estado: **hecho en local, sin CI de GitHub y sin revisión en una pantalla real**.

El inventario de opcionales (`GATE-CIRCUITS-LAB-OPCIONALES-47-49.md` §5) dejaba dos sin código: la **flecha de
correspondencia** y el **GIF/MP4 de la animación**. Al ir a hacerlos apareció que tampoco existía lo que los sostiene,
y que el spec no marca como opcional: la **comparación lado a lado** con pan/zoom sincronizados (§6.8.2) y la
**exportación «serie de pasos»** (§6.12). Se hacen las cuatro cosas. El MP4 no.

## 1. Defecto previo corregido: pasos intermedios incompletos en Laplace

§6.10 pide que cada paso sea un **estado completo**. En los modos `laplace` y `laplace_simbolico` el paso intermedio
era el transformado **a medio montar**. En un RC, el paso 1 («V1 → 1,5 V») dibujaba **solo** `V1`, y `R1` y `C1`
desaparecían hasta el paso siguiente.

- `laplace`: `circuito_en_s.foto()` fotografiaba solo lo ya montado. Ahora añade lo pendiente tal cual estaba
  (`laplace_circuito.py`).
- `laplace_simbolico`: el paso llevaba solo los grupos acumulados. Ahora lleva lo ya tratado, en forma simbólica, y lo
  pendiente como en el original. Las piezas que no cambian en `s` van en su forma simbólica desde el paso 1, para que
  ninguna cambie de forma sin un paso propio (`dibujo.py`).
- El estado final no cambia: sigue siendo el certificado (`pasos` lo exige, y hay una prueba que lo compara).
- Lo destapó la correspondencia: recorriendo los pasos, `R1` desaparecía en el paso 1 y reaparecía en el 2 sin que
  nada la creara, y la correspondencia fallaba cerrado.

Pruebas de regresión, sobre 16 casos que cubren los 11 modos, con 7 de Laplace (tres órdenes de piezas, condición
inicial, y una `H` controlada por la bobina, con el amperímetro de §4.8):

- si un paso sustituye una pieza, todo lo demás del paso anterior sigue;
- lo sustituido ya no está en su paso, y no hay referencias repetidas;
- lo que ningún paso sustituye no cambia entre pasos intermedios.

## 2. Ola 50: comparación lado a lado `M0 | Mx` y flecha de correspondencia (§6.8.2)

### Qué hace

- **Botón «M0 | Mx»** en la página Transformar. Es una tercera vista de la pila, excluyente con la vista de bloques:
  - a la izquierda, el original (paso 0); a la derecha, el transformado (último paso);
  - lo que cambia se resalta a la derecha: `changed` si conserva la referencia, `new` si es nueva;
  - lo que desaparece sin sustituto se resalta `removed` a la izquierda;
  - lo que crea una sustitución no colectiva se coloca en el sitio de su origen, desplazado 2 celdas por cada pieza
    nueva (§6.9).
- **Pan/zoom sincronizados** en los dos sentidos (`LienzoSincronizado`):
  - el aviso sale de `event()`, después de que la clase base atienda rueda, arrastre, teclado o cambio de tamaño;
  - copiar la vista (`pon_vista`) no vuelve a avisar, así que no hay rebote;
  - al cargar pasos, los dos lados arrancan con la misma vista.
- **Casilla «Flechas»** (opcional, apagada por defecto):
  - une cada pieza que cambió con la pieza o piezas del original de las que sale, con la regla en el centro;
  - la sustitución colectiva (Thévenin) se dibuja a trazos y sin etiqueta;
  - las piezas intactas no llevan flecha, porque están en el mismo sitio;
  - una flecha con un extremo fuera de la vista no se dibuja.
- **Correspondencia** (`circuits/correspondencia.py`, sin Qt): se deduce **recorriendo los pasos certificados**:
  - las referencias que un paso crea heredan la procedencia de la sustituida;
  - una sustitución colectiva hereda la de todo lo que el paso quita o reescribe;
  - un cambio en el sitio apunta a sí mismo.
- **Falla cerrado** (`EntradaInvalida`) con: una pieza sin procedencia, una colectiva que no quita nada, un nombre que
  reaparece sin que nada lo cree, o la lista de pasos vacía. La vista entonces no dibuja ninguna flecha ni resaltado,
  y `aviso` dice por qué.

### Evidencia (`tests/test_circuits_ci7_ola50_lado_a_lado.py`, 101 pruebas)

- **Oráculo:** el grafo transformado de §6.4 (`grafo_transformado.construye`). Deduce la procedencia **por otro
  camino**, de las `Sustitucion` del modo y no de los estados. Para cada pieza del transformado, el conjunto de
  orígenes y la marca «cambia» coinciden en los 16 casos.
  - **Límite:** los dos caminos parten de la misma ejecución del modo. Un error en el modo que afectara igual a
    estados y sustituciones no se vería.
- **Invariantes:** los orígenes y lo «sin destino» reparten el original, y todo el transformado tiene al menos una
  flecha (T6-10 en la vista).
- **Casos concretos:**
  - continua: `C1` sin destino;
  - pequeña señal: `Q1 → R9101 + G9102` (`TR-SS-5-Q`) y `V2` cambiada en el sitio;
  - Thévenin: `V1`, `R1` y `R2` → `Vth` y `Rth`, colectiva;
  - diodo por tramos: `D1` sin destino.
- **Metamórfica:** permutar el orden de las piezas no cambia la correspondencia, salvo el nombre de la R nueva.
- **Vista**, sin pantalla (`QT_QPA_PLATFORM=offscreen`):
  - el botón solo se activa con pasos;
  - resaltados y colocación;
  - sincronía de zoom y pan en los dos sentidos, con eventos de rueda reales;
  - ausencia de rebote, con un evento cualquiera;
  - las flechas siguen a las piezas tras el pan: los extremos se mueven exactamente lo desplazado;
  - las flechas fuera de vista se omiten;
  - el fallo limpia los resaltados;
  - exclusión mutua con la vista de bloques;
  - refresco al cambiar de pasos con la comparación abierta.
- **Mutaciones:** 22/22 detectadas. Cuatro sobrevivieron a la primera tanda y cada una dio una prueba nueva:
  - una R que cambiaba de forma en silencio;
  - el rebote, que no se probaba con un evento real;
  - el fallo que no limpiaba los resaltados;
  - la vista inicial común, que faltaba al cambiar de pasos.

### Lo que no se ha demostrado

- El aspecto en una pantalla real. Solo se ha mirado una captura sin pantalla.
- El pan con arrastre del ratón: solo se ha probado con la rueda. El aviso sale de `event()` igual para los dos, pero
  el arrastre no se ha ejercitado.
- La comparación sigue al **último** paso (`Mx`), no al paso que se está viendo.

## 3. Ola 51: serie de pasos (SVG, PDF) y GIF de la animación (§6.12)

### Qué hace

- **Botón «Exportar pasos…»** en la página Transformar (`ui/exporta_pasos.py`), según la extensión:
  - **SVG:** un fichero por paso (`x_00.svg`, `x_01.svg`…, con más cifras si hay más de 100 pasos), con el título y
    la descripción del paso en los metadatos;
  - **PDF:** una página A4 apaisada por paso, con el título, la descripción, la regla, los datos del paso (la «lista
    de ecuaciones» que entrega el modo) y las hipótesis, y debajo el dibujo;
  - **GIF animado:** un fotograma por paso, con la duración de la reproducción automática (`duracion_ms` dividido por
    la velocidad elegida, en centésimas) y bucle infinito.
- **Cómo se dibuja cada fotograma:** con el mismo lienzo y las capas marcadas por el usuario, en un `TransformPage`
  oculto. La página del usuario no se mueve.
  - El encuadre es el del paso 0 en todos los fotogramas, para que las piezas no salten.
  - Con movimiento reducido: cada fotograma es el estado del paso, sin el fundido intermedio.
- **Codificador GIF propio** (`ui/gif_anim.py`, Python puro). Pillow no es dependencia del proyecto y Qt no escribe
  GIF.
  - Paleta exacta si hay 256 colores o menos; si hay más, paleta fija (cubo 6×6×6 y 40 grises) sin tramado.
  - LZW de 2 a 12 bits, con borrado al llenarse la tabla.
  - Validación de tamaño, fotogramas, duraciones, paleta e índices.

### Defecto cazado al hacerlo

El primer exportador pintaba con el lienzo de la página oculta, que su layout encogía a 608×404. El esquema salía en
la mitad del fichero. Ahora el exportador usa un lienzo propio de tamaño fijo. Lo cubre una prueba con dos
comprobaciones: el lienzo mide lo pedido, y el esquema ocupa la mayor parte del ancho.

### Evidencia (`tests/test_circuits_ci7_ola51_exporta_pasos.py`, 37 pruebas)

- **GIF contra Pillow**, un decodificador independiente:
  - **ida y vuelta exacta** de los índices de color con 1, 2, 3, 5, 16, 129 y 256 colores, de 1×1 a 500×400;
  - ruido que llena y reinicia la tabla LZW;
  - imágenes planas y rachas largas;
  - duraciones (0 → 2 cs, 15 → 2 cs, 1234 → 123 cs) y bucle 0;
  - borde de 256 frente a 257 colores;
  - error de la paleta fija acotado a ±25 por canal en 5000 colores aleatorios.
- **Fotogramas:**
  - cada fotograma decodificado es el paso dibujado aparte, ya cuantizado;
  - los colores coinciden con los de `QImage.pixelColor` (±25 por la paleta fija). Es otra vía de Qt, que detecta
    un cambio B↔R.
- **SVG** leído con `xml.etree`: cada fichero lleva el título de su paso y las referencias de sus piezas, `Q1` no
  aparece en el paso que la sustituye, y apagar la capa de valores quita los valores.
- **PDF** leído con `pypdf`: una página por paso, con el índice, la regla y las claves de los datos.
- **Página:**
  - el botón solo se activa con pasos;
  - exportar no mueve el paso que se ve;
  - la velocidad de la página llega a las duraciones;
  - un error se muestra y no deja exportación.
- **Mutaciones:** 27/27 detectadas. Dos sobrevivieron a la primera tanda y cada una dio una prueba nueva: el borde de
  257 colores y el orden B↔R.

### Lo que no se ha demostrado

- Que el GIF, el SVG y el PDF se vean bien en navegadores y visores. Solo se han leído con Pillow, ElementTree y
  pypdf.
- **MP4: no se hace.** Necesita un codificador externo (`ffmpeg`), que no es dependencia del proyecto ni está
  garantizado en Windows.
- Los fotogramas intermedios del fundido: el GIF salta de estado a estado.

### Observación, sin corregir

Los valores calculados de los pasos transformados se dibujan con unas 30 cifras y se solapan
(`R9101 = 503.1428224335…ohm`). §6.9 pide notación de ingeniería (`4,7 kΩ`). Es un defecto previo del dibujo, visto
en las capturas de esta ola. **No se corrige aquí.**

### Defecto propio corregido después (2026-11-14, ola 52)

La batería de la ola 52 terminó un trozo con «1551 passed» y salida 139: una violación de segmento **al cerrar el
intérprete**, sin marco de Python. Se reprodujo con las pruebas de la ola 51 sola (2 de 8 vueltas; la ola 50, 0 de 8).

- **Causa:** `exporta_pasos` cerraba con `page.deleteLater()`. Sin bucle de eventos eso no borra nada, y la página
  oculta quedaba suelta hasta el cierre de la aplicación, cuando Qt la destruía con Python ya desmontado. Tres pruebas
  creaban además páginas con `_pagina` sin registrarlas.
- **Arreglo:** borrado inmediato con `shiboken6.delete`, y las páginas de las pruebas se registran con
  `qtbot.addWidget`.
- **Tras el arreglo:** 0 violaciones en 16 vueltas. Con la tasa anterior (1 de cada 4), salir limpio 16 veces por azar
  tiene una probabilidad cercana al 1 %. Es evidencia, no prueba: el fallo es intermitente.

## 4. Inventario de opcionales: cambios

| Línea de `CIRCUITS_LAB.md` | Opcional | Antes | Ahora |
|---|---|---|---|
| 2290 | flecha de correspondencia `M0 \| Mx` | sin código | **hecha, ola 50** (con la comparación lado a lado, que tampoco existía) |
| 2444 | GIF de la animación | sin código | **hecho, ola 51** (con la serie SVG/PDF, que tampoco existía) |
| 2444 | MP4 de la animación | sin código | **no hecho**: necesita `ffmpeg` (hecho en la ola 53, `GATE-CIRCUITS-LAB-HUECOS-53.md`) |

El resto de la tabla de `GATE-CIRCUITS-LAB-OPCIONALES-47-49.md` §5 sigue igual: varios opcionales «con código» sin
verificar contra el spec y varios sin clasificar.

## 5. Comandos y resultados (local, Linux, Python 3.13, sin pantalla; **no es CI**)

```text
python -m pytest -q -p no:cacheprovider tests/test_circuits_ci7_ola50_lado_a_lado.py      # 101 pasan
python -m pytest -q -p no:cacheprovider tests/test_circuits_ci7_ola51_exporta_pasos.py    # 37 pasan
# mutaciones (copia aparte del árbol): 22/22 (ola 50) y 27/27 (ola 51) detectadas
```

Batería de regresión: ver §6.

## 6. Batería de regresión (local, no CI)

Los 87 ficheros `tests/test_*.py` que mencionan `laplace`, `dibujo`, `grafo_trans`, `TransformPage` o `schematic`
(con las dos olas nuevas), en 4 trozos en paralelo, sobre el commit de las olas 50–51:

```text
QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider -m "not slow and not perf and not external" <trozo>
```

Resultado: **3019 pasan, 0 fallan, 2 saltadas** (703 + 1019 + 560 + 737), los cuatro con salida 0.

- Una primera tanda secuencial con `-x` se cortó por el límite de 25 minutos que le puse (código 143) y no informó.
- `pytest-xdist` no está instalado en este contenedor, así que `-n` no estaba disponible.

**No se ha corrido:** el resto de la suite (los demás ficheros de circuitos y los de otros laboratorios), las marcas
`slow`, `perf` y `external`, ni la CI de GitHub.
