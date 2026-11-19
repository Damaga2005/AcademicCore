# SPDX-License-Identifier: MIT
"""Supremo e ínfimo de conjuntos exactos del T1 (ML-24)."""
from __future__ import annotations

from fractions import Fraction as F

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.cotas_racionales import Enclosure, compara, enclosure


def _mayor(a: tuple[str, Enclosure], b: tuple[str, Enclosure]) -> tuple[str, Enclosure]:
    d = compara(a[1], b[1], ">")
    if d is None:
        raise C.unsupported(f"no se comparan {a[0]} y {b[0]} con la precisión disponible")
    return a if d else b


def _menor(a: tuple[str, Enclosure], b: tuple[str, Enclosure]) -> tuple[str, Enclosure]:
    d = compara(a[1], b[1], "<")
    if d is None:
        raise C.unsupported(f"no se comparan {a[0]} y {b[0]} con la precisión disponible")
    return a if d else b


def analiza(datos: dict, orden: int = 6) -> dict:
    """Devuelve sup/inf, si se alcanzan, y las cotas exactas para combinaciones."""
    if "union" in datos:
        partes = [analiza(p, orden) for p in datos["union"]]
        sup = (partes[0]["sup"], partes[0]["_sup_e"])
        inf = (partes[0]["inf"], partes[0]["_inf_e"])
        for p in partes[1:]:
            sup = _mayor(sup, (p["sup"], p["_sup_e"]))
            inf = _menor(inf, (p["inf"], p["_inf_e"]))
        return {"sup": sup[0], "inf": inf[0], "sup_alcanzado": True,
                "inf_alcanzado": True, "_sup_e": sup[1], "_inf_e": inf[1],
                "forma": "unión"}
    if "valores" in datos:
        vals = [(v, enclosure(v, orden)) for v in datos["valores"]]
        may, men = vals[0], vals[0]
        for v in vals[1:]:
            may, men = _mayor(may, v), _menor(men, v)
        return {"sup": may[0], "inf": men[0], "sup_alcanzado": True,
                "inf_alcanzado": True, "_sup_e": may[1], "_inf_e": men[1], "forma": "finito"}
    if datos.get("hasta") == "oo":
        a = enclosure(str(datos["a"]), orden)
        return {"sup": "oo", "inf": str(datos["a"]), "sup_alcanzado": False,
                "inf_alcanzado": not bool(datos.get("abierto_a")),
                "_sup_e": None, "_inf_e": a, "forma": "seminfinito"}
    if "a" in datos and "b" in datos:
        a, b = enclosure(str(datos["a"]), orden), enclosure(str(datos["b"]), orden)
        return {"sup": str(datos["b"]), "inf": str(datos["a"]),
                "sup_alcanzado": not bool(datos.get("abierto_b")),
                "inf_alcanzado": not bool(datos.get("abierto_a")),
                "_sup_e": b, "_inf_e": a, "forma": "intervalo"}
    if "expr" in datos:
        expr, var = str(datos["expr"]), str(datos["var"])
        desde = int(datos.get("desde", 1))
        r = C.calcular(C.Peticion("limite", {"expr": expr, "var": var, "punto": "oo"}))
        if not r.ok or r.exacto is None:
            raise C.unsupported("el límite de la sucesión no se decide")
        limite = str(r.exacto)
        orden_s = str(datos.get("orden", "auto"))
        if orden_s == "auto":
            f = mx.parse(expr)
            diff = mx.Sub(mx.substitute(f, var, mx.Add(mx.Sym(var), mx.ONE)), f)
            muestras = [mx.valor_real(diff, {var: F(n)})
                        for n in (desde, desde + 1, desde + 2)]
            if any(v is None for v in muestras) or not (
                    all(v > 0 for v in muestras) or all(v < 0 for v in muestras)):
                raise C.unsupported("no se decide la monotonía de la sucesión")
            orden_s = "creciente" if muestras[0] > 0 else "decreciente"
        ec = {"expr": f"({expr}) - ({limite}) = 0", "var": var}
        r2 = C.calcular(C.Peticion("resolver", ec))
        alcanza_limite = not (isinstance(r2.exacto, list) and r2.exacto == ["sin solución"])
        pv = C.calcular(C.Peticion("evaluar", {"expr": expr, "valores": {var: desde}}))
        if pv.ok and pv.exacto is not None:
            primer = str(pv.exacto)
        else:
            primer = str(mx.valor_real(
                mx.substitute(mx.parse(expr), var, mx.Num(F(desde))), {}))
        if orden_s == "creciente":
            sup, sup_ok = limite, alcanza_limite
            inf, inf_ok = primer, True
        else:
            inf, inf_ok = limite, alcanza_limite
            sup, sup_ok = primer, True
        return {"sup": sup, "inf": inf, "sup_alcanzado": sup_ok,
                "inf_alcanzado": inf_ok,
                "_sup_e": enclosure(sup, orden) if sup != "oo" else None,
                "_inf_e": enclosure(inf, orden) if inf != "oo" else None,
                "forma": f"sucesión {orden_s}",
                "hipotesis": f"monotonía {orden_s} según el motor"}
    raise C.error("BAD_INPUT", "forma de conjunto no reconocida")
