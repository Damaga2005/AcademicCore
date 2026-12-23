# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: helpers de graficas cientificas (oleada 3, §9.15).

Construyen el `Graph`/`Serie` del contrato de MathLab desde datos
calculados por las operaciones: muestreo de funciones con filtrado de
no-finitos y descripcion accesible obligatoria (el texto alternativo
que consume la UI y `como_texto`).
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Iterable, Sequence

from academic_core.domain.circuits.mathlab.contract import Graph, Serie
from academic_core.domain.circuits.physics.constantes import valor as _cte


def serie_xy(nombre: str, xs: Sequence[float], ys: Sequence[float]) -> Serie:
    return Serie(name=nombre, xs=tuple(float(x) for x in xs), ys=tuple(float(y) for y in ys))


def grafica_xy(
    series: Iterable[Serie], x_label: str, y_label: str, description: str
) -> Graph:
    return Graph(
        series=tuple(series), x_label=x_label, y_label=y_label,
        description=description,
    )


def muestrear(
    funcion: Callable[[float], float], x0: float, x1: float, n: int = 101
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Muestrea `funcion` en n puntos de [x0, x1], descartando no-finitos."""
    if n < 2:
        raise ValueError("muestrear requiere n >= 2")
    xs: list[float] = []
    ys: list[float] = []
    for i in range(n):
        x = x0 + (x1 - x0) * i / (n - 1)
        try:
            y = float(funcion(x))
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if math.isfinite(x) and math.isfinite(y):
            xs.append(float(x))
            ys.append(y)
    return tuple(xs), tuple(ys)

def fotogramas_prefijo(
    xs: Sequence[float], ys: Sequence[float], n_fotogramas: int = 25
) -> tuple[tuple[tuple[float, ...], tuple[float, ...]], ...]:
    """Fotogramas temporales como prefijos crecientes de una serie calculada.

    Cada fotograma es la serie truncada en un conteo creciente de puntos
    (de 2 a N), de modo que reproducirlos dibuja la curva «en el tiempo»
    sin interpolar: son estados calculados, no transiciones inventadas
    (§9.15.5). Devuelve tupla de (xs_prefijo, ys_prefijo).
    """
    if n_fotogramas < 2:
        raise ValueError("fotogramas_prefijo requiere n_fotogramas >= 2")
    xs_t = tuple(float(x) for x in xs)
    ys_t = tuple(float(y) for y in ys)
    if len(xs_t) != len(ys_t):
        raise ValueError("xs e ys deben tener la misma longitud")
    total = len(xs_t)
    if total < 2:
        return ((xs_t, ys_t),) if total == 1 else ()
    conteos: list[int] = []
    for i in range(n_fotogramas):
        k = 2 + round((total - 2) * i / (n_fotogramas - 1))
        if not conteos or k > conteos[-1]:
            conteos.append(k)
    if conteos[-1] != total:
        conteos.append(total)
    return tuple((xs_t[:k], ys_t[:k]) for k in conteos)


def lineas_campo_carga_puntual(
    q_c: float, n_lineas: int = 12, r_min: float = 1.0, r_max: float = 5.0,
    n_puntos: int = 25,
) -> tuple[tuple[str, tuple[float, ...], tuple[float, ...], tuple[float, ...]], ...]:
    """Líneas radiales del campo de una carga puntual para escenas 3D (§9.15.4).

    Direcciones deterministas (esfera de Fibonacci) y muestreo radial
    uniforme entre r_min y r_max. El criterio de dibujo se declara: las
    líneas son radiales y su densidad/escala es visual (normalización de
    escena), no una magnitud física; el sentido entrante/saliente lo da
    el signo de q_c y se nombra en cada curva. Con q_c == 0 no hay líneas.
    Formato: curvas (nombre, xs, ys, zs) para `PlotView3D.set_datos`.
    """
    if n_lineas < 1 or n_puntos < 2 or not (0.0 < r_min < r_max):
        raise ValueError("lineas_campo_carga_puntual: n_lineas>=1, n_puntos>=2, 0<r_min<r_max")
    if q_c == 0.0:
        return ()
    sentido = "saliente" if q_c > 0 else "entrante"
    radios = tuple(r_min + (r_max - r_min) * i / (n_puntos - 1) for i in range(n_puntos))
    curvas = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_lineas):
        y_dir = 1.0 - (i / max(1, n_lineas - 1)) * 2.0 if n_lineas > 1 else 0.0
        rad = math.sqrt(max(0.0, 1.0 - y_dir * y_dir))
        theta = golden * i
        dx, dy, dz = math.cos(theta) * rad, y_dir, math.sin(theta) * rad
        curvas.append((
            f"línea E {sentido}",
            tuple(dx * r for r in radios),
            tuple(dy * r for r in radios),
            tuple(dz * r for r in radios),
        ))
    return tuple(curvas)

def grafica_con_banda(
    nombre: str,
    xs: Sequence[float],
    ys: Sequence[float],
    sigma: float | Sequence[float],
    x_label: str,
    y_label: str,
    descripcion: str,
) -> Graph:
    """Gráfica con banda de incertidumbre ±1σ alrededor de una curva (PHY-VIS-007).

    Series: nombre (valor central), ``nombre +1σ`` y ``nombre -1σ``.
    `sigma` puede ser un escalar o una secuencia de igual longitud.
    """
    xs_t = tuple(float(x) for x in xs)
    ys_t = tuple(float(y) for y in ys)
    if len(xs_t) != len(ys_t) or not xs_t:
        raise ValueError("grafica_con_banda: xs e ys de igual longitud no vacía")
    if isinstance(sigma, (int, float)):
        sig_t = tuple(float(sigma) for _ in ys_t)
    else:
        sig_t = tuple(float(s) for s in sigma)
    if len(sig_t) != len(ys_t):
        raise ValueError("grafica_con_banda: sigma de igual longitud que ys")
    return grafica_xy(
        [
            serie_xy(nombre, xs_t, ys_t),
            serie_xy(f"{nombre} +1σ", xs_t, [y + s for y, s in zip(ys_t, sig_t)]),
            serie_xy(f"{nombre} -1σ", xs_t, [y - s for y, s in zip(ys_t, sig_t)]),
        ],
        x_label,
        y_label,
        descripcion,
    )


def serie_residuos(
    xs: Sequence[float],
    ys_observados: Sequence[float],
    ys_predichos: Sequence[float],
    nombre: str = "residuos",
) -> Serie:
    """Serie de residuos observado − predicho frente a x (PHY-VIS-007)."""
    xs_t = tuple(float(x) for x in xs)
    obs = tuple(float(y) for y in ys_observados)
    pred = tuple(float(y) for y in ys_predichos)
    if not (len(xs_t) == len(obs) == len(pred)):
        raise ValueError("serie_residuos: xs, observados y predichos de igual longitud")
    return serie_xy(nombre, xs_t, [o - p for o, p in zip(obs, pred)])


def csv_de_grafica(graph: Graph) -> str:
    """CSV textual de un `Graph` con metadatos (ejes y descripción), §9.15.6."""
    lineas = [
        f"# x: {graph.x_label}",
        f"# y: {graph.y_label}",
        f"# descripcion: {graph.description}",
    ]
    for serie in graph.series:
        lineas.append(f"# serie: {serie.name}")
        lineas.append("x,y")
        for x, y in zip(serie.xs, serie.ys):
            lineas.append(f"{x:.17g},{y:.17g}")
    return "\n".join(lineas) + "\n"

def malla_esfera_equipotencial(
    radio: float, n_lat: int = 10, n_lon: int = 14,
    centro: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[str, int, int, tuple[tuple[float, float, float], ...]]:
    """Malla esférica equipotencial parametrizada para `PlotView3D` (PHY-VIS-003).

    Formato mallas: (nombre, nu, nv, puntos) con nu*nv puntos en orden
    fila a fila (latitud × longitud, con la costura longitudinal cerrada
    duplicando el primer meridiano). Todos los puntos están a distancia
    `radio` del centro: para una carga puntual son superficies V = cte.
    """
    if radio <= 0 or n_lat < 2 or n_lon < 3:
        raise ValueError("malla_esfera_equipotencial: radio>0, n_lat>=2, n_lon>=3")
    cx, cy, cz = (float(c) for c in centro)
    puntos: list[tuple[float, float, float]] = []
    for i in range(n_lat):
        lat = -math.pi / 2.0 + math.pi * i / (n_lat - 1)
        cos_lat = math.cos(lat)
        for j in range(n_lon):
            lon = 2.0 * math.pi * j / (n_lon - 1)
            puntos.append((
                cx + radio * cos_lat * math.cos(lon),
                cy + radio * cos_lat * math.sin(lon),
                cz + radio * math.sin(lat),
            ))
    return (f"equipotencial r={radio:g} m", n_lat, n_lon, tuple(puntos))


def mallas_equipotenciales_carga(
    q_c: float,
    radios: Sequence[float] = (1.5, 3.0, 4.5),
    n_lat: int = 10,
    n_lon: int = 14,
) -> tuple[tuple[str, int, int, tuple[tuple[float, float, float], ...]], ...]:
    """Esferas equipotenciales de una carga puntual (misma geometría para ±Q).

    Devuelve una malla por radio; con q_c == 0 no hay campo y se devuelve
    tupla vacía (V≡0 no define superficies). El valor de V en cada esfera
    es k·Q/r y su signo lo da Q, declarado en la UI.
    """
    if q_c == 0.0:
        return ()
    return tuple(malla_esfera_equipotencial(float(r), n_lat, n_lon) for r in radios)

def huella_grafica(graph: Graph) -> str:
    """Huella determinista (sha256) de los datos de una gráfica (PHY-VIS-006).

    Arnés de snapshot de regresión a nivel de datos. Cada eje de cada serie se
    escribe como su escala (máximo en valor absoluto) y los puntos divididos
    por ella, con 12 cifras decimales: el último bit de la libm de cada
    plataforma (p. ej. un cos(π/2) de 6e-17) no la altera; un cambio en ejes,
    descripción, nombres, número de puntos o valores por encima de ~1e-12 de
    la escala, sí. No es una captura de píxeles ni una prueba de corrección
    física.
    """
    h = hashlib.sha256()
    for texto in (graph.x_label, graph.y_label, graph.description):
        h.update(texto.encode("utf-8"))
    for serie in graph.series:
        h.update(serie.name.encode("utf-8"))
        for valores in (serie.xs, serie.ys):
            escala = max((abs(v) for v in valores), default=0.0) or 1.0
            h.update(f"|{len(valores)};{escala:.12g};".encode())
            # «+ 0.0» convierte -0.0 en 0.0
            h.update("".join(f"{round(v / escala, 12) + 0.0:.12f};" for v in valores).encode())
    return h.hexdigest()


def informe_grafica_texto(
    graph: Graph,
    operacion: str,
    metodo: str,
    unidades: dict[str, str] | None = None,
    hipotesis: Iterable[tuple[str, str]] = (),
    fuente: str = "PhysicsLab (cálculo local)",
    version: str = "",
) -> str:
    """Bloque de informe completo de una gráfica (§9.15.6, PHY-VIS-006).

    Incluye figura (descripción accesible y ejes), series con conteo de
    puntos y unidades conocidas, método/sello, hipótesis, fuente y versión.
    """
    unidades = unidades or {}
    lineas = [
        f"# Informe de gráfica — {operacion}",
        "",
        f"- Fuente: {fuente}",
        f"- Versión: {version}",
        f"- Método (sello de verificación): {metodo}",
        "",
        "## Figura",
        "",
        graph.description,
        f"- Ejes: x = {graph.x_label} · y = {graph.y_label}",
        "",
        "## Series",
        "",
    ]
    for serie in graph.series:
        unidad = unidades[serie.name] if serie.name in unidades else ""
        sufijo = f" ({unidad})" if unidad else ""
        lineas.append(f"- {serie.name}: {len(serie.xs)} puntos{sufijo}")
    lineas += ["", "## Hipótesis", ""]
    hip = list(hipotesis)
    if hip:
        for nombre, estado in hip:
            lineas.append(f"- {nombre}: {estado}")
    else:
        lineas.append("- (ninguna declarada)")
    lineas.append("")
    return "\n".join(lineas)

ELEMENTOS_PROYECTO_VALIDOS: tuple[str, ...] = (
    "apoyo_simple", "apoyo_fijo", "polea_fija", "restriccion_lisa",
)


def proyecto_dcl_a_texto(
    fuerzas: Iterable[tuple[str, float, float]], elementos: Iterable[str]
) -> str:
    """Serializa el proyecto DCL (fuerzas y elementos) a JSON versionado (§9.15.6)."""
    datos = {
        "version": 1,
        "fuerzas": [
            {"nombre": str(nombre), "fx": float(fx), "fy": float(fy)}
            for nombre, fx, fy in fuerzas
        ],
        "elementos": [str(e) for e in elementos],
    }
    return json.dumps(datos, ensure_ascii=False, indent=2)


def proyecto_dcl_desde_texto(
    texto: str,
) -> tuple[list[tuple[str, float, float]], list[str]]:
    """Valida y deserializa un proyecto DCL JSON (versión 1).

    Lanza ValueError con el motivo si el formato no es el declarado:
    versión soportada, fuerzas numéricas finitas y elementos conocidos.
    """
    try:
        datos = json.loads(texto)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"proyecto DCL no es JSON válido: {exc}") from None
    if not isinstance(datos, dict) or datos.get("version") != 1:
        raise ValueError("proyecto DCL: se requiere version 1")
    fuerzas_raw = datos.get("fuerzas")
    elementos_raw = datos.get("elementos")
    if not isinstance(fuerzas_raw, list) or not isinstance(elementos_raw, list):
        raise ValueError("proyecto DCL: 'fuerzas' y 'elementos' deben ser listas")
    fuerzas: list[tuple[str, float, float]] = []
    for i, f in enumerate(fuerzas_raw):
        if not isinstance(f, dict):
            raise ValueError(f"proyecto DCL: fuerzas[{i}] debe ser un objeto")
        try:
            fx = float(f["fx"])
            fy = float(f["fy"])
            nombre = str(f["nombre"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"proyecto DCL: fuerzas[{i}] requiere nombre/fx/fy numéricos") from None
        if not (math.isfinite(fx) and math.isfinite(fy)):
            raise ValueError(f"proyecto DCL: fuerzas[{i}] no finitas")
        fuerzas.append((nombre, fx, fy))
    elementos: list[str] = []
    for e in elementos_raw:
        if e not in ELEMENTOS_PROYECTO_VALIDOS:
            raise ValueError(
                f"proyecto DCL: elemento desconocido {e!r} "
                f"(válidos: {', '.join(ELEMENTOS_PROYECTO_VALIDOS)})")
        elementos.append(str(e))
    return fuerzas, elementos


def campo_carga_puntual_en(
    q_c: float, punto: tuple[float, float, float]
) -> tuple[float, tuple[float, float, float], float]:
    """Potencial y campo de una carga puntual en un punto (PHY-VIS-003).

    Devuelve (V, (Ex,Ey,Ez), |E|) en SI. En el origen (singular) lanza
    ValueError: la consulta de punto no inventa un valor en la carga.
    """
    x, y, z = (float(punto[0]), float(punto[1]), float(punto[2]))
    r = math.sqrt(x * x + y * y + z * z)
    if r <= 0:
        raise ValueError("punto en la carga (singular): E y V no están definidos")
    ke = _cte("ke_coulomb")
    v = ke * q_c / r
    factor = ke * q_c / (r ** 3)
    campo = (factor * x, factor * y, factor * z)
    return v, campo, abs(v) / r

def potencial_cargas_en(
    cargas: Iterable[tuple[float, tuple[float, float, float]]],
    punto: tuple[float, float, float],
) -> float:
    """Potencial SI de un conjunto de cargas puntuales en un punto (PHY-VIS-003).

    `cargas`: iterable de (Q_C, (x,y,z)). Lanza ValueError si el punto
    coincide con alguna carga (singular).
    """
    px, py, pz = float(punto[0]), float(punto[1]), float(punto[2])
    ke = _cte("ke_coulomb")
    total = 0.0
    for q_c, (cx, cy, cz) in cargas:
        dx, dy, dz = px - float(cx), py - float(cy), pz - float(cz)
        r = math.sqrt(dx * dx + dy * dy + dz * dz)
        if r <= 0:
            raise ValueError("punto sobre una carga (singular): V no definido")
        total += ke * float(q_c) / r
    return total


def campo_cargas_en(
    cargas: Iterable[tuple[float, tuple[float, float, float]]],
    punto: tuple[float, float, float],
) -> tuple[float, tuple[float, float, float], float]:
    """(V, E, |E|) de cargas puntuales en un punto, por superposición SI."""
    px, py, pz = float(punto[0]), float(punto[1]), float(punto[2])
    ke = _cte("ke_coulomb")
    v_total = 0.0
    ex = ey = ez = 0.0
    for q_c, (cx, cy, cz) in cargas:
        dx, dy, dz = px - float(cx), py - float(cy), pz - float(cz)
        r2 = dx * dx + dy * dy + dz * dz
        if r2 <= 0:
            raise ValueError("punto sobre una carga (singular): E no definido")
        r = math.sqrt(r2)
        factor = ke * float(q_c) / (r2 * r)
        ex += factor * dx
        ey += factor * dy
        ez += factor * dz
        v_total += ke * float(q_c) / r
    modulo = math.sqrt(ex * ex + ey * ey + ez * ez)
    return v_total, (ex, ey, ez), modulo


def _potencial_seguro(cargas, punto) -> float:
    """Potencial para ray-casting: singularidad tratada como ±valor enorme."""
    try:
        return potencial_cargas_en(cargas, punto)
    except ValueError:
        return 1.0e30


def isosuperficie_potencial_cargas(
    cargas: Iterable[tuple[float, tuple[float, float, float]]],
    v0: float,
    centro: tuple[float, float, float] = (0.0, 0.0, 0.0),
    n_theta: int = 18,
    n_phi: int = 24,
    r_max: float = 8.0,
    n_muestras: float = 240,
) -> tuple[str, int, int, tuple[tuple[float, float, float], ...]]:
    """Isosuperficie V=V0 por ray-casting desde `centro` (PHY-VIS-003).

    Para cada dirección (θ,φ) de una rejilla se busca el primer cruce
    V(r)−V0=0 barriendo r∈(0, r_max] y se refina por bisección (60
    iteraciones). Direcciones sin cruce dan puntos NaN (la superficie no
    existe ahí). Formato mallas de PlotView3D: (nombre, nu, nv, puntos)
    con nv=n_phi+1 (costura duplicada). Límite declarado: primer cruce
    desde el centro; superficies que no cortan ningún rayo no aparecen.
    """
    lista_cargas = [(float(q), (float(c[0]), float(c[1]), float(c[2]))) for q, c in cargas]
    if not lista_cargas or n_theta < 2 or n_phi < 3 or r_max <= 0 or n_muestras < 8:
        raise ValueError("isosuperficie: se requieren cargas, n_theta>=2, n_phi>=3, r_max>0")
    cx, cy, cz = float(centro[0]), float(centro[1]), float(centro[2])
    nv = n_phi + 1
    puntos: list[tuple[float, float, float]] = []
    nan = float("nan")
    radios = [r_max * (i + 1) / n_muestras for i in range(int(n_muestras))]
    for i in range(n_theta):
        theta = math.pi * i / (n_theta - 1)
        sin_t, cos_t = math.sin(theta), math.cos(theta)
        for j in range(nv):
            phi = 2.0 * math.pi * j / n_phi
            ux, uy, uz = sin_t * math.cos(phi), sin_t * math.sin(phi), cos_t
            anterior_r = 0.0
            anterior_f = _potencial_seguro(lista_cargas, (cx, cy, cz)) - v0
            hallado = None
            for r in radios:
                f = _potencial_seguro(lista_cargas, (cx + ux * r, cy + uy * r, cz + uz * r)) - v0
                if anterior_f == 0.0:
                    hallado = anterior_r
                    break
                if (anterior_f < 0 < f) or (f < 0 < anterior_f):
                    lo, hi = anterior_r, r
                    flo = anterior_f
                    for _ in range(60):
                        mid = 0.5 * (lo + hi)
                        fm = _potencial_seguro(
                            lista_cargas, (cx + ux * mid, cy + uy * mid, cz + uz * mid)) - v0
                        if (flo < 0 < fm) or (fm < 0 < flo):
                            hi = mid
                        else:
                            lo, flo = mid, fm
                    hallado = 0.5 * (lo + hi)
                    break
                anterior_r, anterior_f = r, f
            if hallado is None:
                puntos.append((nan, nan, nan))
            else:
                puntos.append((cx + ux * hallado, cy + uy * hallado, cz + uz * hallado))
    return (f"equipotencial V={v0:g} V", n_theta, nv, tuple(puntos))

