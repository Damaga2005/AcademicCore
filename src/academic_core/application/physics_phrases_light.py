# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan los problemas de luz y de sonido que cambian de medio, pasan por una lente o llegan de algo que se mueve.

Mismas reglas que ``physics_phrases_topics``: «#» es la cantidad que se está colocando y «@» cualquier otra.
"""

from __future__ import annotations

#: medio → (índice, cómo se dice). Los que un enunciado suele callar; el vidrio no, porque cambia mucho de uno a otro
_MEDIA = ((r"(?:el )?(?:aire|vacio)", 1.0, "el índice del aire (1)"), (r"(?:el )?agua", 1.33, "el índice del agua (1,33)"), (r"(?:el )?diamante", 2.42, "el índice del diamante (2,42)"))
_FIRST = tuple((rf"(?:\bdel?|desde(?: el)?|procedente del?|por el|viaja en el|en el) {w}\b(?! \().{{0,140}}(?:\bal?\b|\ben\b|hacia|sobre|interfase|otro medio|incide|\by (?:el|un)\b)", "n1", n, say) for w, n, say in _MEDIA)
_SECOND = tuple((rf"(?:\bal?|hacia(?: el)?|\by (?:el )?|incide (?:en|sobre) (?:el |la superficie del )?|entra en (?:el )?|penetra en (?:el )?|sale al?|rodeado de|en contacto con(?: el)?)\s*{w}\b(?! \()", "n2", n, say) for w, n, say in _MEDIA)
#: antes de que se nombre a dónde va la luz
_N1 = r"^(?:(?!\bal\b|\ba (?:un|otro)|\ben (?:un|otro) (?:medio|vidrio|liquido|bloque)|hacia|\bsobre\b|incide en|penetra en|entra en|segundo|\by (?:un|el|de)\b|\bn_?2\b).)*(?:indice.{0,20}|\bn ?=? ?|\()#|\bn_?1 ?= ?#"
_N2 = r"(?:\bal\b|hacia|\ben (?:un|el)|sobre|segundo|otro|\ba (?:un|otro)|\bn_?2\b|revestimiento|\by (?:de|el|un)).{0,50}(?:indice.{0,20}|\bn ?=? ?|\()#|\bn_?2 ?= ?#"

_APEX = r"(?:prisma|vertice|refringen\w*|apical|apice|entre (?:sus|las) (?:dos )?caras|caras).{0,40}(?:angulo|de|forman|es|vale).{0,12}#|angulo (?:de refringencia|del (?:prisma|vertice|apice)|apical|diedro).{0,16}#"
_PRISM_OUT = ((r"desde el aire|del aire|en el aire|al aire|\baire\b|^(?!.*(?:rodead|exterior|fuera))", "n0", 1.0, "fuera está el aire (índice 1)"),)
_DOPPLER = r"doppler|(?:ambulancia|sirena|tren|coche|claxon|silbato|foco|emit\w*|observador|fuente|moto).{0,160}(?:hz\b).{0,160}(?:oye|percib|escuch|frecuencia|recibe)|(?:acerca|aleja).{0,120}\bhz\b"
_STILL = r"(?:foco|fuente|sirena|altavoz|campana|ambulancia|bocina|emisor)[^.?]{0,30}(?:quiet|parad|en reposo|fij|inmovil|estacionad)"
_NOT_DOPPLER = r"\bluz\b|galaxia|estrella|radar|murcielago|\beco\b|longitud de onda|antes y despues|refleja|submarino|agua|acerca.*alej|aleja.*acerc|cruza|viento|ambos|los dos"
_HEARD = {"v": r"(?:sonido|propaga).{0,34}#", "f": r"(?:emit|frecuencia|sirena|claxon|silbato|suena|toca|pita|propia|sonido de).{0,34}#", "fo": r"(?:oye|percib|escuch|recibe|mide).{0,34}#"}
_HEARS = {"fo": r"(?:que|a que|con que|la|cual es la) frecuencia(?! (?:propia|emitida|de la sirena|(?:de|es) ?\d))", "f": r"frecuencia (?:propia|emitida|real|con que emite|que emite)"}
_SOUND = (r"^(?!.*velocidad (?:del|de propagacion del) sonido)", "v", 340.0, "la velocidad del sonido en el aire (unos 340 m/s)")

#: cuántas veces mayor sale la imagen y si está derecha: (cómo se dice, aumento)
_SIZES = ((r"doble", 2.0), (r"triple", 3.0), (r"mitad", 0.5), (r"tercera parte", 1 / 3), (r"mismo tamano|igual tamano", 1.0))
_UP, _DOWN = r"\b(?:derecha|virtual)\b", r"\b(?:invertida|real y|pantalla)\b"
_TIMES = tuple((rf"^(?=.*{how}).*{size}", "M", sign * m, f"imagen {'derecha' if sign > 0 else 'invertida'}, {m:.3g} veces el objeto".replace(".", ",")) for how, sign in ((_UP, 1.0), (_DOWN, -1.0)) for size, m in _SIZES)

LIGHT: tuple[tuple[str, str, dict], ...] = (
    ("angulo_limite", r"angulo limite|angulo critico|reflexion total", {
        "cues": {"n1": _N1 + r"|^(?:(?!\bal\b|\by\b|hacia|sobre).)*(?:vidrio|agua|diamante|prisma|liquido|medio).{0,24}#", "n2": _N2, "L": r"(?:limite|critico).{0,14}#"},
        "asks": {"L": r"angulo (?:limite|critico)(?! (?:de|es) ?\d)|a partir de que angulo|(?:que|el) angulo.{0,40}reflexion total", "n1": r"indice de refraccion"},
        "given": tuple((rf"^(?!.*\b(?:al|sobre|hacia)(?: el)? {w}).*\b{w}", "n1", n, say) for w, n, say in _MEDIA if n > 1) + tuple(g for g in _FIRST + _SECOND if g[2] != 1.0 or g[1] == "n2") + ((r"^(?!.*\b(?:hacia|al|a un|y el|y de|revestimiento)\b (?:el |un )?(?:agua|vidrio|medio|liquido|aceite|indice))", "n2", 1.0, "fuera está el aire (índice 1)"),), "never": r"doppler|prisma de|fuente puntual|profundidad"}),
    ("refraccion", r"refract|refraccion|(?:rayo|luz|haz|laser).{0,120}(?:incide|pasa del?)", {
        "cues": {"n1": _N1, "n2": _N2 + r"|(?:vidrio|agua|cristal|diamante|liquido|hielo|aceite) \(?(?:de |con |tiene |cuyo )?(?:indice.{0,20}|n ?= ?)#", "i": r"(?:incid|incidencia|con un angulo|formando).{0,50}#|(?:entra|llega)[^#]{0,60}@ a #|^(?!.*refract\w* .{0,20}#).*#", "r": r"(?:refract|refraccion|se desvia a|dentro).{0,30}#"},
        "asks": {"r": r"angulo (?:de refraccion|refractado|que forma el rayo refractado|de(?:l rayo)? refractado|con (?:el )?que se refracta)|con que angulo (?:se refracta|sale|entra|sigue|se propaga)|que angulo (?:de refraccion|se refracta|forma)", "n2": r"(?:que|el|su|cual es el) indice(?: de refraccion)?(?! (?:de(?: refraccion)?|es) ?\d)", "i": r"angulo de incidencia(?! (?:de|es) ?\d)|con que angulo (?:incide|debe incidir)"},
        "given": _FIRST + _SECOND + ((r"^(?!.*\b(?:desde|procedente|viaja|atraviesa|sale(?! refract)|pasa|medio|aire)\b)(?!.*\b(?:del|por el|en el) (?:agua|vidrio|diamante)).*(?:incide|entra en un)", "n1", 1.0, "viene por el aire (índice 1)"),), "never": r"prisma|lamina|espesor|limite|critico|reflexion total|(?:con|a|de) la superficie (?:de|un)|respecto a la superficie|longitud de onda|velocidad|rendija|lente|brewster|polariz"}),
    ("prisma_limite", r"prisma.{0,300}(?:no (?:emerja|salga|emerge|sale)|reflexion total|a partir del? cual)|(?:reflexion total).{0,200}prisma", {
        "cues": {"n": r"indice.{0,60}#|\bn ?=? ?#", "A": _APEX, "n0": r"(?:exterior|fuera|rodead).{0,40}#"}, "told": ("n0",), "asks": {"im": r"angulo (?:limite |minimo |maximo )?(?:con (?:el )?que|de (?:incidencia|entrada))|(?:que|el) angulo"},
        "given": _PRISM_OUT, "never": r"agua|sumerg|base del prisma|catet|isosceles|rectangul"}),
    ("prisma", r"(?=.*prisma)(?=.*(?:sumerg|dentro del? agua|rodeado (?:de|por) agua))", {      # fuera no hay aire
        "cues": {"n": r"(?:prisma|vidrio|cristal|diamante|plastico|metacrilato)[^#]{0,30}indice[^@#]{0,30}#", "n0": r"(?:agua|liquido|aceite)[^@#]{0,34}#", "A": _APEX, "i": r"(?:incid|incidencia|entra)[^@#]{0,60}#"}, "told": ("i", "x", "de", "e", "s", "t", "n0"),
        "asks": {"e": r"angulo (?:de (?:emergencia|salida)|(?:con (?:el )?que|que) (?:sale|emerge))|con que angulo (?:sale|emerge)", "de": r"desviacion|se desvia", "r1": r"angulo (?:de refraccion )?(?:en|tras|dentro)[^.;]{0,30}(?:primera cara|prisma)"},
        "given": ((r"^(?!.*agua (?:de|con) (?:un )?indice).*\bagua\b", "n0", 1.33, "el índice del agua (1,33)"),), "never": r"desviacion minima|minima desviacion|limite|critico|no (?:emerja|salga)|dispersion|\brojo|\bvioleta|\bazul|catet|isosceles|volumen|bloque|desliza|empuje"}),
    ("prisma", r"prisma", {
        "cues": {"n": r"(?:indice.{0,60}|\bn ?=? ?)#", "A": _APEX, "i": r"(?:incid|incidencia|entra).{0,60}#", "x": r"#.{0,8}\b(?:del?|desde el|desde la) (?:su |la )?(?:vertice|arista)|vertice.{0,20}#(?!°)", "s": r"recorre.{0,30}#", "t": r"tarda.{0,20}#", "n0": r"(?:exterior|fuera|rodead).{0,40}#", "de": r"desvi\w+.{0,20}#", "e": r"(?:emerg|sale|salida).{0,30}#"}, "told": ("i", "x", "de", "e", "s", "t", "n0"),
        "asks": {"e": r"angulo (?:de (?:emergencia|salida|refraccion a la salida)|(?:con (?:el )?que|que) (?:sale|emerge))|con que angulo (?:sale|emerge)|\bemergera|\b(?:sale|saldra) (?:el rayo|la luz)|angulos?[^.;]{0,30}trayectoria", "de": r"desviacion|se desvia", "r1": r"angulo (?:de refraccion )?(?:en|tras|dentro)[^.;]{0,30}(?:primera cara|prisma)|angulos?[^.;]{0,30}trayectoria", "t": r"(?:que|el|cuanto) tiempo|cuanto tarda",
                 "n": r"(?:que|el|su) indice(?: de refraccion)?(?! (?:de(?: refraccion)?|es|vale) ?\d)", "s": r"(?:que|la) distancia.{0,30}(?:dentro|interior)|recorrido"},
        "given": (*_PRISM_OUT, (r"incide (?:perpendicularmente|normalmente)|incidencia normal|(?:perpendicular|normal)(?:mente)? a (?:una|la) (?:primera )?(?:de sus )?cara", "i", 0.0, "entra perpendicular a la cara")),
        "never": r"desviacion minima|minima desviacion|limite|critico|no (?:emerja|salga)|sumerg|agua|dispersion|\brojo|\bvioleta|\bazul|polariz|catet|isosceles|volumen|bloque|desliza"}),
    ("dos_lentes", r"(?:dos|segunda|otra) lentes?|lentes .{0,40}\ba y b\b", {
        "cues": {"f1": r"(?:focal|\bf).{0,30}#|lentes.{0,30}\bde # y", "f2": r"(?:focal|\bf).{0,60}#|lentes.{0,30}\bde @ y (?:de )?#", "L": r"(?:separad|separacion|distan entre|a una distancia una de otra|situad[ao]).{0,16}#(?!.{0,30}(?:objeto|izquierda))|lentes.{0,40}separad.{0,14}#", "y": r"objeto (?:luminoso |vertical )?de (?:tamano )?#(?!.{0,8}de la lente)|#.{0,8}de (?:alto|altura|tamano)",
                 "s1": r"(?:objeto|distancia|situad[ao]|coloca|pone).{0,40}#.{0,16}(?:a la izquierda|delante|de la primera|del sistema)"},
        "asks": {"i2": r"(?:posicion|donde|lugar).{0,40}(?:imagen|se form)|(?:a que distancia).{0,30}imagen", "y2": r"tamano.{0,20} (?:de |de la |tiene la )?(?:imagen|y la posicion)|altura de la imagen", "M": r"aumento"},
        "never": r"divergente|microscopio|telescopio|espejo|pantalla|ocular|objetivo|imagen .{0,12} a \d"}),
    ("lente", r"\blente|dioptria|lupa", {
        "cues": {"D": r"objeto.{0,60} a # (?:a la (?:izquierda|derecha) )?(?:de distancia )?de (?:una|la) pantalla|pantalla.{0,40} a # (?:de(?:l| un| su)? objeto)|(?:objeto y|entre).{0,30}pantalla.{0,30}(?:es de|hay|separad\w+|distan\w*) #", "f": r"(?:focal|distancia focal|\bf'?).{0,14}#|#.{0,8}(?:focal|de distancia focal)|\blente (?:delgada )?(?:con|di)vergente de #(?! de (?:diametro|radio|indice|aumento))", "si": r"(?:imagen|pantalla).{0,50}#(?!.{0,12}(?:de alto|de altura))", "y": r"objeto (?:luminoso |vertical |real )?de #|#.{0,8}de (?:alto|altura|tamano)|(?:mide|altura(?: de)?) #", "s": r"objeto, a # de este|\ba # del objeto,? (?:se )?(?:hay|situa|coloca|pone)\w* (?:una|la) lente|\ba #,? (?:de distancia )?(?:a la (?:izquierda|derecha) |por delante |delante )?(?:de|del centro de|ante) (?:una|la|dicha|esta) (?!imagen|pantalla)|objeto.{0,60} a #|(?:coloca|situa|pone)\w*.{0,20} a #", "P": r"#", "M": r"aumento.{0,10}#"},
        "asks": {"si": r"donde (?:se forma|esta|queda|aparece)|(?:a que distancia|posicion).{0,30}imagen|que posicion", "M": r"\baumento|cuant[oa]s? (?:veces )?aumenta\b", "yi": r"tamano (?:de la|de su|tiene la|tendra la) imagen|(?:altura|tamano) de la imagen|que tamano|como de grande", "P": r"(?:que|la|su) potencia|cuantas dioptrias", "f": r"(?:que|la|su) distancia focal|que focal|la focal", "s": r"(?:donde|puntos|lugares|sitios|posiciones|en que punto)[^.?]{0,60}(?:colocar|poner|situar|coloca|pone|situa)\w*[^.?]{0,12} (?:la|una) lente|a que distancia.{0,40}(?:colocar|poner|situar|objeto)|posicion(?:es)? .{0,20}(?:colocar|objeto|poner|situar)"},
        "given": _TIMES, "never": r"dos lentes|segunda lente|otra lente|sistema|espejo|microscopio|telescopio|ojo|gafas|radios? de curvatura|virtual de|plano ?convexa|camara|separadas?.{0,20}lente|imagen.{0,20} a \S+ ?c?m? del? (?:un |su )?objeto", "turns": ((r"divergente|biconcava|concava", "f"), (r"divergente|biconcava|concava", "P"))}),
    ("doppler", _DOPPLER, {
        "cues": {**_HEARD, "vo": r"#"}, "asks": {**_HEARS, "vo": r"(?:que|a que|con que|la) velocidad.{0,30}(?:mueve|va|acerca|aleja|observador|coche)"},
        "given": (_SOUND, (r".", "vs", 0.0, "el que emite está quieto")), "never": rf"^(?!.*{_STILL}).*|" + _NOT_DOPPLER, "turns": ((r"alej|se aparta|huye", "vo"),)}),
    ("doppler", _DOPPLER, {
        "cues": {**_HEARD, "vs": r"#"}, "asks": {**_HEARS, "vs": r"(?:que|a que|con que|la) velocidad.{0,30}(?:mueve|va|acerca|aleja|tren|ambulancia|coche|foco|fuente)"},
        "given": (_SOUND, (r".", "vo", 0.0, "quien oye está quieto")),
        "never": rf"{_STILL}|(?:observador|oyente|persona|ciclista|peaton|corredor|conductor)[^.?]{{0,40}}(?:acerca|aleja|mueve|corre|viaja|en movimiento|\bva\b|a @)|" + _NOT_DOPPLER, "turns": ((r"alej|se aparta|huye", "vs"),)}),
    ("haz_de_fotones", r"cuantos fotones|numero de fotones|fotones (?:por|cada|emite|que emite)|flujo de fotones|\d fotones(?: s\b|/s| s⁻¹)", {
        "cues": {"n": r"^.*#", "t": r"#", "f": r"frecuencia.{0,14}#"}, "asks": {"n": r"cuantos fotones|numero de fotones", "P": r"(?:que|la|su) potencia(?! (?:de|es) ?\d)", "Et": r"energia (?:recibida|que recibe|total|emitida|que emite)"}, "never": r"electron|celula|metal|ev\b|rendimiento|eficiencia"}),
)

__all__ = ["LIGHT"]
