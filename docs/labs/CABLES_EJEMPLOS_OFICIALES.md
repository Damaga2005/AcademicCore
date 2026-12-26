# «Elegir un cable»: ejemplos con solución oficial

Fuente: Ministerio de Ciencia y Tecnología, *Guía técnica de aplicación del Reglamento electrotécnico para baja tensión*, **GUÍA-BT-ANEXO 2, «Cálculo de las caídas de tensión»**, edición sep. 2003, revisión 1, apartado 5. Leída el 2026-12-25 en una copia de plcmadrid.es, no en la web del Ministerio. Pruebas: `tests/test_cable_sizing.py`. Entrada: `application.cable_sizing.study`.

Tolerancia: la sección normalizada, exacta; la calculada, una unidad de la última cifra que da la guía (redondea unas veces y corta otras).

| Ejemplo | Guía: calculada → elegida | App: calculada → elegida | Resultado |
|---|---|---|---|
| 1. Línea general de 145 kW, 40 m, cos φ 0,9 | — → 240 mm² (con su tabla 5) | → 300 mm² | **No coincide** |
| 2. Derivación, 25 A, 10 m | 4,52 → 6 | 4,529 → 6 | Coincide |
| 3. Derivación, 25 A, 22 m | 9,96 → 10 | 9,964 → 10 | Coincide |
| 3. Enchufes, 16 A, 30 m | 2,9 → 4 | 2,899 → 4 | Coincide |
| 4. Derivación, 25 A, 35 m | 15,85 → 16 | 15,85 → 16 | Coincide |
| 5. Derivación, 40 A, 10 m | 7,2 → 10 | 7,246 → 10 | Coincide |
| 5. Derivación, 40 A, 22 m | 15,9 → 16 | 15,94 → 16 | Coincide |
| 5. Derivación, 40 A, 35 m | 25,3 → 35 | 25,36 → 35 | Coincide |

En alcance: 8. Coinciden: 7. No coinciden: 1. Sin resolver: 0. Excluidos: 0.

**Ejemplo 1.** La guía no usa la fórmula, sino su tabla 5 (caída por amperio y kilómetro, con una reactancia que no declara). La app usa 0,1 Ω/km, el valor que la misma guía aconseja a falta de datos, y pide un cable más grueso.

**No demostrado.** Los siete casos son monofásicos, de cobre con PVC y cos φ = 1, y en todos manda la caída de tensión. No hay ningún caso oficial de línea enterrada, aluminio, factores de corrección ni cortocircuito: esos solo se han comprobado rehaciendo la cuenta aparte.

**Fuera.** Las intensidades admisibles para interiores (ITC-BT-19, tabla 1; el BOE la publica como imagen: las escribe quien usa la app), redes aéreas (ITC-BT-06), varias cargas en la misma línea, neutro y conductor de protección, y las secciones mínimas que fija cada instrucción.
