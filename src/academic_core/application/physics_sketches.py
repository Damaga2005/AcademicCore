# SPDX-License-Identifier: MIT
"""El dibujo de un problema de Física: fuerzas, rayos, cargas, choques…

Un dibujo es una lista de trazos en las unidades del problema, con «y» hacia arriba; cómo se pinta lo decide la pantalla. Los valores son los que ha
dado el motor: aquí solo se colocan. Las flechas de un mismo tipo (fuerzas entre sí, velocidades entre sí) están a escala.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from academic_core.application.math_solver import number
from academic_core.domain.circuits.physics.calculadoras import calcular

Point = tuple[float, float]
#: Los papeles de un trazo; la pantalla les pone color.
ROLES = ("body", "ground", "soft", "weight", "normal", "friction", "force", "speed", "ray", "plus", "minus")


@dataclass(frozen=True)
class Item:
    kind: str                                               # line, arrow, circle, dot, text
    points: tuple[Point, ...]
    role: str = "body"
    text: str = ""
    r: float = 0.0                                          # radio de un círculo, en unidades del problema
    dash: bool = False
    fill: bool = False
    middle: bool = False                                    # el rótulo, a media flecha y no en la punta


@dataclass(frozen=True)
class Sketch:
    items: tuple[Item, ...]
    about: str                                              # para quien no lo ve
    notes: tuple[str, ...] = ()                             # lo que hay que saber para no leerlo mal
    free: bool = False                                      # los dos ejes con distinta escala


@dataclass
class _Board:
    items: list[Item] = field(default_factory=list)
    said: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    free: bool = False

    def line(self, *points: Point, role: str = "body", dash: bool = False, fill: bool = False) -> None:
        self.items.append(Item("line", points, role, dash=dash, fill=fill))

    def arrow(self, a: Point, b: Point, role: str, text: str = "", dash: bool = False, middle: bool = False) -> None:
        self.items.append(Item("arrow", (a, b), role, text, dash=dash, middle=middle))

    def circle(self, c: Point, r: float, role: str = "body", fill: bool = True, dash: bool = False) -> None:
        self.items.append(Item("circle", (c,), role, r=r, fill=fill, dash=dash))

    def dot(self, c: Point, role: str = "body", text: str = "") -> None:
        self.items.append(Item("dot", (c,), role, text))

    def text(self, at: Point, text: str, role: str = "soft") -> None:
        self.items.append(Item("text", (at,), role, text))

    def angle(self, c: Point, r: float, a: float, b: float, text: str) -> None:
        """El arco de un ángulo, de ``a`` a ``b`` grados, con su valor."""
        if abs(b - a) < 0.5:
            return
        self.line(*(_polar(c, r, a + (b - a) * i / 24) for i in range(25)), role="soft")
        self.text(_polar(c, r * 1.45, (a + b) / 2), text)

    def vectors(self, unit: str, size: float, *vectors: tuple) -> None:
        """Flechas a escala: (origen, dirección en grados, módulo con signo, papel, nombre). La mayor mide ``size``."""
        top = max((abs(v[2]) for v in vectors), default=0.0)
        for origin, angle, value, role, name in vectors:
            if top and abs(value) > 1e-9 * top:
                text = f"{name} = {_n(abs(value))} {unit}"
                self.arrow(origin, _polar(origin, size * value / top, angle), role, text)
                self.said.append(text)
            else:
                self.notes.append(f"{name} vale cero y no se dibuja")

    def done(self, about: str) -> Sketch:
        return Sketch(tuple(self.items), ". ".join([about, *self.said]) + ".", tuple(dict.fromkeys(self.notes)), self.free)


def _n(v: float) -> str:
    return "0" if v == 0 else number(float(v), 3)


def _sub(i: int) -> str:
    return str(i).translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


def _polar(c: Point, r: float, degrees: float) -> Point:
    a = math.radians(degrees)
    return c[0] + r * math.cos(a), c[1] + r * math.sin(a)


_DRAW: dict = {}


def _draws(*ops: str):
    def keep(fn):
        _DRAW.update(dict.fromkeys(ops, fn))
        return fn
    return keep


def sketch(op: str, entry: dict, values: dict) -> Sketch | None:
    """El dibujo de esa operación, o ``None`` si no lo tiene o con esos datos no se puede dibujar."""
    make = _DRAW.get(op)
    if make is None:
        return None
    try:
        out = make(entry, values)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
    if out is None or not all(math.isfinite(c) for i in out.items for p in i.points for c in p):
        return None
    return out


OPS = _DRAW


# -- mecánica --------------------------------------------------------------------------------------------------------------

def _ramp(b: _Board, theta: float) -> Point:
    """La rampa, de base 10; devuelve el punto del que cuelga el cuerpo. Con mucha pendiente se acorta la base, no se cambia el ángulo."""
    c, s = math.cos(math.radians(theta)), math.sin(math.radians(theta))
    foot, top = (0.0, 0.0), (10 * c, 10 * s)
    b.line(foot, (top[0], 0.0), top, foot, role="ground", fill=True)
    b.angle(foot, 1.9, 0, theta, f"{_n(theta)}°")
    return 5.5 * c, 5.5 * s


@_draws("calculadora_dinamica_newton_general")
def _block(e: dict, v: dict) -> Sketch | None:
    theta = e["angulo_plano_deg"]
    if not 0 <= theta < 90:
        return None
    b = _Board()
    x, y = _ramp(b, theta)
    up = theta + 90
    corners = [_polar(_polar((x, y), s, theta), h, up) for s, h in ((-1.0, 0.0), (1.0, 0.0), (1.0, 1.4), (-1.0, 1.4))]
    b.line(*corners, corners[0], fill=True)
    mid = _polar((x, y), 0.7, up)
    slope = [(mid, -90, e["masa_kg"] * e["gravedad_m_s2"], "weight", "mg"), (_polar((x, y), 1.4, up), up, v["fuerza_normal_N"], "normal", "N"), ((x, y), theta, v["fuerza_rozamiento_real_N"], "friction", "Fr")]
    if e["fuerza_externa_paralela_N"]:
        slope.append((_polar(mid, math.copysign(1.0, e["fuerza_externa_paralela_N"]), theta), theta, e["fuerza_externa_paralela_N"], "force", "F"))
    b.vectors("N", 4.5, *slope)
    a = v["aceleracion_m_s2"]
    if v["en_movimiento"]:
        start = _polar(_polar((x, y), 2.4, up), -1.0 if a > 0 else 1.0, theta)
        b.arrow(start, _polar(start, -2.2 if a > 0 else 2.2, theta), "speed", f"a = {_n(abs(a))} m/s²")
        b.notes.append("La aceleración no va a la misma escala que las fuerzas")
    return b.done(f"Bloque en un plano inclinado {_n(theta)} grados, " + ({"rampa_abajo": "que baja", "rampa_arriba": "que sube"}[v["sentido_movimiento"]] if v["en_movimiento"] else "en reposo"))


@_draws("calculadora_solido_rigido_rodadura_general", "rodadura_plano_inclinado")
def _roller(e: dict, v: dict) -> Sketch | None:
    long = "angulo_plano_deg" in e
    theta, m, g = (e["angulo_plano_deg"], e["masa_kg"], e["gravedad_m_s2"]) if long else (e["theta_grados"], e["M"], e["g"])
    friction, a, slips = (v["fuerza_rozamiento_N"], v["aceleracion_centro_masas_m_s2"], v["desliza"]) if long else (v["fuerza_rozamiento_Fr"], v["aceleracion_CM"], not v["rueda_sin_deslizar"])
    if not 0 <= theta < 90:
        return None
    b = _Board()
    touch = _ramp(b, theta)
    up = theta + 90
    c = _polar(touch, 1.3, up)
    b.circle(c, 1.3)
    b.line(c, _polar(c, 1.3, up - 60), role="soft")
    normal = v.get("fuerza_normal", m * g * math.cos(math.radians(theta)))
    b.vectors("N", 4.5, (c, -90, m * g, "weight", "mg"), (touch, up, normal, "normal", "N"), (touch, theta, friction, "friction", "Fr"))
    start = _polar(_polar(c, 1.2, up), -1.4, theta)
    if a > 0:
        b.arrow(start, _polar(start, -2.2, theta), "speed", f"a = {_n(a)} m/s²")
        b.notes.append("La aceleración no va a la misma escala que las fuerzas")
    return b.done(f"Cuerpo redondo en un plano inclinado {_n(theta)} grados, que {'desliza mientras rueda' if slips else 'rueda sin deslizar'}")


@_draws("escalera_apoyada_estatica")
def _ladder(e: dict, v: dict) -> Sketch:
    L, alpha, g = e["L"], e["alpha_grados"], e["g"]
    b = _Board()
    top = _polar((0.0, 0.0), L, 180 - alpha)                 # la pared, a la izquierda
    wall = top[0]
    b.line((wall, 1.25 * top[1] + 0.05 * L), (wall, 0.0), (0.45 * L, 0.0), role="ground")
    b.line((0.0, 0.0), top)
    b.angle((0.0, 0.0), 0.16 * L, 180 - alpha, 180, f"{_n(alpha)}°")
    forces = [((0.0, 0.0), 90, v["normal_suelo_N1"], "normal", "N suelo"), (top, 0, v["normal_pared_N2"], "normal", "N pared"), ((0.0, 0.0), 180, v["fuerza_rozamiento_suelo_Fr"], "friction", "Fr"),
              (_polar((0.0, 0.0), L / 2, 180 - alpha), -90, e["M"] * g, "weight", "Mg")]
    if e["M_persona"] > 0:
        at = _polar((0.0, 0.0), e["L_persona"], 180 - alpha)
        b.dot(at)
        forces.append((at, -90, e["M_persona"] * g, "weight", "mg persona"))
    b.vectors("N", 0.42 * L, *forces)
    return b.done(f"Escalera apoyada a {_n(alpha)} grados del suelo, " + ("en equilibrio" if v["escalera_estable"] else "que resbala: haría falta más rozamiento del que hay"))


@_draws("equilibrio_general_2d")
def _balance(e: dict, v: dict) -> Sketch:
    b = _Board()
    known = [(f[0], f[1], f"F{_sub(i)}" if len(e["fuerzas_conocidas_N"]) > 1 else "F", "force") for i, f in enumerate(e["fuerzas_conocidas_N"], 1)]
    for i, (x, y) in enumerate(e["direcciones"], 1):
        m = v[f"magnitud_{i}_N"]
        known.append((m * x, m * y, f"T{_sub(i)}", "normal"))
        if m < 0:
            b.notes.append(f"T{_sub(i)} sale negativa: tira al revés de la dirección que has dado")
    b.vectors("N", 4.0, *(((0.0, 0.0), math.degrees(math.atan2(y, x)), math.hypot(x, y), role, name) for x, y, name, role in known))
    b.dot((0.0, 0.0))
    top = max(math.hypot(x, y) for x, y, _n_, _r in known) or 1.0
    at = (9.0, 0.0)                                          # al lado, una detrás de otra: si hay equilibrio, se cierra
    route = [at]
    for x, y, _name, _role in known:
        route.append((route[-1][0] + 4 * x / top, route[-1][1] + 4 * y / top))
    left = min(p[0] for p in route)
    shift = max(0.0, 7.0 - left)
    for (a, c), (_x, _y, name, role) in zip(zip(route, route[1:], strict=False), known, strict=True):
        b.arrow((a[0] + shift, a[1]), (c[0] + shift, c[1]), role, name)
    b.notes.append("A la derecha, las mismas fuerzas una detrás de otra: vuelven al principio porque suman cero")
    return b.done("Fuerzas sobre un punto en equilibrio")


@_draws("viga_biapoyada_cargas")
def _beam(e: dict, v: dict) -> Sketch | None:
    L, loads = e["L_m"], sorted((float(a), float(f)) for a, f in e["cargas"])
    if not loads or len(loads) > 12:
        return None
    b = _Board(free=True)
    b.line((0.0, 0.0), (L, 0.0))
    for x in (0.0, L):
        b.line((x, 0.0), (x - 0.025 * L, -0.3), (x + 0.025 * L, -0.3), (x, 0.0), role="ground", fill=True)
    top = max(abs(f) for _a, f in loads)
    for x, f in loads:
        high = 1.4 * abs(f) / top
        if f:
            b.arrow(*(((x, high), (x, 0.0)) if f > 0 else ((x, 0.0), (x, high))), "weight")
        b.text((x, high + 0.45), f"{_n(abs(f))} N", role="body")
    peak = max(top, abs(v["reaccion_izquierda_N"]), abs(v["reaccion_derecha_N"]))
    for x, r, name in ((0.0, v["reaccion_izquierda_N"], "R izq."), (L, v["reaccion_derecha_N"], "R der.")):
        if r:
            ends = ((x, -0.35 - 1.2 * abs(r) / peak), (x, -0.35))
            b.arrow(*(ends if r > 0 else ends[::-1]), "normal", f"{name} = {_n(abs(r))} N")
            b.said.append(f"{name} = {_n(r)} N")
    # cortante y flector salen del motor, preguntándole por secciones a cada lado de cada carga
    cuts = sorted({0.0, L, *(a for a, _f in loads)})
    eps = 1e-9 * L

    def section(x: float) -> tuple[float, float]:
        r = calcular({"operacion": "viga_biapoyada_cargas", "entrada": {**e, "x_seccion_m": x}, "nivel_detalle": "resumen"}).valores
        return r["cortante_en_x_N"], r["momento_en_x_N_m"]
    shear, moment = [(0.0, 0.0)], []
    for x0, x1 in zip(cuts, cuts[1:], strict=False):
        (v0, m0), (v1, m1) = section(x0 + eps), section(x1 - eps)
        shear += [(x0, v0), (x1, v1)]
        moment += [(x0, m0), (x1, m1)]
    shear.append((L, 0.0))
    for base, points, name, unit, role in ((-3.6, shear, "Cortante", "N", "friction"), (-6.6, moment, "Flector", "N·m", "speed")):
        high = max(abs(y) for _x, y in points) or 1.0
        b.line((0.0, base), (L, base), role="ground")
        b.line(*((x, base + y / high) for x, y in points), role=role)
        x, y = max(points, key=lambda p: abs(p[1]))
        b.dot((x, base + y / high), role, f"{name}: {_n(y)} {unit}")
        b.said.append(f"{name} máximo {_n(y)} {unit} en x = {_n(x)} m")
    return b.done(f"Viga de {_n(L)} m con {len(loads)} {'carga' if len(loads) == 1 else 'cargas'}, y debajo su cortante y su momento flector")


@_draws("atwood_con_inercia_polea")
def _atwood(e: dict, v: dict) -> Sketch:
    b = _Board()
    a = v["aceleracion_a_m_s2"]
    r = 1.3
    b.line((0.0, 2.1), (0.0, 0.0), role="ground")
    b.line((-1.8, 2.1), (1.8, 2.1), role="ground")
    b.circle((0.0, 0.0), r)
    b.dot((0.0, 0.0))
    forces = []
    for x, m, t, i in ((-r, e["m1"], v["tension_cuerda_m1_T1_N"], 1), (r, e["m2"], v["tension_cuerda_m2_T2_N"], 2)):
        y = -5.0
        b.line((x, 0.0), (x, y))
        b.line((x - 0.6, y), (x + 0.6, y), (x + 0.6, y - 1.1), (x - 0.6, y - 1.1), (x - 0.6, y), fill=True)
        forces += [((x, y), 90, t, "normal", f"T{_sub(i)}"), ((x, y - 1.1), -90, m * e["g"], "weight", f"m{_sub(i)}g")]
        if a:
            side = x * 2.6
            down = (i == 2) == (a > 0)
            b.arrow((side, y - 0.1), (side, y - 1.5) if down else (side, y + 1.3), "speed", f"a = {_n(abs(a))} m/s²")
    b.vectors("N", 3.2, *forces)
    b.notes.append("La aceleración no va a la misma escala que las fuerzas")
    return b.done("Dos masas colgadas de una polea con masa")


@_draws("pendulo_vertical_huygens")
def _pendulum(e: dict, v: dict) -> Sketch | None:
    if "tension_fondo_N" not in v or not 0 < e["theta0_grados"] <= 180:
        return None
    b = _Board()
    th = e["theta0_grados"]
    b.line((-1.0, 0.0), (1.0, 0.0), role="ground")
    start, low = _polar((0.0, 0.0), 5, -90 - th), (0.0, -5.0)
    b.line((0.0, 0.0), start, role="soft", dash=True)
    b.line(*(_polar((0.0, 0.0), 5, -90 - th * (1 - i / 40)) for i in range(41)), role="soft", dash=True)
    b.circle(start, 0.3)
    b.angle((0.0, 0.0), 1.2, -90 - th, -90, f"{_n(th)}°")
    b.line((0.0, 0.0), low)
    b.circle(low, 0.3)
    b.vectors("N", 3.4, (low, 90, v["tension_fondo_N"], "normal", "T"), (low, -90, e["m"] * e["g"], "weight", "mg"))
    b.arrow(low, (2.6, -5.0), "speed", f"v = {_n(v['velocidad_fondo_m_s'])} m/s")
    b.said.append(f"v = {_n(v['velocidad_fondo_m_s'])} m/s")
    return b.done(f"Péndulo que se suelta a {_n(th)} grados y pasa por el punto más bajo")


def _impact(m1: float, m2: float, before: Point, after: Point, about: str, spring: bool = False) -> Sketch:
    b = _Board()
    top = max(map(abs, (*before, *after))) or 1.0
    r1, r2 = ((0.55 + 0.45 * (m / max(m1, m2)) ** (1 / 3)) for m in (m1, m2))
    for y, title, speeds, gap in ((0.0, "Antes", before, 3.2), (-4.2, "Después", after, 3.2)):
        b.line((-9.5, y - 1.0), (9.5, y - 1.0), role="ground")
        b.text((-8.6, y + 1.3), title)
        if spring and title == "Antes":
            right = gap - r2
            b.line((right - 2.0, y - 0.4), *((right - 1.8 + 1.6 * k / 8, y - 0.4 + (0.25 if k % 2 else -0.25)) for k in range(9)), (right, y - 0.4))
        for x, r, s, i in ((-gap, r1, speeds[0], 1), (gap, r2, speeds[1], 2)):
            c = (x, y - 1.0 + r)
            b.circle(c, r)
            b.text(c, f"m{_sub(i)}", role="body")
            if abs(s) > 1e-9 * top:
                b.arrow((x, c[1] + r + 0.35), (x + 3.0 * s / top, c[1] + r + 0.35), "speed", f"{_n(abs(s))} m/s")
            else:
                b.text((x, c[1] + r + 0.5), "quieto")
            b.said.append(f"{title.lower()}, v{_sub(i)} = {_n(s)} m/s")
    return b.done(about)


@_draws("colision_dos_cuerpos_1d")
def _collision(e: dict, v: dict) -> Sketch:
    kind = "elástico" if e["e"] == 1 else "en el que quedan pegados" if e["e"] == 0 else f"con restitución {_n(e['e'])}"
    return _impact(e["m1"], e["m2"], (e["v1i"], e["v2i"]), (v["v1f"], v["v2f"]), f"Choque {kind}")


@_draws("choque_con_muelle_1d")
def _spring(e: dict, v: dict) -> Sketch:
    return _impact(e["m1"], e["m2"], (e["v1i"], e["v2i"]), (v["velocidad_v1f_SLAB"], v["velocidad_v2f_SLAB"]), "Choque a través de un muelle", spring=True)


@_draws("cruce_rio_relativo")
def _river(e: dict, v: dict) -> Sketch:
    b = _Board()
    k = 3.6 if e["en_kmh"] else 1.0
    unit = "km/h" if e["en_kmh"] else "m/s"
    vr, vb = e["v_rio"] / k, e["v_barca"] / k
    size = 5.0 / max(vr, vb)
    plans = [("El más rápido", 90.0)]
    if v["posible_enfrente"]:
        plans.append(("Justo enfrente", 90.0 + v["cruce_enfrente"]["angulo_aguas_arriba_grados"]))
    wide = 11.0
    b.line((-2.5, 0.0), (wide * len(plans) - 2.5, 0.0), role="ground")
    b.line((-2.5, 6.5), (wide * len(plans) - 2.5, 6.5), role="ground")
    for i, (title, angle) in enumerate(plans):
        o = (i * wide + 1.5, 0.0)
        tip = _polar(o, size * vb, angle)
        end = (tip[0] + size * vr, tip[1])
        b.arrow(o, tip, "force", f"barca {_n(e['v_barca'])} {unit}", middle=True)
        if vr:
            b.arrow(tip, end, "weight", f"río {_n(e['v_rio'])} {unit}", middle=True)
        b.arrow(o, end, "speed", f"{_n(math.hypot(end[0] - o[0], end[1]) / size * k)} {unit}", middle=True)
        b.text((o[0], -0.8), title)
        b.said.append(f"{title}: proa a {_n(abs(angle - 90))} grados aguas arriba")
    if not v["posible_enfrente"]:
        b.notes.append("El río va más deprisa que la barca: no se puede llegar justo enfrente")
    b.notes.append("Son velocidades, no distancias: la flecha resultante marca el rumbo que se sigue visto desde la orilla")
    return b.done("Cruzar un río: velocidad de la barca, del río y la suma")


@_draws("curva_peraltada_rozamiento")
def _bank(e: dict, v: dict) -> Sketch | None:
    if e["cilindro_vertical"] or not 0 < e["theta_grados"] < 80:
        return None
    b = _Board()
    th, g = e["theta_grados"], e["g"]
    x, y = _ramp(b, th)
    up = th + 90
    c = [_polar(_polar((x, y), s, th), h, up) for s, h in ((-1.2, 0.0), (1.2, 0.0), (1.0, 1.0), (-1.0, 1.0))]
    b.line(*c, c[0], fill=True)
    mid = _polar((x, y), 0.5, up)
    for angle, m, role, name in ((-90, 1.0, "weight", "peso"), (up, 1 / math.cos(math.radians(th)), "normal", "normal")):
        b.arrow(mid, _polar(mid, 3.6 * m, angle), role, name)
    b.arrow(mid, (mid[0] - 3.6 * math.tan(math.radians(th)), mid[1]), "speed", f"v²/R = {_n(g * math.tan(math.radians(th)))} m/s²")
    b.notes.append(f"A la velocidad óptima, {_n(v['velocidad_optima_m_s'])} m/s, basta la normal para girar: peso y normal suman hacia el centro de la curva, sin rozamiento")
    return b.done(f"Vehículo en una curva con {_n(th)} grados de peralte, a la velocidad óptima")


# -- óptica ----------------------------------------------------------------------------------------------------------------

@_draws("calculadora_lents_primes_i_dioptres", "calculadora_vibracions_ones_harmonica_optica")
def _lens(e: dict, v: dict) -> Sketch | None:
    if e.get("tipo") == "lente_delgada":
        s, f, h, s2, m = e["posicion_objeto_s_m"], e["distancia_focal_f_m"], e["altura_objeto_y_m"], v.get("posicion_imagen_s_prima_m"), v.get("aumento_lateral")
        mirror = False
    elif e.get("submodo") == "lente":
        s, f, h, s2, m = e["s_objeto_m"], e["focal_imagen_f_prime_m"], e["y_objeto_m"], v.get("distancia_imagen_s_prime_m"), v.get("aumento_lateral_m")
        mirror = False
    elif e.get("submodo") == "espejo":
        s, f, h, s2, m = e["s_objeto_m"], v["distancia_focal_f_m"], e["y_objeto_m"], v.get("distancia_imagen_s_prime_m"), v.get("aumento_lateral_m")
        mirror = True
    else:
        return None
    if s >= 0 or not h or not f:
        return None
    far = s2 is None or not math.isfinite(s2) or abs(s2) > 40 * abs(s)
    b = _Board(free=True)
    out = -1.0 if mirror else 1.0                            # hacia dónde sale la luz
    reach = max(abs(s), 0.0 if far else abs(s2), 1.6 * abs(f)) * 1.15
    tall = max(abs(h), 0.0 if far else abs(m * h), 0.4 * abs(h)) * 1.25
    b.line((-reach, 0.0), (0.12 * reach if mirror and (far or s2 < 0) and f < 0 else reach, 0.0), role="ground")
    if mirror:
        bend = math.copysign(0.02 * reach, f)                # cóncavo (f < 0): los bordes hacia la luz
        b.line(*((bend * (k / 12) ** 2, tall * k / 12) for k in range(-12, 13)))
        b.dot((f, 0.0), "soft", "F")
        b.dot((2 * f, 0.0), "soft", "C")
    else:
        w = 0.025 * reach
        shape = [(w * (1 - (k / 12) ** 2) if f > 0 else w * (0.25 + (k / 12) ** 2), tall * k / 12) for k in range(-12, 13)]
        b.line(*shape, *((-x, y) for x, y in reversed(shape)), shape[0], fill=True)
        b.dot((-f, 0.0), "soft", "F")
        b.dot((f, 0.0), "soft", "F′")
    top = (s, h)
    b.arrow((s, 0.0), top, "force", "Objeto")
    # paralelo al eje, por el centro y por el foco: los tres salen de la punta y se juntan en la de la imagen
    hits = [h, 0.0]
    third = -h * f / (s - f) if mirror else h * f / (s + f) if s + f else None
    if third is not None and math.isfinite(third) and abs(third) <= tall:
        hits.append(third)
    for hit in hits:
        b.line(top, (0.0, hit), role="ray")
        if far:
            end = (out * reach, hit - h / f * out * reach)
        else:
            end_x = s2 if s2 * out > 0 else out * reach
            end = (end_x, hit + (m * h - hit) * end_x / s2)
        if abs(end[1]) > 1.3 * tall:
            end = (end[0] * (t := (math.copysign(1.3 * tall, end[1]) - hit) / (end[1] - hit)), hit + (end[1] - hit) * t)
        b.line((0.0, hit), end, role="ray")
        if not far and s2 * out < 0:                         # la imagen virtual, en la prolongación hacia atrás
            b.line((0.0, hit), (s2, m * h), role="ray", dash=True)
    if far:
        b.notes.append("Los rayos salen paralelos: la imagen se forma en el infinito")
        said = "sin imagen a distancia finita"
    else:
        real = s2 * out > 0
        b.arrow((s2, 0.0), (s2, m * h), "speed", "Imagen", dash=not real)
        said = f"imagen {'real' if real else 'virtual'} a {_n(abs(s2))} m, {'derecha' if m > 0 else 'invertida'} y {'del mismo tamaño' if abs(abs(m) - 1) < 1e-9 else f'con aumento {_n(abs(m))}'}"
        if not real:
            b.notes.append("La imagen es virtual: los rayos no pasan por ella, lo parece al prolongarlos hacia atrás (a trazos)")
    b.notes.append("Las alturas y las distancias van a escalas distintas")
    what = ("Espejo " + ("cóncavo" if f < 0 else "convexo")) if mirror else "Lente " + ("convergente" if f > 0 else "divergente")
    return b.done(f"{what} de focal {_n(abs(f))} m con el objeto a {_n(-s)} m: {said}")


@_draws("calculadora_snell_reflexio_total")
def _snell(e: dict, v: dict) -> Sketch | None:
    n1, n2, i = e["n1"], e["n2"], e["angulo_incidencia_deg"]
    if not 0 <= i < 90:
        return None
    b = _Board()
    if "angulo_vertice_prisma_deg" in e:
        A, dev = e["angulo_vertice_prisma_deg"], v.get("desviacion_minima_prisma_deg")
        if dev is None or not 5 <= A <= 120:
            return None
        half, H = math.radians(A / 2), 6.0
        w = H * math.tan(half)
        b.line((-w, 0.0), (0.0, H), (w, 0.0), (-w, 0.0), fill=True)
        b.angle((0.0, H), 1.0, 270 - A / 2, 270 + A / 2, f"{_n(A)}°")
        y = H * 0.45
        a, c = (-(H - y) * math.tan(half), y), ((H - y) * math.tan(half), y)
        b.line(_polar(a, -5.0, dev / 2), a, c, role="ray")
        b.arrow(c, _polar(c, 5.0, -dev / 2), "ray")
        cross = (0.0, a[1] + (0.0 - a[0]) * math.tan(math.radians(dev / 2)))
        b.line(a, _polar(cross, 3.0, dev / 2), role="soft", dash=True)
        b.line(cross, c, role="soft", dash=True)
        b.angle(cross, 2.4, -dev / 2, dev / 2, f"δ = {_n(dev)}°")
        b.notes.append("Es el paso con desviación mínima: el rayo cruza el prisma en paralelo a la base")
        return b.done(f"Rayo que cruza un prisma de {_n(A)} grados y se desvía {_n(dev)} grados")
    b.line((-5.0, 0.0), (5.0, 0.0), (5.0, -4.6), (-5.0, -4.6), (-5.0, 0.0), role="ground", fill=True)
    b.line((0.0, 4.6), (0.0, -4.6), role="soft", dash=True)
    b.text((-4.0, 0.6), f"n₁ = {_n(n1)}")
    b.text((-4.0, -0.7), f"n₂ = {_n(n2)}")
    b.arrow(_polar((0.0, 0.0), 4.4, 90 + i), (0.0, 0.0), "ray")
    b.angle((0.0, 0.0), 1.5, 90, 90 + i, f"{_n(i)}°")
    b.arrow((0.0, 0.0), _polar((0.0, 0.0), 4.4, 90 - i), "friction", f"reflejado, {_n(100 * v['reflectancia_R'])} %")
    if v["reflexion_total_interna"]:
        b.notes.append("Reflexión total: no pasa luz al otro lado")
        return b.done(f"Rayo que llega a {_n(i)} grados y se refleja entero")
    r = v["angulo_refraccion_deg"]
    b.arrow((0.0, 0.0), _polar((0.0, 0.0), 4.4, r - 90), "speed", f"refractado, {_n(100 * v['transmitancia_T'])} %")
    b.angle((0.0, 0.0), 1.5, -90, r - 90, f"{_n(r)}°")
    return b.done(f"Rayo que llega a {_n(i)} grados y pasa a {_n(r)} grados de la normal")


# -- electricidad y magnetismo ---------------------------------------------------------------------------------------------

def _field(charges: list, x: float, y: float) -> Point:
    ex = ey = 0.0
    for q, cx, cy in charges:
        d = math.hypot(x - cx, y - cy)
        if d:
            ex += q * (x - cx) / d**3
            ey += q * (y - cy) / d**3
    return ex, ey


def field_line(charges: list, x: float, y: float, way: int, size: float) -> list[Point]:
    """Una línea de campo desde un punto, siguiéndola con Runge-Kutta 4 hasta una carga o hasta salir de la vista."""
    out = [(x, y)]
    h = way * size / 90

    def unit(px: float, py: float) -> Point:
        ex, ey = _field(charges, px, py)
        n = math.hypot(ex, ey)
        return (ex / n, ey / n) if n else (0.0, 0.0)
    cx, cy = (sum(c[k] for c in charges) / len(charges) for k in (1, 2))
    for _ in range(700):
        a = unit(x, y)
        b = unit(x + h * a[0] / 2, y + h * a[1] / 2)
        c = unit(x + h * b[0] / 2, y + h * b[1] / 2)
        d = unit(x + h * c[0], y + h * c[1])
        dx, dy = (h * (a[k] + 2 * b[k] + 2 * c[k] + d[k]) / 6 for k in (0, 1))
        if math.hypot(dx, dy) < 0.2 * abs(h):               # un punto de campo nulo
            break
        x, y = x + dx, y + dy
        out.append((x, y))
        if abs(x - cx) > 1.5 * size or abs(y - cy) > 1.1 * size or any(q * way < 0 and math.hypot(x - px, y - py) < size / 45 for q, px, py in charges):
            break
    return out


@_draws("potencial_sistema_carregues_puntuals")
def _charges(e: dict, v: dict) -> Sketch | None:
    places = [(*c["pos"], 0.0, 0.0)[:3] for c in e["cargas"]] + [(*e["punto"], 0.0, 0.0)[:3]]
    flat = next((k for k in (2, 1, 0) if len({p[k] for p in places}) == 1), None)
    if flat is None or len(places) > 13:                     # no están en un plano paralelo a los ejes
        return None
    i, j = (k for k in range(3) if k != flat)
    charges = [(c["q"], p[i], p[j]) for c, p in zip(e["cargas"], places, strict=False) if c["q"]]
    if not charges:
        return None
    at = places[-1][i], places[-1][j]
    seen = [(x, y) for _q, x, y in charges] + [at]
    size = max(max(p[k] for p in seen) - min(p[k] for p in seen) for k in (0, 1)) or 1.0
    b = _Board()
    top = max(abs(q) for q, _x, _y in charges)
    for sign in (1, -1):                                     # salen de las positivas; de las negativas, las que no llegan de otra
        if sign < 0 and any(q > 0 for q, _x, _y in charges) and sum(q for q, _x, _y in charges) >= 0:
            break
        for q, x, y in charges:
            n = max(4, round(14 * abs(q) / top)) if q * sign > 0 else 0
            for k in range(n):
                a = 2 * math.pi * (k + 0.5) / n
                run = field_line(charges, x + size / 40 * math.cos(a), y + size / 40 * math.sin(a), sign, size)
                if len(run) > 3:
                    b.line(*run[::2], role="soft")
                    mid = len(run) * 2 // 5
                    b.items.append(Item("arrow", (run[mid - 1], run[mid]) if sign > 0 else (run[mid], run[mid - 1]), "soft"))
    for q, x, y in charges:
        b.circle((x, y), size / 28, "plus" if q > 0 else "minus")
        b.text((x, y), "+" if q > 0 else "−", role="body")
        b.said.append(f"carga de {_n(q)} C en ({_n(x)}; {_n(y)}) m")
    E = v["campo_electrico_vector_N_C"]
    here, strong = (E[i], E[j]), v["campo_electrico_modulo_N_C"]
    b.dot(at, "force", "P")
    if strong and math.hypot(*here) > 1e-9 * strong:
        k = 0.45 * size / math.hypot(*here)
        b.arrow(at, (at[0] + k * here[0], at[1] + k * here[1]), "force", f"E = {_n(strong)} V/m")
    else:
        b.notes.append("En P el campo es cero")
    axes = "xyz"
    b.notes.append(f"Visto en el plano {axes[i]}{axes[j]}. Las líneas marcan la dirección del campo; donde se juntan, es más fuerte")
    return b.done("Cargas, sus líneas de campo y el campo en el punto P")


@_draws("moviment_carrega_camp_magnetic")
def _orbit(e: dict, v: dict) -> Sketch | None:
    if not e["q"] or not e["B"] or not v["radi_orbita_m"]:
        return None
    b = _Board()
    for x in range(-3, 4):
        for y in range(-3, 4):
            b.text((x * 1.6, y * 1.6), "×")
    b.circle((0.0, 0.0), 3.4, "ray", fill=False)
    b.line((0.0, 0.0), _polar((0.0, 0.0), 3.4, 215), role="soft", dash=True)
    b.text(_polar((0.0, 0.0), 1.9, 200), f"r = {_n(v['radi_orbita_m'])} m")
    p = _polar((0.0, 0.0), 3.4, 45)
    way = 135 if e["q"] * e["B"] > 0 else -45                # B entrando en el papel: la positiva gira al revés que el reloj
    b.circle(p, 0.3, "plus" if e["q"] > 0 else "minus")
    b.arrow(p, _polar(p, 2.4, way), "speed", "v")
    b.arrow(p, _polar(p, 2.0, 225), "force", "F")
    b.notes.append("Las × son el campo B, que entra en el papel" if e["B"] > 0 else "Las × son el sentido contrario al campo, que aquí es negativo")
    if e["theta_deg"] % 180 and abs(e["theta_deg"] - 90) > 1e-9:
        b.notes.append(f"Se ve de frente: además avanza {_n(abs(v['pas_helix_m']))} m por vuelta a lo largo de B")
    return b.done(f"Carga {'positiva' if e['q'] > 0 else 'negativa'} que gira con radio {_n(v['radi_orbita_m'])} m en un campo magnético")


# -- materiales ------------------------------------------------------------------------------------------------------------

@_draws("tensor_tensiones_2d")
def _mohr(e: dict, v: dict) -> Sketch | None:
    top = max(map(abs, (e["sigma_xx_Pa"], e["sigma_yy_Pa"], e["tau_xy_Pa"])))
    s1, s2 = v["sigma1_Pa"], v["sigma2_Pa"]
    if not top or s1 - s2 < 1e-6 * top:
        return None
    k, unit = next((k, u) for k, u in ((1e9, "GPa"), (1e6, "MPa"), (1e3, "kPa"), (1.0, "Pa")) if top >= k or k == 1.0)
    c, r = (s1 + s2) / 2 / k, (s1 - s2) / 2 / k
    b = _Board()
    lo, hi = min(0.0, c - r), max(0.0, c + r)
    room = 0.25 * (hi - lo)
    b.line((lo - room, 0.0), (hi + room, 0.0), role="ground")
    b.line((0.0, -1.25 * r), (0.0, 1.25 * r), role="ground")
    b.text((hi + room, 0.12 * r), "σ")
    b.text((0.0, 1.4 * r), "τ")
    b.circle((c, 0.0), r, "ray", fill=False)
    x, y = (e["sigma_xx_Pa"] / k, e["tau_xy_Pa"] / k), (e["sigma_yy_Pa"] / k, -e["tau_xy_Pa"] / k)
    b.line(x, y, role="soft", dash=True)
    b.dot(x, "force", "X")
    b.dot(y, "force", "Y")
    b.dot((s1 / k, 0.0), "speed", f"σ₁ = {_n(s1 / k)} {unit}")
    b.dot((s2 / k, 0.0), "speed", f"σ₂ = {_n(s2 / k)} {unit}")
    b.dot((c, r), "friction", f"τ máx = {_n(r)} {unit}")
    b.dot((v["sigma_x_prima_Pa"] / k, v["tau_xprima_yprima_Pa"] / k), "normal", f"plano a {_n(e['angulo_grados'])}°")
    b.said += [f"σ₁ = {_n(s1 / k)} {unit}", f"σ₂ = {_n(s2 / k)} {unit}", f"τ máxima = {_n(r)} {unit}"]
    b.notes.append("τ hacia arriba. Un giro del plano en la pieza es el doble en el círculo, y en sentido contrario")
    return b.done("Círculo de Mohr")


__all__ = ["Item", "OPS", "ROLES", "Sketch", "field_line", "sketch"]
