# GATE 2025 (EC/AE) — validación oficial con el motor (regla 11)

> **Fuentes primarias oficiales** (IIT Roorkee, organizador GATE 2025): portal
> `https://gate2025.iitr.ac.in/` → `question-papers.html`. Descarga 2026-12-11.
> SHA256 — EC.pdf `FE940ACE98711B8CB21505FA265044B23B382E649F427D2AEA933696A67932EF`,
> EC_Keys.pdf `F6E9DAB5223AC39B40EA829A0B036DAFE4D73D91B2020DE8F617E3104203EF04`,
> AE.pdf `1B7612D39AF768C3D1A950B7E59A80927E7879A80A8EC302CEA28DEBCD4B5533`,
> AE_Keys.pdf `72E49BDB2174D6EEE146821005DC4DAB2F20DFECF6E018A9C6CA86CD9AC734E6`.
> Casos en `tests/test_aero_validacion_oficial_gate2025.py`.

| Caso | Enunciado | Motor | Clave | Ítem (sin cambio de estado) |
|---|---|---|---|---|
| EC Q33 | G (6,3) impresa en el enunciado | dmin = 3 (`minimum_distance_from_generator_matrix`, filas leídas geométricamente del PDF) | NAT: 3 | Familia PH-03b (adicional) |
| AE Q53 | OF = 8000 km a θ=0°, OG = 10000 km a θ=60° | e = 0,6667 (`orbita_desde_dos_radios`, nueva) | NAT: 0,66–0,67 | AS-01 (adicional) |
| AE Q63 | 800 inyectores Ø4 mm, Cd 0,65, ρ 1000, Δp 10 bar, Ve 1500 m/s | F = 438,3 kN (`injector_thrust`, nueva) | NAT: 430–442 kN | Sin ítem propio (propulsión líquida; adicional) |

No incorporado: AE Q32 (etapas idénticas, clave C=20): la entrada del motor
(`identical_stages`) necesita Δv total y coeficiente estructural, ausentes
del enunciado; producir la masa de la segunda etapa exigiría derivar la
fracción de carga en el test (regla 11). Queda documentado, no forzado.

Las evidencias adicionales no tocan el campo `evidence` del inventario
(la puerta exige un único fichero por ítem y estos ítems ya son OFICIAL
con su fichero previo); quedan como regresión ejecutable y trazabilidad aquí.