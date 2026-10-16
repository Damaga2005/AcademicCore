# Gate: CI-8 ola 2 — Alterna, unidades y diseño con serie E

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §14.2.1 (resto AC),
§14.2.2 (resto) y §14.3 (diseño) · Código:
`src/academic_core/domain/engineering/circuits/{calc_ac,calc_unidades}.py`
más `calc_divisor_diseno` en `calc_dc.py`

Segunda ola de CI-8: 15 calculadoras (9 de alterna, 5 de unidades, 1 de
diseño). Cada una con ficha B.4, traza con motivo y segundo camino
ejecutado. Lo que pide modelos de CI-9 o series E48+ sigue fuera y se
dice en cada ficha.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Z de R/L/C con MNA complejo | ✔ | fórmula contra fuente de prueba (`measure_port` test) en módulo y fase |
| Fasores ×4 operaciones | ✔ | muestreo temporal con correlación (±) y polar certificado + identidades (×/÷) |
| P/Q/S/fp + C de corrección | ✔ | S = VI\*/2 por vía compleja; C verificada recalculando el fp |
| Resonancia serie/paralelo | ✔ | \|Z(f0)\| = R y \|Z(f1)\| = R√2 evaluadas (banda estrecha declarada) |
| Trifásica Y/Δ | ✔ | potencia por vía línea y por vía fase |
| Trafo ideal | ✔ | primario medido contra n²·RL |
| Colores 4/5/6 bandas ↔ valor | ✔ | ida y vuelta + exhaustivo (valor→bandas) |
| Placas/solenoide/mutua | ✔ | fórmula inversa |
| Thevenin↔Norton | ✔ | carga por las dos vías |
| Neper, prefijos, dimensional, cifras, tolerancias | ✔ | ida y vuelta, relectura, segundo punto ×10, recuento, presupuesto GUM |
| Divisor inverso (5 parejas E12/E24) | ✔ | recálculo directo + error ordenado |

**51 pruebas** en `tests/test_circuits_ci8_ola2.py`.

## 2. Bugs y decisiones

| # | Punto |
|---|---|
| 1 | `Decimal(Fraction)` no existe: tres constructores usaban `Decimal()` directo sobre `Fraction` (neper, fase, geo). Patrón a vigilar en olas siguientes: siempre `_qdec`. |
| 2 | Convenciones en posición en `_res` (iban a `hipotesis` y reventaba el digest): las 9 llamadas de `calc_ac`/`calc_unidades` usan `conv=`/`validez=` con palabra clave. |
| 3 | El motor T define n como N2/N1 (Z = R/n²); la ficha usa n = N1/N2 (libro) y pasa 1/n al motor. Documentado en el código, verificado contra 400 Ω. |
| 4 | Oro/plata como alias de dorado/plateado: lo que escribe un alumno. |
| 5 | Colores: la tolerancia siempre va en `cols[n−1]`; el multiplicador en `cols[n−2]`. Valor→bandas devuelve la más cercana con error (no finge exactitud) y el exhaustivo lo confirma. |
| 6 | Geometría en SI plano (m², m, H): el lector no tiene m² compuesto y el precedente (razón dB) ya fijó que lo adimensional entra como número. Declarado en ficha. |
| 7 | Tolerancias: RSS analítico con sensibilidades exactas (serie) y `(Req/Ri)²` (paralelo) contra `evaluate_budget` del GUM (2 %). |
| 8 | Dimensional: coherencia = el motor evalúa sin error en el punto dado + misma dimensión al ×10. Lo incoherente se rechaza con el motivo del motor. |

## 3. Límites honestos

1. **Sin series E48+** (llega con §14.3 completo) y sin inversas de filtros/op-amp (olas de CI-9).
2. **f1/f2 por banda estrecha**: con Q baja el R√2 se desplaza; la validez lo dice.
3. **Cifras con mitad arriba** (ingeniería); GUM redondea distinto en sus informes y no se mezcla.
4. **Sin UI**: la pestaña sale con CI-8 completo.
