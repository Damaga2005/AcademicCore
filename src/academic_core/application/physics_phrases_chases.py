# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan los temas de ``formulas_de_persecuciones_y_empujes``. Mismas reglas que ``physics_phrases_topics``."""

from __future__ import annotations

_G = (r"^(?!.*(?:\bluna\b|\bmarte\b|gravedad|horizontal))", "g", 9.8, "la gravedad en la Tierra")

CHASES: tuple[tuple[str, str, dict], ...] = (
    ("alcanzar", r"(?=.*\balcanz)(?=.*(?:por delante|de ventaja|delante|detras|separad|a una distancia|le lleva|persigue))", {
        "cues": {"d": r"#[^@#]{0,6}(?:por |mas )?(?:delante|detras|de ventaja|de distancia)|(?:ventaja|separad\w*|distancia|le lleva)[^@#]{0,16}#", "v1": r"^[^@#]*#(?!.*(?:persigue|detras va|por detras))|(?:persigue|policia|perseguidor|detras)[^@#]{0,24}#", "v2": r"(?:otro|delante|que va|huye|ladron|camion)[^@#]{0,24}#"},
        "asks": {"t": r"cuanto (?:tiempo )?(?:tarda|tardara)|cuando|que tiempo", "x1": r"(?:que|a que) distancia|cuanto recorre|donde"},
        "never": r"aceler|fren|reposo|parad|sale(?:n)? a las|horas? (?:despues|mas tarde)|minutos (?:despues|mas tarde)|°|angulo|altura|sentido contrario|hacia el otro"}),
    ("separarse", r"(?=.*(?:se (?:separa|divide|parte|rompe|fragmenta)|explota|estalla))(?=.*(?:dos|2) )?(?=.*(?:se (?:separa|divide|parte|rompe|fragmenta)\w* en (?:dos|2)|en (?:dos|2) (?:partes|trozos|fragmentos|pedazos)))", {
        "cues": {"Mt": r"^[^@#]*#", "m1": r"\bde #(?= y @)|(?:primer[oa]?|uno|una)[^@#]{0,14}de #", "m2": r"\bde @ y (?:de |otr[oa] de )?#|(?:segund[oa]|otr[oa])[^@#]{0,14}de #", "v1": r"(?:primer[oa]?|una?|sale|sigue)[^@#]{0,30}#", "v0": r"(?:iba|viaja|se mueve|va|volaba|velocidad)[^@#]{0,14}#", "v2": r"$^", "dE": r"$^"},
        "asks": {"v2": r"velocidad[^.|?]{0,40}(?:otr[oa]|segund[oa])", "dE": r"energia"}, "given": ((r"^(?!.*(?:\biba\b|viaja|volaba|se mueve|moviendo|\bva a\b))", "v0", 0.0, "antes estaba parado"),),
        "never": r"angulo|°|perpendicular|tres|norte|sur|este\b|oeste|sentido contrario|vertical"}),
    ("cohete", r"(?=.*\bcohete)(?=.*(?:gases|combustible))(?=.*(?:empuje|fuerza|aceleracion))", {
        "cues": {"q": r"#", "vg": r"#", "m": r"(?:cohete|masa)[^@#]{0,24}#", "F": r"$^", "a": r"$^"}, "asks": {"F": r"empuje|que fuerza", "a": r"aceleracion"}, "given": (_G,), "never": r"agota|velocidad final|masa final|tiempo|segundos de|depues|tsiolkov"}),
    ("trabajo_que_cambia_la_velocidad", r"(?=.*(?:pasa|acelera|sube|aumenta|frena|reduce|cambi)\w*[^.]{0,30}@? ?(?:de|desde|a|hasta)\b)(?=.*(?:trabajo|energia[^.|?]{0,20}(?:hace falta|necesit|aporta)))(?=.*(?:km/h|m/s))", {
        "cues": {"m": r"#", "v0": r"(?:de|desde) #(?= (?:a|hasta) @)", "v": r"@ (?:a|hasta) (?:los )?#", "t": r"#"}, "asks": {"W": r"(?:que|cuanto|el) trabajo|energia", "P": r"potencia"}, "told": ("v0", "v"),
        "never": r"rozamiento|coeficiente|pendiente|cuesta|inclinad|altura|carga|campo|muelle|recorre|distancia|\d m\b(?!/)"}),
    ("separarse", r"(?=.*\bsalta\w*\b)(?=.*(?:desde|de) (?:una|la|un|el) (?:barca|bote|barco|vagoneta|balsa|monopatin))", {
        "cues": {"m1": r"(?:hombre|mujer|persona|nin[oa]|chic[oa]|alguien|pescador\w*|nadador\w*)[^@#]{0,14}#", "m2": r"(?:barca|bote|barco|vagoneta|balsa|monopatin)[^@#]{0,20}#", "v1": r"#", "Mt": r"$^", "v2": r"$^", "dE": r"$^", "v0": r"$^"},
        "asks": {"v2": r"velocidad[^.|?]{0,40}(?:barca|bote|barco|vagoneta|balsa|monopatin)|(?:barca|bote|barco|vagoneta|balsa|monopatin)[^.|?]{0,40}velocidad"},
        "given": ((r"", "v0", 0.0, "antes estaba todo parado"),), "never": r"\biba\b|se movia|moviendose|avanza|navega|respecto (?:a|de) (?:la|el)|angulo|°"}),
    ("apoyado", r"(?=.*\bpresion\b)(?=.*(?:persona|mujer|hombre|nin[oa]|cuerpo|caja|bloque|elefante|mesa|coche|libro|pies|suelas?|tacon|pisa))(?=.*\d ?kg\b)", {
        "cues": {"m": r"#", "S": r"#", "P": r"$^", "N": r"$^"}, "asks": {"p": r"(?:que|la|cual es la|cuanta) presion"}, "given": (_G,), "never": r"agua|liquido|profundidad|gas|aire|atmosfer|inclinad|\bdos\b|cuatro|cada (?:pie|rueda|pata)|embolo|empuja|\d ?n\b"}),
    ("apoyado", r"(?=.*(?:sobre|en) (?:una|la|el|un) (?:mesa|suelo|superficie horizontal))(?=.*\bnormal\b)", {
        "cues": {"m": r"#", "P": r"\bpesa #", "S": r"$^"}, "asks": {"N": r"\bnormal\b", "P": r"(?:el|su) peso"}, "given": (_G,), "never": r"inclinad|°|angulo|empuj|tira|estira|ascensor|rozamiento|otro|encima|\d ?n\b"}),
    ("fuerzas_en_angulo_recto", r"(?=.*\bfuerzas\b)(?=.*(?:perpendiculares|en angulo recto|forman(?:do)?(?: un angulo de)? 90))", {
        "cues": {"F1": r"#", "F2": r"@ y (?:de |otra de )?#", "m": r"#", "R": r"$^", "al": r"$^"}, "asks": {"R": r"resultante|fuerza total", "a": r"aceleracion", "al": r"que angulo|direccion"}, "never": r"tres|rozamiento|carga|campo|\bpeso\b|velocidad"}),
    ("arco_y_flecha", r"(?=.*\bflecha)(?=.*(?:arco|arquer|cuerda|tensa))", {
        "cues": {"F": r"#", "x": r"#", "m": r"#", "k": r"#", "E": r"$^", "v": r"$^"}, "asks": {"v": r"(?:que|con que|a que) velocidad", "E": r"energia"}, "never": r"altura|angulo|°|alcance|distancia|rendimiento|blanco|diana"}),
    ("salto_del_hidrogeno", r"(?=.*\bhidrogeno\b)(?=.*(?:nivel|\bn ?= ?\d))(?=.*(?:pasa|salta|cae|transicion|baja|sube))", {
        "cues": {"nb": r"(?:de|desde|del)(?: el)?(?: nivel)? ?(?:n ?= ?)?#", "na": r"(?:al?|hasta)(?: el)?(?: nivel)? ?(?:n ?= ?)?#", "E": r"$^", "lam": r"$^", "f": r"$^"}, "order": ("na", "nb"), "asks": {"lam": r"longitud de onda", "E": r"energia", "f": r"frecuencia"},
        "never": r"\bev\b|\d ?nm\b|ionizar|infinito|muon|helio|energia del nivel|radio"}),
)

__all__ = ["CHASES"]
