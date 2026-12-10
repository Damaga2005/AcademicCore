# Informe · ejercicios reales UPV/EHU (DE) contra el motor

Fecha: 2026-12-07 · Protocolo: `docs/labs/ci9_ejercicios_reales/PROTOCOLO.md` ·
Catálogo: `CATALOGO.md` · Redes: `redes/`.

## Qué se ha hecho

Se han leído los ocho PDF de la colección de Dispositivos Electrónicos de la
UPV/EHU (enunciados `00/02/04/06` y soluciones `01/03/05/07`) y se ha
transcrito enunciado, datos y respuesta oficial de 14 casos. En cada uno se ha
llamado al motor por su API pública (`academic_core.domain.circuits.circuits…`)
y se ha comparado con la respuesta oficial con una tolerancia declarada y
justificada. Las redes de los casos circuitales están en `redes/`.

## Recuento

| Estado | Casos |
|---|---|
| en alcance (catalogados) | 14 |
| **coincide** | **8** (EHU-SEM-01, EHU-SEM-03, EHU-SEM-06, EHU-DIO-01, EHU-DIO-02, EHU-DIO-02b, EHU-DIO-05, EHU-DIO-12) |
| discrepa | 4 (EHU-SEM-02, EHU-DIO-13, EHU-FET-01, EHU-BJT-06: una cifra cada uno) |
| parcial | 2 (EHU-SEM-04, EHU-FET-05) |
| no soportado | 0 |
| excluido | 0 |

Revisión del 2026-12-10: EHU-SEM-03 pasa a coincide (`calc_exceso_portadores`); EHU-DIO-13 (`calc_diodo_ajuste`) y EHU-FET-01 (`calc_jfet_diseno`) pasan de no soportado a discrepa en una cifra cada uno (I0 y RS); EHU-SEM-04 a parcial; EHU-BJT-06 pasa de no soportado a discrepa en `β` (`calc_bjt_componentes`: `γ`, `αT`, `α`, `I_C0` coinciden). Más tarde el mismo día: la incoherencia de EHU-DIO-02b (aquí «no soportado», «coincide» en la revisión `EHU_DE_2`) se resuelve a **coincide** con prueba; además, SEM-01, DIO-01, DIO-02 y DIO-12, que figuraban como «coincide» sin ninguna prueba con su id, la tienen ya (`tests/test_circuits_ehu_de_oficial.py`, el motor hace la cuenta: `ni2=` y `tau_n`/`tau_p` evitan entradas derivadas). EHU-DIO-05 pasa a coincide con la nueva salida `fraccion_electrones`. SEM-02 (fila de 300 K) y FET-05 (punto Q) tienen prueba de su parte coincidente y siguen parciales. EHU-SEM-06 pasa a coincide con `calc_fotorresistencia` (apartado a, simbólico, excluido). EHU-SEM-02 pasa de parcial a discrepa en una celda de 20 (`calc_portadores_ionizacion`: n a 251 K, 0,005444 frente a 0,0055).

Un conjunto que coincide valida solo esos ejercicios, no el motor en general.

## No intentados (excluidos de entrada, no catalogados)

La mayoría de los ejercicios de la colección esconden el circuito en una
**figura raster** (no hay texto ni vectorial que transcribir, y no hay OCR en el
entorno). Se han excluido sin adivinar la topología a partir de la respuesta:

- Diodo: 7, 11, 14-26, 28-31 (el 30 además pide leer una gráfica C-V).
- BJT: todos los problemas de circuito (estáticos 2-4, 7-14; dinámicos 1-14); el 6 es el único de tecnología, catalogado.
- FET: 2-4, 6-11 salvo el 5; el 1 es de diseño y sí se cataloga.

## Carencias del motor encontradas (no se han corregido aquí)

1. **`calc_is_diodo` revienta en inversa grande**: con `V = −10 V` lanza `decimal.DivisionByZero` al calcular `rd = vt/(i_v + i_s)` porque `exp(−400)` es indistinguible de 0 en el contexto y `i_v + i_s = 0` (`dispositivos_ext.py`). Evidencia: EHU-DIO-02b.
2. **Sin generación-recombinación ni transitorio de exceso**: no hay calculadora de régimen estacionario con `G` óptica (`G·τ`) ni de decaimiento del exceso. Evidencia: EHU-SEM-03.
3. **Sin inversa resistividad → dopaje** (ni elección de movilidad por gráficas). Evidencia: EHU-SEM-04. La inversa existe desde el 2026-12-10 (`calc_dopado_desde_resistividad`): `n0` y `p0` coinciden; `μp` de gráficas sigue sin soporte, y EHU-SEM-04 pasa a parcial.
4. **Sin extracción de parámetros de modelo de diodo** (`m`, `I0`, `Vγ`, `Rf`) a partir de puntos I-V. Evidencia: EHU-DIO-13.
5. **Cadena de componentes de corriente del BJT incompleta**: solo `β_F` del modelo de base corta (`calc_bjt_base_corta`); no da `γ`, `αT`, `α` ni `IC0`, y su `β_F = 1071` dista 5,9× del oficial 180,94 (emisor largo y recombinación en base fuera del modelo). Evidencia: EHU-BJT-06. Desde el 2026-12-10 `calc_bjt_componentes` (anchuras finitas, coth/cosh exactos) da `γ`, `αT`, `α`, `β`, `I_C0` e `I_CBO`: coinciden todas salvo `β` (179,75 frente a 180,94).
6. **Sin diseño inverso de JFET**: `calc_jfet` solo resuelve el punto Q con `RD`/`RS` dados (para MOS sí existe `calc_mos_diseno`). Evidencia: EHU-FET-01.
7. **La ganancia de pequeña señal del JFET no se devuelve**: `calc_jfet` da `gm` pero no `Av` (hay camino AC de JFET en el MNA, pero no calculadora de ejercicio). Evidencia: EHU-FET-05.
8. **`calc_portadores` no acepta `ni(T)` directa ni fracciones de ionización**: su `ni` está anclado a 300 K y se escala con `T`; asume ionización total. Evidencia: EHU-SEM-02. Desde el 2026-12-10 `calc_portadores_ionizacion` toma la fracción ionizada y la `ni` como datos.
9. **Fotorresistencia intrínseca**: `calc_resistencia_barra` exige dopaje > 0 y no admite movilidades del enunciado, así que solo se puede calcular `ρ`, no `R`. Evidencia: EHU-SEM-06. Resuelto el 2026-12-10 con `calc_fotorresistencia` (τ = 2τ₀ exacta en el intrínseco, exceso, R a oscuras, iluminada y tras apagar).

## Pendiente

- Las carencias 1-9, si se quieren cerrar, son trabajo de motor en fases posteriores.
- El resto de la colección UPV/EHU (figuras) queda pendiente de un flujo de transcripción de esquemas (OCR/visión o transcripción manual documentada); no se ha intentado.
- No se ha ejecutado la suite completa de tests (solo comandos dirigidos), ni CI.

## Qué no está probado

Solo se ha validado lo que dice `CATALOGO.md`: 14 ejercicios nombrados, 4 de ellos
resueltos con coincidencia. No hay ninguna afirmación de corrección general del
motor a partir de este conjunto.

## Reproducción

Los casos se ejecutaron con:

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
python <script con las llamadas del CATALOGO.md>
```

Cada entrada del catálogo anota el import y la llamada exactos. Los netlists se
resuelven con `spice.parse_spice(texto)` y
`academic_core.domain.circuits.mna.nonlinear.solve_nonlinear_dc(circuito)`.
