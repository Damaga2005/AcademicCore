# GATE 2019 (EC/AE) — localizados por OCR, SIN clave oficial accesible

> **Fuentes**: papers oficiales en el archivo del portal GATE 2026 de IIT
> Guwahati (`gate2026.iitg.ac.in/doc/download/2019/`), descargados el
> 2026-12-11 (PDF escaneados, lectura por OCR con RapidOCR):
> ec_2019.pdf SHA256 `73C7B52338E5E1EB568639D6305DF1A95B884F144230C1596D5B869BF00F6DAA`,
> ae_2019.pdf SHA256 `0CDD918D7107844A23E1E99B69E6A095657DE67F75C47335C8507336D3C7C43A`.
> **Las claves oficiales 2019 no se localizaron**: el portal del organizador
> (IIT Madras, `gate2019.iitm.ac.in`) no resuelve DNS, el archivo 2026 no
> guarda `Answer_keys2019/` (404 en los patrones probados) y la búsqueda
> web solo devuelve fuentes secundarias. Sin clave oficial no hay validación
> incorporable (regla 11): lo localizado queda como registro y dos utilidades
> ORACULO motivadas por esos enunciados, sin estatus oficial.

| Caso localizado (OCR) | Qué se construyó | Estatus |
|---|---|---|
| EC Q7: 0001→0000111, 0011→1100110 ⇒ código de 0010 | `linear_codeword_from_examples` (GF(2), span de ejemplos) → 1100001 por linealidad | ORACULO (sin clave) |
| EC Q47: umbral óptimo con ruido uniforme | — | No incorporado: sin entrada de detector ML para ese canal y la optimización no debe vivir en el test |
| AE Q42: Δv de escape desde circular a 4000 km | Cubierto por `orbita_circular.dv_to_escape_km_s` existente (2,5679 km/s) | ORACULO (sin clave) |
| AE Q46: Δv con Ve=3000, mf=1000 kg, Δmp=720 kg | `delta_v_from_burnout_mass` (1626,97 m/s) | ORACULO (sin clave) |
| AE Q60: OE de inyectores | — | Ya incorporado en la capa 17 vía GATE 2025 (mismo tipo de enunciado) |

Tests de consistencia (sin estatus oficial) en
`tests/test_aero_gate2019_utilities.py`.