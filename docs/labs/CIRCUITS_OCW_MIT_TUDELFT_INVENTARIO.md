# Circuitos: material abierto de MIT OCW y TU Delft OCW (inventario honesto)

Fecha: 2026-11-15. Licencia de las fuentes: CC BY-NC-SA 4.0 (MIT OCW y TU Delft OCW). No se versionan los PDF; se cita la fuente
y se codifican los datos y las cifras impresas como casos de prueba.
Copias locales: `Downloads/Circuits_Lab_Ejercicios/` (6 cursos MIT en zip oficial + 13 PDF de TU Delft). Nota: la plataforma
de TU Delft OCW anuncia su sustitución a finales de 2026.

## 1. Qué se descargó y qué se ha usado

| Fuente | PDF descargados | Con «sol/answers» en el nombre | Probado en | Estado |
|---|---|---|---|---|
| MIT 6.101 (2007) | 59 | 6 | `tests/test_circuits_mit_ocw_6101.py` (21 pruebas) | **parcial**: PS1 P1,P2,P4,P5; PS2 P1,P4; PS3 P1; PS4 P1,P4. El hueco de `calc_jfet` se cerró |
| MIT 6.622 (2023) | 157 | 20 | `tests/test_circuits_mit_ocw_6622.py` (22 pruebas) |X PS3–PS5, PS7, PS9–PS10 y Assessments: no examinados (manuscritos, KPVS o datos de hojas de características) |
| MIT 6.622 ampliación | (en los 157) | PS5, PS6, PS8, PS10 | `tests/test_circuits_mit_ocw_6622_ampliacion.py` (24 pruebas) | **parcial**: PS5 térmico (datos reconstruidos y 2 discrepancias impresas), PS6.2–6.4 (numpy), PS8.1–8.3 (motor), PS10.1 y PS10.3 (motor fasorial). Casi todo aritmética/numpy: el motor no tiene calculadora térmica, de PWM ni de armónicos |
| MIT 6.012 exámenes | (en los 151) | exam1/2 S08, exam1/2 F09, exam2 S06 | `tests/test_circuits_mit_ocw_6012_examenes_motor.py` (el antiguo `..._6012_examenes.py` se retiró el 2026-11-29) | **parcial**: cifras impresas con ni = 1e10 y regla de 60 mV (aritmética propia), `calc_mos_ps` (gm) y un equivalente lineal con `G`. Contraste con `calc_pn`: Vbi 0,81 V frente a 0,84 impreso (constantes). Cualitativos y figuras: no probados |
| MIT 6.013 (2009) | 72 | 12 | `tests/test_circuits_mit_ocw_6013.py` (10 pruebas) | **parcial**: PS6.1(a), PS6.2(a)(b)(c), PS7.1(b)(c), PS7.2(a), examen P4(a)(b)(c) y quiz 2 P4 (el «2π» de C = 1e-10/2π se pierde en el texto y se dedujo de Zn = 1 − j impreso). El resto es campos/ondas planas: fuera del motor de circuitos |
| TU Delft ET4119 | 13 | 6 | `tests/test_circuits_tudelft_et4119.py` (6 pruebas) | **parcial**: HW2 P1. HW1 y HW2 P2 solo aritmética |
| MIT 6.003 (2011) | 111 | 25 | `tests/test_circuits_mit_ocw_6003_motor.py` (el antiguo `..._6003.py` se retiró el 2026-11-29) | **parcial**: HW7 P3 (oscilador RC de tres etapas, K = 8) , HW4 P6 (divisores y RLC) y HW9 P5 (RC con onda cuadrada). Revisadas todas las soluciones: solo sol04, sol07 y sol09 son circuitales; HW4 P4 (valor inicial/final) es Laplace puro y no se codificó |
| MIT 6.012 (2005 y 2009) | 151 | 13 | `tests/test_circuits_mit_ocw_6012_examenes_motor.py` (el antiguo `..._6012.py` se retiró el 2026-11-29) | **parcial**: diagnóstico P1–P3 y examen 1 S06 P1(a)(b). Examen 2, S08, 2005 y finales sin usar. **Dos discrepancias documentadas** (§2) |
| TU Delft ET4252 / ET8017 | (en los 13) | respuestas 2007–2009 | — | **no usado** |

Total de pruebas nuevas de este bloque: 118 (21 + 22 + 24 + 10 + 6 + 6 + 20 + 9); ejecutadas juntas con las 78 de García: 192 pasan. «Probado» significa: la cifra impresa de la solución oficial coincide con el motor y con un oráculo propio, bajo las tolerancias del redondeo impreso. No significa cobertura del curso.

## 2. Huecos del motor encontrados (y cuáles se cerraron)

**Cerrados en esta rama** (parámetros opcionales con el valor por defecto de antes; los resultados por defecto no cambian):
- `calc_jfet(..., vg=)`: puerta polarizada (6.101 PS3-P4: ID = 3,649 mA frente a 3,65 impreso). Antes era un hueco con una prueba que debía fallar al ampliarlo; ahora es una prueba real.
- `calc_bjt_q(..., vbe=, polaridad=)`: VBE seleccionable y PNP directo (resuelto por el circuito espejo NPN; las tensiones se devuelven en el sentido real y `VCE` sale negativa en activa).
- `calc_semiconductor(..., ni=, mu_n=, mu_p=)` y `calc_pn(..., ni=)`: constantes de material seleccionables. Con ni = 1e10 cm⁻³ y μp = 600 cm²/Vs el motor da σ = 0,961 S/cm (impreso 0,96) y Vbi = 0,833 V (impreso 0,84; la diferencia es kT/q = 25,85 mV frente a la regla de 60 mV).

**Siguen abiertos:**
- `calc_bjt_q` y la comprobación Ebers-Moll interna usan `Is` ajustada al IC calculado cuando `vbe` ≠ 0,7 V (solo para el sello; no cambia el resultado).
- **Discrepancia en la solución impresa (6.012 diagnóstico P3)**: con C = 4 V⁻² del enunciado, R = 20,4 Ω en V = 2 V; la solución imprime 40 Ω (correspondería a C = 2 V⁻²). No es un fallo del motor.
- **Discrepancias de las soluciones impresas (6.622)**: PS5.3 RSA 5,84 frente a 5,64 que sale de su propio 11,25 W; PS5.2 3,43 vías frente a 3,456.
- Convenio de `G` (VCCS): entrega la corriente en el pin «+»; la orientación contraria da un circuito distinto (comprobado en 6.012 diagnóstico P1).
- Para las reconstrucciones de circuitos a partir de la solución impresa (6.101 PS4 P1 y P4; 6.012 diagnóstico P1) la figura no estaba disponible: son interpretaciones mías contrastadas con las cifras impresas.
- **Sin calculadora en el motor** (no tocado): térmica con vías/pulsos, rectificadores trifásicos y con Ls, inversor trifásico, diseño de inductores, THD de PWM, puente completo y perfiles de portadores.

## 3. Lo que esto no prueba

- Ni cierra el criterio (b) de CI-1/CI-2 ni de ninguna otra fase; añade evidencia parcial a CI-1, CI-2, CI-9, CI-10 y CI-11.
- Las soluciones manuscritas (6.622 Assessments, PS5–PS10; 6.012) están escaneadas y no se han leído.
- La CI de GitHub no se ha ejecutado.

**Estado 2026-11-29 (regla 11: «el motor resuelve el examen, la prueba solo comprueba»):** la columna de estado de arriba es
histórica. El recuento vigente por apartado (motor / PARCIAL / discrepancia / no soportado) de MIT y TU Delft está en
`CIRCUITS_VALIDACION_OFICIAL.md`, sección «Regla “el motor resuelve el examen…”».
