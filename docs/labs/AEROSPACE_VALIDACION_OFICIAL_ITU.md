# AerospaceLab: validación oficial de la propagación (lluvia y gases, UIT-R)

> **Regla 11.** Los motores `satcom/propagation.py` (`ae-propagation/1`) y `satcom/gases.py`
> (`ae-gases/1`) calculan a partir de los datos del enunciado. Los tests
> (`tests/test_aero_propagacion_lluvia.py`, `tests/test_aero_propagacion_gases.py`) solo transcriben las
> entradas y la respuesta oficial, y comparan.
>
> **No demuestra** que el modelo sea correcto fuera de estos casos, ni que las Recomendaciones describan
> bien la atmósfera real: valida que el motor reproduce el método de la UIT en los casos publicados.

## Fuentes (descargadas el 2026-12-07)

| Documento | SHA-256 |
|---|---|
| Rec. ITU-R P.838-3 (03/2005), `R-REC-P.838-3-200503-I!!PDF-E.pdf` | `3ab7482993e51fc63c5127a72e9e8930614e73652ac614882760817e7c1469cb` |
| Rec. ITU-R P.618-14 (08/2023), `R-REC-P.618-14-202308-I!!PDF-E.pdf` | `9812e7f34bd8ca0fe71827c1a7ef389761eefe758d0e8862a1c8de4b7065b249` |
| Rec. ITU-R P.840-9 (08/2023), `R-REC-P.840-9-202308-I!!PDF-E.pdf` | `cd554242549a4f3c5854133dce6f7f93dd86e04cfa8a20b5c1ff5fe9357f37b6` |
| P.676-13, fichero de datos «Part 1» (`R11010000020001TXTM.txt`) | `9c38d278274d156c2c4dcacadff9d5a9d591e467acb3b04fd330c8b03694e7be` |
| P.676-13, fichero de datos «Part 2» (`R11010000020002TXTM.txt`) | `a57cb11235018c77a6ccea0bc985df6a1b2c6a841c6dfe9e65154e962ff2f95d` |
| Rec. ITU-R P.835-6 (12/2017), `R-REC-P.835-6-201712-S!!PDF-E.pdf` | `490a51953dd20051e6f99204d2d76da42853e79c86ef8ca754216d68131d6765` |
| Rec. ITU-R P.676-13 (08/2022), `R-REC-P.676-13-202208-I!!PDF-E.pdf` | `8c09b2d2c120bdae33f60c2a7abff873374d54075ce0dc71060de8a5507bbe2f` |
| Rec. ITU-R P.839-4 (09/2013), `R-REC-P.839-4-201309-I!!PDF-E.pdf` | `9547be05cb1cc025ddaff56eed7c8d74389528cb325c4a30b4573dc3774672a2` |
| P.839-4, mapa digital `R-REC-P.839-4-201309-I!!ZIP-E.zip` (h0.txt `a94d7369…cac3`, Lat.txt `62b555e7…af8a`, Lon.txt `e23c9749…5e02`) | `0e16ce47866ce3131ccfcd52a8a37877faa5323ceaf486f136e95c2d1ddeb611` |
| P.837-7, suplemento `R-REC-P.837-7-201706-S!!ZIP-E.zip` (361 MB; solo se extraen MT_Month01-12 y R001; huellas en `infrastructure/itu_maps.py`) | `e1d9f09f69432550ac3f7b71632753cd3ec338825c0de0e34ca7076a00791321` |
| Rec. ITU-R P.837-7 (06/2017, enmiendas editoriales de 2019), `R-REC-P.837-7-201706-S!!PDF-E.pdf` | `b40647adb0e5435543b38af389cd832aa4039c093440a165950182499790f240` |
| Rec. ITU-R P.1510-1 (06/2017), `R-REC-P.1510-1-201706-I!!PDF-E.pdf` | `1227b90b4ea140ab5a1d30533d3801490d848e93614f4fc07be37205f2f0bfc2` |
| P.1510-1, mapas `R-REC-P.1510-1-201706-I!!ZIP-E.zip` (huella de cada fichero en `infrastructure/itu_maps.py`) | `3363eafc8e15969136c1e491e26819b5c2c027a64df7cdcdd3ff97fee481c4a5` |
| Rec. ITU-R P.1511-3 (08/2024), `R-REC-P.1511-3-202408-I!!PDF-E.pdf` | `724e8d71a7c38ac170e52b169a623b5562bef74df0eaf059b6b93d4f35500187` |
| P.1511-3, mapas `R-REC-P.1511-3-202408-I!!ZIP-E.zip` (TOPO.dat `cbdb8a98…97d9`, EGM2008.txt `47c4d7a4…af1baf`; huellas completas en `infrastructure/itu_maps.py`) | `ba4eb8e06ae2c5056661a1aeae0eab059d2891c4a8eec21f8241a4760c9d6679` |
| Rec. ITU-R P.1144-13 (11/2025), `R-REC-P.1144-13-202511-I!!PDF-E.pdf` (interpolación bilineal §1b y bicúbica §2) | `3c56f0e09e4beaf45a3a6db8035682ee122315c6f7344693a4e82aedd82af39f` |
| P.840-9, mapas `R-REC-P.840PartNN-0-202308-I!!ZIP-E.zip`, NN = 01 (anual), 02-13 (meses), 14 (log-normal); Readme en Part15 (docx). Huellas de ZIP y ficheros en `infrastructure/itu_maps.py` | Part01 `b323bf01f0f94d29c4896aec60042950bfbe2539e65eb2e4631aeea29445c81f` |
| Rec. ITU-R P.453-14 (08/2019), `R-REC-P.453-14-201908-I!!PDF-E.pdf` | `fd163ef75cb4fd03848d4fe1fc0a043cb78e0edc164ba29a6bb69209204c17a0` |
| P.453-14, suplemento `R-REC-P.453-14-201908-I!!ZIP-E.zip` (249 MB; solo se extraen los 18 N_wet anuales; huellas en `infrastructure/itu_maps.py`) | `b9eaf20c7f6a5ac657130d6ed74730fa42e182192e1c340e939f593282980ed6` |
| Rec. ITU-R P.836-6 (12/2017, enmiendas editoriales de 2021), `R-REC-P.836-6-201712-I!!PDF-E.pdf` | `5d8625a30ba6b9f6b135ec90dcf7de1da2d85df3d038448144f11d042bc98ddb` |
| P.836-6, suplemento `R-REC-P.836-6-201712-I!!ZIP-E.zip` (218 MB; se extraen TOPO_0DOT5 y los mapas anuales y mensuales de ρ, V y vsch; huellas en `infrastructure/itu_maps.py`) | `beb4631ee2832db19803d319c0a9d76384f4f4695dd1d04105e469d385a6fc4e` |
| Rec. ITU-R P.2145-0 (08/2022), `R-REC-P.2145-0-202208-I!!PDF-E.pdf` | `b7db00d52ce994cb710234bde4ca6f8ced15abc73f6b5361a47b52b35016a102` |
| P.2145-0, mapas `R-REC-P.2145PartNN-0-202208-I!!ZIP-E.zip`: Part01 anual (190 MB), Part02-13 los doce meses (≈ 160 MB cada uno), Part14 Weibull. Huellas de cada fichero en `infrastructure/itu_maps.py` | Part01 `5791f77d397d165844ba04a3bd4651b7778b9c88620809123e3e694face306ef`; Part03 `4a9c0fd6…7730`; Part06 `52ded978…cccd`; Part09 `e2a8e209…6403`; Part12 `61cd334e…ca23`; Part14 `6872eb68…7915713` |
| Rec. ITU-R S.580-6 (01/2004), `R-REC-S.580-6-200401-I!!PDF-E.pdf` (solo texto; sin ejemplos numéricos) | `529186072dad7c8fad2e5df3f5d242832d84a9e2297ac82985f2230f086f7bec` |
| «Validation examples for Study Group 3 Earth-space propagation prediction methods», v8.3.0 (2024-02-12), `CG-3M3J-13-ValEx-Rev8.3.0.xlsx` | `5d2f4b6789de111de50b2be0cc91d9518c873d0e97299e4328abce55088af768` |

## Qué entra como dato (y por qué no es trabajo del test)

- **P.618:** latitud, hs, f, θ, τ, p, hR y R0.01 son las columnas «Input values» de la hoja. hR (P.839),
  R0.01 (P.837) y hs (P.1511) salen de mapas digitales de la UIT. Esos mapas ya están en el motor y se validan
  aparte (secciones de P.839, P.837 y P.1511), pero el test de P.618 no los encadena: ahí siguen siendo datos,
  como en un enunciado. La longitud y la del satélite no se usan (solo sirven en la hoja para obtener θ).
- **Centelleo (P.618 §2.4.1):** f, θ, D, η, p y el Nwet mediano (columna «Median Nwet (P.453)») son
  entradas; Nwet sale de un mapa de P.453 no implementado. El texto pide 0,01 % < p, pero la hoja evalúa
  p = 0,01 % (16 de los 48 casos): el motor admite ese borde y lo documenta. Si se leyera el texto en
  sentido estricto, esos 16 serían «fuera de dominio».
- **Nubes (P.840):** L(p) y los parámetros log-normales mL, sL, PL son columnas de la hoja; salen de los
  mapas de §4, no implementados. Q⁻¹ se calcula por Newton sobre la Q de `comms.metrics` y se comprueba
  sustituyendo.
- **P.676:** p = 1013,25 hPa (presión del aire seco), T = 288,15 K y ρ = 7,5 g/m³. El motor convierte ρ en e
  con la ec. (4); el valor oficial de e (9,97288878634056 hPa) se compara aparte.

## Recuento

| Conjunto | En alcance | Coincide | No coincide | No soportado | Excluido | Tolerancia |
|---|---:|---:|---:|---:|---:|---|
| P.618-14 «A_Rain» (Ap, filas únicas) | 64 | 64 | 0 | 0 | 0 | 1E-12 relativo |
| P.838-3 «Sp.Att» (kH, kV, αH, αV, k, α, γR; filas únicas) | 16 × 7 | 112 | 0 | 0 | 0 | 1E-12 relativo |
| P.838-3 Tabla 5 (116 frecuencias × 4) | 464 | 461 al redondeo; 3 a una unidad de la última cifra | 0 fuera de 1 unidad | 0 | 0 | 1 unidad de la última cifra |
| P.676-13 «SpAtt» (γo, γw, γ de 1 a 350 GHz) | 1050 | 1050 | 0 | 0 | 0 | 1E-12 relativo |
| P.676-13 «SpAtt» (N''O, N''W a 12, 20, 60, 90, 130 GHz) | 10 | 10 | 0 | 0 | 0 | 1E-12 relativo |
| P.618-14 «A_Scint» (A(p) del centelleo, §2.4.1; filas únicas) | 48 | 48 | 0 | 0 | 0 | 1E-12 relativo |
| P.840-9 «A_Clouds» (ε', ε'', η, K_L, Ac con L(p), Ac log-normal; 32 filas × 6) | 192 | 192 | 0 | 0 | 0 | 1E-12 relativo; 0 exacto si el oficial es 0 |
| P.618-14 «Att_Tot», solo combinación ecs. (65)-(66) con AG, AC, AR, AS de la hoja como datos | 68 | 68 | 0 | 0 | 0 | 1E-12 relativo |
| P.676-13 «A_Gas_A2_INST» (Anexo 2 §1.1 y §2.1: es, ps, γo, ho, Ao, γw, hw, Aw, Agas) | 10 × 9 | 90 | 0 | 0 | 0 | 1E-12 relativo |
| P.676-13 «A_Gas_A2_Weib» (§2.4: aV..dV, K_V, Aw cenital, Aw oblicuo si hay θ; 15 filas, 4 sin elevación) | 15 | 15 | 0 | 0 | 0 | 1E-12 relativo |
| P.676-13 «A_Gas_A2_STAT» (§1.2 + §2.3: ē, p̄, γo, ho, Ao, K_V, Aw, Agas; filas distintas) | 77 × 8 | 616 | 0 | 0 | 0 | 1E-12 relativo |
| P.676-13 «A_Gas_A1_2.2.1a/b» (capas: atenuación y curvatura; 3 ejemplos) | 3 × 2 | 6 | 0 | 0 | 0 | A 1E-11, curvatura 1E-9 relativos (cancelación; ver test) |
| P.676-13 «A_Gas_A1_2.2.1a», muestra de capas (P, T, ρ, p seco, e, n, γo, γw) | 26 × 8 | 208 | 0 | 0 | 0 | 1E-12 relativo; n 1E-15 absoluto |
| P.618-14 «XPD» (§4.1: XPDrain, Cice, XPD(p); filas únicas con θ ≤ 60°) | 56 | 56 | 0 | 0 | 0 | 1E-12 relativo; Cice 1E-12 dB absoluto |
| P.618-14 «Freq Scaling» (§2.2.1.3.1: μ1, σ1, μ2, σ2, ξ, σ2/1, 12 Q⁻¹, ejemplo 1; Pᵢ, Aᵢ y P_rain de la hoja como datos) | 19 | 19 | 0 | 0 | 0 | 1E-12 relativo (ejemplo 1E-11) |
| P.618-14 «Freq Scaling», tabla 1 P(A2 > a2 \| A1 = a1) | 400 | 400 | 0 | 0 | 0 | 1E-11 relativo (colas hasta ~1E-29) |
| P.618-14 «Freq Scaling», tabla 2 a2 para un riesgo P | 400 | 400 | 0 | 0 | 0 | 1E-12 relativo |
| P.618-14 «A_scint_Deep» (§2.4.2: θ mrad, ν, Kw, A(p); θ aparente, pL y C0 de la hoja como datos) | 54 × 4 | 216 | 0 | 0 | 0 | 1E-12 relativo |
| P.618-14 «SD-Gain» (§2.2.4.2: a, b, Gd, Gf, Gθ, Gψ, G; A de un emplazamiento como dato de entrada de la hoja) | 21 × 7 | 147 | 0 | 0 | 0 | 1E-12 relativo (medido 3,2E-15) |
| P.618-14 «SD-JP» (§2.2.4.1: ρA, ρR, R1, R2, σlnA, mlnA, Pr, Pa, P(A1 ≥ a1, A2 ≥ a2); P0, d y CDF de cada emplazamiento de la hoja como datos) | 12 × 11 | 132 | 0 | 0 | 0 | 1E-10 relativo (medido ≤ 1,7E-14) |
| P.618-14 «PofA» (§2.2.1.2: α, ρ, d, c_B, P(A > 0); θ, P0 y L_S de la hoja como datos; 8 casos distintos en 30 filas) | 8 × 5 | 40 | 0 | 0 | 0 | 1E-12 relativo |
| P.839-4 «Rain_Height» (h0 por bilineal en el mapa de la Recomendación, h_R = h0 + 0,36; solo lat/lon como datos) | 8 × 2 | 16 | 0 | 0 | 0 | 1E-12 relativo |
| P.837-7 «Rp» (Anexo 1 pasos 4-8: r_ii, P0_anual, R_p y P(R > R_p oficial); p, MT_ii y T_ii de la hoja como datos; 8 emplazamientos × 5 p) | 8 × 13 + 40 × 2 | 184 | 0 | 0 | 0 | 1E-12 relativo; R_p 2E-5 (criterio de parada de la hoja, ver texto) |
| P.837-7 «Rp» desde lat/lon con los mapas: MT_ii (12) y T_ii de P.1510 (12) por emplazamiento; r_ii, P0_anual y R_p de los 40 casos; **local** | 8 × 24 + 40 × 14 | 752 | 0 | 0 | 0 | 1E-12; MT oficial 0 → 0 exacto; R_p 2E-5 |
| Mapa precalculado R0,01 (P.837-7 Nota 1) frente al R0,01 de «A_Rain» (método completo): solo la cota de la Nota 1, **no exacto** | 8 | 8 dentro de 0,3 mm/h (3 idénticos; máx. 0,0216) | 0 | 0 | 0 | cota 0,3 mm/h |
| P.1510-1 «Surf_temp» (T anual y 12 mensuales por bilineal en los mapas oficiales; solo lat/lon como datos; **local**: mapas en caché, no en el repositorio) | 15 × 13 | 195 | 0 | 0 | 0 | 1E-12 relativo |
| P.1511-3 «P.1511 TOPO» (h_s y h_EGM2008 por bicúbica de 16 nodos en los mapas oficiales; solo lat/lon como datos; **local**) | 15 + 15 | 30 | 0 | 0 | 0 | 1E-12 relativo; 0 exacto si el oficial es 0 |
| P.618-14 «A_Rain» desde lat/lon: h_s (P.1511), h_R (P.839) y R0,01 (P.837 Anexo 1 con mapas) calculados por el motor; f, θ, τ, p como datos; **local** | 64 × 4 | 256 | 0 | 0 | 0 | h_s, h_R 1E-12; R0,01 y A_p 2E-5 (bisección de la hoja, ver texto) |
| P.840-9 «P840_9_L» caso 1, L(p) anual desde los mapas (§4.2.1; solo lat, lon y p como datos; filas 55-58 repetidas de 43-46, contadas una vez); **local** | 32 | 32 | 0 | 0 | 0 | 1E-12 relativo; 0 exacto si el oficial es 0 |
| P.840-9 «P840_9_L» caso 2, L(p) mensual (febrero, mayo, agosto, noviembre); **local** | 32 × 4 | 128 a 1E-7 (**no a 1E-12**: los no nulos difieren entre 2E-10 y 5,4E-8) | 0 a 1E-7 | 0 | 0 | 1E-7 relativo, fijada tras ver la discrepancia (ver texto) |
| P.453-14 «Nwet» (§2.2, N_wet anual con p = 50 % desde los mapas; solo lat/lon como datos); **local** | 8 | 8 | 0 | 0 | 0 | 1E-12 relativo |
| P.836-6 «WV» (ρ anual 32, ρ mensual 32 × 4, V anual 32, V mensual 32 × 4; h_s de P.1511 por el motor, no transcrita); **local** | 320 | 320 | 0 | 0 | 0 | 1E-12 relativo |
| P.618-14 «A_Scint_Shallow» (§2.4.3) — (entrada antigua `scintillation_shallow_fade`, A2 y θ2 como datos; se conserva como test de unidad, no cuenta) | 54 × 11 | (216 + 378 parciales) | 0 | 0 | 0 | ver test (A1' 1E-10, γ 1E-8) |
| P.618-14 «A_Scint_Shallow» (§2.4.3) **desde el emplazamiento** (`scintillation_shallow_fade_at_site`): h de P.1511, θ y θ2 por P.834 §4 (ecs. 13-14), Nwet de P.453 y A2 por §2.4.1 a 5°, todos calculados por el motor; solo lat, lon, pL, f, θ0, p, D, η y C0 como datos; **local** | 54 × 5 | 270 | 0 | 0 | 0 | θ, θ1, θ2 1E-11; A2, A(p) 1E-9 relativos |
| P.618-14 «A_scint_Deep» (§2.4.2) **desde el emplazamiento** (`scintillation_deep_fade_at_site`): θ aparente desde θ0 en espacio libre por P.834 §4 con h de P.1511; **local** | 54 × 2 | 108 | 0 | 0 | 0 | θ 1E-11; A(p) 1E-9 relativos |
| P.618-14 «XPD», filas con θ = 85,8° | 8 | — | — | 8 (fuera de dominio: §4.1 pide θ ≤ 60°; la hoja las calcula igualmente) | 0 | — |
| P.2145-0 caso 1: medias anuales y valores excedidos de ρ, P, T, V (79 filas, 47 distintas × 8); hs transcrito y, aparte, hs de P.1511 calculado por el motor; **local** | 47 × 8 | 376 | 0 | 0 | 0 | 1E-12 relativo (medido ≤ 3E-15) |
| P.2145-0 caso 2: kV y λV de Weibull (47 distintas × 2); **local** | 47 × 2 | 94 | 0 | 0 | 0 | 1E-12 relativo (medido ≤ 7E-16) |
| P.2145-0 caso 3: medias y excedidos mensuales (feb, may, ago, nov; 47 distintas × 32); hs de P.1511 por el motor; **local** | 47 × 32 | 1504 | 0 | 0 | 0 | 1E-12 relativo (medido ≤ 7,1E-15) |
| P.618-14 «Att_Tot», cadena completa desde lat/lon, bloque 1 (48 filas: θ desde Sat.lon., hs, Aox, Awv, AG, AS, AC, AR, AT calculados por el motor); **local** | 48 × 9 | 432 | 0 | 0 | 0 | θ 1E-12°; hs, Aox, Awv, AG, AS 1E-12; AC, AR, AT 1E-7 (medido ≤ 3,3E-8; ver texto) |
| P.618-14 «Att_Tot», cadena completa, bloque 2 Ginebra (20 filas, hs local 0,412 km; θ desde Sat.lon., AS, AR, AC, AG, AT); **local** | 20 × 6 | 120 | 0 | 0 (con `ae-total-location/1` eran 4 filas no soportadas, p < 0,01 %; ver texto) | 0 | θ 1E-12°; AG, AS 1E-9 (medido 1,3E-10, ver texto); AC, AR, AT 1E-7 |
| P.618-14 §8 «A_Rain (non-GSO)», 85 intervalos de elevación operativos (M normalizado, N punto medio, O alcance, P margen ajustado, Q P(A > margen), R producto) + totales S y T; **local** | 85 × 6 + 2 | 512 | 0 | 0 | 0 | M, O, P 1E-12 (medido ≤ 2,9E-14); Q, R, S 2E-4 relativo y T 1E-4 absoluto (medido Q, R ≤ 1,3E-4; S 3,4E-5; ver texto) |

Discrepancia medida con el libro: ≤ 7,1E-15 (lluvia) y ≤ 1,3E-14 (gases). Los valores oficiales vienen en
doble precisión; el motor calcula a 50 cifras.

Las 3 de la Tabla 5 que no redondean igual: αV a 4 GHz (motor 1,24755, tabla 1,2476), αV a 37 GHz
(0,86205, tabla 0,8621) y αV a 66 GHz (0,73125, tabla 0,7313). Las tres quedan a menos de una unidad de la
cuarta decimal y justo en la frontera del redondeo; el libro de validación (calculado por la UIT con las
mismas ecuaciones) coincide con el motor a 1E-14. Se registran, no se ocultan.

Las filas del libro repiten casos (la hoja de P.618 tiene 106 filas para 64 casos distintos; la de P.838,
64 para 16): se cuentan una vez.

## Probabilidad de lluvia en trayecto oblicuo (§2.2.1.2)

`satcom/rain_probability.py` (`ae-rain-probability/1`), ecs. (9)-(14), con la integral bivariante de `site_diversity.bivariate_normal_upper` (la misma validada con «SD-JP»). Entradas de la hoja: θ, P0 (P.837) y L_S (ec. 2); lat/lon, h_s y longitud del satélite son auxiliares y el motor no los usa. Discrepancia medida ≤ 9,7E-15 (d), ≤ 2,5E-15 (c_B), ≤ 2,3E-15 (P). Supuestos declarados: P0 = 0 → 0 y P0 = 100 → 100 (límites de (14)); θ = 90° → P0 (texto). Contraste: (14) reescrita en float con c_B de scipy (≤ 1E-6), c_B contra la integral directa, P0 < P(A > 0) < 100, L_S → 0 tiende a P0, monotonía en L_S. Mutaciones 8/8 (θ = 90° y P0 = 100 solo por propiedades). `tests/test_aero_propagacion_probabilidad_lluvia.py`.

## Altura de lluvia (P.839-4)

Primer mapa de la UIT en el motor: `satcom/p839_h0.py` transcribe h0.txt línea a línea (un test reconstruye su SHA-256) y `satcom/rain_height.py` (`ae-rain-height/1`) interpola bilinealmente en la rejilla de 1,5° (comprobada regular contra Lat.txt y Lon.txt). La hoja solo da lat/lon: el motor hace todo lo demás. Discrepancia medida ≤ 2,0E-15. Propiedades: valor exacto en los nodos (incluidos los bordes 90° S y 360°), media en el centro de celda, lineal en un borde, longitud negativa ≡ +360°, continuidad. Mutaciones 7/7 (el tope de fila en 90° S solo por el test de nodos). `tests/test_aero_propagacion_altura_lluvia.py`.

## Intensidad de lluvia (P.837-7 Anexo 1)

`satcom/rain_rate.py` (`ae-rain-rate/1`): pasos 4-8 con las doce MT_ii y T_ii como datos (los pasos 2 y 3 admiten datos locales en lugar de los mapas). La hoja da MT_ii como entrada y T_ii como resultado intermedio, en °C pese al rótulo (con 25,96 sale r = 5,813 como en la hoja); el motor acepta K o °C para que el test no convierta. Medido: r_ii ≤ 4,8E-15, P0_anual ≤ 1,9E-15, P(R > R_p oficial) frente a «Actual P» ≤ 8,9E-15 (comprobación exacta de las ecs. 4-5). R_p frente a la hoja ≤ 8,9E-6: la hoja para su bisección con |P/p − 1| < 1E-5, así que su R_p solo vale a ese nivel; tolerancia 2E-5, fijada tras leer ese criterio y tras una primera medida (no es ciega). El motor cumple |P(R > R_p)/p − 1| < 1E-30. El emplazamiento 23° N 30° E da R_p = 0 (p > P0_anual) en sus 5 filas. Ramas sin caso oficial (t < 0, tope de P0_ii = 70 %, sin lluvia) solo con propiedades; N_feb = 28,25 solo influye con el tope (N·P0_ii no depende de N), así que esa mutación solo la mata el test del tope. Mutaciones 9/9; cinco (N_feb, rama t < 0, las dos del tope del 70 % y la conversión desde K, que la hoja no usa) solo por propiedades. La lectura desde lat/lon con los mapas está en «Mapas de la UIT fuera del repositorio». `tests/test_aero_propagacion_intensidad_lluvia.py`.

## Mapas de la UIT fuera del repositorio

Decisión del usuario (2026-12-07): los mapas grandes no van en el repositorio. `infrastructure/itu_maps.py` los descarga de itu.int la primera vez, comprueba la SHA-256 del ZIP y la de cada fichero (registradas en el módulo) y los guarda en `<user_data_dir>/itu_maps` (o `ACADEMIC_CORE_ITU_MAPS`). Huella distinta → `ItuMapsError` y no se usa; sin caché ni red → `ItuMapsUnavailable`. El dominio solo recibe texto (`satcom/itu_grid.py`, bilineal de P.1144-13 Anexo §1b, filas convertidas bajo demanda). Los tests de hojas que usan mapas solo descargan con `ACADEMIC_CORE_ITU_MAPS_DOWNLOAD=1`; si no hay mapas se **saltan** con el motivo «NO VERIFICADO» (no cuentan como pasados). Su evidencia es local a la máquina donde se ejecutaron. La caché y el fallo cerrado se prueban sin red (`tests/test_aero_mapas_uit_cache.py`, con un conjunto falso).

P.1510-1 (`satcom/surface_temperature.py`, `ae-surface-temperature/1`): «Surf_temp» 15 puntos × 13 valores, incluidos ±89,5° y ±179,5°. `tests/test_aero_propagacion_temperatura_superficie.py`.

P.837-7 desde lat/lon (`rain_rate.rain_rate_at_location`, MT_ii de P.837-7 y T_ii de P.1510-1): las 8 × 12 MT_ii coinciden con la columna de entrada de «Rp» (incluidos los meses con 0 mm en 23° N 30° E, exactos), las T_ii en °C con su columna intermedia, y los 40 R_p como con los datos transcritos. El mapa precalculado de R0,01 (Nota 1) no tiene comparación exacta: «A_Rain» da el R0,01 del método completo; diferencias medidas 0 (3 puntos) a 0,0216 mm/h, dentro de la cota de 0,3 de la Nota 1. Mutaciones de rejillas y mapas 6/6 (el desplazamiento de −360° solo por un test de rejilla). `tests/test_aero_propagacion_lluvia_mapas.py`.

P.1511-3 (`satcom/topography.py`, `ae-topography/1`, y `ItuGrid.interpolate_bicubic` en `ae-itu-grid/2`): «P.1511 TOPO», 15 alturas h_s y 15 ondulaciones h_EGM2008, incluidos ±89,5° y ±179,5°; medido en la prueba previa en coma flotante ≤ 1E-13 relativo. Orientación de la rejilla según el «Readme» de cada mapa: esquina superior izquierda «virtual» (+90,125°, −180,125°) en TOPO y (+90 + 2/12°, −180 − 2/12°) en EGM2008, latitud decreciente por filas. Bicúbica contrastada con el texto de P.1144-13 Anexo §2 (núcleo K(δ) con a = −0,5, filas y luego columnas; coincide término a término con el código). P.1511-3 no cita edición; la vigente en 2024 era la 12 (08/2023), cuyo PDF da 404 en itu.int; se usa la 13, y la coincidencia con los 30 valores de la hoja (v8.3.0, 2024) indica que el método no cambió para estos casos. Bilineal (§1b) también coincide con `interpolate`. Además, propiedades sintéticas: reproduce nodos y polinomios de grado ≤ 2 y, sobre x³, da el error de Catmull-Rom t(1 − t)(1 − 2t) calculado a mano. Ecs. (3)-(4) (conversión elipsoide ↔ geoide) implementadas **sin caso oficial**. Mutaciones 11/11 (el desplazamiento −360° solo por la rejilla sintética). `tests/test_aero_propagacion_topografia.py`.

P.618-14 «A_Rain» desde lat/lon (`satcom/rain_location.py`, `ae-rain-location/3`; la versión 2 añade h_s opcional como dato local y la 3, θ calculado desde la longitud del satélite GSO): el motor obtiene h_s del mapa TOPO de P.1511-3 (m → km), h_R de P.839-4 y R0,01 de P.837-7 Anexo 1 (MT_ii de P.837-7, T_ii de P.1510-1, p = 0,01 %) y aplica §2.2.1.1. Medido en las 64 filas: h_s ≤ 4,9E-14, h_R ≤ 1,7E-15, R0,01 ≤ 4,7E-6, A_p ≤ 3,7E-6. La hoja dice (fila 16) que obtiene R_p por bisección con 1E-3 % de error relativo en P, y pide (fila 17) comprobar A_p con su R0,01 exacto: eso ya se hace a 1E-12 en `test_aero_propagacion_lluvia`; aquí, con el R0,01 propio, la tolerancia es 2E-5 (la de «Rp»; fijada tras leer el criterio y tras una primera medida, no es ciega). **θ lo calcula el motor** desde la columna «Sat.lon.» (versión 3, P.1511-3 §3 con el radio GSO de 42 164,2 km; ver el párrafo de `look_angles`) y se compara con la columna «Elevation angle» a 1E-12° en las 64 filas. Mutaciones 4/4. `tests/test_aero_propagacion_lluvia_desde_lat_lon.py`.

P.840-9 L(p) desde los mapas (`satcom/cloud_maps.py`, `ae-cloud-maps/1`, y `itu_grid.interpolate_exceedance`): bilineal en los dos mapas de probabilidad que rodean p y lineal en log10 p (§4.2.1). Anual: 32/32 a 1E-12. **Mensual: no coincide a 1E-12.** Los 128 valores (los nulos, exactos) difieren de la hoja entre 2E-10 y 5,4E-8 relativo, también en nodos de la rejilla. Los mapas mensuales tienen 3 decimales; si sus valores se redondean a float32 antes de interpolar, el error baja a ≤ 3,8E-9 (prueba en coma flotante, fuera del repositorio), lo que sugiere que la hoja usó los mapas en precisión simple, sin explicarlo del todo. Se acepta con 1E-7 relativo (unas dos unidades de float32; ≤ 5E-8 kg/m² absolutos, frente a la resolución de 0,001 kg/m² de los mapas), tolerancia elegida **después** de ver la discrepancia; queda fijada por `test_mensual_no_coincide_a_1e12`. Mapas log-normales (mL, sL, PL; §4.2.2) descargables y leídos por bilineal, **sin caso oficial propio** (la hoja «A_Clouds» los da como datos). Mutaciones 4/4. `tests/test_aero_propagacion_nubes_mapas.py`.

P.453-14 N_wet (`satcom/refractivity_maps.py`, `ae-refractivity-maps/1`): rejilla de 0,75° con fila 0 = 90° S y columna 0 = 180° O, comprobada con LAT_N.TXT y LON_N.TXT del ZIP; bilineal y lineal en log p (§2.2). «Nwet» 8/8 a 1E-12. Solo hay casos con p = 50 % (un mapa exacto): la interpolación en p de P.453 no tiene caso oficial propio; la comparte con P.840, donde sí se valida. Mapas mensuales no conectados. Mutaciones 3/3. `tests/test_aero_propagacion_refractividad_mapas.py`.

P.836-6 (`satcom/water_vapour.py`, `ae-water-vapour/1`): pasos a)-g) de los Anexos 1 y 2: mapas de 1,125° (fila 0 = 90° N, columna 0 = 0° E, comprobado con LAT1dot125/LON1dot125), altitud de cada nodo por bicúbica (P.1144 §2) en TOPO_0DOT5 (km), escalado X_i = X'_i·exp(−(alt − alt_i)/vsch_i), bilineal y lineal en log p. La altitud del punto es la de P.1511-3 calculada por el motor (la hoja la da como entrada; no se transcribe). «WV» 320/320 a 1E-12 (prueba previa: ≤ 1,9E-15). Sin caso oficial: la altitud dada como dato local da lo mismo; ρ decrece con la altitud. Mutaciones 5/5. `tests/test_aero_propagacion_vapor_mapas.py`.

P.2145-0 (`satcom/climatic_maps.py`, `ae-climatic-maps/1`): §2.1 y §2.2 con los mapas de 0,25° (Tabla 1: fila 0 = 90° S, columna 0 = 180° O). En cada uno de los cuatro nodos el valor se lleva a la altura del punto con la altura de escala y Z_ground (km) del nodo: Ps, ρws, Vs y λ_Vs con exp(−Δh/sch); Ts media y excedida con + tsch·Δh; σ_Ts y k_Vs sin escalar; luego bilineal y lineal en log10 p. Caso 1: 376/376 a 1E-12 con el hs transcrito y también con hs calculado por el motor desde P.1511-3. Caso 2 (Weibull): 94/94. Caso 3 (mensual): la hoja muestra hs con 8 decimales; con ese hs el error sube a ≤ 2,2E-9 (≈ |Δhs|/vsch), y con el hs de P.1511-3 que indica la cabecera baja a ≤ 7,1E-15: se valida por la ruta P.1511 (1504/1504 a 1E-12) y el hs redondeado queda como diagnóstico (`test_caso3_con_hs_redondeado_de_la_hoja`). Las probabilidades 0,02-0,05 % no salen en ningún caso oficial: se contrastan con la Tabla 2 transcrita y con la monotonía de la CCDF en los 22 mapas anuales (4 puntos × 4 magnitudes). Mutaciones 8/8 (una —intercambiar los ficheros de 0,03 y 0,05 %— sobrevivía a los casos oficiales y la mata la monotonía; una más sobre el cargador era equivalente). Los doce meses están registrados (Parts 02-13, huellas en `itu_maps.py`); los ocho sin caso oficial (ene, mar, abr, jun, jul, sep, oct, dic) solo tienen comprobaciones internas: T media anual = media de las mensuales ponderada por días (medido ≤ 8,3E-6 relativo, tolerancia 2E-5; para ρ y V la diferencia llega a ~2E-3 y no se usa), mes más cálido y más frío en su estación (51° N, 64° N, 34° S) y CCDF no creciente en los 18 mapas de cada mes. Intercambios de meses (ene↔jul, ene↔dic, abr↔oct) 3/3 detectados, también por el nombre del fichero (`MonthNN`) que el cargador comprueba. `tests/test_aero_propagacion_p2145_mapas.py`.

P.618-14 §2.5 desde lat/lon (`satcom/total_location.py`, `ae-total-location/3`): hs de P.1511-3 (o dato local), AG con P.2145 (medias y valores en p a la altura hs) y P.676 Anexo 2 §2.2 (`slant_gas_attenuation_statistical`, ya validado con «A_Gas_A2_STAT»), AC con L(p) anual de P.840, AR con la cadena de lluvia, AS con N_wet mediano de P.453, ecs. (65)-(68) (AC y AG en 5 % si p < 5 %; la lluvia solo si p ≤ 5 %). f, τ, D, η y p son datos; θ lo calcula el motor desde «Sat.lon.» (versión 3) y cuadra a 1E-12° en las 68 filas. Bloque 1 (48 filas): hs ≤ 4,9E-14, AG ≤ 3,1E-15, AS ≤ 2,9E-15, AR ≤ 1,9E-8, AC ≤ 3,3E-8, AT ≤ 1,6E-8. AC hereda el desfase de los mapas de L de P.840 (como el mensual) y AR el de la cadena de lluvia (la hoja obtiene R_p por bisección, fila 16); la tolerancia 1E-7 de AC, AR y AT se fijó **después** de medir. Bloque 2 (Ginebra, hs = 0,412 km local): AG y AS difieren 1,1E-10 y 1,3E-10 en todas las p. Su cociente (≈ 1,2, el exponente de sin θ en el centelleo) apunta a θ: con θ = 36,6141654 (7 decimales) bajan a ≤ 5E-14, pero el test usa el θ de la celda (36,6141654045094) y acepta 1E-9. La prueba con el θ redondeado es solo diagnóstico. Las 4 filas con p < 0,01 %: §2.4.1 (paso 8) da la ec. (48) para 0,01 % < p ≤ 50 %, pero §2.5 pide A_S(p) «estimada por la ec. (49)» con p de 50 % a 0,001 %. Desde la versión 2 el motor aplica la ec. (48) también ahí, solo dentro de §2.5 (`scintillation_fade_depth(total_attenuation_range=True)`; fuera de §2.5 sigue fallando cerrado). La hoja hace lo mismo: A_S(0,001)/A_S(0,01) de la hoja = a(0,001)/a(0,01) = 1,4487. Las 4 filas cuadran con las mismas tolerancias; con la versión 1 eran no soportadas. Mutaciones del rango 2/2. Mutaciones 5/5 (sin el tope de 5 %, N_wet al 10 %, lluvia solo hasta 1 %, P(p) cambiada por la media e hs local ignorado). `tests/test_aero_propagacion_total_desde_lat_lon.py`. El test de solo combinación (`test_aero_propagacion_total.py`) se mantiene.

P.1511-3 §3, ángulos de visión y distancia (`satcom/look_angles.py`, `ae-look-angles/2`): ecs. (5)-(13) con WGS 84. **Sin caso oficial propio**: P.1511 no publica ejemplos de §3 y las hojas dan θ como entrada, así que hasta la versión 1 θ era dato en todas las validaciones de propagación (ver «Versión 2» al final del párrafo). Diagnóstico (no cuenta por la regla 11): con la estación a su hs (tomada como altura sobre el elipsoide, como permite el texto) y el satélite GSO a 35 786,063 km sobre el elipsoide, el motor reproduce el θ de los 9 emplazamientos de «A_Rain»/«Att_Tot» a ≤ 4,3E-14°. Con 35 786 km ya no (≈ 1E-5°). Esa altura (= 42 164,2 − 6 378,137 km) **no está en las hojas**: se obtuvo ajustándola a θ oficial. Una búsqueda en textos de la UIT no la encontró: S.1003 da 42 164 km y S.484-3 42 165 km. Oráculos independientes: cénit (ν = 90°, R = Δh), fórmula cerrada esférica de la elevación a un GSO (f = 0, mpmath, ≤ 1E-12°), simetrías de α, reciprocidad de R y horizonte. Mutaciones 5/5. `tests/test_aero_angulos_vision_p1511.py`. **Versión 2:** `gso_look_angles` fija el GSO en el ecuador a 42 164,2 km del centro (`GSO_RADIUS_KM`), y las cadenas «A_Rain»/«Att_Tot» desde lat/lon calculan θ con él (`elevation_from_statement`: θ dato o longitud del satélite, exactamente uno). Origen del radio: es un valor publicado (Maruddani y Dara, J. Commun. 14(7), 2019, ec. (9): «r is the distance from the center of earth to the satellite (42164.2 km)») y es el radio de Kepler redondeado a 0,1 km (GM = 398 600,4418 km³/s², día sidéreo 86 164,0905 s → 42 164,170 km). **Salvedad:** se adoptó *después* de ajustarlo a los θ de las hojas. La coincidencia a 1E-12° muestra que las hojas usan ese radio y que el motor reproduce su θ; no es una prueba independiente de §3, y P.1511 no lo fija. Otra salvedad: el motor (como la hoja) toma h_s como altura sobre el elipsoide sin aplicar la ec. (3). Mutaciones de la versión 2: 3/3 (radio 42 164,17, altura sin restar a, latitud del satélite 0,1°).

P.618-14 §8, trayectos no GSO (`satcom/non_gso_rain.py`, `ae-non-gso-rain/1`): hoja «P.618-14 A_Rain (non-GSO)» (filas 23-114). Se transcriben lat, lon, h_s = 0 (dato local), f, τ, la altitud orbital, el margen en el cénit, la elevación mínima operativa y la distribución temporal de la elevación en 90 intervalos de 1°. El motor calcula el punto medio, el alcance oblicuo sobre Tierra esférica de radio 6378,137 km, el margen ajustado M − 20·log10(R/h), h_R y R0,01 (cadena de mapas) y la p con A_p(θ) = margen. Esa p la saca invirtiendo §2.2.1.1 por bisección en log10 p dentro de [0,001, 5] %, con residuo ≤ 1E-30 dB y UNSUPPORTED fuera de ese dominio. Después suma P(el)·p/100. §8 no fija el alcance, el margen ajustado, el punto medio ni el método de inversión. Son supuestos declarados que reproducen la hoja; el radio 6378,137 se eligió porque 6371 da 4E-4 en O. El producto usa el % visible sin renormalizar, que es lo que hace la hoja y la letra de §8 e). La columna normalizada M se calcula pero no entra en R; tomarla daba un total un 50 % distinto. **Tolerancia de Q, R y S:** la Q de la hoja no cumple su propia condición: A_p(Q_hoja) − margen llega a 7,2E-4 dB con el motor directo, mientras que la p del motor la cumple a 2E-48 dB. Linealizando ese residuo se predice fila a fila la diferencia Q_motor − Q_hoja a ≤ 1E-3 relativo (medido 8,4E-5). Por eso Q y R coinciden a ≤ 1,3E-4 y no a 1E-12. La tolerancia 2E-4 se fijó tras medir. El hueco se atribuye a la inversión de la hoja, cuyo método no está documentado. **Defecto corregido de paso:** `slant_path_rain_attenuation` con θ = 90° exacto fallaba con `decimal.InvalidOperation`: la serie daba cos 90° = −4,7E-50, LG < 0 y √ de negativo. Ahora cos θ = 0 y ζ = 90° (rama (h_R − h_s)/sin θ), con test de regresión y de continuidad. Oráculos sin hoja: zenit y horizonte del alcance, teorema del coseno a 60 cifras, el tiempo bajo la elevación mínima no altera el total, más margen da menos excedencia, h_s > h_R da excedencia 0, y la comprobación del residuo falla cerrada con un A(p) escalón. Mutaciones 11/11: producto con el normalizado, θ = límite inferior, 10·log10, filtro > en lugar de ≥, bisección invertida, Re = 6371, 12 pasos de bisección, sin comprobación de dominio, sin comprobación de residuo, excedencia 1 con lluvia nula y la corrección de θ = 90°. La de residuo solo la mata el test del escalón. `tests/test_aero_propagacion_non_gso.py`.

**Defecto corregido en la bicúbica (rango útil):** `interpolate_bicubic` solo admitía filas/columnas fraccionarias hasta n − 3, cuando los 16 nodos i0−1…i0+2 existen hasta n − 2. El test sintético fijaba ese límite demasiado estricto; ahora fija [1, n − 2] con valores calculados a mano (función lineal reproducida exactamente). No afecta a los casos oficiales de P.1511 (ninguno cae en ese tramo). Mutaciones del límite 4/4.

**Defectos corregidos en la caché:** (1) los ZIP anidados se cortaban en cada «/», también en carpetas dentro de un ZIP («Surface Water Vapor Density/…»); ahora solo se corta tras «.zip». (2) Preguntar `p in mapas` cargaba el mapa; `LazyGrids` ya no lo hace. Ambos con test sin red. Los ZIP interiores leídos se guardan en memoria (los cuatro más recientes) para no releer 200 MB por fichero.

## Mutaciones

Alterar un coeficiente un 1 % (`_KH[0]`, `_AV[3]`, `_KV_MC`) o una línea espectral un 0,1 % (oxígeno de
60,306 GHz, vapor de 22,235 GHz, pseudolínea de 1780 GHz) hace fallar casos oficiales (6 tests). Escalado en frecuencia (`satcom/rain_scaling.py`): 5/5 mutaciones
detectadas (σ2/1 sin ξ, exponente 0,57 → 0,75, μ2/1 sin √(1−ξ²), pendiente invertida, Pᵢ/100 en vez de
Pᵢ/P_rain). §2.2.1.3.2 (ecs. 24-26) implementado sin caso oficial: solo identidades, límite y dominio.
Escalado de la XPD (P.618-14 §4.3, ec. 79, `xpd_frequency_polarization_scaling`): implementado sin caso
oficial (no hay hoja); identidad, transitividad, inversa, periodo de 90° y segunda transcripción en float
(`tests/test_aero_propagacion_xpd_escalado.py`).
Centelleo a θ < 5° (`scintillation_deep_fade`, `scintillation_shallow_fade`): el profundo (§2.4.2) lo resuelve el
motor con el ángulo aparente, pL y C0 como datos (C0 está en la columna intermedia de la hoja porque las entradas
no dicen el tipo de trayecto: supuesto declarado). El poco profundo (§2.4.3) es **parcial**: A2 (§2.4.1 a 5°,
exige Nwet de mapas P.453) y θ2 (P.834 ec. 12, exige la altitud) se transcriben de la hoja; el motor no calcula
P.834. En A1' la hoja usa e = 2,7182818284 (10 decimales): diferencia 2,2E-11, registrada. Mutaciones 6/6
(una sobrevivía —umbral de signo de ν en 45°— porque la hoja no tiene latitudes entre 45° y 50°; se añadió un
test en float que la mata).

Diversidad de emplazamiento (`site_diversity_gain`, §2.2.4.2): 7/7 mutaciones detectadas (0,78, −0,11, 0,59,
−0,025, 0,006, 0,002 y el signo de A − G). La hoja evalúa d = 20 km aunque el texto dice «menos de 20 km»: el
motor acepta 0 < d ≤ 20. El intervalo de frecuencias del método no se ha contrastado con el texto de la
Recomendación (no se restringe f).
Probabilidad conjunta de corte (`satcom/site_diversity.py`, §2.2.4.1): resuelta por el motor en las 12 filas
de «SD-JP». El ajuste log-normal usa solo los pares de la CDF con Pᵢ ∈ {0,01 … 10} % y Pᵢ < P_k: ese
conjunto reproduce la hoja (con todos los Pᵢ < P_k, hasta 0,001 %, mlnA sale 0,150 en vez de 0,165) y
coincide con la biblioteca `itur` (leída, no ejecutada); el texto de P.618 **no** se ha contrastado. Integral
bivariante por la fórmula de Plackett con Gauss–Legendre adaptativo a 50 cifras; contrastada con scipy
(≤ 1E-9) y con la fórmula de Sheppard (h = k = 0, ≤ 1E-24). Mutaciones 8/8. Al escribirla apareció un
defecto: el menos unario (`-x`) de `Decimal` redondea al contexto por defecto (28 cifras), no al de 50; se
corrigió con `ctx.minus` en el código nuevo de hoy (diversidad, IP3 en cascada, acimut GEO). Los usos
anteriores de la forma `-ctx.…(…)` en `satcom` (`propagation.py` 11, `gases.py` 1, `gas_layers.py` 6) se
cambiaron después a `ctx.minus`; `tests/test_aero_precision_menos_unario.py` es un escaneo textual que lo
vigila en `satcom` y `orbital` (no detecta `-variable` en general ni prueba precisión numérica). Al pasar a
50 cifras, el ida y vuelta (21a)→(21b) de P.676 con φ_e = 0 dio un argumento de arcocoseno de 1 + 1E-49 y
falló cerrado; antes pasaba solo porque el redondeo a 28 cifras caía por debajo de 1. Se añadió una cota de
redondeo documentada (1 < x ≤ 1 + 1E-45 → x = 1) y el test pasó de tolerar 1E-11° a 1E-20°.

## Lo que no se ha validado

- Envolvente de lóbulos laterales S.580 (`link_problems.earth_station_sidelobe_envelope_dbi`): texto contrastado con S.580-6 (recomienda 1 y Nota 3), pero **sin caso oficial numérico**. El contraste destapó un defecto: el tramo empieza en max(1°, 100λ/D), no siempre en 1°; con 50 ≤ D/λ < 100 el motor aceptaba ángulos entre 1° y 100λ/D. Corregido; tests de frontera (D/λ = 50, 75, 100, 200) y mutaciones 3/3. Fuera del tramo (S.465 más allá de 20°, Nota 5 condicional, RR Ap. 7 por debajo) sigue UNSUPPORTED.
- Ganancia de codificación (A-06): implementada (`synthesis.coding_gain_db`). Se valida con un tutorial publicado (Langton), no con un examen ni con la UIT: ver [`AEROSPACE_VALIDACION_OFICIAL_NPTEL.md`](AEROSPACE_VALIDACION_OFICIAL_NPTEL.md). La curva BER del código sigue entrando como dato.
- Mapas hechos: P.837-7, P.1510-1, P.839-4, P.1511-3, P.836-6, P.840-9, P.453-14 y P.2145-0 (caché verificada salvo P.839, que va en el repositorio). De P.2145 están registrados el anual, el Weibull y los doce meses; solo cuatro meses tienen caso oficial. P.618 §8 (no GSO) validado en la hoja «A_Rain (non-GSO)» (un único caso; Q a 2E-4 por la inversión de la hoja). La diversidad de trayecto entre satélites de §8 (satélite de mayor elevación) está implementada **sin caso oficial**: la hoja solo trae un satélite. Solo hay identidades: un satélite = caso simple, duplicados y satélites siempre por debajo no cambian nada, visibilidad complementaria = suma; mutaciones 4/4. La cadena completa de «Att_Tot» queda validada en las 68 filas, θ incluido. P.1511-3 ecs. (3)-(4) (elipsoide ↔ geoide): **sin caso oficial**. Ni P.1511 ni las hojas traen alturas elipsoidales, y las hojas no aplican la ec. (3): su θ solo cuadra tomando h_s como elipsoidal. Una búsqueda (2026-12-07) no encontró un ejemplo resuelto publicado. Solo hay ida y vuelta e identidad.
- Gases en trayecto oblicuo: hecho el método instantáneo del Anexo 2 (§1.1 y método 1 de §2.1). También hecho el método por capas
  con refracción (Anexo 1 §2.2.1, §2.2.4-2.2.5, `satcom/gas_layers.py`) con la atmósfera media anual global de
  P.835-6. Ángulos aparentes negativos (§2.2.2, altura rasante) y reciprocidad Espacio-Tierra (§2.2.3,
  ecs. 21a-21b) implementados pero **no validados**: la hoja de la UIT no trae ejemplos de esos apartados.
  Solo verificados bajo supuestos (`tests/test_aero_propagacion_gases_negativo.py`: invariante de Snell,
  integral numérica de la ec. 11 a ≤ 3 % —medido 1,8 % y 1,1 %—, límite φ → 0⁻, monotonía, ida y vuelta).
  Las cinco atmósferas estacionales de P.835-6 (§2-§4, `reference_atmosphere`, parámetro `atmosphere` del
  método por capas y de §2.2.2-2.2.3) están implementadas **sin caso oficial** (P.835 no publica tablas y la
  hoja UIT solo usa la media anual global): segunda transcripción en float a 1E-12, P10/P72 contra las
  constantes de la biblioteca de terceros `itur` 0.4.0 (≤ 2,6E-6), saltos de tramo fijados (p. ej. 18,9 K en
  80 km, verano de latitud media) y orden metamórfico a 22,235 GHz (`tests/test_aero_propagacion_atmosferas.py`). Exceso de camino (ec. 23): calculado pero sin caso oficial. Sin hacer tampoco: el método 2 de vapor (§2.2,
  instantáneo con V medido), implementado con la misma fórmula que §2.3 pero sin caso oficial propio. El
  estadístico (§1.2 + §2.3) y el Weibull (§2.4) sí están validados y la conversión de humedad
  relativa a ρ (P.453). Con θ < 5° el motor responde UNSUPPORTED: el Anexo 2 no fija límite, es un supuesto.
- Diagrama de referencia de estación terrena S.465-6 (`link_problems.earth_station_reference_pattern_dbi`): implementado el 2026-12-08, **sin caso oficial**. Coincide con los valores del texto, queda 3 dB por encima de S.580 y la Nota 4 coincide con el diagrama general en D/λ = 100. Mutaciones: 5 de 5 muertas. Por debajo de φmin, ver el Apéndice 8 a continuación.
- Diagrama de estación terrena del Apéndice 8 del RR, lóbulo principal incluido (`link_problems.appendix8_earth_station_pattern`): implementado el 2026-12-08 a partir del patrón de la biblioteca de diagramas de la ITU (APL), APERR_001V01 (2022-04-28), que da las fórmulas pero **ningún ejemplo numérico**. UP-27 pasa de HUECO a ORACULO (no OFICIAL). Pruebas en `tests/test_aero_antena_ap8.py`: identidad exacta en φm; casi continuidad en φr (15,85 ≈ 10^1,2) y en φb = 48°; igualdad con el lóbulo lateral S.465 entre φr y 48° para D/λ ≥ 100; desplazamiento 20 − 10·log(D/λ) de los tramos con D/λ < 100; dominio. Fallo cerrado: Gmax ≤ 9,3 dB y la zona solapada φb ≤ φ < φr (cuando φr > 48°, que la APL solo avisa) dan UNSUPPORTED. Mutaciones: 7 de 7 muertas (una tras añadir el caso φ = 48° en el solape).
- XPD §4.2 (estadística conjunta con Ap): implementada el 2026-12-08 en `satcom/xpd_joint.py` (`ae-xpd-joint/1`), **sin caso oficial**. Oráculos: NormalDist y Monte Carlo (`tests/test_aero_propagacion_xpd_conjunta.py`). Mutaciones: 4 de 4 muertas. Estado: ORACULO.
- XPD: escalado en frecuencia y polarización (§4.3) y la frontera de los tramos
  de Cf y V(f) en 9, 20, 36 y 40 GHz (el texto impreso no deja ver ≤/<; supuesto documentado en el módulo).
- Nwet desde t y H (P.453-14, ecs. 4, 8 y 9): implementado en `satcom/refractivity.py` (`ae-refractivity/1`), **sin caso oficial**. Se compara con identidades del texto, con N(ec. 2) − Ndry y con la fórmula de Buck (1981) al 0,5 % (`tests/test_aero_propagacion_nwet_humedad.py`). Estado: ORACULO.
- Centelleo a θ < 5° (§2.4.3): cerrado el 2026-12-08 con `satcom/scintillation_site.py` (`ae-scint-site/1`) y
  `satcom/refraction.py` (P.834-9 §4, `ae-refraction/1`). La comprobación por segundo camino resuelve la ec. (12)
  por bisección; las ecs. (13)-(14) difieren ≤ 0,0128° en h ∈ [0, 3] km, de ahí la tolerancia de 0,02°.
  Supuesto: una altitud TOPO negativa se toma como 0, porque P.834 pide 0 ≤ h; ninguno de los tres emplazamientos
  de la hoja la tiene. Mutaciones: 10 de 10 con sentido muertas; una undécima, `θ0 + 0`, era trivial.
  Test: `tests/test_aero_propagacion_centelleo_emplazamiento.py`.
- El salto de Ls en θ = 5° (ec. 1 frente a ec. 2) es del propio método; el test lo fija (2,2 % en un caso).
