# GATE 2026 (EC/AE) — validación oficial con el motor (regla 11)

> **Fuentes primarias oficiales** (IIT Guwahati, organizador GATE 2026): portal
> `https://gate2026.iitg.ac.in/` → `QPs-answer-keys.html`. Descarga 2026-12-11.
> SHA256 — EC.pdf `BA2CA8D147480695485CEA9411020D5F7B6FF5766529BD8F95B6A0B850CA0773`,
> EC_Keys.pdf `ADFFE8DE60903B5A74C2C8E7344EE541EEA855EDACC313F81CB8BF02A4486BD4`,
> AE.pdf `32BB62A076B6312FA20D0CCFB9FB1CC5E14C6293C17579271D00DD6724066E02`,
> AE_Keys.pdf `73B23646B81D56622051329BE8FBC88CAB97F40556093A7AD9BACA5BCA32F572`.
> Casos corridos por el motor en `tests/test_aero_validacion_oficial_gate2026.py`:
> cada test transcribe el enunciado y contrasta con la clave oficial.

| Caso | Enunciado (datos) | Cantidad producida por el motor | Clave oficial | Ítem |
|---|---|---|---|---|
| EC Q44 | QPSK coherente ML, Eb/No = 8,4 dB | BER = 9,97×10⁻⁵ (`ber_from_ebno_db`) | B: 10⁻⁴ (el más cercano de 10⁻³…10⁻⁶) | PH-01b (nuevo OFICIAL) |
| EC Q55 | B = 1 MHz, kT = −174 dBm/Hz, S = −80 dBm | C/B = 11,30 (`shannon_capacity_bps_from_dbm`, nueva) | C: solo «C > 3B» es verdadera | PH-02 (evidencia adicional) |
| EC Q63 | Hamming (7,4,1), BER entrada 0,10 | P(fallo de palabra) = 0,1497 (`block_decoder_failure_probability`, nueva) | NAT: rango 0,10–0,20 | PH-03b (nuevo OFICIAL) |
| AE Q36 | r = 8000p̂+9000q̂ km, v = −6p̂+6q̂ km/s, μ = 398600 | e = 1,175 > 1 (`elementos_orbitales`) | B: hipérbola | AS-11b (evidencia adicional) |
| AE Q39 | c* = 1200 m/s, ṁ = 75 kg/s, Cf = 1,5, At = 0,025 m², g = 9,8 | pc = 3600 kPa, Isp = 183,67 s (`ideal_rocket_from_characteristic_velocity`, nueva) | A: (3600, 183.67) | AM-12 (evidencia adicional) |
| AE Q41 | 10 t vertical, 8 t en 50 s, Isp = 250 s | a neta = 29,4 m/s² = 3g0 (`aceleracion_neta_despegue_gasto_constante`, nueva) | C: 3g0 | AM-13c (evidencia adicional) |
| AE Q55 | Perigeo 300 km, apogeo 3000 km, RT = 6378 km | e = 0,16816 (`elipse_por_apsides`) | NAT: rango 0,167–0,169 | AS-01 (evidencia adicional) |

Tolerancias: Q44 por opción más cercana (semidécada en log₁₀); Q63/Q55-AE por
rango de la clave NAT; Q39 Isp ±0,005 por el redondeo a 2 decimales de la
opción; Q41 exacta (29,4 = 3×9,8 con los datos del enunciado).

Las entradas nuevas existen para que el motor —no el test— produzca la
cantidad preguntada desde los datos del enunciado (sin restas de niveles,
ni masas derivadas en el caller), conforme a la regla 11. Las evidencias
adicionales (PH-02, AS-01, AS-11b, AM-12, AM-13c) se documentan aquí y no en
el campo `evidence` del inventario, porque la puerta exige un único
fichero de validación por ítem; la inversa de Shannon (PH-02c) no queda
validada por Q55 (que es la capacidad directa) y sigue ORACULO.

