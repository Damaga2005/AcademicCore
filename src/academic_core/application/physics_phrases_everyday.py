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
        "cues": {"P": r"#", "td": r"#(?: \w+)? (?:al|cada|por|diari\w+)(?: dia)?", "D": r"(?:al|cada|por) dia[^#]*#|diari\w+[^#]*#|durante #[^#]*(?:(?:al|cada|por) dia|diari)", "t": r"#", "E": r"$^", "K": r"#", "p": _PRICE, "C": r"(?:factura|se paga|pagamos|cuesta en total|gasto) [^@#]{0,20}#"},
        "asks": {"C": r"cuanto (?:cuesta|costara|se paga|pagamos|vale|dinero|gasta en dinero)|que (?:coste|importe)|(?:el|su) (?:coste|importe|precio)(?! (?:del?|por) (?:kwh|kilovatio))|cuantos euros", "K": r"cuant[oa]s (?:kwh|kilovatios)|(?:energia|consum\w*|gasta)[^.|?]{0,30}(?:en )?kwh|cuanta energia", "t": _TIME + r"|cuantas horas", "P": r"que potencia"},
        "given": ((r"(?:(?:al|cada|por) dia|diari).*\b(?:un|al|cada) mes\b(?! de)|\b(?:un|al|cada) mes\b(?! de).*(?:(?:al|cada|por) dia|diari)", "D", 2592000.0, "un mes de 30 días"),), "never": r"\bmasa\b|litros|calient|rendimiento|voltios|resistencia de|semana|al ano"}),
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
    ("curva_sin_derrapar", r"\bcurva\b", {
        "cues": {"v": r"#", "mu": r"#", "R": r"#", "m": r"#"}, "asks": {"v": _V, "mu": r"coeficiente de (?:rozamiento|friccion)(?! .{0,12}\d)", "R": r"(?:que|el) radio(?! .{0,12}\d)", "Fr": r"fuerza de rozamiento"},
        "given": (_EARTH,), "never": r"peralt|°|inclina|sin rozamiento|moto|tren|cuerda|pendulo|acelera|fren|vertical|ciclista"}),
    ("hielo_a_vapor", r"(?=.*hielo)(?=.*(?:vapor|evapor))", {
        "cues": {"m": r"#", "T1": r"hielo[^@#]{0,30}#|#[^@#]{0,30}hielo", "ch": r"hielo[^@#]{0,20}#", "ca": r"agua[^@#]{0,20}#", "Lf": r"fusion[^@#]{0,20}#", "Lv": r"vaporiz[^@#]{0,20}#|ebullicion[^@#]{0,20}#"}, "asks": {"Q": r"(?:que|cuant[oa]|el|la) (?:cantidad de )?(?:calor|energia)"}, "told": ("ch", "ca", "Lf", "Lv"), "apart": r"vapor(?: de agua)? a #",
        "given": ((r"hielo", "ch", 2090.0, "el calor específico del hielo (2090 J/(kg·K))"), (r"hielo", "Lf", 334000.0, "el calor latente de fusión del hielo (334 kJ/kg)"), (r"hielo", "ca", 4180.0, "el calor específico del agua (4180 J/(kg·K))"), (r"vapor", "Lv", 2257000.0, "el calor latente de vaporización del agua (2257 kJ/kg)")),
        "never": r"mezcl|se (?:echa|introduce|anade)|potencia|minutos|equilibrio|recipiente|calorimetro|sublim|vapor (?:a|de agua a) (?!100\b)"}),
    ("altavoces_a_la_vez", r"(?=.*(?:decibel|\bdb\b))(?=.*(?:altavoces|maquinas|motores|violines|personas|fuentes|instrumentos|aspiradoras|motos|coches|sirenas|cantantes|voces|grillos|perros))", {
        "cues": {"b1": r"(?:un[oa]? (?:solo|sola|\w+)|cada un[oa]|altavoces de|maquinas de|motores de|fuentes de|produce|emite)[^@#]{0,40}#", "b": r"(?:todos|todas|juntos|juntas|a la vez|tener|alcanzar|llegar|superar|obtener|conseguir|total)[^@#]{0,30}#", "n": r"#"},
        "asks": {"n": r"cuant[oa]s", "b": r"que nivel|cuantos decibelios|(?:el|que) nivel (?:de intensidad |sonoro |total )*(?:de|si|cuando|que|con|producen|hay|habra)"}, "given": tuple((rf"\b{w}\b (?:altavoces|maquinas|motores|violines|personas|fuentes|instrumentos|aspiradoras|motos|coches|sirenas|cantantes|voces|grillos|perros)", "n", float(k), f"son {w}") for w, k in _NUMBERS),
        "never": r"distancia|metros|\ba @ ?m\b|\ba # ?m\b|potencia|\bw\b|umbral|\d ?m\b"}),
    ("altavoces_a_la_vez", r"^un\w? [^.@#]{0,30}(?:\d ?db\b|decibel).*\b(?:iguales|como el|como ese)\b", {
        "cues": {"b1": r"^un\w? [^@#]{0,30}#", "n": r"#(?= (?:iguales|como))", "b": r"$^", "I1": r"$^", "I": r"$^"}, "asks": {"b": r"cuantos (?:decibelios|db)|que nivel"}, "never": r"distancia|metros|potencia|umbral|\d ?m\b"}),
    ("cargas_iguales", r"(?=.*cargas)(?=.*(?:iguales|identicas|misma carga))(?=.*(?:fuerza|repel))", {
        "cues": {"F": r"#", "d": r"#", "q": r"#"}, "asks": {"q": r"(?:que|la|el valor de(?: la)?|cuanto vale(?: la| cada)?) carga|cuanto (?:vale|valen)", "F": r"(?:que|la|con que) fuerza", "d": r"a que distancia|que distancia"},
        "never": r"campo|potencial|tercera|tres cargas|cuatro|punto|equilibrio|vertice|triangulo|cuadrado|agua|medio|magnetic|velocidad|hilo|cuelg|signo|kg\b|\bg\b|esferas"}),
    ("vueltas", r"cuant[oa]s (?:vueltas|orbitas)", {
        "cues": {"T": r"(?:tarda|periodo|cada|da una vuelta|vuelta)[^@#]{0,40}#", "t": r"(?:en|durante|al cabo de) #", "f": r"#"}, "asks": {"n": r"cuant[oa]s (?:vueltas|orbitas)"},
        "given": ((r"\b(?:al dia|cada dia|en un dia|diarias|por dia)\b", "t", 86400.0, "un día"), (r"\b(?:en una hora|por hora|cada hora)\b", "t", 3600.0, "una hora"), (r"\b(?:al ano|en un ano)\b", "t", 31557600.0, "un año")), "never": r"aceler|fren|hasta|se para\b|se detiene|en parar|en detener|reposo|arranca|\bpasa de|radio|espiras|bobina|\bm/s|km/h|velocidad|altura"}),
    ("flujo_magnetico", r"\bflujo\b(?!.*(?:electric|luminos|calor))", {
        "cues": {"B": r"#", "S": r"#", "l": r"(?:lado|cuadrad\w)[^@#]{0,14}#|#[^@#]{0,10}de lado", "r": r"radio[^@#]{0,10}#|#[^@#]{0,10}de radio", "N": r"#", "th": r"normal[^@#]{0,20}#|#[^@#]{0,30}(?:con (?:la|su) (?:normal|perpendicular)|con el eje)"}, "asks": {"F": r"\bflujo"},
        "given": ((r"^(?!.*\d+ (?:espiras|vueltas)).*\bespira\b", "N", 1.0, "una sola espira"), (r"perpendicular(?:es)? a(?:l| un) (?:campo|plano)|perpendicularmente|campo[^.]{0,30}perpendicular a(?: la espira|l plano)|^(?!.*°)(?=.*paralelo a (?:la normal|su eje))", "th", 0.0, "el campo va en la dirección de la normal")),
        "never": r"varia|cambia|induc|gira|fem\b|electromotriz|hilo|solenoide|corriente|aumenta|disminuye|se anula|\be ?\^|sen\(|cos\(|plano de la espira[^.]{0,30}@|° con (?:el plano|la superficie)"}),
    ("carga_que_pasa", r"electrones.{0,120}(?:corriente|intensidad|\d ?m?a\b)|(?:corriente|intensidad).{0,160}electrones|(?:que|cuanta) carga.{0,40}(?:pasa|atraviesa|circula|transporta)", {
        "cues": {"I": r"#", "t": r"#", "Q": r"#", "N": r"#"}, "asks": {"N": r"cuantos electrones|numero de electrones", "Q": r"(?:que|cuanta|la) carga"}, "never": r"densidad|deriva|seccion|velocidad|condensador|electrolis|energia|haz|campo|foto|metal|rayos"}),
    ("gravedad_con_la_altura", r"(?=.*(?:pesa|peso|gravedad))(?=.*(?:altura|distancia))(?=.*(?:mitad|cuarta parte|tercera parte|tercio|decima parte|%|novena parte))", {
        "cues": {"x": r"#", "R": r"radio[^@#]{0,30}#", "m": r"#", "g0": r"#"}, "asks": {"h": r"a que altura|que altura", "r": r"a que distancia del centro|distancia al centro"} | {"h": r"a que (?:altura|distancia (?:de|sobre) la (?:superficie|tierra))|que altura"},
        "given": (*((rf"\b{w}\b", "x", 1 / n, f"{say} de la gravedad del suelo") for w, n, say in (("mitad", 2, "la mitad"), ("tercera parte", 3, "la tercera parte"), ("tercio", 3, "un tercio"), ("cuarta parte", 4, "la cuarta parte"), ("novena parte", 9, "la novena parte"), ("decima parte", 10, "la décima parte"))), (r"^(?!.*\b(?:luna|marte|jupiter|venus|planeta)\b)", "R", 6.371e6, "el radio de la Tierra"), (_EARTH[0], "g0", *_EARTH[2:])),
        "never": r"reduc\w* (?:en )?un|menos|profundidad|interior|satelite|orbita|potencial|energia|velocidad"}),
    ("gravedad_con_la_altura", r"(?=.*(?:pesa|peso|gravedad))(?=.*\d (?:km|m|kilometros|metros) (?:de altura|sobre la (?:superficie|tierra)|por encima))", {
        "cues": {"h": r"\ba (?:una altura de )?#", "m": r"#", "R": r"radio[^@#]{0,30}#", "x": r"$^", "r": r"$^", "g0": r"$^", "gh": r"$^", "P": r"$^"}, "asks": {"P": r"cuanto pesa|que peso|cual es (?:el|su) peso|el peso", "gh": r"(?:que|la|cual es la|cuanto vale la) (?:aceleracion de la )?gravedad"},
        "given": ((r"^(?!.*\b(?:luna|marte|jupiter|venus|planeta|radio)\b)", "R", 6.371e6, "el radio de la Tierra"), (_EARTH[0], "g0", *_EARTH[2:])),
        "never": r"\bcae|deja caer|lanza|suelta|sube|trabajo|energia|velocidad|orbita|satelite|profundidad|potencia|tiempo|tarda|\bmasa de la tierra|luna|marte|jupiter|venus|planeta"}),
    ("densidad_por_el_empuje", r"(?=.*\bdensidad)(?=.*(?:pesa|peso))(?=.*(?:agua|liquido|aceite|alcohol))(?=.*\baire\b)", {
        "cues": {"P": r"(?:en el aire|fuera)[^@#]{0,20}#|#[^@#]{0,14}(?:en el aire|fuera)|pesa #", "Pa": r"(?:en (?:el )?agua|dentro|sumergido|en (?:el|un) liquido|aparente)[^@#]{0,24}#|#[^@#]{0,30}(?:en (?:el )?agua|dentro|sumergido|en (?:el|un) liquido)", "rl": r"densidad (?:del|de) (?:agua|liquido|aceite|alcohol)[^@#]{0,20}#"}, "told": ("rl",),
        "asks": {"rho": r"(?:que|la|su|cual es (?:la|su)|volumen y) densidad(?! del? (?:agua|liquido|aceite))", "V": r"(?:que|el|su) volumen", "E": r"(?:que|el) empuje"},
        "given": ((r"\ben (?:el )?agua\b(?! de mar| salada)", "rl", 1000.0, "la densidad del agua"), (r"agua (?:de mar|salada)", "rl", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)"), _EARTH), "never": r"flota|hueco|dos liquidos|corona|aleacion|mezcla|que liquido"}),
    ("pilas_en_serie", r"\b(?:dos|tres|cuatro|cinco|seis|\d+) (?:pilas|baterias)\b.{0,100}(?:serie)|serie.{0,40}\b(?:pilas|baterias)\b", {
        "cues": {"n": r"# (?:pilas|baterias)", "e1": r"(?:pilas|baterias|cada una)[^@#]{0,30}#", "r1": r"resistencia interna[^@#]{0,20}#|#[^@#]{0,6}de resistencia interna", "R": r"(?:resistencia|bombilla|resistor)(?! interna)[^@#]{0,20}#"},
        "asks": {"I": r"(?:que|la) (?:corriente|intensidad)", "e": r"(?:tension|voltaje|fem|fuerza electromotriz)[^.|?]{0,20}(?:total|conjunto|dan|tienen)|que (?:tension|voltaje)", "P": r"potencia"},
        "given": (*((rf"\b{w} (?:pilas|baterias)", "n", float(k), f"son {w}") for w, k in (("dos", 2), ("tres", 3), ("cuatro", 4), ("cinco", 5), ("seis", 6))), (r"^(?!.*resistencia interna)", "r1", 0.0, "sin resistencia interna")), "never": r"paralelo|distint|diferent|energia|kwh|horas"}),
    ("polea_con_mesa", r"(?=.*(?:mesa|superficie horizontal|plano horizontal))(?=.*(?:cuelg|colg))(?=.*(?:polea|cuerda|hilo))", {
        "cues": {"m1": r"(?:cuelg\w+|colg\w+)[^@#]{0,40}#|#[^@#]{0,12}(?:que )?(?:cuelg|colg)\w*", "m2": r"#[^@#]{0,40}(?:mesa|horizontal)|(?:mesa|horizontal)[^@#]{0,40}#", "mu": r"#", "F": r"$^", "a": r"$^"},
        "asks": {"a": r"aceleracion", "F": r"tension"}, "given": ((r"sin rozamiento|\blisa\b|sin friccion|rozamiento despreciable|despreci\w+ (?:el )?rozamiento", "mu", 0.0, "la mesa no tiene rozamiento"), _EARTH), "never": r"inclinad|muelle|radio|momento de inercia|masa de la polea|velocidad|tarda"}),
    ("dos_pesos_en_una_polea", r"(?=.*(?:polea|atwood))(?=.*(?:cuelg|colg|atwood|extremos))(?=.*(?:aceleracion|tension|tarda|velocidad))", {
        "cues": {"m1": r"#(?=.*@)|#", "m2": r"#", "h": r"(?:baj\w+|recorr\w+|suelo)[^@#]{0,14}#", "t": r"#", "F": r"$^", "a": r"$^", "v": r"$^"}, "order": ("m2", "m1"),
        "asks": {"a": r"aceleracion", "F": r"tension", "t": r"cuanto (?:tiempo )?tarda", "v": r"velocidad", "h": r"cuanto (?:baja|ha bajado|recorre)"}, "given": (_EARTH,), "never": r"mesa|horizontal|inclinad|rozamiento|radio|momento de inercia|masa de la polea|movil|dos poleas|tres"}),
    ("carga_en_un_campo", r"(?=.*\bcarga\b)(?=.*\bcampo\b)(?=.*(?:fuerza|aceleracion))", {
        "cues": {"q": r"#", "E": r"#", "m": r"#", "F": r"#", "a": r"$^"}, "asks": {"F": r"(?:que|la|cual es la) fuerza", "a": r"aceleracion", "E": r"(?:que|el|cuanto vale el) campo", "q": r"(?:que|la|cuanto vale la) carga(?! de)"}, "never": r"magnetic|\bt\b|velocidad|puntual|crea|otra carga|dos cargas|hilo|plano|placa|equilibrio|cuelga|pesa|a \d+\S* ?(?:cm|mm|m)\b"}),
    ("hielo_en_agua", r"(?=.*\bhielo\b)(?=.*\bagua\b)(?=.*(?:temperatura (?:final|de equilibrio|de la mezcla)|a que temperatura))", {
        "cues": {"mh": r"hielo de #|#[^@#]{0,8}de hielo", "ma": r"#[^@#]{0,8}de agua|agua[^@#]{0,10}#", "Va": r"#[^@#]{0,8}de agua|agua[^@#]{0,10}#", "Ta": r"agua[^#]{0,40}a #", "Tf": r"$^", "Lf": r"fusion[^@#]{0,40}#", "ca": r"calor especifico[^@#]{0,30}#", "Qf": r"$^"}, "asks": {"Tf": r"temperatura"},
        "given": ((r"\d (?:litros?|l|ml|cl) de agua", "rho", 1000.0, "la densidad del agua"), (r"^(?!.*fusion)", "Lf", 334000.0, "el calor latente de fusión del hielo (334 kJ/kg)"), (r"^(?!.*calor especifico)", "ca", 4180.0, "el calor específico del agua (4180 J/(kg·K))")), "never": r"[-−]\s?\d+(?:[.,]\d+)? ?°|bajo cero|vapor|calorimetro|recipiente|vaso de|parte del hielo|cuanto hielo"}),
    ("fuerza_del_agua", r"(?=.*(?:profundidad|sumergid|submarino|buzo|fondo))(?=.*\bfuerza\b)(?=.*(?:escotilla|ventana|ventanilla|superficie|area|tapon|timpano|ojo de buey|cristal))", {
        "cues": {"h": r"#", "rho": r"#", "S": r"#", "F": r"#", "p": r"$^"}, "asks": {"F": r"(?:que|la|cual es la) fuerza", "p": r"(?:que|la) presion", "h": r"que profundidad"},
        "given": ((r"\bagua (?:de mar|salada)|\bmar\b", "rho", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)"), (r"\bagua dulce|\blago\b|\bpiscina\b|\brio\b|\bpantano\b|\bagua\b", "rho", 1000.0, "la densidad del agua"), _EARTH), "never": r"atmosferica|compuerta|pared|empuje|flota|total|absoluta|pesa"}),
    ("espejo_esferico", r"espejo[^.]{0,60}(?:concav|convex)|(?:concav|convex)\w*[^.]{0,30}espejo", {
        "cues": {"R": r"radio[^@#]{0,20}#|#[^@#]{0,8}de radio", "f": r"focal[^@#]{0,14}#|#[^@#]{0,8}de (?:distancia )?focal", "y": r"objeto (?:luminoso |vertical |real )?de #|#[^@#]{0,8}de (?:alto|altura|tamano)|mide #", "s": r"objeto[^@#]{0,60}(?:\ba|distancia de|distancia) #|\ba #[^@#]{0,14}(?:de|del|ante|delante)[^@#]{0,8} espejo|^(?!.*imagen[^?¿.]{0,20}\ba [@#])(?!.*\ba [@#].*\ba [@#]).*\ba #", "si": r"imagen[^@#]{0,40}#(?![^@#]{0,8}de (?:alto|altura))", "M": r"aumento[^@#]{0,10}#", "yi": r"$^"},
        "asks": {"si": r"donde (?:se forma|esta|queda|aparece)|(?:distancia|posicion)[^.|?]{0,30}imagen", "M": r"\baumento", "yi": r"(?:tamano|altura)[^.|?]{0,12}imagen|que tamano", "f": r"(?:distancia|que) focal", "R": r"(?:que|el|su) radio"},
        "turns": (("convex", "R"), ("convex", "f")), "never": r"dos espejos|plano|lente|telescopio|donde (?:hay que|se debe|debe)|virtual a|invertida|derecha|esfera"}),
    ("lanzado_desde_una_altura", r"(?=.*(?:lanza|tira|arroja))(?=.*(?:hacia arriba|verticalmente))(?=.*desde (?:un|una|el|la|lo) (?:balcon|azotea|terraza|torre|edificio|acantilado|ventana|puente|altura|alto|tejado|globo))", {
        "cues": {"h0": r"(?:desde|altura)[^@#]{0,50}#|#[^@#]{0,8}(?:de altura|de alto|del suelo)", "v0": r"#", "H": r"$^", "ts": r"$^", "tc": r"$^", "v": r"$^"},
        "asks": {"H": r"altura maxima|hasta que altura|que altura (?:maxima )?(?:alcanza|llega|sube)", "tc": r"(?:cuanto|que|el) (?:tiempo )?(?:tarda )?(?:en )?(?:llegar|caer|tarda en (?:llegar|caer)|tiempo[^.|?]{0,20}suelo)|tiempo[^.|?]{0,30}(?:suelo|aire)", "v": r"velocidad[^.|?]{0,30}(?:llega|suelo|choca|impact)", "ts": r"tiempo[^.|?]{0,30}(?:altura maxima|en subir)"}, "given": (_EARTH,), "never": r"hacia abajo|°|angulo|horizontal|globo[^.]{0,20}(?:sub|asciend)|dos |otra|a que altura (?:esta|se encuentra)|al cabo de|despues de \d"}),
    # lo que se suelta desde algo que sube sale con su velocidad, hacia arriba
    ("lanzado_desde_una_altura", r"(?=.*\b(?:globo|helicoptero|dron|avioneta|cohete)\b[^.@#]{0,30}\b(?:sub[eí]\w*|asciend\w*|elev\w*))(?=.*(?:\bsuelta|deja caer|se (?:le )?(?:cae|desprende|suelta)))", {
        "cues": {"h0": r"(?:esta a|estando a|se encuentra a|altura de|a una altura de|desde) (?:unos )?#|#[^@#]{0,8}(?:de altura|de alto|del suelo)", "v0": r"(?:sub|asciend|elev)[^@#]{0,40}#", "H": r"$^", "ts": r"$^", "tc": r"$^", "v": r"$^"},
        "asks": {"H": r"altura maxima|hasta que altura", "tc": r"cuanto (?:tiempo )?tarda|tiempo[^.|?]{0,30}(?:suelo|aire)|que tiempo|cuando (?:llega|toca)", "v": r"velocidad[^.|?]{0,30}(?:llega|suelo|choca|impact)"}, "given": (_EARTH,), "never": r"aceler|°|angulo|horizontal|dos |a que altura (?:esta|se encuentra)|al cabo de|despues de \d"}),
    ("peso_en_otro_sitio", r"(?=.*\b(?:luna|marte|jupiter|venus)\b)(?=.*\b(?:tierra)\b)(?=.*\bpes[ao])", {
        "cues": {"P1": r"en la tierra[^@#]{0,24}#|#[^@#]{0,14}en la tierra", "P2": r"(?:luna|marte|jupiter|venus)[^@#]{0,24}#|#[^@#]{0,14}en (?:la luna|marte|jupiter|venus)", "m": r"#", "g1": r"$^", "g2": r"$^"}, "told": ("P1", "P2"),
        "asks": {"P2": r"(?:pesa|peso)[^.|?]{0,30}en (?:la luna|marte|jupiter|venus)|en (?:la luna|marte|jupiter|venus)[^.|?]{0,20}pes", "P1": r"^(?!.*(?:en la tierra pesa|pesa) \d).*(?:pesa|peso)[^.|?]{0,30}en la tierra(?!.*en (?:la luna|marte|jupiter|venus))"},
        "given": ((r"tierra", "g1", 9.8, "la gravedad en la Tierra"), *((rf"\b{w}\b", "g2", g, f"la gravedad en {say}") for w, g, say in (("luna", 1.62, "la Luna (1,62 m/s²)"), ("marte", 3.71, "Marte (3,71 m/s²)"), ("jupiter", 24.79, "Júpiter (24,79 m/s²)"), ("venus", 8.87, "Venus (8,87 m/s²)")))), "never": r"radio|altura|orbita|\bg ?=|gravedad|densidad|sexta parte|veces"}),
    ("agua_que_desplaza", r"(?=.*\bflota)(?=.*\b(?:barco|barca|lancha|buque|balsa|petrolero|portaaviones))(?=.*(?:desplaz|desaloj|sumergid|empuje))", {
        "cues": {"m": r"#", "rho": r"#", "Vs": r"$^", "E": r"$^"}, "asks": {"Vs": r"volumen|cuant[ao]s? (?:agua|litros|metros)", "E": r"empuje"}, "given": ((r"agua (?:de mar|salada)|\bmar\b", "rho", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)"), (r"agua dulce|\brio\b|\blago\b", "rho", 1000.0, "la densidad del agua"), _EARTH), "never": r"densidad del (?:barco|casco)|parte|fraccion|altura|calado"}),
    ("pozo_que_se_oye", r"(?=.*\bpozo)(?=.*(?:se oye|oimos|oye el|se escucha|escuchamos|oigo))", {
        "cues": {"t": r"#", "c": r"sonido[^@#]{0,30}#", "h": r"(?:profundidad|pozo)[^@#]{0,14}#", "t1": r"$^", "t2": r"$^"}, "asks": {"h": r"profundidad|(?:que|a que) (?:altura|distancia)|como de hondo", "t": r"cuanto (?:tiempo )?(?:tarda|pasa)|(?:que|el) tiempo"},
        "given": ((r"^(?!.*sonido[^.;?]{0,40}\d)", "c", 340.0, "la velocidad del sonido en el aire (unos 340 m/s)"), _EARTH), "never": r"\blanza|velocidad inicial|despreci\w+ (?:el tiempo|lo que tarda)"}),
    ("cuerda_sujeta", r"(?=.*\bcuerda)(?=.*\b(?:un|una|dos|tres|cuatro|cinco|\d) (?:vientres?|husos?|antinodos?))", {
        "cues": {"L": r"#", "v": r"#", "F": r"(?:tension|tensa\w*|fuerza)[^@#]{0,20}#", "mu": r"#", "m": r"#", "fn": r"#", "f1": r"fundamental[^@#]{0,20}#", "n": r"$^", "lam": r"$^"},
        "asks": {"fn": r"(?:que|la|cual es la|con que) frecuencia(?! fundamental)", "f1": r"frecuencia fundamental(?! (?:de|es) ?\d)", "v": r"velocidad", "F": r"\btension(?! (?:de|es) ?\d)", "L": r"(?:que|la) longitud (?:de|tiene) la cuerda"},
        "given": tuple((rf"\b(?:{w}) (?:vientres?|husos?|antinodos?)", "n", float(k), f"tantos vientres como el número del armónico: {k}") for w, k in (("un|una|1", 1), ("dos|2", 2), ("tres|3", 3), ("cuatro|4", 4), ("cinco|5", 5))),
        "never": r"velocidad del sonido|tubo|un extremo (?:libre|suelto)|extremo libre|ecuacion|sen\(|\d+ nodos|longitud de onda"}),
    ("cuerda_sujeta", r"(?=.*(?:cuerda|guitarra|violin|piano))(?=.*(?:fundamental|armonico))|(?=.*(?:guitarra|violin|piano))(?=.*(?:vibra|suena|frecuencia))|(?=.*\b(?:cuerda|hilo|alambre))(?=.*\bonda)(?=.*\b(?:tens|fuerza))(?=.*velocidad)", {
        "cues": {"L": r"#", "v": r"#", "F": r"(?:tension|tensa\w*|fuerza)[^@#]{0,20}#", "mu": r"#", "m": r"#", "f1": r"(?:fundamental|vibra|suena)[^@#]{0,20}#", "n": r"$^", "fn": r"$^", "lam": r"$^"},
        "asks": {"f1": r"(?:frecuencia|nota) fundamental(?! (?:de|es) ?\d)", "fn": r"(?:segundo|tercer|cuarto|quinto) armonico", "v": r"velocidad", "F": r"\btension(?! (?:de|es) ?\d)", "lam": r"longitud de onda"},
        "given": tuple((rf"\b{w} armonico", "n", float(k), f"el {w} armónico") for w, k in (("segundo", 2), ("tercer", 3), ("cuarto", 4), ("quinto", 5))), "never": r"ondas? sonora|velocidad del sonido|tubo|un extremo|extremo libre|nodos|vientres|ecuacion|sen\("}),
    ("eco", r"\beco\b|\bsonar\b|\bgrit[ao]\b.{0,80}\b(?:oye|oigo|vuelve|montana|acantilado|pared)", {
        "cues": {"d": r"#", "v": r"#", "t": r"#"}, "asks": {"t": r"cuanto (?:tiempo )?(?:tarda|tardara|pasa)", "d": r"a que distancia|que (?:distancia|profundidad)|a que profundidad|como de lejos", "v": r"velocidad del sonido(?! (?:de|es) ?\d)"},
        "given": ((r"^(?!.*(?:\bagua\b|\bmar\b|submarino|sonar|velocidad del sonido[^.;?]{0,40}\d|\d ?m/s))", "v", 340.0, "la velocidad del sonido en el aire (unos 340 m/s)"),), "never": r"acerca|aleja|frecuencia|otra pared|dos paredes|entre (?:dos|las)|temperatura|km/h"}),
    ("bateria", r"(?=.*(?:bateria|\bpila\b|movil|telefono|power ?bank|cargador))(?=.*\d ?m?ah\b)", {
        "cues": {"q": r"#", "V": r"#", "I": r"#", "P": r"#", "E": r"$^", "t": r"$^"}, "asks": {"E": r"(?:que|cuanta|la) energia", "t": r"cuant[oa]s? (?:tiempo |horas )?(?:tarda|dura|tardara|durara|se tarda)|en cuanto tiempo|cuantas horas", "q": r"que capacidad"},
        "given": (), "never": r"rendimiento|%|perdidas|en serie|en paralelo|interna"}),
    ("velocidad_limite", r"(?=.*(?:paracaid|gota|cae))(?=.*(?:velocidad (?:constante|limite|terminal)))", {
        "cues": {"m": r"#", "v": r"#", "b": r"$^", "F": r"$^", "Pa": r"$^"}, "asks": {"F": r"(?:fuerza|resistencia|rozamiento) (?:del|con el|de) (?:aire|rozamiento)|que fuerza", "Pa": r"potencia"}, "given": (_EARTH,), "never": r"viscos|densidad|coeficiente|area|seccion|radio|empuje|campo|carga"}),
    ("dioptrias", r"(?=.*dioptria)(?=.*(?:lente|lupa))", {"cues": {"f": r"#", "P": r"#"}, "asks": {"P": r"(?:que|cuantas|la|cual es la) (?:potencia|dioptrias)", "f": r"(?:que|la|cual es la|su) (?:distancia )?focal"}, "defines": {},
        "never": r"objeto|imagen|divergente|dos lentes|junt|radio|indice|miope|hipermetrope|gafas|ojo|persona"}),
    ("gafas_de_miope", r"(?=.*(?:miope|\bve bien\b|\bver bien\b|\bve (?:nitid|clar)\w+))(?=.*(?:gafas|lente|lentilla|dioptria|corregir))", {
        "cues": {"x": r"(?:hasta|mas alla de|a mas de|remoto[^@#]{0,20})[^@#]{0,14}#", "P": r"$^", "f": r"$^"}, "asks": {"P": r"gafas|dioptrias|potencia|que lentes?|corregir", "f": r"distancia focal"}, "never": r"desde|a partir|hipermetrop|presbicia|leer|punto proximo|cerca|entre"}),
    ("moleculas_de_una_masa", r"(?=.*(?:cuant[ao]s (?:moleculas|moles)|numero de (?:moleculas|moles)))(?=.*\d ?(?:kg|g|mg)\b)", {
        "cues": {"m": r"#", "Mm": r"#", "n": r"$^", "N": r"$^"}, "asks": {"N": r"moleculas", "n": r"\bmoles\b"},
        "given": tuple((rf"\b(?:de|del) {w}\b", "Mm", mm, f"la masa molar {say}") for w, mm, say in (("agua", 18.015, "del agua (18,015 g/mol)"), ("(?:co2|dioxido de carbono)", 44.009, "del CO₂ (44,009 g/mol)"), ("(?:o2|oxigeno)", 31.998, "del O₂ (31,998 g/mol)"), ("(?:n2|nitrogeno)", 28.014, "del N₂ (28,014 g/mol)"))),
        "never": r"presion|temperatura|volumen|litro|atm|°|mezcla|atomos|disolucion"}),
)

__all__ = ["EVERYDAY"]
