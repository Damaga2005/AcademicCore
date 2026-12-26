# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan los temas de ``formulas_de_giro_y_equilibrio``. Mismas reglas que ``physics_phrases_topics``."""

from __future__ import annotations

_G = (r"^(?!.*(?:\bluna\b|\bmarte\b|gravedad))", "g", 9.8, "la gravedad en la Tierra")

TURNING: tuple[tuple[str, str, dict], ...] = (
    ("momento_de_una_fuerza", r"(?=.*\b(?:momento|par)\b)(?=.*\bfuerza)(?=.*(?:\beje\b|bisagra|puerta|\btuerca|\bllave\b|\bgiro\b|\bgozne))", {
        "cues": {"F": r"#", "d": r"#", "al": r"#", "b": r"$^", "M": r"(?:momento|par)[^@#]{0,14}#"},
        "asks": {"M": r"\b(?:que|el|cual es el|calcula el) (?:momento|par)(?! (?:de|es) ?\d)", "F": r"que fuerza", "d": r"a que distancia"},
        "given": ((r"^(?!.*(?:°|grados|inclinad|oblicu|paralel))", "al", 90.0, "la fuerza va en perpendicular al brazo"),), "never": r"inercia|angular|cinetic|magnetic|dipol|espira|equilibr|balanc|dos fuerzas|vector|\bi\b.{0,8}\bj\b"}),
    ("balancin", r"balancin|sube y baja|subibaja|palanca", {
        "cues": {"m1": r"^[^@#]*#", "d1": r"^[^@#]*@[^@#]*#", "m2": r"^[^@#]*@[^@#]*@[^@#]*#", "d2": r"^[^@#]*@[^@#]*@[^@#]*@[^@#]*#", "F1": r"^[^@#]*#", "F2": r"^[^@#]*@[^@#]*@[^@#]*#"},
        "asks": {"d2": r"(?:a que distancia|donde|a cuanto|a cuantos metros)", "m2": r"(?:que|cual es la|la) masa|cuanto (?:pesa|debe pesar)", "F2": r"que fuerza"},
        "given": (_G,), "never": r"tres|otros dos|pesa la tabla|tabla (?:de|pesa)|barra (?:de|pesa)|extremo|longitud|largo|potencia y resistencia"}),
    ("energia_de_giro", r"energia (?:cinetica )?de (?:rotacion|giro)|energia (?:cinetica )?rotacional|momento angular de (?:un|una) (?:disco|cilindro|esfera|bola|aro|rueda)|momento de inercia de (?:un|una) (?:disco|cilindro|esfera|bola|aro)|^(?!.*(?:plano|rampa|rueda|suelo|baja|desliz|resbal|m/s|km/h)).*\b(?:disco|cilindro|esfera|bola|aro)\b.*\bgira\b.*energia cinetica", {
        "cues": {"m": r"#", "r": r"radio[^@#]{0,10}#|#[^@#]{0,8}de radio", "w": r"#", "f": r"#", "T": r"#", "I": r"(?:inercia)[^@#]{0,14}#", "k": r"$^", "E": r"$^", "Lz": r"$^"},
        "asks": {"E": r"energia", "I": r"momento de inercia(?! (?:de|es) ?\d)", "Lz": r"momento angular"},
        "given": ((r"\b(?:disco|cilindro)\b(?!.*\b(?:hueco|hueca)\b)", "k", 0.5, "un disco o un cilindro macizo: k = 1/2"), (r"\b(?:esfera|bola)\b(?!.*\b(?:hueca|hueco|cascara)\b)", "k", 0.4, "una esfera maciza: k = 2/5"), (r"\b(?:aro|anillo)\b", "k", 1.0, "un aro: k = 1")),
        "never": r"rueda sin (?:deslizar|resbalar)|baja|rampa|plano|tarda|frena|aceler|extremo|varilla|barra|traslacion|total|diametro"}),
    ("autonomia", r"(?=.*\bbateria\b)(?=.*(?:gasta|consume|consumo))(?=.*(?:cada|por|/) ?@? ?(?:100 )?k(?:m|ilometros))(?=.*(?:autonomia|cuantos kilometros|que distancia|cuanto recorre|hasta donde))", {
        "cues": {"E": r"bateria[^@#]{0,24}#", "Ec": r"(?:gasta|consume|consumo)[^@#]{0,20}#", "dc": r"(?:cada|por|/|en) ?#", "d": r"$^"}, "asks": {"d": r"autonomia|cuantos kilometros|que distancia|cuanto recorre|hasta donde"},
        "given": ((r"(?:cada|por|/) ?k(?:m|ilometro)\b", "dc", 1.0, "un kilómetro"),), "never": r"rendimiento|velocidad|potencia|\bah\b|voltios|%"}),
    ("subir_una_cuesta", r"(?=.*(?:cuesta|pendiente|puerto|rampa))(?=.*(?:\bsub[ei]|asciende|remonta))(?=.*(?:potencia|km/h|m/s))", {
        "cues": {"m": r"#", "p": r"#", "al": r"#", "v": r"#", "P": r"(?:potencia|desarrolla)[^@#]{0,14}#", "F": r"$^", "t": r"$^", "h": r"$^"},
        "asks": {"P": r"(?:que|cuanta|la|cual es la) potencia", "v": r"(?:que|a que|con que) velocidad", "F": r"que fuerza"}, "given": (_G,),
        "never": r"rozamiento|resistencia|aire|aceler|rendimiento|coeficiente|sin motor|parte|lanza|hasta (?:donde|que)|altura|desnivel|energia|trabajo"}),
    ("curva_con_peralte", r"(?=.*peralt)(?=.*\bcurva)", {
        "cues": {"R": r"#", "v": r"#", "al": r"#"}, "asks": {"al": r"(?:que|el|su|cual es el) (?:angulo|peralte|inclinacion)|cuanto (?:hay que|debe) peralt|que inclinacion", "v": r"(?:que|a que|la|con que) velocidad(?! (?:de|es) ?\d)", "R": r"(?:que|el) radio"},
        "given": (_G,), "never": r"(?<!sin )rozamiento(?! (?:despreciable|nulo))|coeficiente|minima|derrap|masa|fuerza|normal"}),
    ("giro_que_se_cierra", r"(?=.*(?:patinador|bailarin|plataforma|taburete|silla giratoria|estrella))(?=.*(?:momento de inercia|inercia))(?=.*(?:gira|giro))", {
        "cues": {"I1": r"(?:pasa |de |inercia )[^@#]{0,24}#(?=[^@#]{0,30}(?:a|hasta|y) @)|^(?!.*(?:pasa|cambia|reduce) de)[^|]*inercia[^@#]{0,14}#", "I2": r"@[^@#]{0,10} (?:a|hasta) #|(?:reduce|baja|pasa)[^@#]{0,14} a #", "w1": r"#", "w2": r"$^", "Lz": r"$^"},
        "asks": {"w2": r"(?:que|con que|a que|cual es la) velocidad", "E2": r"energia[^.|?]{0,24}final"}, "never": r"freno|motor|rozamiento|se sube|cae|disco de|persona de"}),
)

__all__ = ["TURNING"]
