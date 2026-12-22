# SPDX-License-Identifier: MIT
"""HTML de la pestaña de resultados (subconjunto de texto enriquecido de Qt).

Los valores largos se recortan para que la tabla se lea; completos quedan en el informe.
"""

from __future__ import annotations

import html

from academic_core.ui.physics_formulario import acentuar, etiqueta_de, nombre_de, unidad_bonita

_VISIBLES = 8  # elementos de una serie antes de recortar
_HIPOTESIS_OK = ("cumplida", "cumple", "verificad")


def valor_texto(v) -> str:
    """Número con 6 cifras; series y diccionarios, recortados."""
    if isinstance(v, bool):
        return "sí" if v else "no"
    if isinstance(v, float):
        return f"{v:.6g}"
    if isinstance(v, (list, tuple)):
        if len(v) <= _VISIBLES:
            return "[" + ", ".join(map(valor_texto, v)) + "]"
        cabeza = ", ".join(map(valor_texto, v[: _VISIBLES - 2]))
        return f"[{cabeza}, …, {valor_texto(v[-1])}]  ({len(v)} valores)"
    if isinstance(v, dict):
        pares = list(v.items())
        texto = "\n".join(f"{k}: {valor_texto(x)}" for k, x in pares[:_VISIBLES])
        return texto + (f"\n… ({len(pares)} entradas)" if len(pares) > _VISIBLES else "")
    return str(v)


def html_resultados(res, t) -> str:
    """``t``: tokens del tema."""
    esc = html.escape
    filas = [
        f"<p style='font-size:18px; font-weight:600; margin:4px 0 0 0;'>{esc(nombre_de(res.operacion))}</p>",
        f"<p style='color:{t.secondary}; font-size:12px; margin:0 0 12px 0;'>{esc(res.operacion)}</p>",
        "<table width='100%' cellspacing='0' cellpadding='9'>",
        f"<tr bgcolor='{t.card_header}'><th align='left'>Magnitud</th><th align='right'>Valor</th>"
        "<th align='left'>Unidades</th></tr>",
    ]
    for i, (clave, v) in enumerate(res.valores.items()):
        nombre = etiqueta_de(clave)[0]
        unidad = unidad_bonita(res.unidades.get(clave, "—"))
        escalar = isinstance(v, (int, float)) and not isinstance(v, bool)
        estilo = "font-size:17px; font-weight:600;" if escalar else "font-size:13px;"
        fondo = f" bgcolor='{t.inset}'" if i % 2 else ""
        filas.append(
            f"<tr{fondo}><td width='34%' valign='middle'>{esc(nombre)}<br>"
            f"<span style='color:{t.secondary}; font-size:11px;'>{esc(clave)}</span></td>"
            f"<td align='right' valign='middle'><span style='{estilo}'>"
            f"{esc(valor_texto(v)).replace(chr(10), '<br>')}</span></td>"
            f"<td width='16%' valign='middle' style='color:{t.secondary};'>{esc(unidad)}</td></tr>")
    filas.append("</table>")
    if res.hipotesis:
        filas.append("<p style='font-weight:600; margin:16px 0 4px 0;'>Hipótesis</p>")
        for nombre, estado in res.hipotesis:
            bien = estado.lower().startswith(_HIPOTESIS_OK)
            color, marca = (t.success_ink, "✔") if bien else (t.secondary, "•")
            filas.append(
                f"<p style='margin:2px 0;'><span style='color:{color};'>{marca}</span>&nbsp;&nbsp;"
                f"{esc(acentuar(nombre.replace('_', ' ')))} <span style='color:{t.secondary};'>— {esc(acentuar(estado.replace('_', ' ')))}</span></p>")
    if res.avisos:
        filas.append("<p style='font-weight:600; margin:16px 0 4px 0;'>Avisos</p>")
        filas.extend(f"<p style='color:{t.error_ink}; margin:2px 0;'>⚠ {esc(a)}</p>" for a in res.avisos)
    return "".join(filas)
