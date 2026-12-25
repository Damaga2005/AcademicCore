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

_DOPPLER = r"doppler|(?:ambulancia|sirena|tren|coche|claxon|silbato|foco|emit\w*|observador|fuente|moto).{0,160}(?:hz\b).{0,160}(?:oye|percib|escuch|frecuencia|recibe)|(?:acerca|aleja).{0,120}\bhz\b"
_STILL = r"(?:foco|fuente|sirena|altavoz|campana|ambulancia|bocina|emisor)[^.?]{0,30}(?:quiet|parad|en reposo|fij|inmovil|estacionad)"
_NOT_DOPPLER = r"\bluz\b|galaxia|estrella|radar|murcielago|\beco\b|longitud de onda|antes y despues|refleja|submarino|agua|acerca.*alej|aleja.*acerc|cruza|viento|ambos|los dos"
_HEARD = {"v": r"(?:sonido|propaga).{0,34}#", "f": r"(?:emit|frecuencia|sirena|claxon|silbato|suena|toca|pita|propia|sonido de).{0,34}#", "fo": r"(?:oye|percib|escuch|recibe|mide).{0,34}#"}
_HEARS = {"fo": r"(?:que|a que|con que|la|cual es la) frecuencia(?! (?:propia|emitida|de la sirena|(?:de|es) ?\d))", "f": r"frecuencia (?:propia|emitida|real|con que emite|que emite)"}
_SOUND = (r"^(?!.*velocidad (?:del|de propagacion del) sonido)", "v", 340.0, "la velocidad del sonido en el aire (unos 340 m/s)")

LIGHT: tuple[tuple[str, str, dict], ...] = (
    ("angulo_limite", r"angulo limite|angulo critico|reflexion total", {
        "cues": {"n1": _N1 + r"|^(?:(?!\bal\b|\by\b|hacia|sobre).)*(?:vidrio|agua|diamante|prisma|liquido|medio).{0,24}#", "n2": _N2, "L": r"(?:limite|critico).{0,14}#"},
        "asks": {"L": r"angulo (?:limite|critico)(?! (?:de|es) ?\d)|a partir de que angulo|(?:que|el) angulo.{0,40}reflexion total", "n1": r"indice de refraccion"},
        "given": tuple((rf"^(?!.*\b(?:al|sobre|hacia)(?: el)? {w}).*\b{w}", "n1", n, say) for w, n, say in _MEDIA if n > 1) + tuple(g for g in _FIRST + _SECOND if g[2] != 1.0 or g[1] == "n2") + ((r"^(?!.*\b(?:hacia|al|a un|y el|y de|revestimiento)\b (?:el |un )?(?:agua|vidrio|medio|liquido|aceite|indice))", "n2", 1.0, "fuera está el aire (índice 1)"),), "never": r"doppler|prisma de|fuente puntual|profundidad"}),
    ("refraccion", r"refract|refraccion|(?:rayo|luz|haz|laser).{0,120}(?:incide|pasa del?)", {
        "cues": {"n1": _N1, "n2": _N2 + r"|(?:vidrio|agua|cristal|diamante|liquido|hielo|aceite) \(?(?:de |con |tiene |cuyo )?(?:indice.{0,20}|n ?= ?)#", "i": r"(?:incid|incidencia|con un angulo|formando).{0,50}#|^(?!.*refract\w* .{0,20}#).*#", "r": r"(?:refract|refraccion|se desvia a|dentro).{0,30}#"},
        "asks": {"r": r"angulo (?:de refraccion|refractado|que forma el rayo refractado|de(?:l rayo)? refractado|con (?:el )?que se refracta)|con que angulo (?:se refracta|sale|entra|sigue|se propaga)|que angulo (?:de refraccion|se refracta|forma)", "n2": r"(?:que|el|su|cual es el) indice(?: de refraccion)?(?! (?:de(?: refraccion)?|es) ?\d)", "i": r"angulo de incidencia(?! (?:de|es) ?\d)|con que angulo (?:incide|debe incidir)"},
        "given": _FIRST + _SECOND + ((r"^(?!.*\b(?:desde|procedente|viaja|atraviesa|sale|pasa|medio|aire)\b)(?!.*\b(?:del|por el|en el) (?:agua|vidrio|diamante)).*incide", "n1", 1.0, "viene por el aire (índice 1)"),), "never": r"prisma|lamina|espesor|limite|critico|reflexion total|(?:con|a|de) la superficie (?:de|un)|respecto a la superficie|longitud de onda|velocidad|rendija|lente|brewster|polariz"}),
    ("lente", r"\blente|dioptria|lupa", {
        "cues": {"f": r"(?:focal|distancia focal|\bf'?).{0,14}#|#.{0,8}(?:focal|de distancia focal)", "si": r"(?:imagen|pantalla).{0,50}#(?!.{0,12}(?:de alto|de altura))", "y": r"objeto (?:luminoso |vertical |real )?de #|#.{0,8}de (?:alto|altura|tamano)|(?:mide|altura(?: de)?) #", "s": r"\ba #,? (?:de distancia )?(?:a la (?:izquierda|derecha) |por delante |delante )?(?:de|del centro de|ante) (?:una|la|dicha|esta) (?!imagen)|objeto.{0,60} a #|(?:coloca|situa|pone)\w*.{0,20} a #", "P": r"#", "M": r"aumento.{0,10}#"},
        "asks": {"si": r"donde (?:se forma|esta|queda|aparece)|(?:a que distancia|posicion).{0,30}imagen|que posicion", "M": r"\baumento", "yi": r"tamano (?:de la|de su|tiene la|tendra la) imagen|(?:altura|tamano) de la imagen|que tamano|como de grande", "P": r"(?:que|la|su) potencia|cuantas dioptrias", "f": r"(?:que|la|su) distancia focal|que focal|la focal", "s": r"a que distancia.{0,40}(?:colocar|poner|situar|objeto)"},
        "never": r"dos lentes|segunda lente|otra lente|sistema|espejo|microscopio|telescopio|ojo|gafas|radios? de curvatura|virtual de|veces (?:mayor|menor|mas)|plano ?convexa|camara|separad|imagen.{0,20} a \S+ ?c?m? del? (?:un |su )?objeto|objeto.{0,40} de (?:una|la) pantalla|entre el objeto y", "turns": ((r"divergente|biconcava|concava", "f"), (r"divergente|biconcava|concava", "P"))}),
    ("doppler", _DOPPLER, {
        "cues": {**_HEARD, "vo": r"#"}, "asks": {**_HEARS, "vo": r"(?:que|a que|con que|la) velocidad.{0,30}(?:mueve|va|acerca|aleja|observador|coche)"},
        "given": (_SOUND, (r".", "vs", 0.0, "el que emite está quieto")), "never": rf"^(?!.*{_STILL}).*|" + _NOT_DOPPLER, "turns": ((r"alej|se aparta|huye", "vo"),)}),
    ("doppler", _DOPPLER, {
        "cues": {**_HEARD, "vs": r"#"}, "asks": {**_HEARS, "vs": r"(?:que|a que|con que|la) velocidad.{0,30}(?:mueve|va|acerca|aleja|tren|ambulancia|coche|foco|fuente)"},
        "given": (_SOUND, (r".", "vo", 0.0, "quien oye está quieto")),
        "never": rf"{_STILL}|(?:observador|oyente|persona|ciclista|peaton|corredor|conductor)[^.?]{{0,40}}(?:acerca|aleja|mueve|corre|viaja|en movimiento|\bva\b|a @)|" + _NOT_DOPPLER, "turns": ((r"alej|se aparta|huye", "vs"),)}),
    ("haz_de_fotones", r"cuantos fotones|numero de fotones|fotones (?:por|cada|emite|que emite)", {
        "cues": {"n": r"^.*#", "f": r"frecuencia.{0,14}#"}, "asks": {"n": r"cuantos fotones|numero de fotones", "P": r"(?:que|la|su) potencia(?! (?:de|es) ?\d)"}, "never": r"electron|celula|metal|ev\b|energia total|rendimiento|eficiencia"}),
)

__all__ = ["LIGHT"]
