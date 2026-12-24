# SPDX-License-Identifier: MIT
"""Salidas e informes del editor (CI-4 §7.9): BOM, netlist jerárquico e informe.

Tres vistas de texto del mismo `Circuit` —el modelo canónico, P8—:

- la **lista de materiales** (BOM): las piezas agrupadas por tipo, valor y unidad,
  con sus referencias ordenadas y su cuenta; se puede pedir **aplanada** (las
  piezas de dentro de los bloques en lugar del bloque) pasando la biblioteca;
- el **netlist con jerarquía**: el de arriba más un `.subckt` por cada hoja
  alcanzable (las hojas de las hojas incluidas), listo para leer o exportar;
- el **informe de práctica**: un `Document` de `documents/` (enunciado,
  componentes, netlist, hipótesis, pasos de transformación, resultados,
  comparación teoría–simulación–medida y notas) que :func:`render_informe`
  pasa a Markdown, HTML o LaTeX.

Todo son funciones puras: nada de estado global, nada de E/S. La biblioteca de
hojas (`{nombre: SubSheet}`) entra como argumento.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from academic_core.documents import ast as A
from academic_core.domain.circuits.circuit import BLOCK, Circuit
from academic_core.domain.circuits.circuits.bloques import (
    SubSheet, aplanar, subckt_text,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

__all__ = ["BomRow", "a_ascii", "bom", "bom_csv", "netlist_de_informe", "netlist_jerarquico",
           "informe_practica", "render_informe"]


@dataclass(frozen=True)
class BomRow:
    """Una línea de la lista de materiales: un tipo con un valor, y sus refs."""

    tipo: str
    valor: str
    unidad: str
    referencias: tuple[str, ...]

    @property
    def cantidad(self) -> int:
        return len(self.referencias)

    def as_row(self) -> tuple[str, str, str, int, str]:
        return (self.tipo, self.valor, self.unidad, self.cantidad,
                ", ".join(self.referencias))


# -- lista de materiales (BOM) ---------------------------------------------------------
def bom(circuito: Circuit, biblioteca: dict[str, SubSheet] | None = None, *,
        aplanar_jerarquia: bool = False) -> list[BomRow]:
    """Las piezas agrupadas por tipo, valor y unidad, con sus referencias.

    Con ``aplanar_jerarquia`` cada bloque se sustituye por su hoja (y las de
    dentro), así que la lista lleva las piezas reales y no el bloque; hace falta
    la ``biblioteca``. Sin aplanar, un bloque aparece como una línea ``X`` con
    el nombre de su hoja como valor.
    """
    base = circuito
    if aplanar_jerarquia and any(c.type.upper() == BLOCK
                                 for c in circuito.components):
        if not biblioteca:
            raise EntradaInvalida(
                "para aplanar la BOM hace falta la biblioteca de hojas")
        base = aplanar(circuito, biblioteca)
    grupos: dict[tuple[str, str, str], list[str]] = {}
    for c in base.components:
        tipo, valor, unidad = _clave_de(c)
        grupos.setdefault((tipo, valor, unidad), []).append(c.ref.upper())
    return [BomRow(t, v, u, tuple(sorted(refs)))
            for (t, v, u), refs in sorted(grupos.items())]


def bom_csv(filas: list[BomRow]) -> str:
    """La lista de materiales como CSV (cabecera fija, referencias separadas por `;`)."""
    lineas = ["Tipo,Valor,Unidad,Cantidad,Referencias"]
    for r in filas:
        lineas.append(",".join(_csv(campo) for campo in
                               (r.tipo, r.valor, r.unidad, str(r.cantidad),
                                "; ".join(r.referencias))))
    return "\n".join(lineas) + "\n"


# -- ASCII para los formatos que lo piden (§17.8, CI-16 B4) -----------------------------
#: Los símbolos físicos con su alternativa ASCII del spec; el resto pierde el acento.
_ASCII = {"µ": "u", "μ": "u", "Ω": "ohm", "Ω": "ohm", "°": "deg", "±": "+-", "§": "sec. ",
          "×": "x", "−": "-", "–": "-", "—": "-", "·": "*", "√": "sqrt", "≈": "~",
          "«": '"', "»": '"', "“": '"', "”": '"', "‘": "'", "’": "'", "…": "..."}


def _translitera(texto: str, otro: str) -> str:
    for k, v in _ASCII.items():
        texto = texto.replace(k, v)
    sin_marcas = "".join(ch for ch in unicodedata.normalize("NFKD", texto)
                         if not unicodedata.combining(ch))
    return "".join(ch if ord(ch) < 128 else otro for ch in sin_marcas)


def a_ascii(texto: str) -> str:
    """Un netlist (SPICE o el jerárquico) solo en ASCII, para LTspice, PSpice y compañía.

    Los comentarios (`*`) se transliteran («traducción de §7.6.3» → «traduccion de
    sec. 7.6.3»); en las demás líneas, cada nombre también, y si dos nombres distintos
    quedan iguales («nudo_ñ» y «nudo_n») se rechaza: renombrar en silencio uniría dos
    redes. Lo que no tiene equivalente pasa a «?» en un comentario y a «_» en un nombre.
    """
    vistos: dict[str, set] = {}
    lineas = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("*"):
            lineas.append(_translitera(linea, "?"))
            continue
        for token in re.findall(r"[^\s=(),]+", linea):
            vistos.setdefault(_translitera(token, "_"), set()).add(token)
        lineas.append(_translitera(linea, "_"))
    choques = sorted(sorted(v) for v in vistos.values() if len(v) > 1)
    if choques:
        raise EntradaInvalida("en ASCII se confunden " + "; ".join(" y ".join(c) for c in choques)
                              + ": cambia uno de los nombres antes de exportar")
    return "\n".join(lineas)


# -- netlist con jerarquía -------------------------------------------------------------
def netlist_jerarquico(circuito: Circuit,
                       biblioteca: dict[str, SubSheet] | None = None) -> str:
    """El netlist de arriba más un `.subckt` por cada hoja que alcanza.

    El de arriba instancia los bloques por nombre (``X1 … hoja``); cada hoja que
    aparece —y las que aparecen dentro de esas, en cualquier profundidad— viaja
    como un bloque `.subckt … .ends`, así que el texto se lee entero sin abrir
    la biblioteca. Una hoja desconocida o un ciclo se denuncian con el error de
    `aplanar`.
    """
    biblioteca = biblioteca or {}
    usadas = _hojas_alcanzables(circuito, biblioteca)
    if usadas:
        # el ciclo (A dentro de B dentro de A) lo denuncia `aplanar`; sin esto se
        # emitían los dos .subckt recursivos como si fuera un netlist válido
        from academic_core.domain.circuits.circuits.bloques import aplanar
        aplanar(circuito, biblioteca)
    partes = [_cuerpo_sin_end(circuito.to_storage())]
    for nombre in sorted(usadas):
        partes.append(subckt_text(biblioteca[nombre]).rstrip("\n"))
    return "\n".join(partes) + "\n.end\n"


def netlist_de_informe(circuito: Circuit,
                       biblioteca: dict[str, SubSheet] | None = None) -> str:
    """El netlist SPICE que lee una persona y un simulador (NX-3).

    El de guardar (:func:`netlist_jerarquico`) lleva líneas `*@ …` con los modelos en
    JSON y valores como ``0.0000001F``, que en SPICE son femtofaradios. Lo que SPICE no
    reproduce va dentro, como `* AVISO`.
    """
    from academic_core.domain.circuits.circuits.spice import (
        genera_spice_informe,
        genera_spice_jerarquico,
    )
    if any(c.type.upper() == BLOCK for c in circuito.components):
        texto, avisos = genera_spice_jerarquico(circuito, biblioteca or {})
    else:
        texto, avisos = genera_spice_informe(circuito)
    cabecera, resto = texto.split("\n", 1)
    # la etiqueta `[engcircuit/…]` es del formato de guardar
    cabecera = f"* {circuito.name}"
    return "\n".join([cabecera, *(f"* AVISO: {a}" for a in avisos), resto])


# -- informe de práctica ---------------------------------------------------------------
#: Anexo C: lo que se supone cuando el enunciado no declara nada (se marca «supuesto»).
CONVENCIONES_SUPUESTAS = (
    ("Amplitud", "pico en circuitos y fasores; eficaz en potencia"),
    ("Fasor", "e^{+jωt}"),
    ("Referencia de fase", "coseno"),
    ("Signo de potencia", "convención pasiva (absorbida +)"),
    ("Temperatura", "300 K (290 K en ruido)"),
    ("Impedancia de referencia S", "50 Ω"),
    ("Constantes", "CODATA 2018 / SI 2019; las del enunciado prevalecen"),
)


def informe_practica(circuito: Circuit, biblioteca: dict[str, SubSheet] | None = None,
                     *, titulo: str = "", enunciado: str = "", hipotesis: str = "",
                     resultados=(), medidas=(), pasos=(), traza=None, notas: str = "",
                     aplanar_bom: bool = True, metodo: str = "", convenciones=None,
                     sellos=()) -> A.Document:
    """El informe de práctica como `Document` de `documents/`.

    CI-15 §18.2 añade tres secciones, **solo cuando se piden**: ``metodo`` (texto),
    ``convenciones`` (``None`` = no aparece; un dict o pares ``(nombre, valor)`` = las
    declaradas; ``"supuestas"`` = las del Anexo C marcadas como supuestas) y ``sellos``
    (pares ``(nombre, valor)``: digests y estado de reproducibilidad). El esquema
    como imagen no es del AST: lo añade `render_informe(…, esquema_png=)` en HTML.

    ``resultados`` son pares ``(magnitud, valor)``; ``medidas`` son cuádruplas
    ``(magnitud, teoría, simulación, medida)``; ``pasos`` es una lista de textos
    (los pasos de transformación de §6.12). Las secciones que no tienen datos no
    aparecen; el enunciado y las notas caen a «…» para que el documento nunca
    salga vacío.
    """
    biblioteca = biblioteca or {}
    nombre = titulo or circuito.name
    filas = bom(circuito, biblioteca,
                aplanar_jerarquia=aplanar_bom and bool(biblioteca))
    hijos: list = [
        A.heading(1, [A.text(nombre)]),
        _seccion("Enunciado", *_parrafos(enunciado)),
    ]
    if metodo:
        hijos.append(_seccion("Método", *_parrafos(metodo)))
    if convenciones is not None:
        if convenciones == "supuestas":
            filas_c = [(k, f"{v} (supuesto)") for k, v in CONVENCIONES_SUPUESTAS]
        else:
            filas_c = [(str(k), str(v)) for k, v in
                       (convenciones.items() if hasattr(convenciones, "items") else convenciones)]
        if filas_c:
            hijos.append(_seccion("Convenciones", _tabla_pares(("Convención", "Valor"), filas_c)))
    hijos += [
        _seccion("Componentes", _tabla_bom(filas)),
        _seccion("Netlist", A.code_block(netlist_de_informe(circuito, biblioteca), "spice")),
    ]
    if hipotesis:
        hijos.append(_seccion("Hipótesis", *_parrafos(hipotesis)))
    if pasos:
        hijos.append(_seccion("Pasos de transformación", A.bullet_list(
            [A.list_item(_parrafos(str(p))) for p in pasos], ordered=True)))
    if traza is not None:
        from academic_core.domain.circuits.circuits.latex_pasos import paso_a_latex
        pasos_traza = getattr(getattr(traza, "traza", traza), "pasos", ()) or ()
        if pasos_traza:
            bloques = []
            for idx, p in enumerate(pasos_traza, start=1):
                regla = getattr(p, "regla", "") or f"Paso {idx}"
                bloques.append(A.paragraph([A.text(f"Paso {idx} — {regla}")]))
                tex = paso_a_latex(p)
                if tex:
                    bloques.append(A.paragraph([A.equation(tex, format="latex", display=True)]))
                motivo = getattr(p, "motivo", "")
                if motivo:
                    bloques.append(A.paragraph([A.text(f"Justificación: {motivo}")]))
            hijos.append(_seccion("Desarrollo paso a paso", *bloques))
    if resultados:
        hijos.append(_seccion("Resultados", _tabla_resultados(resultados)))
    if medidas:
        hijos.append(_seccion("Comparación teoría–simulación–medida",
                              _tabla_medidas(medidas)))
    if notas or circuito.notes:
        hijos.append(_seccion("Notas", *_parrafos(notas or circuito.notes)))
    if sellos:
        hijos.append(_seccion("Sellos", _tabla_pares(
            ("Sello", "Valor"), [(str(k), str(v)) for k, v in sellos])))
    doc = A.Document(A.Metadata(title=nombre, origin="circuit:informe"),
                     ({"parser": "circuits", "version": "7.9"},), tuple(hijos))
    A.validate(doc)
    return doc


def render_informe(doc: A.Document, formato: str = "md", esquema_png: bytes | None = None,
                   nombre_imagen: str = "esquema.png") -> str:
    """Renderiza el informe: ``md`` (por defecto), ``html`` o ``latex``.

    El HTML y el LaTeX salen como documentos completos (con cabecera) para que
    se guarden tal cual: el LaTeX compila a PDF con `pdflatex`. ``esquema_png`` (la imagen
    del esquema) se incrusta en HTML y en Markdown como URI `data:` justo tras el título; en
    LaTeX no se puede incrustar: el `.tex` referencia el fichero ``nombre_imagen`` (con
    `\\includegraphics`) y **quien escribe el `.tex` debe guardar el PNG con ese nombre al
    lado**. En todos los formatos el esquema va además como netlist.
    """
    from academic_core.documents import render_html, render_latex, render_markdown
    f = (formato or "md").lower()
    if f in ("md", "markdown"):
        texto = render_markdown.render(doc)
        return _con_esquema_md(texto, esquema_png, doc.meta.title) if esquema_png else texto
    if f == "html":
        cuerpo = render_html.render(doc)
        if esquema_png:
            cuerpo = _con_esquema_html(cuerpo, esquema_png, doc.meta.title)
        return _envoltura_html(cuerpo, doc.meta.title)
    if f in ("tex", "latex"):
        cuerpo = render_latex.render(doc)
        if esquema_png:
            cuerpo = _con_esquema_latex(cuerpo, esquema_png, nombre_imagen)
        return _envoltura_latex(cuerpo, doc.meta.title)
    raise EntradaInvalida(f"formato de informe desconocido: {formato!r}")


# -- helpers ---------------------------------------------------------------------------
def _clave_de(c) -> tuple[str, str, str]:
    """Tipo, valor y unidad de una pieza para agrupar (el bloque, por su hoja)."""
    tipo = c.type.upper()
    if tipo == BLOCK:
        return tipo, str((c.parameters or {}).get("sheet", "")), ""
    if c.value is None:
        return tipo, "", ""
    # forma canónica de ingeniería: 1000 Ω y 1 kΩ son la misma pieza (antes salían
    # en dos filas de la lista de materiales)
    from academic_core.domain.circuits.units import parse_unit

    unidad, valor_q = c.value.unit, c.value.value
    base = (valor_q * unidad.factor).normalize()
    if unidad.base and base:
        exp3 = (base.adjusted() // 3) * 3
        prefijos = {-15: "f", -12: "p", -9: "n", -6: "u", -3: "m", 0: "", 3: "k",
                    6: "M", 9: "G", 12: "T"}
        if exp3 in prefijos:
            try:
                unidad = parse_unit(prefijos[exp3] + unidad.base)
                valor_q = (base / unidad.factor).normalize()
            except Exception:  # noqa: BLE001 - unidad sin prefijos: se deja como venía
                unidad, valor_q = c.value.unit, c.value.value
    valor = format(valor_q.normalize(), "f")
    if "." in valor:
        valor = valor.rstrip("0").rstrip(".")
    unidad_txt = unidad.display
    return tipo, valor, "" if unidad_txt == "1" else unidad_txt


def _csv(campo: str) -> str:
    """Un campo CSV (RFC 4180): comillas si lleva coma, comilla, `\\n` o `\\r`, y protegido
    contra la inyección de fórmulas (`sim_csv.celda_segura`)."""
    from academic_core.domain.circuits.circuits.sim_csv import celda_segura
    campo = celda_segura(campo)
    if any(ch in campo for ch in ',"\n\r'):
        return '"' + campo.replace('"', '""') + '"'
    return campo


def _cuerpo_sin_end(texto: str) -> str:
    lineas = texto.splitlines()
    if lineas and lineas[-1].strip() == ".end":
        lineas = lineas[:-1]
    return "\n".join(lineas)


def _hojas_alcanzables(circuito: Circuit, biblioteca: dict[str, SubSheet]) -> set[str]:
    out: set[str] = set()
    cola = [circuito]
    while cola:
        actual = cola.pop()
        for c in actual.components:
            if c.type.upper() != BLOCK:
                continue
            nombre = str((c.parameters or {}).get("sheet", "")).strip()
            if nombre in out:
                continue
            hoja = biblioteca.get(nombre)
            if hoja is None:
                raise EntradaInvalida(
                    f"{c.ref}: la hoja {nombre!r} no está en la biblioteca")
            out.add(nombre)
            cola.append(hoja.circuito)
    return out


def _valida_png(png: bytes) -> None:
    if not bytes(png).startswith(b"\x89PNG\r\n\x1a\n"):
        raise EntradaInvalida("el esquema no es un PNG")
    if len(png) > 8 * 1024 * 1024:
        raise EntradaInvalida("el esquema es demasiado grande para incrustarlo")


def _con_esquema_md(texto: str, png: bytes, titulo: str) -> str:
    """Imagen `data:` en Markdown, tras la primera línea `# título` (o al principio)."""
    import base64
    _valida_png(png)
    alt = f"Esquema de {titulo}".replace("[", "(").replace("]", ")").replace("\n", " ")
    figura = ("## Esquema\n\n![" + alt + "](data:image/png;base64,"
              + base64.b64encode(bytes(png)).decode("ascii") + ")\n\n")
    lineas = texto.split("\n")
    for i, ln in enumerate(lineas):
        if ln.startswith("# "):
            return "\n".join(lineas[:i + 1]) + "\n\n" + figura.rstrip("\n") + "\n" + "\n".join(lineas[i + 1:])
    return figura + texto


def _con_esquema_latex(cuerpo: str, png: bytes, nombre: str) -> str:
    _valida_png(png)
    import re
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.png", nombre or ""):
        raise EntradaInvalida(f"nombre de imagen no válido para LaTeX: {nombre!r}")
    return ("\\section{Esquema}\n\\begin{center}\n"
            f"\\includegraphics[width=\\linewidth]{{{nombre}}}\n\\end{{center}}\n\n" + cuerpo)


def _con_esquema_html(cuerpo: str, png: bytes, titulo: str) -> str:
    """Incrusta la imagen tras el primer `</h1>` (o al principio si no hay título)."""
    import base64
    from html import escape
    _valida_png(png)
    figura = ("<h2>Esquema</h2>\n<p><img alt=\"" + escape(f"Esquema de {titulo}", quote=True)
              + "\" src=\"data:image/png;base64," + base64.b64encode(bytes(png)).decode("ascii")
              + "\"></p>\n")
    fin = cuerpo.find("</h1>")
    if fin < 0:
        return figura + cuerpo
    fin += len("</h1>")
    return cuerpo[:fin] + "\n" + figura + cuerpo[fin:]


def _tabla_pares(cabecera: tuple, filas) -> A.Node:
    cab = A.table_row([A.table_cell([A.text(t)], header=True) for t in cabecera])
    cuerpo = [A.table_row([A.table_cell([A.text(c)]) for c in fila]) for fila in filas]
    return A.table(cab, cuerpo)


def _seccion(titulo: str, *cuerpo) -> A.Node:
    return A.section(titulo, cuerpo)


def _parrafos(texto: str) -> tuple:
    lineas = [ln.strip() for ln in str(texto or "").splitlines() if ln.strip()]
    if not lineas:
        lineas = ["…"]
    return tuple(A.paragraph([A.text(ln)]) for ln in lineas)


def _tabla_bom(filas: list[BomRow]) -> A.Node:
    cabecera = A.table_row([A.table_cell([A.text(t)], header=True) for t in
                            ("Tipo", "Valor", "Unidad", "Cantidad", "Referencias")])
    cuerpo = [A.table_row([A.table_cell([A.text(c)]) for c in
                           (r.tipo, r.valor, r.unidad, str(r.cantidad),
                            ", ".join(r.referencias))]) for r in filas]
    return A.table(cabecera, cuerpo)


def _tabla_resultados(resultados) -> A.Node:
    cabecera = A.table_row([A.table_cell([A.text("Magnitud")], header=True),
                            A.table_cell([A.text("Valor")], header=True)])
    cuerpo = [A.table_row([A.table_cell([A.text(str(m))]),
                           A.table_cell([A.text(str(v))])])
              for m, v in resultados]
    return A.table(cabecera, cuerpo)


def _tabla_medidas(medidas) -> A.Node:
    cabecera = A.table_row([A.table_cell([A.text(t)], header=True) for t in
                            ("Magnitud", "Teoría", "Simulación", "Medida")])
    cuerpo = [A.table_row([A.table_cell([A.text(str(c))]) for c in fila])
              for fila in medidas]
    return A.table(cabecera, cuerpo)


def _envoltura_html(cuerpo: str, titulo: str) -> str:
    from html import escape
    return ("<!DOCTYPE html>\n<html lang=\"es\">\n<head>\n"
            "<meta charset=\"utf-8\">\n"
            f"<title>{escape(titulo)}</title>\n</head>\n<body>\n"
            f"{cuerpo}\n</body>\n</html>\n")


# Símbolos que `inputenc` no conoce y que salen en los informes (✔ del sello, Ω, ≈, letras
# griegas…). Se declaran en el preámbulo; sin ellos `pdflatex` aborta (comprobado con pdflatex).
_UNICODE_LATEX = {
    "✔": "\\checkmark", "✘": "\\times", "≈": "\\approx", "\u03a9": "\\Omega", "\u2126": "\\Omega",
    "μ": "\\mu", "−": "-", "≤": "\\leq", "≥": "\\geq", "≠": "\\neq", "∞": "\\infty",
    "π": "\\pi", "√": "\\surd", "Δ": "\\Delta", "∑": "\\sum", "∂": "\\partial",
    "⇒": "\\Rightarrow", "↔": "\\leftrightarrow", "≡": "\\equiv", "∥": "\\parallel",
    "⊥": "\\perp", "ω": "\\omega", "α": "\\alpha", "β": "\\beta", "γ": "\\gamma",
    "λ": "\\lambda", "φ": "\\varphi", "θ": "\\theta", "ϕ": "\\phi",
    "δ": "\\delta", "ε": "\\varepsilon", "ζ": "\\zeta", "η": "\\eta", "κ": "\\kappa",
    "ν": "\\nu", "ξ": "\\xi", "ρ": "\\rho", "σ": "\\sigma", "τ": "\\tau", "χ": "\\chi",
    "ψ": "\\psi", "Γ": "\\Gamma", "Θ": "\\Theta", "Λ": "\\Lambda", "Φ": "\\Phi",
    "Ψ": "\\Psi", "Σ": "\\Sigma", "Π": "\\Pi", "ℓ": "\\ell", "∆": "\\Delta",
    "∠": "\\angle", "→": "\\rightarrow", "←": "\\leftarrow", "⇔": "\\Leftrightarrow",
    "∫": "\\int", "∏": "\\prod", "∇": "\\nabla", "∈": "\\in", "∝": "\\propto",
    "≪": "\\ll", "≫": "\\gg", "∼": "\\sim", "⋅": "\\cdot", "′": "{}^{\\prime}", "″": "{}^{\\prime\\prime}",
    "⊕": "\\oplus", "∧": "\\wedge", "∨": "\\vee", "ℜ": "\\Re", "ℑ": "\\Im", "⟨": "\\langle", "⟩": "\\rangle",
    "⚠": "\\triangle", "✓": "\\checkmark", "✗": "\\times", "●": "\\bullet", "○": "\\circ",
}


#: Fuera de Latin-1, lo que `inputenc` ya conoce con T1.
_LATEX_DE_SERIE = set("–—‘’“”„…•€™ŒœŠšŽžŸŁłĞğİıŞşĆćČčĘęĄąŃńŘřŚśŹźŻż")


def _en_latex(c: str) -> str:
    """Cómo se escribe ``c`` si no está en la tabla: super y subíndices, lo que tenga
    equivalente ASCII y, si no hay otra cosa, su código a la vista. Nunca se pierde en silencio."""
    clase, _, codigos = unicodedata.decomposition(c).partition(" ")
    if clase in ("<super>", "<sub>") and codigos:
        base = "".join(chr(int(x, 16)) for x in codigos.split())
        base = _UNICODE_LATEX.get(base, base if base.isascii() else "")
        if base:
            return f"\\ensuremath{{{{}}{'^' if clase == '<super>' else '_'}{{{base}}}}}"
    from academic_core.documents.render_latex import escape
    plano = "".join(x for x in unicodedata.normalize("NFKD", c) if x.isascii())
    if plano.strip():
        return escape(plano)
    if unicodedata.category(c) in ("Zs", "Cf"):
        return " " if unicodedata.category(c) == "Zs" else "{}"
    return f"\\texttt{{[U+{ord(c):04X}]}}"


def _declara_unicode(cuerpo: str = "") -> str:
    """Los símbolos de la tabla y, además, todo lo que ``cuerpo`` traiga y pdflatex no conozca:
    con uno solo sin declarar, `inputenc` aborta (NX-4)."""
    otros = sorted({c for c in cuerpo if ord(c) > 0xFF} - set(_UNICODE_LATEX) - _LATEX_DE_SERIE)
    return "".join(
        f"\\DeclareUnicodeCharacter{{{ord(c):04X}}}{{\\ensuremath{{{m}}}}}\n"
        for c, m in _UNICODE_LATEX.items() if m) + "".join(
        f"\\DeclareUnicodeCharacter{{{ord(c):04X}}}{{{_en_latex(c)}}}\n" for c in otros)


def _envoltura_latex(cuerpo: str, titulo: str) -> str:
    from academic_core.documents.render_latex import escape
    cuerpo, titulo = (unicodedata.normalize("NFC", x) for x in (cuerpo, titulo))
    pre = ("% !TEX program = pdflatex\n"
           "\\documentclass[11pt]{article}\n"
           "\\usepackage[utf8]{inputenc}\n"
           "\\usepackage[T1]{fontenc}\n"
           "\\usepackage{amsmath}\n"
           "\\usepackage{amssymb}\n"
           "\\usepackage{graphicx}\n"
           "\\usepackage{booktabs}\n" + _declara_unicode(cuerpo + titulo))
    return (pre + "\\title{" + escape(titulo) + "}\n"
            + "\\begin{document}\n\\maketitle\n" + cuerpo
            + "\n\\end{document}\n")
