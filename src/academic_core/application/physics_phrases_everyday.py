# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan las situaciones corrientes: aparatos que gastan, trenes y túneles, botes, rampas, ríos, piezas iguales.

Mismas reglas que ``physics_phrases_topics``: «#» es la cantidad que se está colocando y «@» cualquier otra. Los temas están en
``formulas_de_situaciones_corrientes``.
"""

from __future__ import annotations

_EARTH = (r"^(?!.*\b(?:luna|marte|jupiter|venus|saturno|mercurio|otro planeta)\b)", "g", 9.8, "la gravedad en la Tierra")
_SMOOTH = (r"sin (?:rozamiento|friccion)|\blis[oa]\b|despreci\w* (?:el|la) (?:rozamiento|friccion)|rozamiento despreciable", "mu", 0.0, "sin rozamiento")
_V = r"(?:que|con que|a que|la|su) (?:velocidad|rapidez)"
_TIME = r"cuanto (?:tiempo )?(?:se )?(?:tarda|tardara|dura|necesita)|que tiempo|cuanto tiempo|(?:el|su) tiempo (?:que|de|en|total|hasta|para)"
_FAR = r"que (?:distancia|espacio|longitud)|cuanto (?:espacio |trecho )?(?:recorre|avanza|sube|se desliza)|cuantos metros|(?:la distancia|el espacio)|distancia (?:de frenado|que recorre)|hasta donde"
_HIGH = r"(?:que|a que|hasta que|la) altura|cuanto sube"
_SLOPE = r"(?:plano|rampa|pendiente|cuesta|ladera)"
_NUMBERS = (("dos", 2), ("tres", 3), ("cuatro", 4), ("cinco", 5), ("seis", 6), ("siete", 7), ("ocho", 8), ("nueve", 9), ("diez", 10))
_PRICE = r"(?:kwh|kilovatio[- ]?hora)[^@#]{0,40}#|(?:precio|a|cuesta|vale)[^@#]{0,20}#[^@#]{0,12}(?:€|euros?)?[^@#]{0,12}(?:/ ?|por |el |cada )(?:kwh|kilovatio)"


def _how_many(thing: str) -> tuple:
    return tuple((rf"\b{w}\b (?:\w+ )?{thing}|{thing} (?:\w+ )?\b{w}\b", "n", float(n), f"son {w}") for w, n in _NUMBERS)


def _equal(thing: str, join: str) -> str:
    return rf"(?=.*{join})(?=.*{thing})(?=.*(?:iguales|identic|cada un[oa]|(?:{thing}) de # ?(?:cada|en)|\b(?:tres|cuatro|cinco|seis|siete|ocho|nueve|diez|\d+) {thing} de (?:\d+(?:[.,]\d+)?) ?\S+ (?:en |conect|asoci|cada)))"


_R, _C = r"(?:resistencias|resistores|bombillas)", r"condensadores"
_CELL = r"(?:que|la|cual es la) (?:tension|voltaje|diferencia de potencial)"
_ALL = r"(?:total|equivalente)"
_R_ASKS = {"R": rf"(?:que|la|su|cual es la) resistencia (?:\w+ )?{_ALL}|{_ALL}", "I": r"(?:que|la|cual es la) (?:corriente|intensidad)(?![^.|?]{0,24} cada)", "V": _CELL + r"(?! (?:en|de) cada)"}
_C_ASKS = {"C": rf"(?:que|la|su|cual es la) capacidad (?:\w+ )?{_ALL}|{_ALL}", "U": r"energia", "V": _CELL + r"(?! (?:en|de) cada)"}
_MIXED = r"mixto|en serie.*en paralelo|en paralelo.*en serie|interna|distint|otra|otro|desconect|se quita|funde"

EVERYDAY: tuple[tuple[str, str, dict], ...] = (
    ("consumo", r"kwh|kilovatio|€|euros?\b", {
        "cues": {"P": r"#", "td": r"# (?:al|cada|por|diari\w+)(?: dia)?", "D": r"(?:al|cada|por) dia[^#]*#|diari\w+[^#]*#|durante #[^#]*(?:(?:al|cada|por) dia|diari)", "t": r"#", "E": r"$^", "K": r"#", "p": _PRICE, "C": r"(?:factura|se paga|pagamos|cuesta en total|gasto) [^@#]{0,20}#"},
        "asks": {"C": r"cuanto (?:cuesta|costara|se paga|pagamos|vale|dinero|gasta en dinero)|que (?:coste|importe)|(?:el|su) (?:coste|importe|precio)(?! (?:del?|por) (?:kwh|kilovatio))|cuantos euros", "K": r"cuant[oa]s (?:kwh|kilovatios)|(?:energia|consum\w*|gasta)[^.|?]{0,30}(?:en )?kwh|cuanta energia", "t": _TIME + r"|cuantas horas", "P": r"que potencia"},
        "given": ((r"(?:(?:al|cada|por) dia|diari).*\b(?:un|al|cada) mes\b(?! de)|\b(?:un|al|cada) mes\b(?! de).*(?:(?:al|cada|por) dia|diari)", "D", 2592000.0, "un mes de 30 días"),), "never": r"litros|calient|rendimiento|voltios|resistencia de|semana|al ano"}),
    ("pasar_por_un_tunel", r"tren.{0,120}(?:tunel|puente)|(?:tunel|puente).{0,120}tren", {
        "cues": {"l": r"tren[^@#]{0,40} (?:de|mide) #|tren[^@#]{0,40}(?:longitud|largo)[^@#]{0,10}#", "L": r"(?:tunel|puente)[^@#]{0,40}#", "v": r"#", "t": r"#", "d": r"$^"},
        "asks": {"t": _TIME, "v": _V, "L": r"longitud del? (?:tunel|puente)|cuanto mide el (?:tunel|puente)", "l": r"longitud del tren|cuanto mide el tren"}, "never": r"aceler|frena|dentro del tunel|completamente dentro|otro tren|dos trenes"}),
    ("rebote", r"rebot|\bbot[ae]\b", {
        "cues": {"h1": r"(?:cae|caer|suelta|desde|altura de)[^@#]{0,40}#", "h2": r"(?:rebot|bot[ae]\b|sube|asciende|alcanza)[^@#]{0,40}#", "m": r"#", "x": r"(?:conserva|mantiene)[^@#]{0,30}#", "y": r"(?:pierde)[^@#]{0,30}#"},
        "asks": {"v2": _V + r"[^.|?]{0,30}(?:sale|rebota|despues|tras|abandona)", "v1": _V + r"[^.|?]{0,30}(?:llega|choca|antes|impacta|golpea)", "h2": _HIGH, "y": r"(?:que|la) (?:fraccion|parte|porcentaje|proporcion|tanto por ciento)[^.|?]{0,40}(?:pierde|perdid|disipa)", "x": r"(?:que|la) (?:fraccion|parte|porcentaje|proporcion)[^.|?]{0,40}conserva", "Q": r"(?:que|cuanta|la) energia[^.|?]{0,30}(?:pierde|perdid|disipa)"},
        "given": (_EARTH,), "never": r"pared|raqueta|lanza|fuerza|impulso|tiempo de contacto|segundo bote|cuantos botes|coeficiente de restitucion"}),
    ("lanzado_plano_arriba", rf"(?=.*{_SLOPE})(?=.*(?:lanza|velocidad inicial|se le da una velocidad|con una velocidad|a # ?.*(?:motor apagado|punto muerto)|sube[^.]{{0,40}} (?:a|con) \d))(?=.*(?:sub|arriba|ascend))", {
        "cues": {"v0": r"#", "al": r"#", "mu": r"#", "L": r"(?:recorre|sube|avanza)[^@#]{0,10}#", "h": r"altura[^@#]{0,10}#", "a": r"$^", "t": r"#", "m": r"#", "W": r"$^"},
        "asks": {"W": r"energia[^.|?]{0,30}(?:pierde|disipa|perdid|rozamiento)", "L": _FAR, "h": _HIGH, "t": _TIME, "a": r"(?:que|la|con que) (?:aceleracion|deceleracion)", "v0": r"velocidad inicial(?! (?:de|es) ?\d)"},
        "given": (_EARTH, _SMOOTH), "never": r"\bvuel|baj|desciend|regres|motor(?! apagado)|empuj|fuerza|tira|horizontal.{0,40}(?:despues|luego)|trabajo|energia (?:cinetica|potencial|mecanica)|muelle|cuerda|polea"}),
    ("subir_por_un_plano", rf"(?=.*{_SLOPE})(?=.*(?:sub|arriba|ascend|arrastr|empuj|tira))(?=.*(?:fuerza|trabajo))", {
        "cues": {"F": r"fuerza[^@#]{0,30}#", "m": r"#", "al": r"#", "mu": r"#", "a": r"#", "L": r"#", "h": r"altura[^@#]{0,20}#|#[^@#]{0,8}de altura", "N": r"$^", "Fr": r"$^", "W": r"$^"},
        "asks": {"F": r"(?:que|la|con que) fuerza(?! (?:normal|de rozamiento))", "a": r"(?:que|la|con que|su) aceleracion", "W": r"(?:que|el) trabajo", "N": r"(?:que|la) (?:fuerza )?normal", "Fr": r"(?:que|la) fuerza de rozamiento"},
        "given": (_EARTH, _SMOOTH, (r"velocidad constante|sin aceler", "a", 0.0, "a velocidad constante no hay aceleración")),
        "never": r"\bbaj|desliz|desciend|fuerza (?:horizontal|maxima|minima)|cuerda|polea|cable|muelle|velocidad (?:inicial|final)|potencia|rueda|esfera|cilindro|reposo|equilibrio|sujet|manten"}),
    ("parar_por_rozamiento", r"(?=.*(?:rozamiento|friccion))(?=.*(?:par(?:a|arse|e|ar)\b|detien|deten|fren))", {
        "cues": {"v0": r"#", "mu": r"#", "d": r"(?:recorre|tras|despues de)[^@#]{0,10}#|# (?:hasta|antes de) ", "t": r"#", "m": r"#"},
        "asks": {"d": _FAR, "t": _TIME, "mu": r"coeficiente de (?:rozamiento|friccion)", "v0": r"velocidad inicial(?! (?:de|es) ?\d)", "W": r"energia[^.|?]{0,30}(?:pierde|disipa|perdid|rozamiento)", "Fr": r"fuerza de rozamiento", "a": r"(?:que|la|su) (?:aceleracion|deceleracion)"},
        "given": (_EARTH,), "never": rf"{_SLOPE}|curva|empuj|muelle|cuerda|polea|reaccion|disco|rueda|volante|choc|\bcae\b|baja"}),
    ("motor_que_sube", r"rendimiento.{0,200}(?:sub|elev|levant)|(?:sub|elev|levant).{0,200}rendimiento", {
        "cues": {"P": r"#", "eta": r"#", "Pu": r"util[^@#]{0,14}#", "m": r"#", "h": r"#", "t": r"#", "W": r"$^", "E": r"$^"},
        "asks": {"t": _TIME, "P": r"(?:que|la) potencia", "eta": r"(?:que|el|su) rendimiento(?! (?:del|de|es) ?\d)", "E": r"(?:que|cuanta|la) energia[^.|?]{0,20}(?:consum|gast)", "m": r"que masa|cuantos kilos", "h": _HIGH},
        "given": (_EARTH,), "never": rf"litros|agua|caudal|{_SLOPE}|carnot|termic"}),
    ("cruzar_un_rio", r"(?=.*\brio\b)(?=.*(?:corriente|arrastr))(?=.*(?:barc|bote|lancha|nada|canoa|piragua|embarcacion|cruza))", {
        "cues": {"vb": r"(?:barc|bote|lancha|nad|canoa|piragua|embarcacion|cruza|respecto (?:al|del) agua)[^#]{0,60}#", "vr": r"(?:corriente|agua (?:lleva|baja|va)|arrastr)[^@#]{0,40}#|#[^@#]{0,12}(?:de corriente)", "A": r"#", "t": r"#", "v": r"$^"},
        "asks": {"t": _TIME, "d": r"cuanto se desvia|desvia|(?:que|cuanta) (?:distancia|deriva)[^.|?]{0,40}(?:arrastr|corriente|abajo|desvi)|(?:rio|aguas) abajo|donde (?:llega|desembarca)|arrastra", "v": r"velocidad (?:total|real|resultante|respecto (?:a|de) la (?:orilla|tierra))", "D": r"distancia (?:total )?(?:recorrida|que recorre)"},
        "never": r"angulo|justo enfrente|llegar enfrente|contra (?:la )?corriente|a favor|ida y vuelta|°|punto opuesto"}),
    ("resistencias_iguales_serie", _equal(_R, "en serie"), {"cues": {"n": r"#", "R1": r"#", "V": r"#", "I": r"#"}, "asks": {**_R_ASKS, "V1": _CELL + r"[^.|?]{0,12} cada"}, "given": _how_many(_R), "never": _MIXED + "|condensador"}),
    ("resistencias_iguales_paralelo", _equal(_R, "en paralelo"), {"cues": {"n": r"#", "R1": r"#", "V": r"#", "I": r"#"}, "asks": {**_R_ASKS, "I1": r"(?:corriente|intensidad)[^.|?]{0,24} cada"}, "given": _how_many(_R), "never": _MIXED + "|condensador"}),
    ("condensadores_iguales_serie", _equal(_C, "en serie"), {"cues": {"n": r"#", "C1": r"#", "V": r"#"}, "asks": {**_C_ASKS, "V1": _CELL + r"[^.|?]{0,12} cada", "Q": r"(?:que|la) carga"}, "given": _how_many(_C), "never": _MIXED + "|resistencia"}),
    ("condensadores_iguales_paralelo", _equal(_C, "en paralelo"), {"cues": {"n": r"#", "C1": r"#", "V": r"#"}, "asks": {**_C_ASKS, "Q1": r"(?:que|la) carga[^.|?]{0,20} cada", "Q": r"(?:que|la) carga(?: total)?(?![^.|?]{0,20} cada)"}, "given": _how_many(_C), "never": _MIXED + "|resistencia"}),
    *((f"tres_resistencias_{join}", rf"(?=.*en {join})(?=.*(?:tres (?:resistencias|resistores)|resistencias de [^.]*@[^.]*@[^.]*@|resistencias))", {
        "cues": {"V": r"#", "I": r"#", "P": r"#", "R": r"equivalente[^@#]{0,10}#"}, "asks": {**_R_ASKS, "P": r"(?:que|la) potencia (?:total|disipada|consumida)"}, "never": _MIXED + r"|condensador|iguales|cada|cuatro|cinco"}) for join in ("serie", "paralelo")),
    ("prisma_desviacion_minima", r"prisma.*desviacion (?:es )?minima|desviacion minima.*prisma|desviacion minima", {
        "cues": {"A": r"(?:prisma|vertice|refringente|apice|equilatero)[^@#]{0,40}#", "D": r"desviacion[^@#]{0,24}#", "n": r"#", "i": r"incidencia[^@#]{0,10}#", "r": r"$^"},
        "asks": {"n": r"indice", "D": r"desviacion minima(?! (?:de|es)(?: de)? ?\d)", "i": r"angulo[^.|?]{0,24}(?:incid|entra)", "A": r"angulo del prisma"}, "given": ((r"equilatero", "A", 60.0, "un prisma equilátero: 60°"),), "never": r"sumerg|agua|longitud de onda|dispersion|rojo|violeta"}),
    ("prensa_y_peso", r"(?=.*(?:\bkg\b|kilos|tonelada|que masa))(?:.*?(?:prensa|gato|elevador|ascensor|elevadora) hidraulic|.*?embolos?)", {
        "cues": {"F2": r"$^", "F1": r"(?:aplica|ejerce|empuja|pequen)[^@#]{0,40}#", "S1": r"(?:pequen|menor|primer)[^@#]{0,30}#|embolos?[^@#]{0,30}#", "S2": r"(?:grande|mayor|segundo|otro)[^@#]{0,30}#|embolos?[^@#]{0,30}@ y (?:de )?#", "m": r"#"}, "order": ("S1", "S2"),
        "asks": {"F1": r"que fuerza|la fuerza|con que fuerza", "m": r"que masa|cuantos kilos|que peso|que carga"}, "given": (_EARTH,), "never": r"radio|diametro|\bgas\b"}),
)

__all__ = ["EVERYDAY"]
