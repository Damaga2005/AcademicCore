# GATE 2023 (AE/EC) — validación oficial con el motor (regla 11)

> **Fuentes primarias oficiales** (IIT Kanpur, organizador GATE 2023):
> papers y claves alojados en el portal GATE 2026 de IIT Guwahati
> (`gate2026.iitg.ac.in/doc/download/2023/` y `.../Answer_keys2023/`).
> Descarga 2026-12-11. SHA256 — AE2023.pdf
> `57F8EE7ECEB147195F67C780E3B1E0B30E07CF7A081E4133AFB1536866F1C6FE`,
> AE2023_Keys.pdf `D747834D269ECE433EB63F494C3FAEF1DA933585DA9AEB9CC79BD554C3AB94EF`,
> EC2023.pdf `38BF51BCD3AB44DDC8FEBCC39EBC5F09641CF28A045A33492DA17FBB52E8D970`,
> EC2023_Keys.pdf `6925765C563B40105E153A95ED652C7C4D7D95056D9B6197D629372CB3784513`.
> Caso en `tests/test_aero_validacion_oficial_gate2023.py`.

| Caso | Enunciado | Motor | Clave oficial | Ítem |
|---|---|---|---|---|
| AE Q63 | Periodo circular 90 min; RT = 6370 km, MT = 5,98×10²⁴ kg, G = 6,67×10⁻¹¹ | Altitud = 283 km (`altitud_orbita_circular_desde_periodo`, nueva; μ = G·M dentro del motor) | NAT: 260–300 km | AM-02 (adicional) |

No incorporados, con motivo: AE Q35 (Isp de ramjet desde eficiencia: sin
ítem de inventario ni entrada de motor de ramjet; no se crea una fórmula
ad-hoc para un solo NAT), AE Q38 (comparación de velocidades finales con
masa final derivada de gasto×tiempo en el caller) y AE Q65 (estequiometría
H2/O2: sin familia de motor ni ítem). EC 2023: barrido sin aciertos de
enlace/BER/Shannon. Sin cambios de inventario (evidencia de fichero único).

> **Actualización (capa 26):** AE Q35 queda incorporado vía
> `ramjet_specific_impulse_from_efficiency` (Isp = 4800 s, clave 4800–4900);
> el caso se corre en `tests/test_aero_layer26.py`. Sigue sin ítem de
> inventario propio (evidencia adicional documentada).