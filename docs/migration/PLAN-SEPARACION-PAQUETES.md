# Plan: sacar de `domain/circuits` lo que no es de Circuitos

Fecha: 2026-10-31. Estado: **plan aprobado en sus destinos; S-3 ejecutado el 2026-12-14 (opción A de D-S3, ver `docs/gates/GATE-SEPARACION-S3.md`). Resto de pasos sin ejecutar.**

## 1. Por qué

En CI-R (2026-10-30) se movió el antiguo paquete de ingeniería **entero** a `domain/circuits`
por decisión del usuario. Con él entraron paquetes que no son del laboratorio de
Circuitos: `mathlab`, `physics`, `signals`, `dsp`, `orbital`, `satcom`,
`digital` y `digital_circuit.py`. Este plan los saca a su sitio. Es una fase
**propia**, separada del cierre de CI-R: CI-R se cierra sin ella.

**Se queda en `domain/circuits/`** (mapa de `CIRCUITS_LAB.md` §3.8): `mna`, `ac`,
`thevenin`, `control`, `metrology`, `rf`, `lab`, `circuits`, `structural` (D28),
`comms` (D29, a revisar con Signals), `symbolic` y `math` (hasta S-5), `gum.py`,
`circuit.py`, `simulation.py`, `units.py`, `equations.py`, `calc.py`, `models.py`,
y los demás que §3.8 marca como núcleo.

## 2. Destinos (decididos por el usuario el 2026-10-31)

| Paquete hoy | Destino | Laboratorio dueño |
|---|---|---|
| `domain/circuits/digital/`, `digital_circuit.py` | `domain/digital/` | Digital Design |
| `domain/circuits/orbital/`, `satcom/` | `domain/aerospace/{orbital,satcom}` | Aerospace |
| `domain/circuits/dsp/`, `signals/` | `domain/signals/` (con `dsp/` dentro) | Signals |
| `domain/circuits/physics/` | `domain/physics/` | Physics |
| `domain/circuits/math/`, `symbolic/` | `domain/math_core/` (D25) | Math (compartido) |
| `domain/circuits/mathlab/` | `domain/mathlab/` | Math |

## 3. Inventario (medido el 2026-10-31 con `git grep`)

| Paquete | Líneas `.py` | Ficheros de `src` fuera de él que lo importan | Ficheros de `tests` | Docs que lo citan |
|---|---|---|---|---|
| `digital` (+ `digital_circuit.py`, 300) | 1 981 | `execution/digital.py`, `application/digital_service.py`, `application/digital_design.py` y 9 de `domain/circuits` (incluido el propio `digital_circuit.py`) | 11 | 5 gates, 2 labs |
| `orbital` | 648 | `execution/orbital.py`, `ui/aerospace`, `ui/modules` | 3 | 1 gate, 1 lab |
| `satcom` | 1 570 | `execution/engineering_deep.py` | 2 | — |
| `dsp` | 2 229 | `execution/engineering_deep.py` y 4 de Circuitos (`conversion_ad.py` ×2, `conversion_ad_ext.py`, `osciladores_verificacion.py`: `dsp.dft.fft`) | 4 | 1 gate, 1 lab |
| `signals` | 10 468 | `ui/signals_lab`, `application/signals_service` | 14 | 2 labs |
| `physics` | 23 526 | `ui/physics_lab` | 24 | 2 labs |
| `mathlab` | 95 056 | `ui/math_lab`, `ui/physics_lab`, `application/mathlab_bridge`, `physics` (34 imports), `signals` (3) y Circuitos (18) | 114 | 4 superpowers, 2 labs, 2 architecture |

### 3.1 Dependencias entre paquetes (imports, medido)

| De → a | Imports | Qué usa |
|---|---|---|
| `orbital` → Circuitos | 14 | `math`, `control.errors` |
| `satcom` → Circuitos | 24 | `control.errors`, `math`, `comms.metrics`, `rf.margins`, `metrology`, `control.response` |
| `dsp` → Circuitos | 21 | `control.{errors,poly,stability,tf}`, `math`, `metrology`, `units` |
| Circuitos → `dsp` | 4 | `dsp.dft.fft` |
| `mathlab` → Circuitos | 14 | `symbolic` (13), `math.rational` (1) |
| Circuitos → `mathlab` | 18 | `estadistica`, `eventos`, `probabilidad`, `senales` (desde `metrology`, `control`, `circuits/simulacion.py`, `circuits/semiconductores.py`) |
| `physics` → `mathlab` | 34 | — |
| `signals` → `mathlab` | 3 | — |
| `digital` → nada de lo anterior | 0 | — |

**Ciclos que hay que romper:** Circuitos ↔ `dsp` y Circuitos ↔ `mathlab`. Mientras
todo vive en el mismo paquete no se ven; al separar, quedan como ciclos entre
paquetes de primer nivel.

## 4. Orden y pasos

De menos a más riesgo. Cada paso es **independiente** y deja la suite como estaba.

| Paso | Qué | Riesgo | Bloqueo |
|---|---|---|---|
| **S-0** Línea base | Suite completa (todas las marcas) en `main`, guardada por fichero; etiqueta `pre-separacion` | — | Arreglar o aislar el cuelgue de `pytest -n 8` hacia el 95 % (visto en la auditoría CI-0..CI-5), o fijar la ejecución por trozos como oficial |
| **S-1** `digital` → `domain/digital` | Sin dependencias con Circuitos. Incluye `execution/digital.py` y los servicios de aplicación (solo imports) | Bajo | — |
| **S-2** `orbital`, `satcom` → `domain/aerospace` | Dependencia solo hacia Circuitos (Aerospace consume `math`, `control.errors`, `comms`, `rf`): sin ciclo | Bajo | — |
| **S-3** `dsp`, `signals` → `domain/signals` | Romper Circuitos ↔ `dsp` | Medio | **Decisión D-S3** (abajo) |
| **S-4** `physics` → `domain/physics` | Solo depende de `mathlab`; sigue importándolo donde esté | Bajo–medio | — |
| **S-5** `math`, `symbolic` → `domain/math_core` | Lo que D25 dejó para cuando Math Lab cree el paquete común. Los 13+1 imports de `mathlab` y los de `dsp`/`orbital`/`satcom` pasan a `math_core` | Medio–alto (lo usa todo) | Acuerdo de Math Lab (D25) |
| **S-6** `mathlab` → `domain/mathlab` | Con S-5 hecho, `mathlab` ya no importa Circuitos: el ciclo se rompe solo y queda Circuitos → `mathlab` | Alto (95 k líneas, 114 tests) | S-5 |

### Decisión D-S3 (resuelta 2026-12-14: opción A explícita): el ciclo Circuitos ↔ `dsp`

`test_architecture.py::test_dsp_layer_direction` permite que `dsp` use `control`
hacia abajo y prohíbe que `control`, `mna`, `ac` y `lab` usen `dsp`; pero
`circuits/` (el subpaquete del laboratorio) usa `dsp.dft.fft` en 4 sitios.

| Opción | Efecto |
|---|---|
| **A (recomendada)**: lo genérico que usa `dsp` (`control.errors`, `math`) va a `math_core` (S-5) y `dsp` deja de importar Circuitos salvo `control` | Signals → Circuitos.control y Circuitos → Signals (`fft`): sigue habiendo ciclo de paquete, pero no de módulo; hay que aceptarlo explícitamente o mover `control.{poly,tf,stability}` también |
| B: Circuitos deja de usar `dsp.fft` (FFT propia o en `math_core`) | Signals → Circuitos solo; sin ciclo. Duplica o mueve la FFT |
| C: hacer S-3 después de S-5 | Reduce el ciclo a `control.*` y `fft`; la decisión entre A y B se toma con menos piezas |

Recomendación: **C y luego B** (la FFT es matemática general, su sitio natural es
`math_core`).

## 5. Cómo se hace cada paso (reglas heredadas de CI-R)

1. **`git mv`** en un commit sin otros cambios (conserva el historial).
2. **Codemod** mecánico de imports en `src`, `tests` y `docs`; otro commit.
3. **Sin alias de paquete** (como D2): no se deja `domain.circuits.<x>` apuntando
   al sitio nuevo. Los proyectos guardados guardan etiquetas de esquema, no rutas
   de módulo (§3.7.2); **se prueba** cargando un proyecto guardado antes del paso.
4. Las **etiquetas de traza** `engineering.*` no se tocan (entran en los digests).
5. **Prueba de no-referencias**: como `test_circuits_ci_r_sin_referencias.py`,
   falla si queda `domain.circuits.<x>` en `src`, `tests` o `docs` (salvo
   históricos: CHANGELOG y gates cerrados).
6. **Pruebas de arquitectura**: `test_architecture.py` busca hoy `dsp`, `rf` y
   `comms` bajo `domain/circuits`; se actualizan las rutas sin relajar las reglas.
7. **Manifiesto de hashes** de los ficheros movidos (contenido antes = después,
   salvo líneas de import), como pedía CI-R.2 para `digital`.
8. **Criterio de salida**: mismo número de pruebas por fichero, mismos resultados
   que S-0; prueba de humo de la app (abrir el laboratorio afectado y uno de
   Circuitos). Gate `docs/gates/GATE-SEPARACION-S<n>.md`.

## 6. Alcance entre laboratorios

Cada paso toca código y documentación de **otro** laboratorio (Digital Design,
Aerospace, Signals, Physics, Math). Por AGENTS.md, cada paso necesita el visto
bueno explícito del usuario antes de empezar; este plan no lo da por adelantado.
Los cambios en la documentación de esos laboratorios se limitan a **rutas**; no
se cambia su comportamiento ni su estado.

## 7. Lo que este plan no sabe todavía

- Si hay imports dinámicos (cadenas con rutas de módulo, `importlib`) que el
  `git grep` no ve: el inventario de S-0 debe buscarlos.
- Si `packaging/windows/academicore.spec` u otra configuración de empaquetado
  lista rutas de módulo.
- El coste real de S-5/S-6; las cifras de §3 son tamaños, no estimaciones.
