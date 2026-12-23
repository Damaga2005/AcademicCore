# Barrido de valores — 2026-12-22

> **Actualización 2026-12-22** (detalle en `PHYSICS_LAB.md` §9.409): Física repetida tras los cambios: 0 `inesperado` (antes 152), 6479 `ok`, 2392 `rechazo`, 410 `no_verificado`, 133 `no_finito` (infinitos con aviso o listas con NaN omitidas). Circuitos no se ha tocado. Los hallazgos de Física de las tablas siguientes son el estado anterior.

**Estado:** hallazgos abiertos, ninguno arreglado. Herramienta: `tools/barrido_valores.py`.
Árbol: `main` en `1851db5` (los motores barridos no han cambiado en esta rama). Linux, Python 3.13.

```bash
python tools/barrido_valores.py salida.json
```

## Qué se ha probado

- **Física:** las operaciones con muestra canónica, cambiando cada dato numérico de uno en uno
  por 0, −1, ×10⁻⁶, ×10⁻³, ×10³ y ×10⁶. Los datos de texto no se cambian.
- **Circuitos:** el resolutor sobre RC, RL y RLC serie con R, L y C en varias décadas,
  pidiendo `H`, `EDO`, `x(…, 1m)` y `Bode`.
- **Fuera:** Matemáticas, Señales, Digital, Aeroespacial y el resto del resolutor de Circuitos.

## Resultado

| Clase | Física | Circuitos |
|---|---:|---:|
| `ok` | 6487 | 334 |
| `rechazo` | 2218 | 0 |
| `no_verificado` | 403 | 0 |
| `inesperado` | 152 | 28 |
| `autocomprobacion` | 0 | 18 |
| `no_finito` | 136 | 0 |
| `lento` | 18 | 0 |
| **Total** | **9414** | **380** |

`ok` significa que respondió sin excepción y sin valores no finitos, **no** que sea correcto.
Muchos valores del barrido no tienen sentido físico: un `rechazo` es lo esperado.

## Excepciones de Python sin traducir (55 operaciones)

El motor debería rechazar con un error propio y un mensaje; en su lugar sale la excepción interna.

| Lab | Operación | Casos | Excepción | Un ejemplo |
|---|---|---:|---|---|
| circuitos | `RLC x` | 28 | Overflow | `R=1 L=1u C=1000u` |
| fisica | `calculadora_guia_ones_rectangular_i_slab` | 11 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `escalfament_termic_pols_electromagnetic` | 11 | ZeroDivisionError, ValueError | `calor_especific_J_kg_K x 0` |
| fisica | `calculadora_incidencia_oblicua_i_conductors` | 7 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `calculadora_ona_plana_general` | 6 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `espectre_freq_i_propagacio_medi` | 6 | ZeroDivisionError, ValueError | `mu_r x 0` |
| fisica | `flux_potencia_superficie_finita_apertura` | 6 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `magnetizacion_langevin_brillouin` | 6 | OverflowError | `momento_magnetico_medio_J_T x 1000` |
| fisica | `calculadora_polsos_electromagnetics` | 5 | ZeroDivisionError, ValueError | `n x 0` |
| fisica | `calculadora_medis_amb_perdues_general` | 4 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `calculadora_semiconductors_fermi_i_dopatge` | 4 | ZeroDivisionError | `temperatura_k x 1e-06` |
| fisica | `difraccio_obertura_i_criteri_ona_plana` | 4 | ZeroDivisionError | `c x 0` |
| fisica | `union_pn_canonica` | 4 | ZeroDivisionError, ValueError | `T_K x 1e-06` |
| fisica | `analisis_pozo_potencial_1d` | 3 | ZeroDivisionError, ValueError | `m x 0` |
| fisica | `calculadora_medis_estratificats_slabs` | 3 | ZeroDivisionError | `c x 0` |
| fisica | `energia_solido_rodante` | 3 | ValueError, ZeroDivisionError | `g x -1` |
| fisica | `fem_moviment_vareta_rails_frenat` | 3 | KeyError | `v x 0` |
| fisica | `inversio_parametres_ona_plana_i_potencia` | 3 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `ona_plana_1d_harmonico_medi` | 3 | ZeroDivisionError | `c x 0` |
| fisica | `ona_plana_condicions_contorn_fase_i_polaritzacio` | 3 | ZeroDivisionError | `c x 0` |
| fisica | `ona_plana_triada_ortogonal_camp_i_propagacio` | 3 | ZeroDivisionError | `c x 0` |
| fisica | `calculadora_emissio_superficial_corrent` | 2 | ZeroDivisionError | `c x 0` |
| fisica | `calculadora_sensors_triangulacio_multicami` | 2 | ZeroDivisionError | `c x 0` |
| fisica | `calculadora_termodinamica_processos_cicles_general` | 2 | ZeroDivisionError, ValueError | `volumen_V1_m3 x 0` |
| fisica | `ciclos_termicos_avanzados` | 2 | OverflowError | `gamma x 1000` |
| fisica | `conductor_bimetal_lic_coaxial_paral_lel` | 2 | ZeroDivisionError | `sigma1 x 0` |
| fisica | `densitat_volum_no_uniforme_esfera_cilindre` | 2 | ZeroDivisionError | `n x 1000` |
| fisica | `energia_densitat_i_forca_condensador` | 2 | ZeroDivisionError | `v0 x 0` |
| fisica | `espectro_ruido_acustico` | 2 | OverflowError | `niveles_banda_dB x 1000` |
| fisica | `magnetisme_materia_susceptibilitat_curie` | 2 | ZeroDivisionError | `n x 0` |
| fisica | `ona_plana_3d_complexa_transversalitat` | 2 | ZeroDivisionError | `c x 0` |
| fisica | `ona_plana_medi_permetivitat_i_potencia_ajustada` | 2 | ZeroDivisionError, ValueError | `epsilon_r x 0` |
| fisica | `ona_pulsada_parametres_i_fwhm` | 2 | ZeroDivisionError, ValueError | `n x 0` |
| fisica | `oscilador_armonico_simple` | 2 | ZeroDivisionError | `v0 x 0` |
| fisica | `pressio_radiacio_i_propulsio_fotonica` | 2 | ZeroDivisionError, ValueError | `massa_kg x 0` |
| fisica | `radar_pulsat_abast_atenuacio_i_ambiguitat` | 2 | ZeroDivisionError | `c_m_s x 0` |
| fisica | `reconstruccio_ona_restriccions_geometriches` | 2 | ZeroDivisionError, ValueError | `c x 0` |
| fisica | `rodadura_rueda` | 2 | ZeroDivisionError | `M x 0` |
| fisica | `vacantes_concentracion` | 2 | OverflowError | `entropia_formacion_eV_K x 1000` |
| fisica | `variacion_entropia_gas_ideal` | 2 | ZeroDivisionError | `V1 x 0` |
| fisica | `velocitat_deriva_densitat_corrent` | 2 | ZeroDivisionError | `I x 0` |
| fisica | `aleta_e_intercambiador_cruzado` | 1 | OverflowError | `longitud_m x 1e+06` |
| fisica | `autoinduccio_geometries_canoniques` | 1 | ZeroDivisionError | `l x 0` |
| fisica | `calculadora_electromagnetisme_canonico_pau` | 1 | ZeroDivisionError | `m_kg x 0` |
| fisica | `calculadora_polaritzacio_i_cascada_retardadors` | 1 | ZeroDivisionError | `impedancia_intrinseca_ohm x 0` |
| fisica | `calculadora_solido_rigido_rodadura_general` | 1 | ValueError | `altura_descenso_m x -1` |
| fisica | `equilibri_conductors_esferics_connectats` | 1 | ZeroDivisionError | `Q_total x 0` |
| fisica | `gas_ideal_estado` | 1 | ZeroDivisionError | `T x 0` |
| fisica | `gravedad_efectiva` | 1 | ZeroDivisionError | `R_T x 0` |
| fisica | `ona_electromagnetica_plana_relacions` | 1 | ZeroDivisionError | `frequencia_Hz x 0` |
| fisica | `ona_plana_direccio_arbitraria_i_retards` | 1 | ZeroDivisionError | `n x 0` |
| fisica | `rodadura_plano_inclinado` | 1 | ZeroDivisionError | `M x 0` |
| fisica | `selector_velocitats_wien` | 1 | ZeroDivisionError | `q x 0` |
| fisica | `vector_poynting_i_intensitat` | 1 | ValueError | `I x -1` |
| fisica | `verificacion_contorno_interfaz` | 1 | ZeroDivisionError | `normal x 0` |

## El motor descarta su propio resultado (1 operación)

`InvarianteRota`: la fórmula del transitorio no cuadra con el contraste numérico y no se muestra.
Falla en cerrado, pero el usuario se queda sin respuesta.

| Lab | Operación | Casos | Un ejemplo |
|---|---|---:|---|
| circuitos | `RLC x` | 18 | `R=1 L=1u C=1n` |

## Valores no finitos, por revisar (23 operaciones)

Algún infinito puede ser correcto (por ejemplo, un radio de curvatura con aceleración nula).
Hay que mirarlos uno a uno.

| Lab | Operación | Casos | Un ejemplo |
|---|---|---:|---|
| fisica | `calculadora_incidencia_oblicua_i_conductors` | 35 | `c x -1` |
| fisica | `rodadura_billar` | 22 | `g x 0` |
| fisica | `calculadora_energia_pozo_potencial_general` | 15 | `masa_kg x 1e-06` |
| fisica | `calculadora_guia_ones_rectangular_i_slab` | 9 | `c x 1000` |
| fisica | `calculadora_medis_amb_perdues_general` | 6 | `c x -1` |
| fisica | `oscilador_amortiguado` | 6 | `m x 1e-06` |
| fisica | `niveles_moleculares_cuarto_orden` | 4 | `constante_anarmonicidad_xe x 1000` |
| fisica | `niveles_moleculares_orden_superior` | 4 | `constante_anarmonicidad_xe x 1000` |
| fisica | `niveles_moleculares_quinto_orden` | 4 | `constante_anarmonicidad_xe x 1000` |
| fisica | `niveles_moleculares_sexto_orden` | 4 | `constante_anarmonicidad_xe x 1000` |
| fisica | `niveles_moleculares_tercer_orden` | 4 | `constante_anarmonicidad_xe x 1000` |
| fisica | `niveles_moleculares_anarmonicos` | 3 | `constante_anarmonicidad_xe x 1000` |
| fisica | `niveles_moleculares_distorsion_centrifuga` | 3 | `constante_anarmonicidad_xe x 1000` |
| fisica | `pressio_radiacio_i_propulsio_fotonica` | 3 | `potencia_W x 0` |
| fisica | `calculadora_cinematica_general_3d` | 2 | `aceleracion_m_s2 x 0` |
| fisica | `calculadora_electromagnetisme_canonico_pau` | 2 | `q_C x 0` |
| fisica | `curva_peraltada_rozamiento` | 2 | `mu_e x 1000` |
| fisica | `integrador_edo_convergencia` | 2 | `x0 x 0` |
| fisica | `resistencia_geometria_temperatura` | 2 | `T0 x 1000` |
| fisica | `acustica_potencia_directividad` | 1 | `presion_rms_Pa x 0` |
| fisica | `calculadora_semiconductors_fermi_i_dopatge` | 1 | `mu_n_movilidad x -1` |
| fisica | `componentes_intrinsecas` | 1 | `a x 0` |
| fisica | `niveles_moleculares_acoplados` | 1 | `constante_acoplamiento_Hz x 1e+06` |

## Más de 5 s (5 operaciones)

Casi siempre por pedir mallas o números de pasos enormes; falta un límite con mensaje.

| Lab | Operación | Casos | Un ejemplo |
|---|---|---:|---|
| fisica | `simulacion_calor_1d_explicita` | 8 | `difusividad_m2_s x 1000` |
| fisica | `particula_caja_3d` | 6 | `nx x 1000` |
| fisica | `oscilador_3d_isotropo` | 2 | `nr x 1e+06` |
| fisica | `integrador_edo_convergencia` | 1 | `n_pasos x 1e+06` |
| fisica | `rotacion_libre_euler_general` | 1 | `n_pasos x 1e+06` |
