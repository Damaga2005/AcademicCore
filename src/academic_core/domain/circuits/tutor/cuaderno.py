# SPDX-License-Identifier: MIT
"""CI-14 (§16.7): el cuaderno del alumno y su exportación.

«Cada resolución se puede guardar como cuaderno (enunciado, esquema, pasos, resultados y notas del
alumno) y exportar a PDF/Markdown/DOCX. La exportación incluye las convenciones declaradas
(Anexo C) en cabecera.» El cuaderno es un ``Document`` de ``documents/`` (el mismo AST del informe
de práctica), así que Markdown, HTML, LaTeX y DOCX salen del mismo contenido. El PDF lo escribe la
UI desde el HTML (``ui/informe_pdf``), igual que el informe de práctica.

Las convenciones que el enunciado **no** declara se muestran como **supuestas** con el valor por
defecto del Anexo C (§C «Si el enunciado no la declara»); nunca se omiten.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from academic_core.documents import ast as A
from academic_core.domain.circuits.tutor import honestidad as HO
from academic_core.domain.circuits.tutor import niveles as NV
from academic_core.domain.circuits.tutor.explicable import Explicable

MAX_NOTAS = 20_000
MAX_ENUNCIADO = 20_000
FORMATOS = ("md", "html", "latex", "docx")

#: Anexo C, columna «por defecto» (las que valen para cualquier resolución)
CONVENCIONES_POR_DEFECTO = (
    ("amplitud", "pico en circuitos y fasores; eficaz en potencia"),
    ("fasor", "e^{+jωt}"),
    ("referencia de fase", "coseno"),
    ("dB", "20·log para amplitud, 10·log para potencia"),
    ("signo de potencia", "convención pasiva (absorbida +)"),
    ("temperatura", "300 K"),
    ("constantes", "las del enunciado primero; si no, CODATA 2018 / SI 2019"),
)


class CuadernoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Cuaderno:
    titulo: str
    enunciado: str
    esquema: str                 # netlist SPICE o circuits/1 como texto ("" si no hay)
    nivel: str
    explicacion: str             # texto verificado (o traza cruda marcada)
    sello: str
    resultados: tuple            # ((nombre, mostrar), …)
    hipotesis: tuple             # ((texto, estado), …)
    convenciones: tuple          # ((clave, valor, declarada: bool), …)
    notas: str
    digest_traza: str
    verificado_cifras: bool
    diferencias: tuple = ()      # Anexo C: texto de cada «convención cambiada → qué cambia»

    @property
    def digest(self) -> str:
        partes = [self.titulo, self.enunciado, self.esquema, self.nivel, self.explicacion, self.sello,
                  self.notas, self.digest_traza] + [f"{n}={v}" for n, v in self.resultados]
        partes += [f"{k}={v}/{d}" for k, v, d in self.convenciones]
        partes += [f"dif={t}" for t in self.diferencias]
        return hashlib.sha256("\n".join(partes).encode()).hexdigest()[:16]


def crea(e: Explicable, *, titulo: str = "", enunciado: str = "", esquema: str = "",
         nivel: str = "pasos", notas: str = "", convenciones=(), diferencias=()) -> Cuaderno:
    """Un cuaderno de la resolución ``e``. Las ``convenciones`` declaradas (par clave-valor)
    prevalecen sobre las del motor y sobre las de por defecto; las que falten van como supuestas.
    ``diferencias``: los textos de ``modos.cambia_convencion`` (qué cambia al cambiar una
    convención, recalculado por el motor), que se exportan en su sección."""
    for nombre, t, lim in (("titulo", titulo, 200), ("enunciado", enunciado, MAX_ENUNCIADO),
                           ("notas", notas, MAX_NOTAS), ("esquema", esquema, 200_000)):
        if not isinstance(t, str) or len(t) > lim:
            raise CuadernoInvalido(f"{nombre}: texto de hasta {lim} caracteres")
    if isinstance(diferencias, str) or not all(isinstance(t, str) and len(t) <= MAX_NOTAS for t in diferencias) \
            or len(tuple(diferencias)) > 50:
        raise CuadernoInvalido("diferencias: hasta 50 textos")
    ex = NV.explica(e, nivel)
    declaradas = {str(k).lower(): str(v) for k, v in tuple(e.convenciones) + tuple(convenciones)}
    conv = [(k, v, True) for k, v in declaradas.items()]
    for k, v in CONVENCIONES_POR_DEFECTO:
        if k.lower() not in declaradas:
            conv.append((k, v, False))
    res = tuple((r.nombre, r.mostrar) for r in e.resultados if r.mostrar)
    return Cuaderno(titulo.strip() or e.titulo, enunciado.strip(), esquema, nivel, ex.texto, ex.sello,
                    res, HO.hipotesis_visibles(e), tuple(conv), notas.strip(), e.digest, ex.verificado_cifras,
                    tuple(diferencias))


# -- documento -----------------------------------------------------------------------------

def _parrafos(texto: str) -> list:
    bloques = [b.strip() for b in re.split(r"\n\s*\n", texto or "") if b.strip()]
    return [A.paragraph([A.text(b)]) for b in bloques] or [A.paragraph([A.text("…")])]


def _seccion(titulo: str, *hijos):
    return A.section(titulo, list(hijos))


def a_documento(c: Cuaderno) -> A.Document:
    """El cuaderno como ``Document``. Orden fijo: título, **convenciones** (cabecera), enunciado,
    esquema, explicación (con su sello), hipótesis, resultados y notas del alumno."""
    filas_conv = [A.table_row([A.table_cell([A.text(k)]), A.table_cell([A.text(v)]),
                               A.table_cell([A.text("declarada" if d else "supuesta (por defecto)")])])
                  for k, v, d in c.convenciones]
    hijos = [
        A.heading(1, [A.text(c.titulo)]),
        _seccion("Convenciones declaradas", A.table(
            A.table_row([A.table_cell([A.text("Convención")], header=True),
                         A.table_cell([A.text("Valor")], header=True),
                         A.table_cell([A.text("Estado")], header=True)]), filas_conv)),
        _seccion("Enunciado", *_parrafos(c.enunciado)),
    ]
    if c.esquema:
        hijos.append(_seccion("Esquema", A.code_block(c.esquema, "spice")))
    hijos.append(_seccion(f"Resolución (nivel: {c.nivel})", *_parrafos(c.explicacion)))
    if not c.verificado_cifras:
        hijos.append(_seccion("Aviso", A.paragraph([A.text(
            "El texto de la explicación no pasó el verificador de cifras y se muestra la traza cruda.")])))
    if c.hipotesis:
        hijos.append(_seccion("Hipótesis", A.bullet_list(
            [A.list_item([A.paragraph([A.text(f"{t} [{e}]")])]) for t, e in c.hipotesis])))
    if c.resultados:
        hijos.append(_seccion("Resultados", A.table(
            A.table_row([A.table_cell([A.text("Magnitud")], header=True),
                         A.table_cell([A.text("Valor")], header=True)]),
            [A.table_row([A.table_cell([A.text(n)]), A.table_cell([A.text(v)])]) for n, v in c.resultados])))
    if c.diferencias:
        hijos.append(_seccion("Cambio de convención (recalculado por el motor)", A.bullet_list(
            [A.list_item([A.paragraph([A.text(t)])]) for t in c.diferencias])))
    hijos.append(_seccion("Notas del alumno", *_parrafos(c.notas)))
    doc = A.Document(A.Metadata(title=c.titulo, origin="circuit:cuaderno"),
                     ({"parser": "circuits", "version": "16.7"},), tuple(hijos))
    A.validate(doc)
    return doc


def exporta(c: Cuaderno, formato: str = "md"):
    """``md``/``html``/``latex`` → ``str``; ``docx`` → ``bytes``. El PDF lo escribe la UI desde el
    HTML. Un formato desconocido se rehúsa."""
    if formato not in FORMATOS:
        raise CuadernoInvalido(f"formato {formato!r}; los formatos son {', '.join(FORMATOS)} "
                               "(el PDF lo escribe la interfaz desde el HTML)")
    doc = a_documento(c)
    if formato == "docx":
        from academic_core.documents import render_docx
        return render_docx.render(doc)
    from academic_core.domain.circuits.circuits.salidas import render_informe
    return render_informe(doc, formato)
