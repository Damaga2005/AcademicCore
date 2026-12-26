# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan los temas de ``formulas_de_energia``: máquinas térmicas, bombas, pendientes, muelles que lanzan, péndulos y gases que se expanden.

Mismas reglas que ``physics_phrases_topics``: «#» es la cantidad que se está colocando y «@» cualquier otra.
"""

from __future__ import annotations

_G = (r"^(?!.*(?:\bluna\b|\bmarte\b|gravedad))", "g", 9.8, "la gravedad en la Tierra")
_SMOOTH = r"sin rozamiento|sin friccion|liso|lisa|despreci\w+ (?:el )?rozamiento|rozamiento despreciable"

ENERGY: tuple[tuple[str, str, dict], ...] = (
    ("maquina_termica", r"(?=.*(?:maquina|motor|ciclo|central))(?=.*(?:absorbe|toma|recibe|extrae))(?=.*(?:cede|expulsa|desprende|entrega al foco|foco frio))|(?=.*(?:maquina|motor|ciclo) termic)(?=.*rendimiento)(?=.*(?:absorb|calor))|(?=.*\bde calor\b.{0,20}(?:maquina|motor))(?=.*\bde trabajo)", {
        "cues": {"Qc": r"(?:absorbe|absorber|toma|recibe|extrae)[^@#]{0,40}#|(?:da|aporta|suministra) # (?:de calor )?a (?:una maquina|un motor)|#[^@#]{0,8}(?:del foco caliente|de calor del foco caliente)", "Qf": r"(?:cede|expulsa|desprende|entrega)[^@#]{0,40}#|#[^@#]{0,14}(?:al foco frio|al ambiente)", "W": r"trabajo[^@#]{0,20}#|#[^@#]{0,8}de trabajo", "eta": r"rendimiento[^@#]{0,20}#", "Tc": r"(?:foco caliente|caliente|caldera)[^@#]{0,24}#|entre[^@#]{0,20}#(?= y @)", "Tf": r"(?:foco frio|\bfrio)[^@#]{0,24}#|entre[^@#]{0,20}@ y #", "em": r"$^"},
        "asks": {"em": r"rendimiento maximo|rendimiento (?:de|del ciclo de) carnot", "eta": r"(?:que|el|su|cual es (?:el|su)) rendimiento(?! (?:maximo|es de|del? \d|de carnot))", "W": r"(?:que|cuanto|el) trabajo", "Qf": r"(?:calor|energia)[^.|?]{0,24}(?:cede|expulsa|desprende)|cuanto calor cede", "Qc": r"(?:calor|energia)[^.|?]{0,24}(?:absorbe|toma|necesita)"},
        "never": r"frigorific|nevera|bomba de calor|aire acondicionado|eficiencia|potencia|\bpor (?:segundo|minuto|hora)|kw\b|ciclos por"}),
    ("bomba_de_agua", r"(?=.*(?:bomba|bombe\w+|motor))(?=.*\bagua\b)(?=.*(?:altura|sub|elev|pozo|profund))(?=.*(?:potencia|energia|trabajo|cuanto tarda|cuantos litros))", {
        "cues": {"Vol": r"#", "t": r"#", "q": r"#", "h": r"(?:altura|hasta|elev\w+|sub\w+|profund\w+)[^@#]{0,20}#|#[^@#]{0,8}de (?:altura|profundidad|alto)", "eta": r"rendimiento[^@#]{0,14}#", "Pc": r"(?:consume|consumida|bomba de|motor de)[^@#]{0,10}#", "P": r"potencia[^@#]{0,20}#", "m": r"#", "W": r"$^"},
        "asks": {"Vol": r"cuantos litros|que volumen|cuanta agua", "Pc": r"potencia[^.|?]{0,30}consum", "P": r"(?:que|la|cual es (?:la|su)) potencia(?![^.|?]{0,30}consum)", "W": r"(?:que|el|cuanto) trabajo|(?:que|la|cuanta) energia", "t": r"cuanto (?:tiempo )?tarda"},
        "given": ((r"\bagua\b(?! (?:de mar|salada))", "rho", 1000.0, "la densidad del agua"), (r"(?:por|cada|un) minuto", "t", 60.0, "un minuto"), (r"(?:por|cada|un) segundo", "t", 1.0, "un segundo"), (r"(?:por|cada|una|en 1) hora", "t", 3600.0, "una hora"), _G), "never": r"bomba de calor|presion|diametro|tuberia|calent|velocidad"}),
    ("frigorifico", r"frigorific|nevera|refrigerador|congelador|bomba de calor|aire acondicionado", {
        "cues": {"Qf": r"(?:absorbe|extrae|saca|quita|toma|retira)[^@#]{0,40}#|#[^@#]{0,24}(?:del interior|del foco frio|de dentro)", "W": r"trabajo[^@#]{0,20}#|(?:gasta|consume)[^@#]{0,20}#", "Qc": r"(?:cede|expulsa|echa|entrega|aporta|da)[^@#]{0,40}#", "ef": r"^(?!.*bomba de calor).*(?:eficiencia|cop)[^@#]{0,14}#", "ec": r"bomba de calor.*(?:eficiencia|cop)[^@#]{0,14}#|(?:eficiencia|cop)[^@#]{0,14}#.*bomba de calor"},
        "asks": {"ec": r"bomba de calor.*(?:eficiencia|\bcop\b)", "ef": r"^(?!.*bomba de calor).*(?:eficiencia|\bcop\b)", "Qc": r"(?:calor|energia)[^.|?]{0,30}(?:cede|expulsa|echa|entrega|aporta|exterior|cocina|habitacion)", "Qf": r"(?:calor|energia)[^.|?]{0,24}(?:absorbe|extrae|saca|quita|toma)", "W": r"trabajo"},
        "never": r"temperatura|°|\d k\b|carnot|potencia|kw|\bw\b"}),
    ("enfriar_y_congelar", r"(?=.*\bagua\b)(?=.*(?:congel|(?:en|hacer) hielo|cubitos))(?=.*(?:calor|energia))", {
        "cues": {"m": r"#", "V": r"#", "T1": r"(?:agua|litros?|esta|desde|\ba)[^@#]{0,14}#", "Lf": r"(?:fusion|solidificacion|latente)[^@#]{0,40}#", "ca": r"calor especifico[^@#]{0,30}#", "Q": r"$^", "Q1": r"$^", "Q2": r"$^"}, "asks": {"Q": r"calor|energia"},
        "given": ((r"\d (?:litros?|l|ml|cl)\b", "rho", 1000.0, "la densidad del agua"), (r"^(?!.*(?:fusion|solidificacion|latente))", "Lf", 334000.0, "el calor latente de fusión del hielo (334 kJ/kg)"), (r"^(?!.*calor especifico)", "ca", 4180.0, "el calor específico del agua (4180 J/(kg·K))")), "never": r"[-−]\s?\d+(?:[.,]\d+)? ?°|bajo cero|vapor|derret|fund[ei]|tarda|potencia|frigorific|entropia"}),
    ("bajar_sin_rozamiento", rf"(?=.*(?:pendiente|tobogan|rampa|plano inclinado|ladera|cuesta|montana rusa))(?=.*(?:baj|desliz|desciend|desde))(?=.*(?:{_SMOOTH}))(?=.*velocidad)", {
        "cues": {"h": r"(?:altura|desde)[^@#]{0,14}#|#[^@#]{0,8}de (?:altura|alto)", "al": r"#", "l": r"(?:recorre|longitud)[^@#]{0,14}#|(?:pendiente|tobogan|rampa|ladera|cuesta|plano inclinado) (?:liso |lisa )?de #|#[^@#]{0,8}de (?:largo|longitud)", "m": r"#", "v0": r"(?:velocidad inicial|parte con|empieza)[^@#]{0,14}#", "v": r"$^", "Ec": r"$^", "Ep": r"$^"},
        "asks": {"v": r"(?:que|la) velocidad(?! inicial)", "Ec": r"energia cinetica"}, "given": ((r"^(?!.*(?:velocidad inicial|parte con|empuj|lanz))", "v0", 0.0, "arriba está parado"), _G),
        "never": r"coeficiente|muelle|resorte|sub[ei]|hacia arriba|bucle|rizo|aceleracion|tarda|rueda|cilindro|esfera|loop|luego|despues"}),
    ("muelle_que_lanza", r"(?=.*(?:muelle|resorte))(?=.*(?:lanz|dispar|sale|impuls|empuj|soltar|suelta))(?=.*comprim)", {
        "cues": {"k": r"#", "x": r"comprim\w+[^@#]{0,14}#", "m": r"#", "v": r"#", "h": r"altura[^@#]{0,14}#", "E": r"$^"},
        "asks": {"v": r"velocidad", "h": r"(?:que|la) altura", "E": r"energia", "x": r"cuanto (?:hay que |se )(?:ha )?comprim", "k": r"constante (?:del|elastica)"}, "given": (_G,), "never": r"coeficiente|(?<!sin )rozamiento|plano|rampa|inclinad|periodo|oscila|choca|°"}),
    ("pendulo_que_se_suelta", r"pendulo|(?:bola|cuerpo|masa|columpio)[^.]{0,60}(?:hilo|cuerda|cadena)[^.]{0,80}(?:suelt|solt)", {
        "cues": {"L": r"#", "al": r"#", "m": r"#", "h": r"$^", "v": r"$^", "F": r"$^", "Ec": r"$^"},
        "asks": {"v": r"velocidad", "F": r"\btension", "h": r"(?:que|la) altura", "Ec": r"energia cinetica"}, "given": (_G,), "never": r"periodo|bala|choca|impact|velocidad angular|conico|gira|circular|fisico|varilla|barra|a \d+ ?° de la vertical y"}),
    ("gas_que_se_expande", r"(?=.*(?:isoterm|temperatura constante|misma temperatura))(?=.*(?:expan|comprim|compresion))(?=.*(?:trabajo|calor))", {
        "cues": {"n": r"#", "Te": r"#", "V1": r"(?:de|desde|ocupa)[^@#]{0,10}#(?= (?:y (?:pasa|llega) )?(?:a|hasta) )", "V2": r"@ (?:y (?:pasa|llega) )?(?:a|hasta) (?:los )?#", "p1": r"(?:de|desde)[^@#]{0,14}#(?= (?:a|hasta) )", "p2": r"@ (?:a|hasta) (?:las )?#", "W": r"$^", "Q": r"$^"},
        "asks": {"W": r"trabajo", "Q": r"(?:que|cuanto|el) calor"}, "never": r"adiabat|irreversible|presion constante|van der waals|real"}),
)

__all__ = ["ENERGY"]
