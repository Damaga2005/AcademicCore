# AerospaceLab — validación oficial: cohete sonda (MIT Unified Engineering, P6)

**Fuente.** MIT Unified Engineering (16.unified), Spring Term 2004.
- **Enunciado:** *Problem P6 (Propulsion)*, <https://web.mit.edu/16.unified/www/SPRING/propulsion/Homework/P6.html>.
- **Solución:** «Unified Propulsion P6 Solutions — Waitz»,
  <http://web.mit.edu/16.unified/www/SPRING/propulsion/Homework/P6sol.pdf>. Es una página manuscrita escaneada, leída
  renderizada.
- Ambos se descargaron el 2026-12-08.
- La solución usa los datos de 2004 (Tc = 4000 K, Ae = 0.01 m², 35/50 kg). La versión de 2005 (`p6new.html`) cambia
  los datos y no tiene solución publicada: no se usa.

**Enunciado:** Tc = 4000 K, Pc = 5 MPa, At = 0.0006 m², Ae = 0.01 m², propulsante 35 kg, masa al despegue 50 kg,
R = 300 J/kg-K, γ = 1.35. Pide:
- (a) Isp y empuje al despegue;
- (b) altura en vertical sin arrastre.

**Supuestos declarados:**
- pa al despegue se transcribe como «1 atm».
- La solución define Isp = ue/g. El motor lo da como `isp_exit_velocity_s`, con g0 = 9.80665 m/s².
- En (b): c = ue y el ṁ de la tobera, como en la solución, y g = 9.80665 m/s² (el enunciado no da g).

**Ficheros:**
- Test: `tests/test_aero_validacion_oficial_mit_unified_p6.py`.
- Tests de dominio: `tests/test_aero_tobera_garganta.py`. Incluyen:
  - ida y vuelta área ↔ presión;
  - R ≡ M;
  - coherencia de los tres Isp;
  - oráculo RK4 del ascenso;
  - rechazos.
- Tolerancia: una unidad del último dígito impreso.

**Motor nuevo:**
- `tobera_garganta(gas_constant=…, exit_area=…)`: Me por la rama supersónica de Ae/At, por bisección en Decimal.
- Vistas `isp_vacuum_s`, `isp_s`, `isp_exit_velocity_s`, `exit_pressure_kpa` y el campo `momentum_thrust_n`. Los
  empujes se calculan con `rocket.thrust` y los Isp con `rocket.specific_impulse`.
- `ascenso_vertical(initial_mass, propellant_mass, g, exhaust_velocity + mass_flow | nozzle)` → `rocket.vertical_ascent`.
  Comprobación interna: h = ∫v dt en la forma con mf.

| Cantidad | Oficial | Motor | Resultado |
|---|---:|---:|---|
| Me | 4.27 | 4.2659 | coincide |
| Isp = ue/g (s) | 271 | 270.66 | coincide |
| ue (m/s) | 2654 | 2654.23 | coincide |
| ṁ (kg/s) | 1.85 | 1.8517 | coincide |
| pe (kPa) | 20.0 | 20.006 | coincide |
| T al despegue (N) | 4102 | 4101.65 | coincide |
| T sin término de presión (N) | 4915 | 4914.84 | coincide |
| t_bo (s) | 18.9 | 18.902 | coincide |
| u_bo (m/s) | 3010 | 3010.26 | coincide |
| h_bo (m) | 22532 | 22530.65 | `xfail`: la solución usa g = 9.8 m/s² |
| Δh de planeo (m) | 462370 | 462017.6 | `xfail`: ídem |
| Altura total (km) | 485 | 484.55 | coincide |

**Recuento:** 12 en alcance, 10 coinciden y 2 son `xfail` con cota. Ninguno no soportado.

**Diagnóstico** (no cuenta como caso): `test_g_de_la_fuente`. Con g = 9.8 m/s², el motor da h_bo = 22 531.8 m y
Δh = 462 369.7 m.

**Errata no evaluada:** la línea de t_bo imprime «35 kg / 2.14 kg/s = 18.9 s». Ese 18.9 s corresponde a
ṁ = 1.85 kg/s.

**Ítems:**
- **AM-12, OFICIAL:** empuje con término de presión e Isp de una tobera dada.
- **AM-13e, OFICIAL:** cohete sonda vertical.
- **AM-12b, sigue PUBLICADA:** las entradas directas `empuje` / `impulso_especifico`, con ṁ y Ve como datos, no
  tienen caso oficial propio.

**Qué no prueba:**
- Un solo problema.
- No cubre la separación del chorro en sobreexpansión ni el arrastre.
