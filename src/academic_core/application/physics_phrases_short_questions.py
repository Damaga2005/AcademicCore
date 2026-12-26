# SPDX-License-Identifier: MIT
"""Preguntas de una línea: «¿qué energía equivale a 1 g de materia?», «un barco de 50 toneladas flota», «sale 5 s después». Mismas reglas que ``physics_phrases_topics``."""

from __future__ import annotations

_YEARS = r"(?:pasan?|transcurren?|han pasado|dura|tarda)"

SHORT_QUESTIONS: tuple[tuple[str, str, dict], ...] = (
    ("relatividad", r"(?=.*\benergia)(?=.*\b(?:equivalen?|equivalente|corresponden?|contienen?|hay en|encierra)\b)(?=.*\b(?:masa|materia)\b)", {
        "cues": {"m": r"#"}, "asks": {"E0": r"energia"}, "never": r"proton|electron|neutron|nucleo|atomo|enlace|defecto|reaccion|fision|fusion|velocidad|0?[.,]\d+ ?c\b|\bu\b|cinetica|calor|combustible|gasolina|central"}),
    ("relatividad", rf"(?=.*\d ?c\b)(?=.*\bnave\b)(?=.*{_YEARS})(?=.*\ben la (?:tierra|nave)\b)", {
        "cues": {"b": r"#", "t0": rf"(?:en la nave|a bordo|para (?:el|la) astronauta)[^@#]{{0,24}}{_YEARS} #|{_YEARS} #[^@#]{{0,12}}(?:en la nave|a bordo)", "t": rf"en la tierra[^@#]{{0,24}}{_YEARS} #|{_YEARS} #[^@#]{{0,12}}en la tierra"},
        "asks": {"t": rf"cuant[oa]s? (?:tiempo |anos |dias |horas |minutos )?(?:han )?{_YEARS} (?:[a-z]+ )?en la tierra", "t0": rf"cuant[oa]s? (?:tiempo |anos |dias |horas |minutos )?(?:han )?{_YEARS} (?:[a-z]+ )?(?:en la nave|a bordo)"},
        "never": r"distancia|estrella|anos luz|ida y vuelta|longitud|otra nave"}),
    ("atravesar_y_frenar", r"(?=.*\b(?:bala|proyectil|flecha)\b)(?=.*\batraviesa)(?=.*\bsale)(?=.*\benergia)", {
        "cues": {"m": r"#", "v0": r"^[^@#]*(?:@[^@#]*)?#(?!.*^.*sale)|a # (?:atraviesa|entra|llega)", "v": r"sale[^@#]{0,24}#", "d": r"#", "F": r"$^", "t": r"$^", "a": r"$^"}, "asks": {"W": r"energia"}, "never": r"calor|temperatura|bloque de|pendulo"}),
    ("calor", r"(?=.*\bcalor\b)(?=.*(?:produce|desprende|genera|da|libera))(?=.*\d ?k?w\b)(?=.*(?:hornillo|estufa|calefactor|calentador|radiador|plancha|horno|brasero|resistencia electrica))", {
        "cues": {"P": r"#", "t": r"#"}, "asks": {"Q": r"calor"}, "never": r"agua|°c|rendimiento|ω|ohm|voltio|\d ?v\b|\d ?a\b|masa|kwh|cuesta|euro"}),
    ("flujo_magnetico", r"(?=.*\bespira)(?=.*\bflujo\b)(?=.*\bcampo\b)(?!.*(?:°|angulo|perpendicular|paralel|normal|inclinad))", {
        "cues": {"B": r"#", "S": r"#", "l": r"(?:lado|cuadrad\w)[^@#]{0,14}#|#[^@#]{0,10}de lado", "r": r"radio[^@#]{0,10}#|#[^@#]{0,10}de radio", "N": r"$^"}, "asks": {"F": r"\bflujo"},
        "given": ((r"^(?!.*\d+ (?:espiras|vueltas))", "N", 1.0, "una sola espira"), (r"", "th", 0.0, "no se dice el ángulo: se toma el campo perpendicular a la espira")),
        "never": r"varia|cambia|induc|gira|fem\b|electromotriz|hilo|solenoide|corriente|aumenta|disminuye|se anula|electric|espiras|\be ?\^|sen\(|cos\("}),
    ("orbita", r"(?=.*\b(?:planeta|cometa|asteroide|mercurio|venus|la tierra|marte|jupiter|saturno|urano|neptuno)\b)(?=.*\d ?(?:ua|unidades astronomicas)\b[^.?]{0,8}\bsol\b)", {
        "cues": {"r": r"#", "T": r"$^", "v": r"$^", "h": r"$^", "R": r"$^", "rs": r"$^"}, "asks": {"T": r"\bperiodo|cuanto (?:tiempo )?tarda|cuanto dura (?:un|su) ano|cuantos anos", "v": r"velocidad"},
        "given": ((r"", "M", 1.989e30, "la masa del Sol"),), "never": r"masa|elipti|perihelio|afelio|luz|satelite|excentric"}),
    ("densidad", r"(?=.*\b(?:barco|buque|barca|submarino|yate|balsa)\b)(?=.*\b(?:flota|flotando)\b)(?=.*(?:que|cuant[oa]s?) (?:volumen|litros|metros cubicos))(?=.*(?:desaloja|desplaza))", {
        "cues": {"m": r"#", "rho": r"densidad[^@#]{0,20}#"}, "asks": {"V": r"volumen|litros|metros cubicos"},
        "given": ((r"\bmar\b|agua salada|oceano", "rho", 1025.0, "al flotar desaloja su propio peso de agua; la del mar, unos 1025 kg/m³"), (r"^(?!.*(?:\bmar\b|salada|oceano))", "rho", 1000.0, "al flotar desaloja su propio peso de agua, de 1000 kg/m³")), "never": r"empuje|carga|hunde|lastre"}),
    ("alcanzar_al_que_salio_antes", r"(?=.*\balcanz)(?=.*(?:sale|salen|parte|arranca|empieza)\b[^.]{0,30}@? ?(?:despues|mas tarde))", {
        "cues": {"v1": r"^[^@#]*#", "v2": r"(?:otro|otra|segund[oa]|despues|mas tarde|policia|persigue)[^#]{0,40}#(?!\s*(?:despues|mas tarde))", "t0": r"#[^@#]{0,3}(?:despues|mas tarde)", "t2": r"$^", "t1": r"$^", "x": r"$^"},
        "asks": {"t2": r"cuando|cuanto (?:tiempo )?(?:tarda|tardara)|que tiempo", "x": r"(?:que|a que) distancia|donde|cuantos (?:metros|kilometros|km)"},
        "never": r"aceler|fren|reposo|parad|°|angulo|altura|sentido contrario|hacia el otro|sale(?:n)? a las|a que hora|de ventaja|por delante|detras"}),
)

__all__ = ["SHORT_QUESTIONS"]
