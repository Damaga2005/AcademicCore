# Gate: CI-3 ola 1 — Dibujo dinámico (dominio)

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §6 (dominio; sin
animación aún) · Código: `src/academic_core/domain/engineering/circuits/dibujo.py`

Nueve modos de análisis como DATOS puros: cada uno transforma el
circuito, explica cada sustitución (qué cambia y por qué) y se comprueba
por motor real antes de ofrecerse. La animación y las capas van en la
ola 2 sobre `ui/schematic.py`.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| 9 modos declarados | ✔ | `MODOS` + `LEYENDAS` con una línea por modo |
| DC | ✔ | `dc_equivalent` + comprobación de que cada C/L quedó sustituido |
| Media banda | ✔ | sin C/L/fuente DC sobrevivientes; autocurto y referencia comprobados |
| Pequeña señal | ✔ | D→rd, Q→híbrido-π, M/J→G+ro; tensiones de nodo contra el motor (módulo 5 %, fase 0.05 rad) |
| Thévenin | ✔ | colapsa a Vth+Rth y las cargas de prueba del motor cuadran |
| Fasores | ✔ | frecuencia positiva; choque con `frequency` declarada detectado |
| Dos puertos | ✔ | Z/Y/H/G/ABCD por el motor con puertos validados |
| Transitorio / conmutación | ✔ | condiciones iniciales pedidas; dinámica sustituida a fuentes |
| Diodo por tramos | ✔ | ON/OFF/Vγ por diodo; estados inventados rechazados |
| Degeneraciones dichas, no ocultadas | ✔ | paso bajo en media banda, sin fuente AC, sin nada que transformar |

**30 pruebas** en `tests/test_circuits_ci3.py`.

## 2. Bugs y decisiones

| # | Punto |
|---|---|
| 1 | Media banda se comía el componente cortocircuitado sin fundir los nudos (la red quedaba entera colgando). Ahora funde y quita. |
| 2 | Pequeña señal quitaba la fuente DC en vez de ponerla a tierra: `vcc` quedaba flotante y el AC daba basura. Ahora la V se sustituye por una de 0 V. |
| 3 | Signo de la fuente G del híbrido-π: el colector subía en vez de hundirse (180°). Convención canónica (el hallazgo de CI-5): el + al emisor. |
| 4 | `sin nudos que comparar` cuando todo cuadraba EXACTO (no registraba nodos). Contador de nudos comparados. |
| 5 | `solve_ac` ignora `ac_mag`: en el incremental el valor DC es la magnitud del fasor y se copia. |
| 6 | Degenerancia medida por autocurto (dos pines en el mismo nudo) y pérdida de referencia, no por número de nudos vivos. |
| 7 | Nudos huérfanos al quitar dinámica se pegan a «0» (`_nudos_flotantes`) para no dejar cuelgues falsos. |

## 3. Límites honestos

1. **Sin animación ni capas.** Ola 2 (UI): el dominio entrega la lista
   de operaciones, la UI la reproduce fotograma a fotograma.
2. **Sin modelos de conmutadores ni subcircuitos.** Interruptores,
   CI-4; subcircuitos, especificación pendiente.
3. **Sin Bode/Nyquist/Smith.** Los modos son de topología; las gráficas
   son CI-7 y usan estos mismos circuitos.
4. **MOS/JFET sin cuerpo ni λ reales** en el incremental (gm+ro; γ y
   λ finos, CI-9).
