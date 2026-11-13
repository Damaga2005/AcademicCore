# Gate: CI-7 ola 18 — medidas reales (CSV), desviación y diagnóstico guiado (§8.10)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec `docs/labs/CIRCUITS_LAB.md`
§8.10 («importar medidas reales (CSV) y comparar con la simulación, con desviación y
diagnóstico guiado») · Gate previo `GATE-CIRCUITS-LAB-CI7-15.md` §4.

## 1. Veredicto

**Hecho para el Bode, CI-7 sigue sin cierre formal.**

- `circuits/medidas_reales.py` (fuera del paquete `lab` porque N-091/N-092 prohíben ahí ciertos
  módulos):
  - `importa_medidas`: CSV `nombre[unidad]` de dos columnas, con coma o con punto y coma y coma
    decimal, o el CSV de las gráficas (`x,curva,y`) eligiendo la curva. Rehúsa NaN, infinitos,
    celdas vacías, x repetidas y columnas de más. Si las filas no venían ordenadas, las ordena y
    lo avisa.
  - `compara_medidas`: interpola la simulación en cada x medida (lineal, o en log x). En dB da
    la diferencia y el cociente de amplitudes; en lineal, la desviación relativa, o `None` si la
    simulada es 0. Los puntos fuera de rango se cuentan aparte. Unidades distintas se rehúsan.
  - `diagnostico`: seis **reglas declaradas** que devuelven **sugerencias**, no causas
    (concuerda / ganancia constante con la R_th que daría ese error con 10 MΩ / polo de más con
    `f_p` estimada y, con R_th, la C / offset / ruido / sin patrón). El texto lo dice: «no causas
    probadas».
- Vista: botón «Importar medidas (CSV)…» en el Bode. Superpone la medida (estilo «puntos») y
  enseña la comparación y la sugerencia. Acepta Hz, kHz y MHz; otra cosa la rehúsa y lo dice.
- **Sin hacer**: importar medidas en el osciloscopio y en el barrido (solo el Bode); el
  diagnóstico no mira la fase.

## 2. Evidencia

`tests/test_circuits_ci7_ola18_medidas.py`: **43** pruebas.

Oráculos: las «medidas» se fabrican con una perturbación conocida, en forma cerrada, sobre un
paso bajo de 1 kHz:

| Perturbación | Regla esperada | Número comprobado |
|---|---|---|
| +8 % de ganancia (el ejemplo del spec) | ganancia | media 0,08 (1e-25) |
| ×10/11 (voltímetro de 10 MΩ sobre 1 MΩ) | ganancia | media −1/11 y R_th = 10⁶ Ω (1e-25) |
| polo de más en 50 kHz | polo | f_p = 50 kHz (1e-20); C = 1/(2π·f_p·10⁶) con `mpmath` (1e-30) |
| ±0,05 dB alternos | concuerda | — |
| +0,1 V sobre una senoide | offset | media 0,1 |
| ruido simétrico de media cero (5 semillas) | ruido | — |
| muesca a media banda | no es polo | — |
| 1 + 0,2·x² | sin patrón | — |

La interpolación se comprueba con rectas en x y en log x, donde es exacta. Las reglas son
heurísticas: estas pruebas fijan lo que sugieren **en estos casos**, no que acierten la causa en
general.

Mutaciones a mano: **19**. Detectadas a la primera 17. Las otras dos:

- la caída monótona de la regla del polo no estaba probada; se añadió la prueba de la muesca;
- la comprobación de unidades no llegó a aplicarse en el primer intento (el texto de la mutación
  no casaba); repetida, se detecta.

## 3. Lo que queda abierto

- Medidas en el osciloscopio (t, v) y en el barrido: el dominio lo admite, la vista no lo ofrece.
- Diagnóstico de fase, y los umbrales de las reglas (`UMBRALES`) sin validar con medidas reales
  de laboratorio.
- CI de GitHub, no ejecutada.

## Suite completa (2026-11-13, local, no CI)

Después de las olas 16, 17 y 18: **18 759 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`,
`perf` ni `external` (detalle en `docs/testing/TEST-SUITE.md`). Antes de lanzarla, la batería de
CI-7 y del laboratorio dio 1 fallo propio: la prueba de la página de la ola 15 esperaba una sola
fila de comparación y ahora también sale la medida `vdc`. Se actualizó esa prueba (comportamiento
buscado, no regresión).

> **Nota posterior (2026-11-13):** las medidas en el osciloscopio y en el barrido se hicieron en
> `GATE-CIRCUITS-LAB-CI7-20.md`, que también corrigió un redondeo a 28 cifras en la conversión de
> unidades del Bode de esta ola.
