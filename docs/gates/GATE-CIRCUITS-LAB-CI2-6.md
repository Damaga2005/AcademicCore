# Gate: CI-2 ola 6 — Bode y síntesis inversa

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §5 (Bode directo/inverso) · Código: `src/academic_core/domain/engineering/circuits/{bode,sintesis}.py`

Sexta ola de CI-2: asíntotas por suma de contribuciones, curva real en complejos Decimal-50, errores explícitos por esquina y lectura inversa pendientes→H(s) con chequeo de fase. H(s) declara su ambigüedad; el sketch RC declara su hipótesis (efecto de carga).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Asíntotas por tramos | ✔ | pendientes acumuladas, fase ±90° en [ω/10, 10ω] |
| Curva real exacta | ✔ | complejos Decimal-50; 3.01 dB en esquina simple |
| Errores explícitos | ✔ | simple ∓3 dB, 2.º orden 20·log10(Q), con tolerancia |
| Síntesis por pendientes | ✔ | Δ±20n → polo/cero; K por punto de lectura |
| Fase como comprobación | ✔ | no cuadra → propone complejo/SPD, no finge unicidad |
| Sketch sin valores | ✔ | RC/CR por polo/cero real + hipótesis de desacople |

**8 pruebas** en `tests/test_circuits_ci2_bode.py`.

## 2. Límites honestos

1. **Sin Q resonante verificado contra pico medido**: la fórmula 20·log10(Q) es teórica; la curva la confirma en la esquina.
2. **Sin exámenes reales**: última ola pendiente (§5, requiere transcribir enunciados).
