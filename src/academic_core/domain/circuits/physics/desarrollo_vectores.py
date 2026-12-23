# SPDX-License-Identifier: MIT
"""Fórmulas con vectores: proyecciones, cambios de coordenadas, equilibrio, hodógrafa y potenciales (ver ``desarrollo.py``)."""

from __future__ import annotations

from .desarrollo import Ley

_EJES = "xyz"


def _lista(letra: str, nombre: str, ruta: str, unidad: str = "") -> dict[str, str]:
    return {f"{letra}{e}": f"{nombre}_{{{e}}}|{ruta}.{k}|{unidad}" for k, e in enumerate(_EJES)}


def _proyeccion(paralelo: str, ortogonal: str, factor: str):
    s = _lista("v", "v", "v") | _lista("u", "u", "u") | _lista("p", "p", paralelo) | _lista("q", "q", ortogonal) | {"f": f"k|{factor}|", "P": "p|norma_p|", "Q": "q|norma_q|"}
    punto = " + ".join(f"«v{e}»·«u{e}»" for e in _EJES)
    return s, [
        ("Parte de v a lo largo de u", "", r"\vec p\;=\;\frac{\vec v\cdot\vec u}{\vec u\cdot\vec u}\,\vec u"), ("", "f", rf"\frac{{{punto}}}{{«ux»^{{2}} + «uy»^{{2}} + «uz»^{{2}}}}"), *(("", f"p{e}", f"«f»·«u{e}»") for e in _EJES),
        ("Lo que queda es perpendicular", "", r"\vec q\;=\;\vec v - \vec p"), *(("", f"q{e}", f"«v{e}» - «p{e}»") for e in _EJES),
        *([] if factor else [("", "P", r"\sqrt{«px»^{2} + «py»^{2} + «pz»^{2}}"), ("", "Q", r"\sqrt{«qx»^{2} + «qy»^{2} + «qz»^{2}}")]),   # una operación da el factor, la otra los módulos
    ]


_CURVAS = {
    "cilindric": {"s": "A_{s}|{}As|", "p": r"A_{\varphi}|{}Aphi|", "Z": "A_{z}|{}Az|"}, "esferic": {"r": "A_{r}|{}Ar|", "t": r"A_{\theta}|{}Atheta|", "p": r"A_{\varphi}|{}Aphi|"}, "cartesia": {"X": "A_{x}|{}Ax|", "Y": "A_{y}|{}Ay|", "Z": "A_{z}|{}Az|"},
}


def _coordenadas(d):
    """De donde venga a cartesianas y de ahí a donde vaya, con los ángulos del punto que da el motor."""
    pone = {"A" + k.removeprefix("A"): k for k in d["camp"]}      # el campo se admite como «As» o como «s»
    origen, destino = str(d["origen"]).lower(), str(d["desti"]).lower()
    if origen == destino or origen not in _CURVAS or destino not in _CURVAS or "x" not in d["posicio"] or any(v.split("}")[-1][:-1] not in pone for v in _CURVAS[origen].values()):
        return {}, []
    s = {
        "x": "x|punt_cartesia.x|m", "y": "y|punt_cartesia.y|m", "z": "z|punt_cartesia.z|m", "R": "s|punt_cilindric.s|m", "f": r"\varphi|punt_cilindric.phi_deg|°", "T": r"\theta|punt_esferic.theta_deg|°", "N": "A|norma|",
        **{k: v.replace("{}", "") for k, v in _CURVAS["cartesia"].items()},
    }
    s |= {k: v.replace("{}", "") for k, v in _CURVAS[destino].items()}
    for k, v in _CURVAS[origen].items():
        nombre, clave, _ = v.split("|")
        s[k] = f"{nombre}|camp.{pone[clave.removeprefix('{}')]}|"
    if origen != "cartesia" and destino != "cartesia":
        s |= {k: v.split("|")[0] + "||" for k, v in _CURVAS["cartesia"].items() if k not in _CURVAS[origen] and k not in _CURVAS[destino]}
    lineas = [("Dónde está el punto", "R", r"\sqrt{«x»^{2} + «y»^{2}}")]
    if 0 not in (d["posicio"]["x"], d["posicio"]["y"]):
        # el arcotangente solo distingue medio plano: con x < 0 hay que sumar media vuelta
        giro = "" if d["posicio"]["x"] > 0 else r" + \pi" if d["posicio"]["y"] > 0 else r" - \pi"
        lineas.append(("", "f", r"\arctan\left(\frac{«y»}{«x»}\right)" + giro))
    if "esferic" in (origen, destino) and (d["posicio"].get("z") or 0) > 0:
        lineas.append(("", "T", r"\arctan\left(\frac{«R»}{«z»}\right)"))
    c, n = r"\cos\left(«f»\right)", r"\sin\left(«f»\right)"
    C, S = r"\cos\left(«T»\right)", r"\sin\left(«T»\right)"
    if origen == "cilindric":
        lineas += [("A componentes cartesianas", "X", f"«s»·{c} - «p»·{n}"), ("", "Y", f"«s»·{n} + «p»·{c}")]
    elif origen == "esferic":
        lineas += [("A componentes cartesianas", "X", rf"\left(«r»·{S} + «t»·{C}\right)·{c} - «p»·{n}"), ("", "Y", rf"\left(«r»·{S} + «t»·{C}\right)·{n} + «p»·{c}"), ("", "Z", f"«r»·{C} - «t»·{S}")]
    if destino == "cilindric":
        lineas += [("A componentes cilíndricas", "s", f"«X»·{c} + «Y»·{n}"), ("", "p", f"-«X»·{n} + «Y»·{c}")]
    elif destino == "esferic":
        lineas += [("A componentes esféricas", "r", rf"\left(«X»·{c} + «Y»·{n}\right)·{S} + «Z»·{C}"), ("", "t", rf"\left(«X»·{c} + «Y»·{n}\right)·{C} - «Z»·{S}"), ("", "p", f"-«X»·{n} + «Y»·{c}")]
    return s, [*lineas, ("El módulo no cambia", "N", r"\sqrt{" + " + ".join(f"«{k}»^{{2}}" for k in _CURVAS[destino]) + "}")]


def _hodografa(d):
    n = len(d["velocidades_m_s"])
    if not 2 <= n <= 6:
        return {}, []
    s = {"L": "L|longitud_hodografa_m_s|m/s", "A": "A|area_barrida_m2_s2|m^{2}/s^{2}"} | {f"{e}{i}": f"v_{{{e}{i + 1}}}|velocidades_m_s.{i}.{k}|m/s" for i in range(n) for k, e in enumerate("xy")} | {f"v{i}": f"v_{{{i + 1}}}||m/s" for i in range(n)}
    tramos = range(n - 1)
    return s, [
        *(("Rapidez en cada instante" if not i else "", f"v{i}", rf"\sqrt{{«x{i}»^{{2}} + «y{i}»^{{2}}}}") for i in range(n)),
        ("Cuánto recorre la punta del vector velocidad", "L", " + ".join(rf"\sqrt{{\left(«x{i + 1}» - «x{i}»\right)^{{2}} + \left(«y{i + 1}» - «y{i}»\right)^{{2}}}}" for i in tramos)),
        ("Área que barre", "A", r"\frac{" + " + ".join(rf"\left(«x{i}»·«y{i + 1}» - «y{i}»·«x{i + 1}»\right)" for i in tramos) + "}{2}"),
    ]


def _cinetico(_d):
    s = _lista("r", "r", "r_CM", "m") | _lista("v", "v", "v_CM", "m/s") | _lista("T", "L", "L_total_SLAB", r"kg\cdot m^{2}/s") | {"m": "m|m_particula|kg", "R": "R|R|m", "w": r"\omega|omega_z|rad/s", "I": r"L'|L_prime_SCM.2|kg\cdot m^{2}/s"}
    s |= {f"C{e}": f"L_{{CM,{e}}}|L_CM_orbital.{k}|kg\\cdot m^{{2}}/s" for k, e in enumerate(_EJES)}
    return s, [
        ("Giro alrededor de su centro: dos masas a distancia R", "I", "2·«m»·«R»^{2}·«w»"), ("El centro de masas también se mueve respecto al origen", "", r"\vec L_{CM}\;=\;\vec r_{CM}\times 2m\,\vec v_{CM}"),
        ("", "Cx", r"2·«m»·\left(«ry»·«vz» - «rz»·«vy»\right)"), ("", "Cy", r"2·«m»·\left(«rz»·«vx» - «rx»·«vz»\right)"), ("", "Cz", r"2·«m»·\left(«rx»·«vy» - «ry»·«vx»\right)"), ("Momento cinético total", "Tz", "«Cz» + «I»"),
    ]


def _equilibrio(d):
    """Tres fuerzas de dirección conocida: regla de Cramer."""
    n = len(d["fuerzas_conocidas_N"])
    s = {f"{'abc'[j]}{e}": f"d_{{{j + 1}{e}}}|direcciones.{j}.{k}|" for j in range(3) for k, e in enumerate(_EJES)} | {f"P{e}": f"P_{{{e}}}||N" for e in _EJES} | {f"k{i}{e}": f"P_{{{i + 1}{e}}}|fuerzas_conocidas_N.{i}.{k}|N" for i in range(n) for k, e in enumerate(_EJES)}
    s |= {"D": "D||", **{f"n{j}": f"n_{{{j + 1}}}||" for j in range(3)}, **{f"F{j}": f"F_{{{j + 1}}}|magnitud_{j + 1}_N|N" for j in range(3)}}

    def det(a: str, b: str, c: str) -> str:
        return rf"«{a}x»·\left(«{b}y»·«{c}z» - «{b}z»·«{c}y»\right) - «{a}y»·\left(«{b}x»·«{c}z» - «{b}z»·«{c}x»\right) + «{a}z»·\left(«{b}x»·«{c}y» - «{b}y»·«{c}x»\right)"
    return s, [
        ("Las fuerzas conocidas, sumadas", "Px", " + ".join(f"«k{i}x»" for i in range(n))), ("", "Py", " + ".join(f"«k{i}y»" for i in range(n))), ("", "Pz", " + ".join(f"«k{i}z»" for i in range(n))),
        ("En equilibrio la suma es cero en los tres ejes", "", r"F_{1}\frac{\vec d_{1}}{n_{1}} + F_{2}\frac{\vec d_{2}}{n_{2}} + F_{3}\frac{\vec d_{3}}{n_{3}} + \vec P\;=\;\vec 0"),
        *(("Largo de cada dirección (no tiene por qué ser unitaria)" if not j else "", f"n{j}", rf"\sqrt{{«{x}x»^{{2}} + «{x}y»^{{2}} + «{x}z»^{{2}}}}") for j, x in enumerate("abc")), ("Determinante de las direcciones", "D", det("a", "b", "c")),
        ("Cada fuerza: su columna, cambiada por −P", "F0", rf"-«n0»·\frac{{{det('P', 'b', 'c')}}}{{«D»}}"), ("", "F1", rf"-«n1»·\frac{{{det('a', 'P', 'c')}}}{{«D»}}"), ("", "F2", rf"-«n2»·\frac{{{det('a', 'b', 'P')}}}{{«D»}}"),
    ]


def _gauge(_d):
    s = _lista("t", r"\dot A", "dAdt_constante", "V/m") | _lista("r", "r", "punto_r_m", "m")
    s |= {f"a{e}": f"A_{{0{e}}}|A0.{k}|T\\cdot m" for k, e in enumerate(_EJES)} | {f"g{e}": rf"\partial_{{{e}}}\phi|grad_phi_V_m.{k}|V/m" for k, e in enumerate(_EJES)} | {f"c{e}": rf"\partial_{{{e}}}\chi|gradiente_chi.{k}|T\cdot m" for k, e in enumerate(_EJES)}
    s |= {f"M{a}{b}": f"M_{{{a}{b}}}|matriz_M_3x3.{i}.{j}|T" for i, a in enumerate(_EJES) for j, b in enumerate(_EJES)}
    s |= {f"E{e}": f"E_{{{e}}}|E_pred_{e}_V_m|V/m" for e in _EJES} | {f"B{e}": f"B_{{{e}}}|B_pred_{e}_T|T" for e in _EJES} | {f"A{e}": f"A_{{{e}}}|A_{e}_T_m|T\\cdot m" for e in _EJES} | {f"N{e}": f"A'_{{{e}}}|A_prima_{e}_T_m|T\\cdot m" for e in _EJES}
    s |= {"f": r"\phi_{0}|phi_en_origen_V|V", "F": r"\phi|phi_en_punto_V|V"}
    return s, [
        ("Campo eléctrico de los potenciales", "", r"\vec E\;=\;-\nabla\phi - \frac{\partial\vec A}{\partial t}"), *(("", f"E{e}", f"-«g{e}» - «t{e}»") for e in _EJES),
        ("Campo magnético: el rotacional de A = A₀ + M·r", "Bx", "«Mzy» - «Myz»"), ("", "By", "«Mxz» - «Mzx»"), ("", "Bz", "«Myx» - «Mxy»"),
        ("Potenciales en el punto", "F", "«f» + «gx»·«rx» + «gy»·«ry» + «gz»·«rz»"), *(("", f"A{e}", f"«a{e}» + «M{e}x»·«rx» + «M{e}y»·«ry» + «M{e}z»·«rz»") for e in _EJES),
        ("Otro A que da los mismos campos", "", r"\vec A'\;=\;\vec A + \nabla\chi"), *(("", f"N{e}", f"«A{e}» + «c{e}»") for e in _EJES),
    ]


def _balance(d):
    """Corrientes que entran y salen de un volumen de control: masa, energía y fuerza sobre la pared."""
    grupos = (("i", "corrientes_entrada", len(d["corrientes_entrada"])), ("o", "corrientes_salida", len(d["corrientes_salida"])))
    if sum(n for *_x, n in grupos) > 4:
        return {}, []
    s = {"g": "g|=g_std|m/s^{2}", "Q": r"\dot Q|calor_suministrado_W|W", "W": r"\dot W|trabajo_producido_W|W", "Mi": r"\dot m_{ent}|flujo_masa_entrada_kg_s|kg/s", "Mo": r"\dot m_{sal}|flujo_masa_salida_kg_s|kg/s", "Ei": r"\dot E_{ent}|energia_entrada_W|W", "Eo": r"\dot E_{sal}|energia_salida_W|W", "R": r"\Delta\dot E|residuo_energia_W|W"}
    s |= {f"P{e}": f"F_{{p,{e}}}|fuerza_presion_{e}_N|N" for e in _EJES} | {f"J{e}": rf"\Delta\dot p_{{{e}}}|flujo_momento_{e}_kg_m_s2|N" for e in _EJES} | {f"F{e}": f"F_{{{e}}}|fuerza_pared_{e}_N|N" for e in _EJES}
    masa, energia, empuja, lleva = {}, {}, {e: [] for e in _EJES}, {e: {"i": [], "o": []} for e in _EJES}
    numero = 0
    for letra, clave, n in grupos:
        for i in range(n):
            numero += 1
            k, r = f"{letra}{i}", f"{clave}.{i}"
            s |= {f"m{k}": rf"\dot m_{{{numero}}}|{r}.flujo_masa_kg_s|kg/s", f"h{k}": f"h_{{{numero}}}|{r}.entalpia_J_kg|J/kg", f"z{k}": f"z_{{{numero}}}|{r}.altura_m|m", f"p{k}": f"p_{{{numero}}}|{r}.presion_Pa|Pa", f"a{k}": f"S_{{{numero}}}|{r}.area_m2|m^{{2}}"}
            s |= {f"v{k}{e}": f"v_{{{numero}{e}}}|{r}.velocidad_m_s.{q}|m/s" for q, e in enumerate(_EJES)} | {f"n{k}{e}": f"n_{{{numero}{e}}}|{r}.direccion_normal.{q}|" for q, e in enumerate(_EJES)}
            masa.setdefault(letra, []).append(f"«m{k}»")
            energia.setdefault(letra, []).append(rf"«m{k}»·\left(«h{k}» + \frac{{«v{k}x»^{{2}} + «v{k}y»^{{2}} + «v{k}z»^{{2}}}}{{2}} + «g»·«z{k}»\right)")
            for e in _EJES:
                empuja[e].append(f"«p{k}»·«a{k}»·«n{k}{e}»")
                lleva[e][letra].append(f"«m{k}»·«v{k}{e}»")
    usa = [e for q, e in enumerate(_EJES) if any(c["velocidad_m_s"][q] or c["direccion_normal"][q] for c in (*d["corrientes_entrada"], *d["corrientes_salida"]))]
    return s, [
        ("Masa que entra y que sale", "Mi", " + ".join(masa["i"])), ("", "Mo", " + ".join(masa["o"])), ("Energía que lleva cada corriente: entalpía, cinética y potencial", "Ei", " + ".join(energia["i"])), ("", "Eo", " + ".join(energia["o"])),
        ("Balance: lo que no cuadra se queda dentro", "R", "«Ei» + «Q» - «Eo» - «W»"),
        *((("Fuerza de las paredes sobre el fluido" if e == usa[0] else ""), f"J{e}", " + ".join(lleva[e]["o"]) + "".join(f" - {x}" for x in lleva[e]["i"])) for e in usa),
        *(("", f"P{e}", r"-\left(" + " + ".join(empuja[e]) + r"\right)") for e in usa), *(("", f"F{e}", f"«J{e}» - «P{e}»") for e in usa),
    ]


_TENSOR = {k: f"\\{'sigma' if k[0] == k[1] else 'tau'}_{{{k}}}|s{k}_Pa|Pa" for k in ("xx", "yy", "zz", "xy", "xz", "yz")} | {
    "q": r"\sigma_{m}||Pa", "J": "J_{2}||Pa^{2}", "D": "J_{3}||Pa^{3}", "p": "p||Pa", "t": r"\theta||",
    "a": r"\sigma_{1}|tension_principal_max_Pa|Pa", "b": r"\sigma_{2}|tension_principal_media_Pa|Pa", "c": r"\sigma_{3}|tension_principal_min_Pa|Pa", "P": "P|presion_hidrostatica_Pa|Pa", "V": r"\sigma_{VM}|tension_von_mises_Pa|Pa", "T": r"\sigma_{T}|criterio_tresca_Pa|Pa",
}
_AX, _AY, _AZ = (rf"\left(«{k}» - «q»\right)" for k in ("xx", "yy", "zz"))

LEYES: list[Ley] = [
    Ley("descomposicio_vectorial_i_projeccio", *_proyeccion("p_paral_lel", "q_ortogonal", "factor_projeccio")),
    Ley("calculadora_camps_curvilinis_i_vectors", *_proyeccion("p_paralelo", "q_ortogonal", ""), {"modo": "descomposicio_ortogonal"}),
    Ley("transformacio_camps_coordenades_curvilinies", {}, (), segun=_coordenadas),
    Ley("hodografa_trayectoria", {}, (), segun=_hodografa),
    Ley("momento_cinetico_sistema", {}, (), segun=_cinetico),
    Ley("equilibrio_general_3d", {}, (), segun=_equilibrio),
    Ley("potenciales_gauge", {}, (), segun=_gauge),
    Ley("balance_volumen_control_abierto", {}, (), segun=_balance),
    Ley("tensor_tensiones_3d_principales", _TENSOR, [
        ("Tensión media y lo que se aparta de ella", "q", r"\frac{«xx» + «yy» + «zz»}{3}"), ("", "J", rf"\frac{{{_AX}^{{2}} + {_AY}^{{2}} + {_AZ}^{{2}}}}{{2}} + «xy»^{{2}} + «xz»^{{2}} + «yz»^{{2}}"),
        ("", "D", rf"{_AX}·\left({_AY}·{_AZ} - «yz»^{{2}}\right) - «xy»·\left(«xy»·{_AZ} - «yz»·«xz»\right) + «xz»·\left(«xy»·«yz» - {_AY}·«xz»\right)"),
        ("Tensiones principales: las tres raíces reales de la cúbica", "p", r"\sqrt{\frac{«J»}{3}}"), ("", "t", r"\frac{1}{3}·\arccos\left(\frac{«D»}{2·«p»^{3}}\right)"),
        ("", "a", r"«q» + 2·«p»·\cos\left(«t»\right)"), ("", "c", r"«q» + 2·«p»·\cos\left(«t» + \frac{2·\pi}{3}\right)"), ("", "b", "3·«q» - «a» - «c»"),
        ("Presión hidrostática", "P", "-«q»"), ("Criterios de fluencia", "V", r"\sqrt{\frac{\left(«a» - «b»\right)^{2} + \left(«b» - «c»\right)^{2} + \left(«c» - «a»\right)^{2}}{2}}"), ("", "T", "«a» - «c»"),
    ]),
]

__all__ = ["LEYES"]
