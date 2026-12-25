# SPDX-License-Identifier: MIT
"""Lo que se contesta al aplicar un teorema de álgebra lineal: la solución, el polinomio, las matrices o los círculos, y no solo que se cumple."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import raices
from academic_core.domain.circuits.mathlab.teoremas_lineales_base import ResultadoTeorema


def _vector(v, K) -> str:
    return "(" + ", ".join(K.texto(x) for x in v) + ")"


def _matriz(m, K) -> str:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    return L.texto_matriz(m, K)


def _polinomio(cs: list, K) -> str:
    """De mayor a menor grado, en λ."""
    out, n = "", len(cs) - 1
    for i, c in enumerate(cs):
        if K.es_cero(c):
            continue
        grado, t = n - i, K.texto(c)
        letra = "" if grado == 0 else "λ" if grado == 1 else f"λ^{grado}"
        menos = t.startswith("-") and not any(s in t[1:] for s in "+-")
        t = t[1:] if menos else t
        pieza = letra if letra and t == "1" else t if not letra else f"{t}*{letra}" if t.isalnum() or "/" in t else f"({t})*{letra}"
        out += (("-" if menos else "") if not out else " - " if menos else " + ") + pieza
    return out or "0"


def rouche(r: ResultadoTeorema, nombres: list[str], K) -> dict[str, str]:
    d = r.datos
    out = {"El sistema es": f"{d['tipo']}: rg(A) = {d['rango_A']}, rg(A|b) = {d['rango_ampliada']} y hay {d['incognitas']} incógnita{'s' if d['incognitas'] > 1 else ''}"}
    x0 = d.get("solucion") or d.get("solucion_particular")
    if not x0:
        return out
    libres = ["λ", "μ", "ν", "ρ"]
    nucleo = d["base_nucleo"]
    if len(nucleo) > len(libres):
        libres = [f"t{i}" for i in range(1, len(nucleo) + 1)]
    partes = []
    for i, nombre in enumerate(nombres):
        t = "" if K.es_cero(x0[i]) else K.texto(x0[i])
        for u, letra in zip(nucleo, libres, strict=False):
            if K.es_cero(u[i]):
                continue
            c = K.texto(u[i])
            menos = c.startswith("-")
            c = c[1:] if menos else c
            t += (" - " if menos else " + ") if t else "-" if menos else ""
            t += letra if c == "1" else f"{c}*{letra}"
        partes.append(f"{nombre} = {t or '0'}")
    return out | {"Solución": ", ".join(partes)}


def cayley(r: ResultadoTeorema, K) -> dict[str, str]:
    d = r.datos
    out = {"Polinomio característico": "p(λ) = " + _polinomio([K.uno(), *d["c_k"]], K), "Se cumple": "p(A) = 0"}
    if d["invertible"]:
        return out | {"Inversa que sale de ahí": _matriz(d["inversa"], K)}
    return out | {"Inversa": "no tiene: su determinante es 0"}


def _en_reales_y_complejos(A: list[list[Fraction]]) -> tuple[bool, bool]:
    """Si es diagonalizable en ℝ y en ℂ, sin hallar los autovalores: lo es en ℂ si el polinomio característico, quitadas las repeticiones,
    ya anula a A; y en ℝ, si además todas sus raíces son reales (Sturm)."""
    n = len(A)

    def por(X, Y):
        return [[sum((X[i][k] * Y[k][j] for k in range(n)), Fraction(0)) for j in range(n)] for i in range(n)]
    p, M = [Fraction(1)], [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    for k in range(1, n + 1):                               # Faddeev y LeVerrier
        AM = por(A, M)
        c = -sum((AM[i][i] for i in range(n)), Fraction(0)) / k
        p.append(c)
        M = [[AM[i][j] + (c if i == j else 0) for j in range(n)] for i in range(n)]
    asc = p[::-1]
    q = raices._divmod(asc, raices._mcd(asc, raices._deriv(asc)))[0]
    V = [[Fraction(0)] * n for _ in range(n)]
    for c in reversed(q):
        V = por(V, A)
        for i in range(n):
            V[i][i] += c
    if any(x for f in V for x in f):
        return False, False
    if len(q) <= 2:
        return True, True
    s, b = raices._sturm(q), raices._cota(q)
    return raices._cambios(s, -b) - raices._cambios(s, b) == len(q) - 1, True


def diagonalizacion(r: ResultadoTeorema, A, K) -> dict[str, str]:
    d = r.datos
    if d["diagonalizable"]:
        return {"Conclusión": "es diagonalizable", "D": _matriz(d["D"], K), "P": _matriz(d["P"], K), "Se cumple": "P⁻¹*A*P = D",
                "Autovalores": ", ".join(f"{K.texto(a['valor'])}" + (f" ({a['m_a']} veces)" if a["m_a"] > 1 else "") for a in d["autovalores"])}
    faltan = "; ".join(f"λ = {K.texto(a['valor'])} es raíz {a['m_a']} veces y solo tiene {a['m_g']} autovector{'es' if a['m_g'] > 1 else ''} independiente{'s' if a['m_g'] > 1 else ''}"
                       for a in d["autovalores"] if a["m_g"] < a["m_a"])
    if getattr(K, "nombre", "") != "ℚ":
        return {"Conclusión": f"no es diagonalizable en {getattr(K, 'nombre', 'ese cuerpo')}"} | ({"Por qué": faltan} if faltan else {})
    reales, complejos = _en_reales_y_complejos([[Fraction(x) for x in f] for f in A])
    if reales:
        return {"Conclusión": "es diagonalizable en ℝ", "Por qué": "todos sus autovalores son reales y tiene bastantes autovectores; alguno no es una fracción"}
    if complejos:
        return {"Conclusión": "no es diagonalizable en ℝ, pero sí en ℂ", "Por qué": "tiene autovalores que no son reales"}
    return {"Conclusión": "no es diagonalizable, ni en ℝ ni en ℂ", "Por qué": faltan or "algún autovalor repetido no tiene bastantes autovectores"}


def rango_nulidad(r: ResultadoTeorema, K) -> dict[str, str]:
    d = r.datos
    return {"Se cumple": f"rg(A) + dim(ker(A)) = dim(V) = n: {d['rango']} + {d['nulidad']} = {d['dimension_dominio']}",
            "Base de la imagen": ", ".join(_vector(v, K) for v in d["base_col"]) or "solo el vector nulo",
            "Base del núcleo": ", ".join(_vector(v, K) for v in d["base_nucleo"]) or "solo el vector nulo"}


def gershgorin(r: ResultadoTeorema) -> dict[str, str]:
    d = r.datos

    def discos(cs):
        return "; ".join(f"centro {c['centro']} y radio {c['radio']}" for c in cs)
    filas, columnas = discos(d["circulos_filas"]), discos(d["circulos_columnas"])
    out = {"Círculos de Gershgorin": filas} if filas == columnas else {"Círculos de Gershgorin por filas": filas, "Por columnas": columnas}
    lo, hi = d["cota_real_filas"]
    out["Los autovalores reales están en"] = f"[{lo}, {hi}]"
    if d["diagonalmente_dominante"]:
        out["Además"] = "cada elemento de la diagonal supera a la suma de los demás de su fila: el determinante no es 0"
    return out
