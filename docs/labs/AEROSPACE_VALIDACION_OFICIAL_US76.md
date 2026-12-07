# AerospaceLab: validación oficial de la atmósfera superior (US 1976, 86–1000 km)

> **Regla 11.** El motor (`orbital/us76_upper.py`, `ae-us76-upper/1`) resuelve las ecuaciones de difusión
> de la norma a partir de la altitud y nada más. El test (`tests/test_aero_atmosfera_superior.py`) solo
> transcribe la altitud y el valor impreso, y compara.
>
> **No demuestra** que el modelo sea correcto fuera de estos 88 valores.

## Fuente

*U.S. Standard Atmosphere, 1976*, NOAA-S/T 76-1562 / NASA-TM-X-74335, NASA NTRS 19770009539. Es un escaneo:
las páginas se leyeron como imagen el 2026-12-07.

| Qué | De dónde |
|---|---|
| Ecuaciones (6), (8), (24)–(42) | págs. 6–15 |
| Constantes | tablas 2, 3, 5, 6, 7 y 9 (págs. 2–5, 13) y apéndice A (pág. 222) |
| Valores de comparación: T, P (mb), ρ | tabla I, págs. 68–73 |
| Valores de comparación: N₂, O, O₂, Ar, He, H | tabla VIII, págs. 210–215 |

## Tolerancia

Una unidad del último dígito impreso:

- 5 cifras para T y P;
- 4 cifras para ρ y las densidades numéricas.

## Excluidos por circulares (6)

Son datos de entrada del motor, no resultados:

- las cinco densidades a 86 km (tabla 9);
- n(H) a 500 km (constante n(H)₁₁ de la tabla 2).

## Lecturas del texto

Tomadas antes de comparar con las tablas y documentadas en el módulo:

- **Gas de fondo de la difusión:**
  - para O y O₂: N₂;
  - para Ar y He: N₂ + O + O₂;
  - para H: las cinco especies.
- **Masa molecular de fondo:** M₀ por debajo de 100 km.
- **Masas atómicas:** M(O) = M(O₂)/2 (apéndice A); M(H) = M(H₂)/2, por analogía.
- **Hidrógeno por encima de 500 km:** el término integral de la eq. (39) se desprecia, como dice el texto
  de la norma.
  - Calculándolo, n(H) a 1000 km sale 4,951E10 frente a 4,967E10 impreso.
  - Despreciándolo, coincide.

## Defecto hallado por el oráculo independiente y corregido

En 100 km el integrando salta (M₀ → M(N₂)). El panel de Simpson que empieza en 100 km usaba el valor de
por debajo, con un error de 9,3E-5 en n(N₂).

- **Lo detectó** el oráculo scipy (`test_against_independent_ode_oracle`).
- **Corrección:** cada panel usa el límite de su lado en las fronteras de régimen.
- **Efecto:** pasaron a coincidir 7 cifras que antes discrepaban (tablas correctas, motor mal).

## Resultado

- 88 cifras en alcance: **84 coinciden** y **4 discrepan**.
- Las 4 que discrepan son presión impresa con 5 cifras, entre −1,3E-5 y −5,1E-5 relativo. Quedan como
  `xfail` estricto.
- Diagnóstico de las 4 discrepancias: **no demostrado**.
- Huecos: 0 no soportados; 6 excluidos.

| Z (km) | Tabla | Magnitud | Oficial | Motor | Estado |
|---|---|---|---|---|---|
| 86 | I | T (K) | 186.87 | 186.867 | coincide |
| 86 | I | P (mb) | 3.7338E-3 | 0.00373384 | coincide |
| 86 | I | ρ (kg/m³) | 6.958E-6 | 6.95788e-06 | coincide |
| 90 | I | T (K) | 186.87 | 186.867 | coincide |
| 90 | I | P (mb) | 1.8359E-3 | 0.00183593 | coincide |
| 90 | I | ρ (kg/m³) | 3.416E-6 | 3.41631e-06 | coincide |
| 90 | VIII | n(N2) (m⁻³) | 5.547E19 | 5.54653e+19 | coincide |
| 90 | VIII | n(O) (m⁻³) | 2.443E17 | 2.44347e+17 | coincide |
| 90 | VIII | n(O2) (m⁻³) | 1.479E19 | 1.47948e+19 | coincide |
| 90 | VIII | n(Ar) (m⁻³) | 6.574E17 | 6.57391e+17 | coincide |
| 90 | VIII | n(He) (m⁻³) | 3.976E14 | 3.97611e+14 | coincide |
| 100 | I | T (K) | 195.08 | 195.081 | coincide |
| 100 | I | P (mb) | 3.2011E-4 | 0.00032011 | coincide |
| 100 | I | ρ (kg/m³) | 5.604E-7 | 5.60405e-07 | coincide |
| 100 | VIII | n(N2) (m⁻³) | 9.210E18 | 9.20966e+18 | coincide |
| 100 | VIII | n(O) (m⁻³) | 4.298E17 | 4.29784e+17 | coincide |
| 100 | VIII | n(O2) (m⁻³) | 2.151E18 | 2.1507e+18 | coincide |
| 100 | VIII | n(Ar) (m⁻³) | 9.501E16 | 9.5006e+16 | coincide |
| 100 | VIII | n(He) (m⁻³) | 1.133E14 | 1.13284e+14 | coincide |
| 110 | I | T (K) | 240.00 | 240 | coincide |
| 110 | I | P (mb) | 7.1042E-5 | 7.10393e-05 | discrepa (xfail estricto) |
| 110 | I | ρ (kg/m³) | 9.708E-8 | 9.7076e-08 | coincide |
| 110 | VIII | n(N2) (m⁻³) | 1.641E18 | 1.6411e+18 | coincide |
| 110 | VIII | n(O) (m⁻³) | 2.303E17 | 2.30246e+17 | coincide |
| 110 | VIII | n(O2) (m⁻³) | 2.621E17 | 2.6207e+17 | coincide |
| 110 | VIII | n(Ar) (m⁻³) | 1.046E16 | 1.04628e+16 | coincide |
| 110 | VIII | n(He) (m⁻³) | 5.821E13 | 5.82034e+13 | coincide |
| 120 | I | T (K) | 360.00 | 360 | coincide |
| 120 | I | P (mb) | 2.5382E-5 | 2.53819e-05 | coincide |
| 120 | I | ρ (kg/m³) | 2.222E-8 | 2.22213e-08 | coincide |
| 120 | VIII | n(N2) (m⁻³) | 3.726E17 | 3.72575e+17 | coincide |
| 120 | VIII | n(O) (m⁻³) | 9.275E16 | 9.27473e+16 | coincide |
| 120 | VIII | n(O2) (m⁻³) | 4.395E16 | 4.3949e+16 | coincide |
| 120 | VIII | n(Ar) (m⁻³) | 1.366E15 | 1.36605e+15 | coincide |
| 120 | VIII | n(He) (m⁻³) | 3.888E13 | 3.88774e+13 | coincide |
| 150 | I | T (K) | 634.39 | 634.392 | coincide |
| 150 | I | P (mb) | 4.5422E-6 | 4.5422e-06 | coincide |
| 150 | I | ρ (kg/m³) | 2.076E-9 | 2.07562e-09 | coincide |
| 150 | VIII | n(N2) (m⁻³) | 3.124E16 | 3.12392e+16 | coincide |
| 150 | VIII | n(O) (m⁻³) | 1.780E16 | 1.77996e+16 | coincide |
| 150 | VIII | n(O2) (m⁻³) | 2.750E15 | 2.74989e+15 | coincide |
| 150 | VIII | n(Ar) (m⁻³) | 5.000E13 | 4.99984e+13 | coincide |
| 150 | VIII | n(He) (m⁻³) | 2.106E13 | 2.10575e+13 | coincide |
| 150 | VIII | n(H) (m⁻³) | 3.767E11 | 3.76746e+11 | coincide |
| 200 | I | T (K) | 854.56 | 854.559 | coincide |
| 200 | I | P (mb) | 8.4736E-7 | 8.47349e-07 | discrepa (xfail estricto) |
| 200 | I | ρ (kg/m³) | 2.541E-10 | 2.54066e-10 | coincide |
| 200 | VIII | n(N2) (m⁻³) | 2.925E15 | 2.92494e+15 | coincide |
| 200 | VIII | n(O) (m⁻³) | 4.050E15 | 4.05008e+15 | coincide |
| 200 | VIII | n(O2) (m⁻³) | 1.918E14 | 1.91781e+14 | coincide |
| 200 | VIII | n(Ar) (m⁻³) | 1.938E12 | 1.9377e+12 | coincide |
| 200 | VIII | n(He) (m⁻³) | 1.310E13 | 1.31008e+13 | coincide |
| 200 | VIII | n(H) (m⁻³) | 1.630E11 | 1.62982e+11 | coincide |
| 300 | I | T (K) | 976.01 | 976.008 | coincide |
| 300 | I | P (mb) | 8.7704E-8 | 8.77034e-08 | coincide |
| 300 | I | ρ (kg/m³) | 1.916E-11 | 1.91574e-11 | coincide |
| 300 | VIII | n(N2) (m⁻³) | 9.593E13 | 9.59255e+13 | coincide |
| 300 | VIII | n(O) (m⁻³) | 5.433E14 | 5.43308e+14 | coincide |
| 300 | VIII | n(O2) (m⁻³) | 3.942E12 | 3.94168e+12 | coincide |
| 300 | VIII | n(Ar) (m⁻³) | 1.568E10 | 1.56812e+10 | coincide |
| 300 | VIII | n(He) (m⁻³) | 7.566E12 | 7.56579e+12 | coincide |
| 300 | VIII | n(H) (m⁻³) | 1.049E11 | 1.0486e+11 | coincide |
| 500 | I | T (K) | 999.24 | 999.236 | coincide |
| 500 | I | P (mb) | 3.0236E-9 | 3.02354e-09 | coincide |
| 500 | I | ρ (kg/m³) | 5.215E-13 | 5.21519e-13 | coincide |
| 500 | VIII | n(N2) (m⁻³) | 2.592E11 | 2.5919e+11 | coincide |
| 500 | VIII | n(O) (m⁻³) | 1.836E13 | 1.83575e+13 | coincide |
| 500 | VIII | n(O2) (m⁻³) | 4.607E9 | 4.60713e+09 | coincide |
| 500 | VIII | n(Ar) (m⁻³) | 3.445E6 | 3.44534e+06 | coincide |
| 500 | VIII | n(He) (m⁻³) | 3.215E12 | 3.21529e+12 | coincide |
| 700 | I | T (K) | 999.97 | 999.97 | coincide |
| 700 | I | P (mb) | 3.1908E-10 | 3.19067e-10 | discrepa (xfail estricto) |
| 700 | I | ρ (kg/m³) | 3.070E-14 | 3.06948e-14 | coincide |
| 700 | VIII | n(N2) (m⁻³) | 1.038E9 | 1.03756e+09 | coincide |
| 700 | VIII | n(O) (m⁻³) | 7.840E11 | 7.84013e+11 | coincide |
| 700 | VIII | n(O2) (m⁻³) | 8.410E6 | 8.4095e+06 | coincide |
| 700 | VIII | n(Ar) (m⁻³) | 1.313E3 | 1313.13 | coincide |
| 700 | VIII | n(He) (m⁻³) | 1.461E12 | 1.4605e+12 | coincide |
| 700 | VIII | n(H) (m⁻³) | 6.556E10 | 6.55529e+10 | coincide |
| 1000 | I | T (K) | 1000.00 | 1000 | coincide |
| 1000 | I | P (mb) | 7.5138E-11 | 7.51342e-11 | discrepa (xfail estricto) |
| 1000 | I | ρ (kg/m³) | 3.561E-15 | 3.56059e-15 | coincide |
| 1000 | VIII | n(N2) (m⁻³) | 4.626E5 | 462600 | coincide |
| 1000 | VIII | n(O) (m⁻³) | 9.562E9 | 9.56221e+09 | coincide |
| 1000 | VIII | n(O2) (m⁻³) | 1.251E3 | 1250.99 | coincide |
| 1000 | VIII | n(Ar) (m⁻³) | 2.188E-2 | 0.0218753 | coincide |
| 1000 | VIII | n(He) (m⁻³) | 4.850E11 | 4.84982e+11 | coincide |
| 1000 | VIII | n(H) (m⁻³) | 4.967E10 | 4.9661e+10 | coincide |

## Comandos

```
python -m pytest -p no:cacheprovider tests/test_aero_atmosfera_superior.py
```

Resultado (local, 2026-12-07): `89 passed, 4 xfailed`.
