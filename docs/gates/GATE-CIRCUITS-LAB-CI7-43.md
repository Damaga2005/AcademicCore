# Gate: CI-7 ola 43 — círculos M del Nyquist y exportación MAT (los dos huecos opcionales)

Fecha: 2026-11-14 · Rama `claude/elegant-lamport-s5i0jd` · Spec §8.9.1 («Nyquist … círculos M (opc.)») y §8.9.3
(«Exportación … MAT opcional») · Matriz `CIRCUITS_CI7_MATRIX.md`, §1, §2 y §5.

## 1. Veredicto

**Los dos huecos opcionales de la matriz de CI-7 pasan a hechos, con los límites de abajo.** No hay más huecos
marcados como opcionales en las matrices de circuits (`CIRCUITS_CI7_MATRIX.md`, `CIRCUITS_CI12_2_MATRIX.md`,
`CIRCUITS_CI12_3_MATRIX.md`, `CIRCUITS_MATRIX.md`; búsqueda de «opcional» en las cuatro).

El spec (`CIRCUITS_LAB.md`) llama «opcional» a más cosas que ninguna matriz inventaría como hueco. Un sondeo por grep
no encuentra rastro en `src` de algunas: MOSFET EKV simplificado, inversión débil (subumbral), importar KiCad y el
cronómetro del modo examen. **No se han inventariado ni se dan por hechas ni por pendientes**. CI-7 sigue en cierre
parcial: nada se ha visto en pantalla real y la CI de GitHub no corre.

### 1.1 Círculos M (`circuits/circulos_m.py`, `ui/nyquist.py`)

- Lugar `|T| = M` con `T = L/(1 + L)` (realimentación unitaria negativa). De `|L| = M·|1 + L|` sale:
  - con `M ≠ 1`, el círculo de centro `−M²/(M² − 1)` y radio `M/|M² − 1|`;
  - con `M = 1` (0 dB), la recta `Re L = −1/2`.
- Casilla «Círculos M» y valores en dB (por defecto −6, −3, 0, 2, 3, 6). Cada círculo se dibuja punteado y con su
  nombre («M = 3 dB»).
- **Recorte** a la caja de la trayectoria, su espejo y −1, con un 10 % de margen. Un círculo cercano a 0 dB tiene
  radio enorme y, entero, aplastaría la curva. Un círculo puede quedar en varios arcos; el que pasa por θ = 0 no se
  parte. Si un círculo no entra en el encuadre, se dice.
- **M_r**: máximo de `|L/(1+L)|` sobre las muestras de ω > 0, marcado en la gráfica. Es una cota inferior del pico
  real y se dice. Si la curva pasa por −1, M_r no es finito.
- Los círculos no entran en el margen de módulo de la ola 40, que sigue siendo de la trayectoria.

### 1.2 Exportación MAT (`circuits/mat5.py`, `PlotWidget.a_mat`)

- Escritor MAT de nivel 5 (MATLAB ≤ 7.2, Octave, `scipy`), sin compresión, *little endian* y sin dependencias (D11).
- «Exportar MAT (MATLAB/Octave)…» en el menú contextual de **todas** las gráficas del núcleo, como CSV y pgfplots.
  `exportar("….mat")` también funciona.
- Variables:
  - una matriz `N × 2` `[x, y]` por curva;
  - `<variable>_nombre` con el nombre original y `<variable>_eje` («izq»/«der»);
  - los rótulos de los ejes en `eje_x`, `eje_izq` y `eje_der`.
- Los nombres se sanean a identificadores de MATLAB: letra inicial, `[A-Za-z0-9_]`, ≤ 63 caracteres. Se evitan los
  repetidos sin distinguir mayúsculas y los choques con las variables compañeras.

**Defecto encontrado y corregido durante la ola.** Al principio los textos iban en `miUINT16` (unidades UTF-16) y
`scipy` los leía mal, así que se cambiaron a `miUTF8`, que es lo que escribe `scipy`. Octave cortó entonces «|H| µΩ»
a «|H| µ», porque cuenta bytes y no caracteres. La comparación de las cuatro codificaciones con los dos lectores
mostró la causa: el error era del oráculo. `scipy` necesita `uint16_codec="utf-16"`, porque por defecto usa el códec
del sistema. Se vuelve a `miUINT16`, como guarda MATLAB sus `char`, y se lee bien con los dos.

### 1.3 Límites declarados

- **MAT:**
  - guarda doble precisión IEEE, no los `Decimal` de 50 cifras; los datos exactos están en el CSV y el pgfplots;
  - no se ha probado en MATLAB, solo en Octave 8.4 y `scipy` 1.18;
  - un carácter fuera del plano básico ocupa dos unidades UTF-16, como en MATLAB.
- **Círculos M:**
  - un arco recortado acaba en la última muestra dentro de la caja, no en el corte exacto con el borde, y un arco de
    una sola muestra no se dibuja;
  - los círculos y M_r solo valen si la curva es la ganancia de lazo `L(jω)`; la vista lo dice;
  - no hay círculos N (fase constante) en el Nyquist: el spec solo pide M y la rejilla N está en el Nichols
    (ola 21).

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola43_circulos_m.py` | **8** |
| `test_circuits_ci7_ola43_mat.py` | **7** (la de Octave se salta si no hay `octave-cli`) |
| **Total** | **15** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| `circulo_m` | 200 valores de M aleatorios (semilla 43). Los cortes con el eje real `x = M/(1−M)` y `x = −M/(1+M)`, despejados con `mpmath`, dan el centro y el radio a 10⁻⁴⁰. Ocho puntos de cada círculo cumplen `|L/(1+L)| = M` a 10⁻⁴⁰ |
| `trazos_m` | 40 cajas aleatorias: todos los puntos de los arcos están dentro de la caja y sobre el círculo (10⁻³⁵). El recuento de muestras dentro coincide con la fuerza bruta en `mpmath`. Casos sueltos: círculo entero cerrado (362 puntos); recta de 0 dB de borde a borde; fuera de la caja, nada; caja de una sola muestra, nada; arco por θ = 0 sin partir |
| `m_r` | 200 nubes aleatorias con `Fraction` (índice y dB a 10⁻⁴⁰). Lazo de segundo orden `L = 1/(s(s + 0,6))`: la muestra no pasa `M_r = 1/(2ζ√(1−ζ²))` y se queda a 10⁻⁶ con 20 000 muestras |
| vista | Nyquist del mismo lazo desde un Bode de 1201 puntos: cada punto de cada círculo cumple `|L/(1+L)| = M` (10⁻⁹) y está en la caja; M_r a 0,05 dB del de libro, por debajo; el margen de módulo no cambia con los círculos; un círculo fuera del encuadre se dice; con una entrada no válida no se dibuja ninguno |
| MAT | `scipy.io.loadmat`: 60 matrices aleatorias (0–9 × 1–4) idénticas en `float`, y textos con µ, «—» y Ω. **GNU Octave 8.4** lee la exportación de una gráfica: dimensiones, los seis valores con `%.17g`, el rótulo y el nombre «\|H\| µΩ». Cabecera comprobada byte a byte; dimensiones del texto vacío (0 × 0) y de un emoji (2 unidades) en los bytes; `inf`, `nan` y `−0`; el menú tiene la entrada |

**Mutaciones a mano: 30 diseñadas, 30 ejecutadas, 30 detectadas:**

- 13 en `circulos_m`: centro, radio, dB/20, la recta, la caja, la unión del arco, el cierre, el desempate, `1 + x`, el
  margen, los repetidos y el arco de una muestra;
- 5 en la vista: la casilla, el aviso de encuadre, el dibujo, el margen de módulo y el aviso de lazo;
- 8 en `mat5`: el relleno a 8 bytes, el orden por columnas, «IM», los 63 caracteres, la letra inicial, el 0 × 0, las
  unidades UTF-16 y los repetidos;
- 4 en `PlotWidget.a_mat`: los compañeros, los nombres reservados, el eje y el formato `.mat`.

En la primera pasada **sobrevivieron 3** y otras 2 no se podían aplicar o eran equivalentes:

- sobrevivieron el arco de una sola muestra y el texto vacío (`scipy` lee igual 1 × 0 que 0 × 0); se añadieron pruebas
  y ahora se detectan;
- la comprobación `is_finite` de `parsea_m` era código muerto, porque `_dec` ya rechaza `inf` y `nan`, y se quitó.
  Otra mutación tenía un texto que no existía.

El script está en el bloc de notas de la sesión y no se versiona.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real: círculos, rótulos y el marcador de M_r.
- El MAT no se ha abierto en MATLAB.
- Octave se instaló en el contenedor solo para estas pruebas. No es una dependencia del proyecto y en otra máquina la
  prueba puede saltarse.
- La CI de GitHub no se ejecutó.

## 4. Comandos

```
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola43_*.py -q -o addopts="" -p no:cacheprovider
```
Resultado observado: 15 pasan, con `octave-cli` 8.4 instalado. Sin Octave, la prueba de Octave se salta (no se ha ejecutado así).

Batería amplia (local, no CI): todos los `tests/test_circuits_ci7_*.py` más los ficheros que importan `ui.plot`,
`ui.nyquist`, `mat5`, `circulos_m` o la página de simulación (68 ficheros con `test_circuits_matriz_trazable.py`),
con `-m "not slow and not perf and not external"`: **1205 pasan, 1 falla**, 3 deseleccionadas (379 s). El fallo era
`test_circuits_ci7_ola30_exportar.py::test_menu_contextual_ofrece_todos_los_formatos`, que fija la lista exacta del
menú de exportación y no contaba la entrada MAT nueva. Se actualizó esa prueba, y `.mat` entra en la de escribir cada
formato: el fichero pasa de 15 a 16 pruebas, y las 16 pasan. Tras editar los documentos se repitieron la matriz
trazable y las pruebas de la ola 43: 25 pasan. **No** se ejecutó la suite completa, ni `slow`/`perf`/`external`, ni
la CI de GitHub.

**Corrección posterior (2026-11-14, olas 44–46).** La batería amplia de las olas 44–46 incluía
`test_f15_app.py::test_f15_018_architecture_edges`, que la de esta ola no incluía, y falló: la interfaz no puede
importar `infrastructure`. El escritor MAT se movió de `infrastructure/mat5.py` a `domain/circuits/circuits/mat5.py`,
sin cambiar el código. Las pruebas de MAT y de exportación vuelven a pasar (`GATE-CIRCUITS-LAB-OPCIONALES-44-46.md`,
§4).

