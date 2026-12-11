# GATE 2021 (EC/AE) — validación oficial con el motor (regla 11)

> **Fuentes primarias oficiales**: archivo en el portal GATE 2026 de IIT
> Guwahati (`gate2026.iitg.ac.in/doc/download/2021/` y
> `.../Answer_keys2021/`), descargadas el 2026-12-11 (papers escaneados;
> lectura por OCR con RapidOCR — los números de estos cuatro enunciados
> salieron limpios y se cruzaron con las claves):
- `2021_ec_2021.pdf` SHA256 `CAB9167225D3C92C96E7397BCE53F3EBDC0F39A64C9740996A166E9913FF415C` (9146552 bytes)
- `Answer_keys2021_ec_2021.pdf` SHA256 `E3EFDFBE87B7492A3BA5325FC4E615879BA8107057BE935BFFDF0C98F2BB8FE3` (613496 bytes)
- `2021_ae_2021.pdf` SHA256 `63795093E0A95435E6CCF0C0DFA5E876DD3E5DA7C89D620397CBEC9947FA8638` (8851176 bytes)
- `Answer_keys2021_ae_2021.pdf` SHA256 `63ADDC6FF46670471757435D90C1BFF401BE4DD6DA1E1DA6C9B467AA6F0C035A` (606166 bytes)
> Casos en `tests/test_aero_validacion_oficial_gate2021.py`.

| Caso | Enunciado | Motor | Clave oficial | Ítem |
|---|---|---|---|---|
| EC Q55 | Directriz 6 dB, 16 kW totales, 8 km | E_pk = 0,2444 V/m (`electric_field_amplitude_from_directive_gain`, nueva) | NAT: 0,224–0,264 (lectura OCR de la clave escaneada; la amplitud pico √2·E_rms cae dentro y la eficaz 0,173 no) | Sin ítem propio (adicional) |
| AE Q8 | 25 MN, 150 s, Isp 2980 N·s/kg | Propelente = 1,258×10⁶ kg (`propellant_mass_burned`, nueva) | C: 1,26×10⁶ kg | AM-13 (adicional) |
| AE Q25 | Circular a 250 km (μ = 398600,4, R = 6378,14 km) | v = 7,7548 km/s (`orbita_circular`) | NAT: 7,75–7,77 km/s | AM-02 (adicional) |
| AE Q44 | pc 14 MPa, T 2100 K, γ 1,32, At 0,1 m², M 22, pe 0,1 MPa | Isp = 218,03 s (`tobera_garganta` con masa molar) | NAT: 216–220 s | AM-12 (adicional) |

Transcripción: enunciados y claves leídos por OCR de los PDF escaneados
oficiales; los cuatro rangos/valores se cruzaron con el cálculo del motor
antes de incorporarlos (un error de dígito OCR haría saltar el rango).
Sin cambios de inventario (evidencia de fichero único por ítem).
