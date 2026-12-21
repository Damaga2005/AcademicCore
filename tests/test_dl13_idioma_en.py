# SPDX-License-Identifier: MIT
"""DL-13: un segundo idioma real, el inglés (``ui/textos_digital_en.py``).

Hasta el corte 22 solo había un idioma «de prueba» (el español entre corchetes), que
demuestra que los textos salen del catálogo pero no que otro idioma funcione de verdad.
Aquí se comprueba con el inglés, traducido a mano clave a clave:

* el catálogo inglés tiene exactamente las claves del español y los mismos campos ``{…}``;
* ningún texto inglés conserva palabras españolas (detector propio: tildes y una lista de
  palabras españolas frecuentes, quitando lo citado «…», el código ``…`` y los términos que
  el usuario escribe como sintaxis, que los lectores solo aceptan en español);
* las mismas ~1 100 llamadas de la auditoría de plantillas, ejecutadas en inglés, no
  dejan palabras españolas en lo que mostraría la interfaz;
* la página entera construida en inglés tampoco, salvo los textos de los componentes
  comunes de la aplicación (fuera de DL-13), contados aparte;
* la variable de entorno ``ACORE_IDIOMA_DIGITAL`` elige el idioma al arrancar la página.

Qué no prueba: la **calidad** de la traducción (que cada frase diga lo mismo que la
española) no se comprueba automáticamente: se revisó a mano y por muestreo; el detector
no ve una palabra española que no esté en su lista ni lleve tilde; y solo mira las salidas
de estas llamadas y de la página recién construida (no todas las ramas del Lab).
"""

from __future__ import annotations

import re
import string

import pytest

from academic_core.ui import textos_digital as TX
from academic_core.ui.textos_digital_en import EN

#: palabras españolas frecuentes que no son inglés (sin «a», «o», «y», «no», «e», «error»,
#: «variable», que también lo son)
ES_PAL = {"de", "del", "la", "las", "el", "los", "que", "con", "una", "uno", "unos", "unas", "para", "por", "sin", "se", "es", "como", "cada", "más", "mas", "está", "esta", "este", "estos", "hay", "puede", "pueden", "entrada", "entradas", "salida", "salidas", "puerta", "puertas", "biestable", "biestables", "red", "redes", "valor", "valores", "fila", "filas", "columna", "columnas", "tabla", "circuito", "estado", "estados", "diseño", "paso", "pasos", "tiempo", "periodo", "retardo", "errores", "número", "numero", "todas", "todos", "ninguna", "ninguno", "otra", "otro", "también", "tambien", "solo", "sólo", "pero", "cuando", "desde", "hasta", "entre", "sobre", "tras", "antes", "después", "despues", "mismo", "misma", "lo", "le", "su", "sus", "ya", "si", "aquí", "aqui", "ver", "elige", "escribe", "falta", "faltan", "tiene", "tienen", "debe", "nombre", "nombres", "función", "funcion", "expresión", "expresion", "resultado", "verificado", "comprobado", "sello"}
#: términos que el usuario escribe tal cual (la sintaxis que leen los motores) y nombres de
#: parámetros JSON: se quedan en español también en inglés
SINTAXIS = {"sí", "asc", "desc", "subida", "bajada", "par", "impar", "alto", "bajo", "rotar", "logico", "aritmetico", "izquierda", "derecha", "binario", "con_signo", "bit_signo", "entradas", "salidas", "reg", "comb", "intervalo", "tabla", "expresion", "circuito", "cero", "signo", "habilitación", "registrada", "modo", "sentido", "estilo", "activo", "reloj_global", "parar", "saltar", "fila", "forma", "tipos", "años", "incertidumbre", "metaestabilidad", "ventana", "laxa", "retardo_de", "notacion", "calculadora", "valores", "formato", "texto", "csv", "paso"}
ACENTO = re.compile(r"[áéíóúñ¿¡ÁÉÍÓÚÑ]")
#: lo que no se mira: un nombre propio, lo citado, el código y los campos
QUITAR = re.compile(r"De Morgan|«[^»]*»|``[^`]*``|`[^`]*`|\{[^{}]*\}")


def _vocabulario_es() -> set[str]:
    from test_dl13_vocabulario_es import _vocabulario
    return set(_vocabulario()["espanol"])


#: todas las palabras españolas del catálogo (oráculo ``wordfreq``, corte 24)
VOC_ES = _vocabulario_es()


def restos(texto: str) -> list[str]:
    """Palabras españolas que quedan en ``texto``: las de la lista fija, las que llevan tilde
    y, desde el corte 24, cualquiera del vocabulario español del catálogo."""
    from test_dl13_vocabulario_es import palabras
    fijas = _restos_fijos(texto)
    return fijas + [p for p in palabras(texto) if p.lower() in VOC_ES and not p.isupper()
                    and p not in SINTAXIS and p not in fijas]


def _restos_fijos(texto: str) -> list[str]:
    """Palabras españolas de la lista fija (o con tilde) que quedan en ``texto``."""
    # palabras enteras: un trozo pegado a cifras («0de6» en un resumen hexadecimal) no es
    # una palabra
    pal = [p for p in re.findall(r"[\wáéíóúñÁÉÍÓÚÑ¿¡]+", QUITAR.sub(" ", texto))
           if not re.search(r"\d", p)]
    return [p for p in pal if p not in SINTAXIS and not p.isupper()
            and (p.lower() in ES_PAL or ACENTO.search(p))]


def _campos(x: str) -> list[str]:
    return sorted(f for _, f, _, _ in string.Formatter().parse(x) if f is not None)


@pytest.fixture
def en():
    TX.usar("en")
    try:
        yield
    finally:
        TX.usar("es")


def test_mismas_claves_y_mismos_campos():
    assert set(EN) == set(TX.ES)
    assert not TX.faltan("en")
    distintos = [k for k in TX.ES if _campos(TX.ES[k]) != _campos(EN[k])]
    assert not distintos, distintos[:20]
    assert all(v.strip() or not TX.ES[k].strip() for k, v in EN.items())


def test_el_detector_ve_el_espanol():
    """Independiente del catálogo: frases españolas sí se detectan; inglesas no."""
    assert _restos_fijos("la tabla de verdad") == ["la", "de"]
    assert restos("la tabla de verdad") == ["la", "de", "verdad"]   # «tabla»: sintaxis
    assert restos("Función mínima") == ["Función", "mínima"]
    assert restos("the truth table of «circuito»") == []
    assert restos("asynchronous: sí or no") == []
    assert restos("digest 065718a80de69042") == []


def test_ningun_texto_ingles_tiene_palabras_espanolas():
    malos = {k: restos(v) for k, v in EN.items() if restos(v)}
    assert not malos, list(malos.items())[:20]


def test_casi_todo_esta_traducido():
    """Lo que queda igual que en español son símbolos, siglas y nombres propios: sin
    palabras españolas (lo comprueba la prueba anterior) y una fracción pequeña."""
    iguales = [k for k in EN if EN[k] == TX.ES[k] and re.search(r"[a-z]{3}", EN[k])]
    print(f"\n{len(iguales)} de {len(EN)} iguales al español (con palabras): {iguales[:15]}")
    assert len(iguales) < 0.03 * len(EN)


def test_ingles_en_uso(en):
    assert TX.idioma() == "en"
    assert TX.t("pestana.karnaugh") == "Karnaugh and synthesis"
    assert TX.tr("Mínimo de literales") == "Fewest literals"
    from academic_core.domain.digital.boolean import parse as P
    with pytest.raises(Exception) as e:
        P.parse_expr("A+")
    assert TX.error(e.value) == "an operand is missing after «+» (position 2)"


def test_la_variable_de_entorno_elige_el_idioma(monkeypatch):
    try:
        monkeypatch.setenv(TX.VARIABLE_IDIOMA, "EN")
        assert TX.usar_el_del_entorno() == "en"
        TX.usar("es")
        monkeypatch.setenv(TX.VARIABLE_IDIOMA, "klingon")
        assert TX.usar_el_del_entorno() == "es"
        monkeypatch.delenv(TX.VARIABLE_IDIOMA)
        assert TX.usar_el_del_entorno() == "es"
    finally:
        TX.usar("es")


# -- las salidas de la auditoría de plantillas, en inglés -------------------------------------

def _textos(x, d=0):
    """Los textos visibles de un resultado, como los escribe la interfaz."""
    import dataclasses

    from academic_core.domain.digital import mensajes as MM
    if d > 8:
        return
    if isinstance(x, (MM.Mensaje, MM.Compuesto, MM.Capital, MM.Tabla, MM.Lista, MM.Nombre,
                      MM.Cientifico, MM.NombreEnMinusculas, MM.Recorte)):
        yield TX.mensaje(x)
    elif isinstance(x, str):
        yield TX.tr(x) if x in TX.ES.values() else x
    elif isinstance(x, BaseException):
        if not isinstance(x, (TypeError, AttributeError, KeyError, IndexError, NameError,
                              AssertionError, RecursionError, UnboundLocalError)) \
                and not (isinstance(x, ValueError) and type(x).__module__ == "builtins"):
            yield TX.error(x)
    elif dataclasses.is_dataclass(x) and not isinstance(x, type):
        for f in dataclasses.fields(x):
            if f.name not in CAMPOS_INTERNOS:
                yield from _textos(getattr(x, f.name), d + 1)
    elif isinstance(x, dict):
        for v in x.values():
            yield from _textos(v, d + 1)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _textos(v, d + 1)
    elif hasattr(x, "explicacion") and callable(x.explicacion):
        try:
            yield from _textos(x.explicacion(), d + 1)
        except Exception as e:  # noqa: BLE001 - la excepción también se mira
            yield from _textos(e, d + 1)


@pytest.fixture(scope="module")
def salidas_en():
    import test_dl13_auditoria_plantillas as A
    TX.usar("en")
    vistos: list[tuple[str, str]] = []
    try:
        def run(nombre, f):
            try:
                r = f()
            except Exception as e:  # noqa: BLE001 - la excepción también se mira
                r = e
            if hasattr(r, "texto") and hasattr(r, "traza"):
                r = r.texto
            for t in _textos(r):
                if nombre.startswith("fich."):      # fuera el marcado
                    t = re.sub(r"<[^>]*>|\\[A-Za-z]+\*?", " ", t)
                vistos.extend((nombre, linea) for linea in t.splitlines() if linea.strip())
        for casos in (A._casos_dominio, A._casos_por_que, A._casos_salidas):
            casos(run)
        yield vistos
    finally:
        TX.usar("es")


#: campos de los resultados que son identificadores y la interfaz no muestra como texto: la
#: gravedad de un hallazgo se ve como símbolo (✘ ! ·), el criterio de coste por la etiqueta
#: del desplegable, la ley por su nombre (``ley.nombre``, con plantilla; su ``id`` y su
#: ``familia`` no se muestran en la página digital)
CAMPOS_INTERNOS = {"gravedad", "criterio", "id", "familia", "certificado_por"}

#: líneas que son código o datos y no se traducen, con su motivo
CODIGO = (
    # la firma Python del constructor MSI (parámetros = claves del JSON que se escriben)
    (re.compile(r"^msi\.ayuda\."), re.compile(r"^Parameters: \(")),
    # lista de identificadores de tipo de ejercicio que se escriben tal cual
    (re.compile(r"^gen\["), re.compile(r"^template '\w+': [\w, ]+$")),
    # nombre de un ejemplo de la galería (identificador del circuito)
    (re.compile(r"^fich\.informe\."), re.compile(r"^\s*[\w]+(-[\w]+)+\s*$")),
    # nombre del parámetro del JSON del elemento (``flanco``)
    (re.compile(r"^(drc|esq)\["), re.compile(r"^DFF with invalid flanco$")),
)


def _es_codigo(nombre: str, linea: str) -> bool:
    return any(n.search(nombre) and t.search(linea) for n, t in CODIGO)


def test_las_salidas_en_ingles_no_dejan_espanol(salidas_en):
    print(f"\n{len(salidas_en)} líneas visibles en inglés")
    assert len(salidas_en) > 25_000
    malos = [(n, sorted(set(restos(t))), t[:120]) for n, t in salidas_en
             if restos(t) and not _es_codigo(n, t)]
    assert not malos, malos[:25]


# -- la página entera en inglés ---------------------------------------------------------------

#: textos de componentes comunes de la aplicación (``ui/workspace.py``) que siguen en español
#: en la página en inglés: desde el corte 24, ninguno (la página los pone en su idioma)
COMUNES: set[str] = set()


def test_la_pagina_entera_en_ingles(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv(TX.VARIABLE_IDIOMA, "en")
    from PySide6.QtWidgets import QAbstractButton
    from test_dl13_accesibilidad_idioma import textos_visibles

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    try:
        core = AcademicApp(Settings.load())
        core.settings.ensure_dirs()
        p = LogicAnalyzerPanel(core)
        assert TX.idioma() == "en"
        vistos = {t for _, t in textos_visibles(p)}
        for b in p.findChildren(QAbstractButton):      # y los menús de los botones
            for a in (b.menu().actions() if callable(getattr(b, "menu", None)) and b.menu() else ()):
                vistos.add(a.text())
                vistos |= {x.text() for x in (a.menu().actions() if a.menu() else ())}
        vistos.discard("")
        p.close()
    finally:
        TX.usar("es")
    malos = sorted((t[:100], restos(t)) for t in vistos if restos(t) and t not in COMUNES)
    print(f"\n{len(vistos)} textos visibles en inglés")
    assert len(vistos) > 500
    assert not malos, malos[:30]
    assert {t for t in vistos if restos(t)} == COMUNES
