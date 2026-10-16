# Gate: CI-8 ola 4 — Analógico (§14.2.4)

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §14.2.4 · Código:
`src/academic_core/domain/engineering/circuits/calc_analogico.py`

Cuarta ola de CI-8: 10 calculadoras analógicas por fórmula cerrada con
comprobación ejecutada. Sin macromodelos ni simulación (CI-9): cada
ficha dice el suyo. Con esto CI-8 cubre §14.2.1–14.2.4 salvo lo que
pide modelos de CI-9.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Op-amp real (GBW/slew/errores) | ✔ | β recompuesta + SR recompuesto |
| Realimentación | ✔ | β recompuesta + sentidos (Af<A, des≥1, BW/Rin↑, Rout↓) |
| Filtro pasivo 1.er orden | ✔ | \|H(fc)\|=1/√2 + R·C·2π·fc=1 + H(jω) compleja |
| Sallen-Key + Butterworth | ✔ | fc y Q recompuestas |
| Orden Butterworth mínimo | ✔ | N cumple y N−1 no llega |
| Wien + 555 ×2 | ✔ | periodo + descomposición alta/baja |
| Schmitt | ✔ | Vsat recompuesto |
| Espejo | ✔ | Iref recompuesta |
| ADC (LSB/SQNR/ENOB/Nyquist) | ✔ | N recompuesto |
| Ruido + Friis | ✔ | Vn²=4kTRB + Friis en racionales |

**24 pruebas** en `tests/test_circuits_ci8_ola4.py`.

## 2. Decisiones

1. **Sin motor de control para la estática.** Su contrato rechaza
   denominadores de grado 0 y una β estática no cabe; el lazo dinámico
   con Nyquist es CI-12. Se dice en el código.
2. **Butterworth perdona 0.05 dB en Ap.** Da 10·log10(2) = 3.0103 dB en
   fp por construcción; exigir 3.000 exacto haría incumplir siempre al
   caso de libro Ap = 3. En As no se perdona nada.
3. **Segundos caminos no circulares.** Donde la inversa era la misma
   cuenta al revés se añadió otra aritmética (compleja, racionales) o
   una descomposición distinta (alta/baja del 555, SR recompuesto).
4. **555 con 1.44 y 0.693.** La descomposición alta+baja tolera 0.5 %
   porque 1.44 ≈ 1/0.693 redondeado.

## 3. Límites honestos

1. **PLL, distorsión e IMD fuera.** Piden dinámica de lazo o espectro
   (CI-12/CI-6); se listan como no cubiertas, no como aproximadas.
2. **Filtros activos de orden > 2 por cascada** (cada etapa Sallen-Key
   por separado); Chebyshev/Cauer, en CI-9 con sensibilidades.
3. **CMRR/PSRR/jitter/INL/1-f fuera.** Todos nombrados en su ficha.
4. **Sin UI**, como las olas anteriores.
