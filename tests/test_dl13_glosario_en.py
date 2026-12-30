"""DL-13 corte 24: coherencia mecánica de la traducción inglesa.

Dos comprobaciones sobre TODO el catálogo (no una muestra):

1. Glosario: si la entrada española usa un término técnico de la tabla
   ``GLOSARIO`` (fuera de citas «…», código y campos ``{…}``), la inglesa
   debe usar su traducción fijada. Las excepciones están listadas una a
   una con el motivo (``EXCEPCIONES``) y la prueba falla si sobra o falta
   alguna, para que no crezcan en silencio.
2. Forma: el mismo número de citas «…» y de llaves ``{``/``}`` en las dos
   lenguas (los campos y los nombres de mando no se pierden al traducir).

Límite: esto mide coherencia de términos y de forma, no la calidad ni la
naturalidad del inglés; no sustituye a una revisión por una persona
nativa, que no se ha hecho.
"""

from __future__ import annotations

import re

from academic_core.ui import textos_digital as TX

GLOSARIO = {
    r"\bbiestables?\b": r"flip-flops?|bistable",
    r"\bminitérminos?\b": r"minterms?",
    r"\bmaxitérminos?\b": r"maxterms?",
    r"\bacarreos?\b": r"carr(y|ies)",
    r"\bindiferentes?\b": r"don't[- ]cares?|indifferent",
    r"\bretardos?\b": r"delays?",
    r"\bpuertas?\b": r"gates?",
    r"\bsondas?\b": r"probes?",
    r"\bflancos?\b": r"edges?",
    r"\bregistros?\b": r"registers?|records?|log",
    r"\bcontador(es)?\b": r"counters?",
    r"\bdecodificador(es)?\b": r"decoders?",
    r"\bcodificador(es)?\b": r"encoders?",
    r"\bmultiplexor(es)?\b": r"multiplexers?|mux",
    r"\bsumador(es)?\b": r"adders?",
    r"\bimplicantes? primos?\b": r"prime implicants?",
    r"\btabla de verdad\b": r"truth[- ]table",
    r"\bmapa de karnaugh\b": r"karnaugh map",
    r"\bsuma de productos\b": r"sum of products",
    r"\bproducto de sumas\b": r"product of sums",
    r"\breloj\b": r"clock|clk",
    r"\bdesbordamiento\b": r"overflow",
    r"\bcomplemento a 2\b": r"two's complement",
    r"\bcomplemento a 1\b": r"ones' complement",
    r"\bredondeo\b": r"round",
    r"\bmetaestabilidad\b": r"metastab",
    r"\bsincronizador(es)?\b": r"synchroni[sz]er",
    r"\bestados?\b": r"states?|status",
    r"\bsalidas?\b": r"outputs?",
    r"\bentradas?\b": r"inputs?|entr(y|ies)",
    r"\bcircuitos?\b": r"circuits?",
    r"\bexpresi(ón|ones)\b": r"expressions?",
    r"\bverificad[oa]s?\b": r"verified",
    r"\bequivalentes?\b": r"equivalent",
    r"\bcoma fija\b": r"fixed[- ]point",
    r"\bmáquinas? de estados\b": r"state machines?|fsm",
    r"\btransici(ón|ones)\b": r"transitions?",
    r"\bcaptura\b": r"captur",
    r"\btraza\b": r"trace",
    r"\bley(es)?\b": r"laws?",
    r"\bpasos?\b": r"steps?",
    r"\bejercicios?\b": r"exercises?",
    r"\bproyectos?\b": r"projects?",
    r"\bversi(ón|ones)\b": r"versions?",
    r"\bperiodos?\b": r"periods?",
    r"\bfrecuencias?\b": r"frequenc",
    r"\briesgos?\b": r"hazards?|risks?",
    r"\bcarreras?\b": r"races?",
    r"\bsimplificaci(ón|ones)\b": r"simplif",
    r"\bsíntesis\b": r"synthes",
    r"\bmemorias?\b": r"memor",
    r"\bbancos? de pruebas\b": r"test ?bench",
}

#: (término, clave) → motivo. Revisadas a mano una a una.
EXCEPCIONES = {
    (r"\bsalidas?\b", "mensaje.app.seq.t.e.no_se_entiende_red"):
        "«salidas:» es palabra clave del formato de red, se deja tal cual",
    (r"\bentradas?\b", "mensaje.app.seq.t.e.no_se_entiende_red"):
        "«entradas:» es palabra clave del formato de red, se deja tal cual",
    (r"\bsalidas?\b", "mensaje.ent.v"): "acarreo de salida → carry out",
    (r"\bsalidas?\b", "mensaje.dd.msi.doc.ADDSUB"): "acarreo de salida → carry out",
    (r"\bentradas?\b", "mensaje.dd.msi.doc.CLA"): "acarreo de entrada → carry in",
    (r"\bentradas?\b", "mensaje.dd.msi.doc.BOOTH"): "acarreo de entrada → carry in",
    (r"\bcoma fija\b", "dominio.calc.coma_fija_y_flotante"):
        "«Coma fija y flotante» → «Fixed and floating point»",
    (r"\bcaptura\b", "mensaje.app.seq.b.me.captura"):
        "captura de unos → ones catching (término del manual)",
    (r"\bpasos?\b", "mensaje.dl.red_cmos.t02"):
        "NMOS de paso → pass NMOS (transistor de paso, no paso de procedimiento)",
    (r"\bpasos?\b", "mensaje.dl.red_cmos.t03"):
        "PMOS de paso → pass PMOS (transistor de paso, no paso de procedimiento)",
    (r"\bpasos?\b", "mensaje.dl.red_cmos.t06"):
        "transistor de paso → pass transistor (no paso de procedimiento)",
    (r"\btraza\b", "mensaje.dl.ej_graf.t17"):
        "verbo «traza» (dibujar gráfica) → plot (no trace de simulación)",
}

#: Claves cuya forma difiere a propósito entre lenguas.
FORMA_DISTINTA = {
    "mensaje.fpl.e.tipo": "en inglés el nombre del campo «tipo» va citado "
    "porque es sintaxis española dentro de una frase inglesa",
}

_FUERA = re.compile(r"«[^»]*»|`[^`]*`|\{[^}]*\}")


def _discrepancias() -> set[tuple[str, str]]:
    en = TX.TEXTOS["en"]
    malas = set()
    for clave, es in TX.ES.items():
        texto_es = _FUERA.sub(" ", es).lower()
        texto_en = en[clave].lower()
        for patron_es, patron_en in GLOSARIO.items():
            if re.search(patron_es, texto_es) and not re.search(patron_en, texto_en):
                malas.add((patron_es, clave))
    return malas


def test_el_glosario_se_respeta_en_todo_el_catalogo() -> None:
    malas = _discrepancias()
    nuevas = malas - set(EXCEPCIONES)
    assert not nuevas, sorted(nuevas)


def test_no_sobran_excepciones_del_glosario() -> None:
    sobran = set(EXCEPCIONES) - _discrepancias()
    assert not sobran, sorted(sobran)


def test_el_glosario_si_se_usa() -> None:
    # control: cada término del glosario aparece en el catálogo español
    texto = " ".join(_FUERA.sub(" ", v).lower() for v in TX.ES.values())
    sin_uso = [p for p in GLOSARIO if not re.search(p, texto)]
    assert not sin_uso, sin_uso


def test_el_detector_de_glosario_detecta_un_fallo() -> None:
    # mutación: una traducción que pierde el término se detecta
    es = _FUERA.sub(" ", "el biestable cambia con el flanco").lower()
    en = "the bistable changes on the slope"
    fallos = [p for p, q in GLOSARIO.items() if re.search(p, es) and not re.search(q, en)]
    assert fallos == [r"\bflancos?\b"]


def test_misma_forma_en_las_dos_lenguas() -> None:
    en = TX.TEXTOS["en"]
    distintas = {
        k for k, v in TX.ES.items()
        if v.count("«") != en[k].count("«")
        or v.count("»") != en[k].count("»")
        or v.count("{") != en[k].count("{")
        or v.count("}") != en[k].count("}")
    }
    assert distintas == set(FORMA_DISTINTA)
