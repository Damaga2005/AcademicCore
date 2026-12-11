# GATE 2022 (EC/AE) — validación oficial con el motor (regla 11)

> **Fuentes primarias oficiales**: archivo en el portal GATE 2026 de IIT
> Guwahati (`gate2026.iitg.ac.in/doc/download/2022/` y
> `.../Answer_keys2022/`), descargadas el 2026-12-11. SHA256 — EC2022.pdf
> `890D52A60173AEE6A8A5E01FC057CCF53BC1969E47324A25B219825DEE2B709D`,
> EC2022_Keys.pdf `C06771669161B1268352C9D1F8B5B17CDC36445FDC6DD2ADF8B027B97DA53B96`,
> AE2022.pdf `44C54C53EB5C5630842E3266F7B1E50BDDAD8405DEAB0B971C7E9CBF9314EA42`.
> Caso en `tests/test_aero_validacion_oficial_gate2022.py`.

| Caso | Enunciado | Motor | Clave oficial | Ítem |
|---|---|---|---|---|
| EC Q62 | BSC (7,4) Hamming, decodificación por distancia mínima, ε = 0,1 | P(correcta) = 0,8503 (`block_decoder_success_probability`, nueva) | NAT: 0,84–0,86 | PH-03b (adicional) |

No incorporados, con motivo: EC Q29 (entropía, MSQ conceptual), EC Q61
(argmax de capacidad BSC sobre α: exigiría optimizar en el test), EC Q63
(error de símbolo ML entre densidades laplacianas: sin detector ML de ese
canal y extracción de densidades dudosa), AE Q46 (MSQ de fórmula r(θ),
sin entrada desde (h, e)), AE Q60 (inversa desde deformaciones con E en la
figura no extraído y sin entrada inversa en el motor).