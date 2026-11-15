# SPDX-License-Identifier: MIT
"""CI-6 §8.16 T8-9: exportar la traza de un resultado a CSV y reimportarla igual.

* `exporta_csv(resultado)`: cabecera `tipo`, `x[etiqueta]`, `y[etiqueta]`
  (y `fase` si el punto tiene tres componentes); los números se escriben con
  `str(Decimal)`, que es exacto y reversible.
* `importa_csv(texto)`: devuelve `(tipo, etiqueta_x, etiqueta_y, puntos)` con
  los mismos `Decimal` (la x puede ser un nombre de nudo en un OP).
* `curvas_de_csv(texto)`: lee el CSV de las gráficas (`ui/plot.py`,
  columnas `x,curva,y`) en `{curva: [(x, y)]}`.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


_DISPARADORES = ("=", "@", "\t", "\r")


def _es_numero(campo: str) -> bool:
    try:
        float(campo)
    except ValueError:
        return False
    return True


def _peligroso(campo: str) -> bool:
    return campo[:1] in _DISPARADORES or (campo[:1] in ("+", "-") and not _es_numero(campo))


def celda_segura(campo) -> str:
    """Anti-inyección de fórmulas (OWASP): una hoja de cálculo evalúa un campo que empieza
    por ``= @ \\t \\r`` o por ``+``/``-`` que no sea un número. Se le antepone ``'``; para
    que sea **reversible** también se antepone a lo que ya empieza por ``'``. Los números
    quedan tal cual."""
    campo = str(campo)
    return "'" + campo if (_peligroso(campo) or campo[:1] == "'") else campo


def celda_original(campo: str) -> str:
    """Inversa de `celda_segura`: quita **un** ``'`` solo si lo que queda es lo que
    `celda_segura` habría protegido (así un fichero antiguo con un ``'`` legítimo se lee igual)."""
    resto = campo[1:]
    return resto if campo[:1] == "'" and (_peligroso(resto) or resto[:1] == "'") else campo


def _num(texto: str):
    try:
        return Decimal(texto)
    except InvalidOperation:
        return texto          # p. ej. el nombre de un nudo


def exporta_csv(resultado) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    tres = any(len(p) == 3 for p in resultado.puntos)
    w.writerow(["# tipo", celda_segura(resultado.tipo)])
    w.writerow([f"x[{resultado.etiqueta_x}]", f"y[{resultado.etiqueta_y}]"]
               + (["fase"] if tres else []))
    for p in resultado.puntos:
        w.writerow([celda_segura(v) for v in p])
    return out.getvalue()


def importa_csv(texto: str) -> tuple:
    filas = list(csv.reader(io.StringIO(texto)))
    if len(filas) < 2 or filas[0][:1] != ["# tipo"] or len(filas[0]) != 2:
        raise EntradaInvalida("CSV de traza: falta la cabecera «# tipo»")
    cab = filas[1]
    if len(cab) < 2 or not (cab[0].startswith("x[") and cab[1].startswith("y[")):
        raise EntradaInvalida("CSV de traza: cabecera de columnas x[…], y[…]")
    ex = cab[0][2:-1]
    puntos = []
    for i, f in enumerate(filas[2:], start=3):
        if len(f) != len(cab):
            raise EntradaInvalida(f"CSV de traza: la fila {i} no tiene {len(cab)} columnas")
        x = celda_original(f[0]) if ex == "nudo" else _num(f[0])   # en un OP la x es el nudo
        puntos.append((x,) + tuple(_num(v) for v in f[1:]))
    return celda_original(filas[0][1]), ex, cab[1][2:-1], puntos


def curvas_de_csv(texto: str) -> dict:
    filas = list(csv.reader(io.StringIO(texto)))
    if not filas or filas[0] != ["x", "curva", "y"]:
        raise EntradaInvalida("CSV de gráfica: cabecera x,curva,y")
    out: dict = {}
    for i, f in enumerate(filas[1:], start=2):
        if len(f) != 3:
            raise EntradaInvalida(f"CSV de gráfica: la fila {i} no tiene 3 columnas")
        out.setdefault(celda_original(f[1]), []).append((_num(f[0]), _num(f[2])))
    return out


__all__ = ["exporta_csv", "importa_csv", "curvas_de_csv", "celda_segura", "celda_original"]
