# Gate: CI-7 ola 40 — anotaciones y líneas de especificación en las demás vistas (§8.9.3)

Fecha: 2026-11-13 · Rama `claude/elegant-lamport-s5i0jd` · Spec §8.9.3 («anotaciones: Mp, Q, picos; líneas de
especificación») · Matriz `CIRCUITS_CI7_MATRIX.md`, §2 y §5 (parcial n.º 3 tras la ola 39).

## 1. Veredicto

**La fila «Anotaciones Mp, Q, picos; líneas de especificación» pasa de parcial a hecha, con los límites de abajo.
CI-7 sigue en cierre parcial**: quedan 2 parciales dentro de la fila (carril digital independiente y enlace
traza ↔ esquema en el resto de gráficas), y nada se ha visto en pantalla real ni en la CI de GitHub.

La ola 38 dejó anotaciones y especificación en el Bode, el osciloscopio y el histograma. Esta ola las lleva a las
demás vistas de la fila de CI-7. Lo que cada una necesita:

| Vista | Anotación | Especificación |
|---|---|---|
| Espectro (`ui/spectrum.py`) | **pico dominante**: el bin más alto con f > 0 (la continua no cuenta y se dice); en texto siempre, el marcador es opcional (casilla) | máscara `y ≤ nivel` o `y ≥ nivel` en un tramo de frecuencias, en la unidad de la escala (dB re 1 V, V pico, V/√Hz); f = 0 no entra (eje log) |
| Barrido (`ui/sweep.py`) | **máximo y mínimo** de los puntos válidos (los fallidos no cuentan) | línea en la unidad del observable |
| I-V (`ui/iv.py`) | (el punto de operación ya estaba) | línea sobre la característica, no sobre la recta de carga |
| Trazador (`ui/trazador.py`) | (los cortes por P_max ya estaban) | **una línea para toda la familia** (`comprueba_familia`): CUMPLE si todas las curvas se comprueban y cumplen, NO CUMPLE si alguna comprobada incumple, **SIN VERIFICAR** si ninguna incumple pero el tramo no corta alguna (p. ej. una curva cortada antes por P_max). No se comprueba la hipérbola |
| Nyquist (`ui/nyquist.py`) | **margen de módulo**: distancia mínima `d` de −1 a la trayectoria (ω > 0 y su espejo) y `Ms = 1/d`, con el punto marcado | `d ≥ d_min`, dibujada como el círculo prohibido alrededor de −1 |
| Smith (`ui/smith.py`) | `|Γ|` máximo de la carga y su trayectoria y su ROE | `ROE ≤ S`, dibujada como el círculo `|Γ| = (S−1)/(S+1)` (raya-punto) |

Dominio nuevo: `circuits/anotaciones_vistas.py` (`pico_dominante`, `extremos`, `comprueba_familia`, `margen_modulo`,
`comprueba_roe`, `roe_de`), con `Decimal` de 50 cifras y `float` rechazado, como el resto de CI-7. El panel compartido
`ui/especificacion.py` gana `fijar_unidad` y `evalua_familia`.

**Defectos encontrados y corregidos durante la ola** (los cazaron las pruebas nuevas): en el Nyquist y en el Smith,
el aviso «especificación no válida» se escribía en la etiqueta y la línea siguiente lo sobrescribía; el usuario no
veía por qué no había veredicto. Ahora el aviso queda delante de la lectura.

**Límites declarados:**

- El margen de módulo es el de la **poligonal dibujada**: entre muestras la curva real puede pasar más cerca de −1.
  Solo tiene sentido si la curva es la ganancia de lazo `L(jω)` (igual que el −1 de la vista); el aviso lo dice.
- El pico del espectro es el bin más alto: su frecuencia tiene la resolución Δf y no se interpola entre bins.
- La especificación del trazador es una sola línea horizontal para toda la familia; no hay especificación por curva.
- Nichols, ojo, dispersión, parámetros S y fasorial no tienen línea de especificación. El §8.9.3 no enumera vistas;
  se han cubierto las de la fila de CI-7 de §21.2 más el histograma (ola 22).
- Nada se ha visto en pantalla real: los círculos y marcadores se comprueban por su geometría y su presencia en el
  modelo de la gráfica, no por su aspecto.

## 2. Evidencia

| Fichero | Pruebas |
|---|---|
| `test_circuits_ci7_ola40_anotaciones_vistas.py` | **16** |
| `test_circuits_ci7_ola40_vistas.py` | **7** |
| **Total** | **23** |

| Qué | Oráculo (no es el código probado) |
|---|---|
| `pico_dominante`, `extremos` | fuerza bruta con `Fraction` sobre 300 listas aleatorias cada una (semillas 40 y 41), con la regla de la primera ocurrencia |
| `comprueba_familia` | 60 familias aleatorias (semilla 42): cada curva evaluada aquí sobre una rejilla de 4001 puntos **más sus vértices**, con `Fraction`; el veredicto y el peor margen se derivan de esa rejilla (igualdad exacta del margen) |
| `margen_modulo` | (a) 80 poligonales aleatorias muestreadas a 2001 puntos por segmento con `Fraction`: la distancia del dominio está entre el mínimo muestreado y ese mínimo menos el paso; (b) `L = K/(s+1)³`, K = 1, 2, 4, 6: mínimo de `|1 + L(jω)|` sobre la curva **continua** con `scipy.optimize.minimize_scalar`, a 2·10⁻⁵ con 6001 muestras; (c) `L = K/(1+jω)`: la circunferencia de centro K/2 dista 1 de −1 (a 2·10⁻⁴, y nunca menos de 1); (d) una curva que pasa por −1 da `Ms` no finito |
| `comprueba_roe` | ejemplo CI-RF-06 del spec (`Z_L = 15 − j10`, `Z₀ = 50`: `|Γ| = 0,5535`, ROE = 3,48); en una línea sin pérdidas `|Γ|` de la trayectoria es el de la carga (`trayectoria_smith`, 120°), y la carta Y da el mismo `|Γ|` (`gamma_admisible`); 100 cargas aleatorias contra `cmath`; ida y vuelta ROE → `|Γ|` → ROE a 10⁻⁴⁰ |
| vistas | tono de 0,5 V a 1 kHz en un bin exacto (fs = 8 kHz, N = 256): pico a 1000 Hz y `20·log₁₀ 0,5 = −6,02 dB`; barrido con un fallo en el máximo (el fallo no cuenta); I-V y trazador con valores a mano; Nyquist de `1/(1+jω)` desde un Bode de 1201 puntos: d ≈ 1 y el círculo de `d_min = 0,5` está a 0,5 de −1 (10⁻¹²); Smith CI-RF-06: el círculo de S = 4 tiene radio 0,6 del círculo unidad |

**Mutaciones a mano: 21 diseñadas, 21 ejecutadas, 21 detectadas** (15 en el dominio: la exclusión de la continua, el
desempate, el umbral `< 0` del veredicto, el estado SIN VERIFICAR, el recorte de `t` a `[0, 1]`, los segmentos,
`Ms = 1/d`, `ROE = (1+g)/(1−g)`, `(S−1)/(S+1)`, `|Γ| ≥ 1`, `S ≥ 1`…; 6 en las vistas: el aviso del Nyquist, f = 0 en
la máscara, la familia vacía del trazador, la unidad del panel, el radio del círculo de Smith y los marcadores del
barrido). Script en el bloc de notas de la sesión, no versionado.

## 3. Lo que no se ha demostrado

- Nada se ha visto en pantalla real (círculos, marcadores, legibilidad de las etiquetas).
- El margen de módulo no se ha contrastado con un sistema real de laboratorio; los oráculos son funciones
  analíticas y poligonales.
- No hay ningún criterio de diseño (p. ej. «Ms ≤ 2») impuesto por defecto: la especificación la pone el usuario.
- La CI de GitHub no se ejecutó (los trabajos acaban sin runner, como en las olas anteriores).

## 4. Comandos

```
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola40_*.py -q -o addopts="" -p no:cacheprovider
```
Resultado observado: 23 pasan.

Batería amplia (local, no CI): todos los `tests/test_circuits_ci7_*.py` más todos los ficheros que importan las
vistas tocadas, `ui.simulation`, `ui.circuits` o `anotaciones` (91 ficheros), y `test_circuits_matriz_trazable.py`,
con `-m "not slow and not perf and not external"`: **1769 pasan, 1 falla**, 2 saltadas, 3 deseleccionadas
(558 s). El fallo era `test_el_documento_generado_esta_al_dia`: `CIRCUITS_MATRIX.md` no listaba el fichero de
pruebas nuevo en `CI-RF-09`. Se regeneró con `python tests/circuits_matriz_logica.py --write` (cambia solo esa
fila) y la puerta da 10 pasan. **No** se ejecutó la suite completa (19 440 pruebas), ni `slow`/`perf`/`external`,
ni la CI de GitHub.
