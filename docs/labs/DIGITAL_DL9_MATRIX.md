# Diseño Digital, fase DL-9 (biblioteca MSI y aritmética): matriz de trazabilidad

Fecha: 2026-12-04. Rama: `claude/peaceful-shannon-ge2ab1`.

Alcance según `DIGITAL_DESIGN_LAB.md` §19: «Mux, decodificadores, comparadores, sumadores
(ripple, lookahead), ALU, PLA/PAL, 7 segmentos; subcircuitos», con el detalle de §9.2–§9.6.

**Estado: primer corte, solo de dominio. No certificado: sin CI** (el pipeline «Diseño
Digital» de GitHub sigue sin arrancar por la facturación de la cuenta; ver la matriz de DL-8).
Hecho: `src/academic_core/domain/digital/msi.py`, 21 tipos de componente **declarativos y
hechos de puertas** (§9.6) en el formato plano `digital-design/1`, con su simulador puerta a
puerta. **No hecho**: integración en el lienzo (elemento MSI, «abrir» un componente,
subcircuitos del usuario), PLA/PAL/ROM, multiplicador de Booth y divisor como circuito,
conversores BCD ↔ binario de varias cifras, modelo de retardo de componentes (§4).

## 1. Comprobaciones (local, Linux, Python 3.13; sin CI)

| Comando | Resultado |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_dl9_msi.py -n 3 -p no:cacheprovider` | 500 passed (51,8 s) |
| `PYTHONPATH=src python -m pytest tests/test_dl9_validacion_oficial.py -p no:cacheprovider` | 6 passed (5 casos oficiales y la prueba de que los oráculos transcritos distinguen variantes) |
| `PYTHONPATH=src python -m pytest tests/test_dl0_validacion_oficial_mit6004.py tests/test_dl8_validacion_oficial.py tests/test_dl9_validacion_oficial.py -n 3 -p no:cacheprovider` (puerta del catálogo) | 465 passed, 6 xfailed (437 en el alcance, 431 coinciden, 6 discrepan) |
| `ruff check` de los ficheros nuevos y tocados | sin hallazgos |
| Suite del laboratorio digital (lista de `digital.yml`, offscreen) | 2356 passed, 6 xfailed (§5) |

## 2. Inventario de alcance → implementación → pruebas

Leyenda de las pruebas (`tests/test_dl9_msi.py`):

- **E**: comparación con la especificación entera escrita en la prueba (oráculo independiente
  de las puertas): exhaustiva si las entradas suman ≤ 17 bits; si no, 4000 vectores
  aleatorios (semilla 9) más el producto de valores frontera por pin.
- **X**: segundo evaluador independiente (red → expresiones por `circuit_expr`, que pasa el
  DRC → evaluación en paralelo con `truth._mask`), mismos vectores (500 aleatorios por encima
  de 17 bits).
- **D**: DRC sin errores, aridad 2–8, sin lógica muerta (toda puerta alimenta algo), pines
  completos.
- **M**: todas las mutaciones de una puerta (invertir AND/OR/XOR, AND ↔ OR, quitar un
  inversor) detectadas por la prueba E exhaustiva.
- **O**: caso oficial (`tests/test_dl9_validacion_oficial.py`).

| Ítem (§) | Función | Tamaños probados | Pruebas | Estado |
|---|---|---|---|---|
| Multiplexor 2^k:1 (9.2) | `multiplexor(k)`, k 1–5 | k = 1–4 (exhaustivo) | E X D M(k=2) | hecho |
| Demultiplexor 1:2^k (9.2) | `demultiplexor(k)` | k = 1–4 | E X D M(k=2) | hecho |
| Decodificador k→2^k con habilitación (9.2) | `decodificador(k, habilitacion)` | k = 1–4, con y sin E | E X D M(k=2) | hecho |
| Codificador 2^k→k (9.2) | `codificador(k)` | k = 1–5, dominio one-hot (fuera: O de los índices, probado con k=3) | E X D | hecho (dominio one-hot) |
| Codificador de prioridad con V (9.2) | `prioridad(k)` | k = 1–4 | E X D M(k=3) O(5.7) | hecho |
| Comparador de magnitud MAY/IG/MEN (9.2) | `comparador(n)`, n 1–16 | n = 1, 2, 3, 4, 8 (exhaustivo), 16 (muestras) | E X D M(n=4) | hecho (sin signo; con signo **no**) |
| Generador / detector de paridad par e impar (9.2) | `generador_paridad`, `detector_paridad` | n = 2–32 / 2–16 | E X D | hecho |
| Binario ↔ Gray (9.2) | `binario_a_gray`, `gray_a_binario` | n = 2, 4, 8, 16 (exhaustivo) | E X D M(n=4) | hecho |
| BCD → exceso 3 (9.2) | `bcd_a_exceso3(cifras)` | 1–4 cifras | E X D M(1) | hecho (fuera de 0–9: suma módulo 16, documentado) |
| BCD ↔ binario de varias cifras (9.2) | — | — | — | **pendiente** |
| Desplazador de barril (9.2) | `desplazador(k, modo, sentido)`: rotar/lógico, izquierda/derecha | 2–16 bits | E X D M(2) O(5.13, 5.15) | hecho (aritmético a la derecha **no**) |
| Semisumador, sumador completo (9.3) | `semisumador`, `sumador_completo` | — | E X D M(FA) | hecho |
| Ripple-carry (9.3) | `sumador_rizado(n)`, n 1–32 | 1, 2, 4, 8 (exhaustivo), 16, 32 | E X D M(n=4) | hecho |
| Carry-lookahead con G/P (9.3) | `sumador_cla(n, bloque)` | n 1–32 × bloque 1, 2, 4, 7 | E X D M(4; 6/4) + profundidad < rizado | hecho (CLA de bloques en cadena; jerárquico de dos niveles **no**; la «explicación» de G/P en la interfaz **no**) |
| Carry-select (9.3) | `sumador_seleccion(n, bloque)` | n 1–32 × bloque 1, 3, 4, 16 | E X D M(6/3) + profundidad < rizado | hecho (X excluido en n ≥ 16 con bloque 1: la expresión pasa de 200 000 nodos; la prueba comprueba que falla cerrado) |
| Restador; sumador/restador C2 con V (9.3) | `sumador_restador(n)` | n 2, 4, 8 (exhaustivo), 16, 32 | E X D M(n=4) | hecho |
| Multiplicador en matriz (9.3) | `multiplicador(n)`, n 1–8 | 1, 2, 3, 4, 6, 8 (exhaustivo) | E D M(n=3); X solo n ≤ 4 (tope de nodos) | hecho (sin signo) |
| Multiplicador de Booth, divisor restaurador (9.3) | — | — | — | **pendiente** como circuito (existen como calculadoras en DL-6) |
| ALU N bits con Z/N/C/V (9.3) | `alu(n, slt)`, tabla de F de H&H fig. 5.15, SLT corregido o bit de signo | n 2, 4, 6 (exhaustivo), 8, 16, 32 | E X D M(4, ambas variantes) O(5.9, 5.11) | hecho |
| Decodificador a 7 segmentos BCD/hex, activo alto/bajo (9.2, 9.5) | `siete_segmentos(modo, activo)` (SOP mínima por QM) | las 4 variantes, 16 entradas | E (tabla habitual 0x3F… escrita en la prueba) X D M | hecho (el display dibujado **no**) |
| ROM/LUT, PLA, PAL, RAM, banco de registros, LUT4+FF (9.4) | — | — | — | **pendiente** (ROM/RAM de DL-8 son de comportamiento, no componentes del lienzo) |
| LED, barra, display, sonda, matriz (9.5) | — | — | — | **pendiente** (interfaz) |
| Declarativo, hecho de puertas (9.6) | `Componente` (tipo, parámetros, pines con anchura, `elements`/`wires`), `CATALOGO` | todas las instancias | D | hecho en el dominio |
| «Abrir» un componente, subcircuitos, elemento en el lienzo (9.6, DL-3) | — | — | — | **pendiente** |
| Símbolo y ayuda por componente (9.6) | solo `descripcion` | — | — | **parcial** |
| Parámetros fuera de rango, entradas que faltan o no son enteros | `_entero`, `evaluar_lote` | 16 combinaciones de parámetros, 4 entradas malas | `test_parametros_invalidos`, `test_entradas_invalidas` | hecho |

## 3. Evidencia independiente y sus límites

- La especificación de cada componente está escrita en la prueba con aritmética entera
  (`+`, `*`, desplazamientos, `bit_count`, signo por resta de 2^n), sin mirar las puertas.
  La tabla de 7 segmentos es la habitual en hexadecimal (`0x3F, 0x06, …`), no la del módulo.
- El simulador (`evaluar_lote`) y el segundo evaluador (DL-0) son caminos distintos; el
  segundo además pasa el DRC.
- Mutaciones: en 21 componentes representativos, **todas** las mutaciones de una puerta se
  detectan. Antes de corregir, sobrevivían 4 en el codificador de prioridad (lógica muerta:
  ahora se poda) y 1 en el carry-select (mutante equivalente por un acarreo de entrada
  constante 1: ahora el sumador completo con Cin = 1 se construye como XNOR/OR, y las
  constantes se propagan al construir).
- Casos oficiales (regla 11): 5 ejercicios de Harris & Harris, *DDCA* 2.ª ed., cap. 5, cuya
  respuesta es un diseño; se transcribe el código de la solución y se compara con el
  componente (catálogo en `DIGITAL_VALIDACION_OFICIAL.md`). **Coinciden los 5.** La ALU de
  serie del motor (SLT corregido con V) **difiere** de la de la 2.ª ed. cuando la resta
  desborda: es una elección documentada, y la prueba usa la variante `bit_signo`, que es la
  de la figura del enunciado. El caso 5.7 no mira la salida V (la solución no la tiene).
- **Límites**: lo exhaustivo cubre los tamaños listados, no todo n; por encima de 17 bits de
  entrada solo hay muestras. Ninguna prueba es una demostración para n arbitrario.

## 4. Pendiente (DL-9)

- Integración en el lienzo (elemento MSI que `esquema.aplanar` expande; «abrir»; subcircuitos
  del usuario con pines y anchura) y su interfaz.
- §9.4: ROM/LUT, PLA/PAL programadas desde la función (con matriz AND-OR), banco de
  registros, LUT4 + biestable.
- §9.3: Booth y divisor restaurador como circuitos; CLA jerárquico; sumador de prefijos;
  comparador con signo; desplazamiento aritmético.
- §9.2: BCD ↔ binario de varias cifras.
- Modelo de retardo de componentes (H&H 5.1 y 5.19 quedan excluidos por eso, ver el catálogo).
- Más casos oficiales con respuesta numérica o de tabla (p. ej. salidas de una ALU para
  operandos dados).

## 5. Suite amplia

`QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest <la lista de digital.yml> -rs -p no:cacheprovider -n 4 -o addopts=""` (local, 2026-12-04): **2356 passed, 6 xfailed** (las 6 discrepancias catalogadas), 23 min 45 s. No es CI.
