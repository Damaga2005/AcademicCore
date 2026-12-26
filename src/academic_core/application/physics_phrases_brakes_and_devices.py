# SPDX-License-Identifier: MIT
"""Cómo se pregunta por la fuerza de unos frenos, la lupa, dos condensadores, la prensa con radios, lo que gira y se cierra, y lo que pesa un litro."""

from __future__ import annotations

_EARTH = (r"^(?!.*\b(?:luna|marte|jupiter|venus|saturno|mercurio|otro planeta)\b)", "g", 9.8, "la gravedad en la Tierra")
_ME = ((r"\belectron", "m", 9.1093837015e-31, "la masa del electrón"), (r"\bproton", "m", 1.67262192369e-27, "la masa del protón"), (r"\bneutron", "m", 1.67492749804e-27, "la masa del neutrón"), (r"\b(?:particula )?alfa\b", "m", 6.6446573357e-27, "la masa de una partícula alfa"))
_TIME = r"cuanto (?:tiempo )?(?:se )?(?:tarda|tardara|dura|necesita|le cuesta)|que tiempo|cuanto tiempo|(?:calcul|hall|determin)\w* (?:el|que) tiempo|\bel tiempo (?:que|de|en|empleado|total)"

_MIXED = r"mixto|en serie.*en paralelo|en paralelo.*en serie|\btres\b|cuatro|cinco|iguales|cada uno de|resistencia|desconect|dielectrico|otro condensador"
_CELL = r"(?:que|la|cual es la) (?:tension|voltaje|diferencia de potencial)"
_BIG = r"microscopio|telescopio|ocular|objetivo|donde|a que distancia"
_LIQUIDS = ((r"\bagua\b(?! de mar| salada)", "rho", 1000.0, "la densidad del agua"), (r"\bmercurio\b", "rho", 13595.0, "la densidad del mercurio (13 595 kg/m³)"), (r"agua (?:de mar|salada)", "rho", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)"))

BRAKES_AND_DEVICES: tuple[tuple[str, str, dict], ...] = (
    ("atravesar_y_frenar", r"(?=.*\bmasa|.*\d ?(?:kg|g|t|toneladas)\b)(?=.*(?:\bfren|se (?:para|detiene)|deten(?:erse|er)|par(?:arse|a en)))(?=.*(?:\bfuerza|energia (?:pierde|se pierde|cinetica pierde|disip|absorb)))(?=.*\d ?(?:km|m)\b(?!/)|.*\d ?s\b|.*energia)", {
        "cues": {"m": r"#", "v0": r"(?:\bva|circula|viaja|marcha|se mueve|iba|corre|\bde|desde|velocidad de|(?<!@ )\ba) (?:a |una velocidad de |los )?#", "v": r"@ (?:a|hasta) (?:los )?#", "d": r"#", "t": r"#", "a": r"$^", "W": r"$^", "F": r"$^"},
        "asks": {"F": r"fuerza", "W": r"energia", "a": r"aceleracion|deceleracion", "t": _TIME}, "given": ((r"^(?!.*\bde \d+(?:,\d+)? ?(?:km/h|m/s)? (?:a|hasta) \d).*(?:se (?:para|detiene)|deten(?:erse|er)|par(?:arse|a en|arlo)|hasta parar|para par)", "v", 0.0, "acaba parado"),),
        "never": r"coeficiente|rozamiento|pendiente|inclinad|cuesta|°|carga|campo|vertical|cae|paracaid|reaccion|proton|electron|muelle|atraviesa|bala|tabla|pared|disco|volante|rueda|gira"}),
    ("lupa", r"\blupa\b(?=.*(?:\ba \d|\d ?[cm]?m de la lupa|distancia (?:de|a) (?:la lupa )?(?:de )?\d))", {
        "cues": {"f": r"(?:focal|foco)[^@#]{0,14}#|#[^@#]{0,8}(?:de )?(?:distancia )?focal", "x": r"\ba #|#[^@#]{0,6}de (?:la|una) lupa|distancia[^@#]{0,16}#", "P": r"#", "pp": r"punto proximo[^@#]{0,14}#", "A": r"$^", "M": r"$^"}, "asks": {"A": r"aument|cuantas veces"}, "never": _BIG + "|objeto"}),
    ("lupa", r"\blupa\b(?!.*(?:\ba \d|\d ?[cm]?m de la lupa))", {
        "cues": {"f": r"(?:focal|foco)[^@#]{0,14}#|#[^@#]{0,8}(?:de )?(?:distancia )?focal", "x": r"\ba #|#[^@#]{0,6}de (?:la|una) lupa|distancia[^@#]{0,16}#", "P": r"#", "pp": r"punto proximo[^@#]{0,14}#", "A": r"$^", "M": r"$^"}, "asks": {"M": r"aument|cuantas veces", "P": r"(?:que|la) potencia|cuantas dioptrias"}, "given": ((r"^(?!.*punto proximo)", "pp", 0.25, "el ojo enfoca hasta 25 cm"),), "never": _BIG}),
    ("energia_de_giro", r"(?=.*\bgira)(?=.*(?:inercia[^@#]{0,14}\d|\d ?kg ?·? ?m²))(?=.*energia)", {
        "cues": {"I": r"#", "w": r"#", "m": r"$^", "r": r"$^", "f": r"#", "T": r"$^", "k": r"$^", "E": r"$^", "Lz": r"$^"}, "asks": {"E": r"energia", "Lz": r"momento angular"}, "never": r"baja|reduce|cierra|encoge|fren|motor|par de|traslacion|rueda sin"}),
    *((f"dos_condensadores_{join}", rf"(?=.*(?:en|asociados en) {join})(?=.*condensadores)", {
        "cues": {"C1": r"^[^@#]*#", "C2": r"@[^@#]{0,8} y (?:de |otro de )?#", "V": r"#", "Q": r"$^", "U": r"$^", "C": r"$^"},
        "asks": {"C": r"(?:capacidad|equivalente|total)(?! .{0,8}\d)", "U": r"energia", "Q": r"(?:que|la) carga(?! (?:de |del )?(?:cada|primer|segund))"} | ({"V1": _CELL + r"[^.|?]{0,20}primer"} if join == "serie" else {"Q1": r"carga[^.|?]{0,20}primer"}),
        "never": _MIXED}) for join in ("serie", "paralelo")),
    ("prensa_y_peso", r"(?=.*(?:\bkg\b|kilos|tonelada|que masa))(?=.*(?:radio|diametro))(?=.*(?:(?:prensa|gato|elevador|ascensor|elevadora) hidraulic|embolos?))", {
        "cues": {"R1": r"radios?[^@#]{0,20}#|#[^@#]{0,3} y (?:de )?@[^@#]{0,8}de radio", "R2": r"radios?[^@#]{0,20}@[^@#]{0,20}#|@[^@#]{0,3} y (?:de )?#[^@#]{0,8}de radio", "D1": r"diametros?[^@#]{0,20}#|#[^@#]{0,3} y (?:de )?@[^@#]{0,8}de diametro", "D2": r"diametros?[^@#]{0,20}@[^@#]{0,20}#|@[^@#]{0,3} y (?:de )?#[^@#]{0,8}de diametro", "m": r"#", "F1": r"(?:aplica|ejerce|empuja)[^@#]{0,40}#", "F2": r"$^", "S1": r"$^", "S2": r"$^"},
        "asks": {"F1": r"que fuerza|la fuerza|con que fuerza", "m": r"que masa|cuantos kilos"}, "given": (_EARTH,), "never": r"\bgas\b|superficie de|seccion de"}),
    ("giro_que_se_cierra", r"(?=.*(?:patinador|bailarin|plataforma|taburete|silla giratoria|estrella))(?=.*inercia[^@#]{0,40}\d)(?=.*(?:cierra|cerrar|encoge|recoge|junta|pega los|baja|reduce))", {
        "cues": {"I1": r"^[^¿?]*?inercia[^@#]{0,14}#(?=.*@)", "I2": r"(?:baja|reduce|disminuye|pasa)[^@#]{0,20}\ba #", "w1": r"#", "w2": r"$^", "Lz": r"$^"}, "asks": {"w2": r"(?:que|con que|a que|cual es la) velocidad"}, "never": r"freno|motor|rozamiento|se sube|cae|disco de|persona de"}),
    ("broglie", r"longitud de onda (?:tiene|lleva|corresponde a) (?:un|una|el|la) (?:electron|proton|neutron|pelota|particula|bala)", {"cues": {}, "asks": {"lam": r"longitud de onda"}, "given": _ME, "never": r"diferencia de potencial|acelerad|foton|\bev\b"}),
    ("presion_liquido", r"(?=.*\bcolumna de (?:agua|mercurio))(?=.*\bpresion)", {"cues": {"h": r"#", "rho": r"#", "p": r"$^"}, "asks": {"p": r"presion"}, "given": (*_LIQUIDS, (r"", "g", 9.8, "la gravedad en la Tierra")), "never": r"radio|diametro|seccion|tubo en u|manometro"}),
    ("masa_energia", r"(?=.*(?:desaparec|se (?:pierde|aniquila)))(?=.*\bmasa\b)(?=.*energia)", {"cues": {}, "asks": {"E": r"energia"}, "never": r"velocidad|nucleon|calor|positron|hielo|vapor|choque|choca"}),
    ("caida", r"(?=.*(?:caer|cae)\b)(?=.*desde #|.*desde \d)", {
        "cues": {"h": r"desde (?:una altura de |los |unos )?#", "g": r"\bg ?= ?#", "t": r"$^", "v": r"$^"}, "asks": {"t": r"cuanto (?:tiempo )?tarda", "v": r"(?:con que|a que|que) velocidad"},
        "given": ((r"", "v0", 0.0, "se deja caer"), _EARTH), "never": r"se oye|oimos|pendulo|\blanza|rebot|\bplano\b|resorte|muelle|polea|proyectil|satelite|barra|varilla|paracaid|rozamiento|resistencia del aire|avion|velocidad inicial|horizontal|rio|agua"}),
)

__all__ = ["BRAKES_AND_DEVICES"]
