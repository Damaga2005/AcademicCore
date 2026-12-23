# SPDX-License-Identifier: MIT
"""Fórmulas de las sumas de Seidel, superficie a superficie (ver ``desarrollo.py`` y ``seidel.py``)."""

from __future__ import annotations

from .desarrollo import Ley

#: con más superficies la cuenta ocupa páginas: se dejan las leyes y los totales salen del motor
_MAXIMO = 3
_SUMAS = (("I", "S_I_esferica_m"), ("II", "S_II_coma_m"), ("III", "S_III_astigmatismo_m"), ("IV", "S_IV_curvatura_m"), ("V", "S_V_distorsion_m"))
_LEY = r"S_{I} = -\sum A^{2}h\,\Delta\left(\frac{u}{n}\right),\quad S_{II} = -\sum A\bar A h\,\Delta\left(\frac{u}{n}\right),\quad S_{III} = -\sum \bar A^{2}h\,\Delta\left(\frac{u}{n}\right)"
_LEY2 = r"S_{IV} = -\sum H^{2}\frac{1}{R}\,\Delta\left(\frac{1}{n}\right),\quad S_{V} = \sum\frac{\bar A}{A}\left(S_{III} + S_{IV}\right)_{j}"


def _superficies(d, n: int) -> dict[str, str]:
    s = {k: f"S_{{{k}}}|{ruta}|m" for k, ruta in _SUMAS} | {"P": "P|S_IV_petzval_1_m|1/m", "H": "H||m"}
    for j in range(n):
        i = j + 1
        s |= {
            f"R{j}": f"R_{{{i}}}|radios_m.{j}|m", f"n{j}": f"n_{{{i}}}|indices_antes.{j}|", f"m{j}": f"n'_{{{i}}}|indices_despues.{j}|", f"v{j}": f"u'_{{{i}}}||rad", f"w{j}": rf"\bar u'_{{{i}}}||rad",
            f"A{j}": f"A_{{{i}}}||rad", f"B{j}": rf"\bar A_{{{i}}}||rad", f"D{j}": rf"\Delta_{{{i}}}||rad", f"C{j}": f"S_{{III,{i}}}||m", f"E{j}": f"S_{{IV,{i}}}||m",
        }
    return s


def _angulo(j: int, h: str, u: str) -> str:
    return rf"\frac{{«n{j}»·«{u}{j}» - «{h}{j}»·\frac{{«m{j}» - «n{j}»}}{{«R{j}»}}}}{{«m{j}»}}"


def _totales(n: int) -> list[tuple[str, str, str]]:
    todas = range(n)
    return [
        *(("Invariantes de cada superficie: A = n·(u + h/R)" if not j else "", f"A{j}", rf"«n{j}»·\left(«u{j}» + \frac{{«h{j}»}}{{«R{j}»}}\right)") for j in todas),
        *(("", f"B{j}", rf"«n{j}»·\left(«q{j}» + \frac{{«g{j}»}}{{«R{j}»}}\right)") for j in todas),
        *(("Salto de u/n" if not j else "", f"D{j}", rf"\frac{{«v{j}»}}{{«m{j}»}} - \frac{{«u{j}»}}{{«n{j}»}}") for j in todas),
        ("", "H", "«A0»·«g0» - «B0»·«h0»"), ("Sumas de Seidel", "", _LEY), ("", "", _LEY2),
        ("", "I", "-" + " - ".join(f"«A{j}»^{{2}}·«h{j}»·«D{j}»" for j in todas)), ("", "II", "-" + " - ".join(f"«A{j}»·«B{j}»·«h{j}»·«D{j}»" for j in todas)),
        *(("", f"C{j}", f"-«B{j}»^{{2}}·«h{j}»·«D{j}»") for j in todas), ("", "III", " + ".join(f"«C{j}»" for j in todas)),
        *(("", f"E{j}", rf"\frac{{«H»^{{2}}}}{{«R{j}»}}·\left(\frac{{1}}{{«n{j}»}} - \frac{{1}}{{«m{j}»}}\right)") for j in todas), ("", "IV", " + ".join(f"«E{j}»" for j in todas)),
        ("", "V", " + ".join(rf"\frac{{«B{j}»}}{{«A{j}»}}·\left(«C{j}» + «E{j}»\right)" for j in todas)),
        ("Curvatura de Petzval", "P", " + ".join(rf"\frac{{1}}{{«R{j}»}}·\left(\frac{{1}}{{«n{j}»}} - \frac{{1}}{{«m{j}»}}\right)" for j in todas)),
    ]


def _dada(d):
    n = len(d["radios_m"])
    if n > _MAXIMO:
        return {}, []
    s = _superficies(d, n)
    for j in range(n):
        for letra, nombre, clave, u in (("h", "h", "alturas_marginales_m", "m"), ("g", r"\bar h", "alturas_principales_m", "m"), ("u", "u", "angulos_marginales_rad", "rad"), ("q", r"\bar u", "angulos_principales_rad", "rad")):
            s[f"{letra}{j}"] = f"{nombre}_{{{j + 1}}}|{clave}.{j}|{u}"
    return s, [
        *(("Refracción paraxial en cada superficie" if not j else "", f"v{j}", _angulo(j, "h", "u")) for j in range(n)), *(("", f"w{j}", _angulo(j, "g", "q")) for j in range(n)), *_totales(n)]


def _propia(d):
    n = len(d["radios_m"])
    if n > _MAXIMO:
        return {}, []
    corrido, sitio = "desplazamiento_stop_relativo" in d, "distancia_stop_m" in d
    s = _superficies(d, n) | {
        "h0": "h_{1}|altura_marginal_inicial_m|m", "u0": "u_{1}|angulo_marginal_inicial_rad|rad", "g": r"\bar h|altura_principal_inicial_m|m", "q": r"\bar u|angulo_principal_inicial_rad|rad",
        "e": r"\varepsilon|" + ("desplazamiento_stop_relativo" if corrido else "epsilon_stop") + "|", "z": "d_{s}|distancia_stop_m|m", "y": r"\bar h_{s}|altura_principal_en_stop_m|m", "Y": "h_{s}||m",
    }
    s |= {"g0": r"\bar h_{1}||m", "q0": r"\bar u_{1}||rad"} if corrido or sitio else {"g0": r"\bar h_{1}|altura_principal_inicial_m|m", "q0": r"\bar u_{1}|angulo_principal_inicial_rad|rad"}
    for j in range(1, n):
        s |= {f"h{j}": f"h_{{{j + 1}}}||m", f"g{j}": rf"\bar h_{{{j + 1}}}||m", f"u{j}": f"u_{{{j + 1}}}||rad", f"q{j}": rf"\bar u_{{{j + 1}}}||rad", f"d{j - 1}": f"d_{{{j}}}|espesores_siguientes_m.{j - 1}|m"}

    def rayo(h: str, u: str, v: str, titulo: str):
        for j in range(n):
            if j:
                yield "", f"{h}{j}", f"«{h}{j - 1}» + «d{j - 1}»·«{v}{j - 1}»"
                yield "", f"{u}{j}", f"«{v}{j - 1}»"
            yield titulo if not j else "", f"{v}{j}", _angulo(j, h, u)

    lineas = list(rayo("h", "u", "v", "Rayo marginal, de superficie en superficie"))
    if sitio:
        k = int(d["superficies_antes_del_stop"])
        # delante de la primera superficie se retrocede; detrás de la k se avanza con el ángulo ya refractado
        altura = f"«h{k - 1}» + «z»·«v{k - 1}»" if k else "«h0» - «z»·«u0»"
        lineas += [("El rayo principal tiene que pasar por el centro del diafragma", "Y", altura), ("", "e", r"-\frac{«y»}{«Y»}")]
    if corrido or sitio:
        lineas += [("Rayo principal con el diafragma en su nuevo sitio", "g0", "«g» + «e»·«h0»"), ("", "q0", "«q» + «e»·«u0»")]
    return s, [*lineas, *rayo("g", "q", "w", "Rayo principal, de superficie en superficie"), *_totales(n)]


LEYES: list[Ley] = [
    Ley("seidel_desde_traza_paraxial", {}, (), segun=_dada),
    *(Ley(op, {}, (), segun=_propia) for op in ("seidel_desde_geometria", "seidel_con_stop_desplazado", "seidel_stop_desde_posicion")),
]

__all__ = ["LEYES"]
