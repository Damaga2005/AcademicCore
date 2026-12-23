# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: simulacion numerica declarada (oleada 4, §9.14).

Integrador de EDO con estudio de convergencia frente a la solucion
analitica y esquema explicito FTCS para el calor 1D, ambos con el
metodo, el paso y el segundo camino (resolucion doble) declarados en
la traza. No son solvers generales: casos clasicos cerrados.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.contrato import error, num, req, unsupported
from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy
from academic_core.domain.circuits.physics.graficas import muestrear as _muestrear
from academic_core.domain.circuits.physics.graficas import serie_xy as _serie_xy


def _numpy():
    """numpy al llamar, no al importar (CI-16 D10: numpy solo como dependencia
    opcional). Sin numpy la operación se rehúsa con UNSUPPORTED en vez de romper."""
    try:
        import numpy
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise unsupported("esta simulación necesita numpy, que no está instalado") from exc
    return numpy


def _validar_n_pasos(entrada: dict[str, Any]) -> int:
    crudo = req(entrada, "n_pasos")
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) <= 0:
        raise error("BAD_INPUT", f"«n_pasos» debe ser un entero positivo, llegó {crudo!r}")
    if int(crudo) > 200_000:
        raise error("BAD_INPUT", f"«n_pasos» ≤ 200000 (presupuesto de cálculo declarado), llegó {int(crudo)}")
    return int(crudo)


def integrador_edo_convergencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Integra una EDO clasica con Euler o RK4 y mide el orden observado (PHY-CMP-001).

    Modos: oscilador_armonico (x'' + w0^2 x = 0) y decaimiento_exponencial
    (x' = -k x). La referencia analitica es exacta en ambos casos; el
    segundo camino es el mismo integrador con el doble de pasos.
    """
    modo = req(entrada, "modo")
    metodo = req(entrada, "metodo")
    if modo not in ("oscilador_armonico", "decaimiento_exponencial"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (oscilador_armonico, decaimiento_exponencial)")
    if metodo not in ("euler", "rk4"):
        raise error("BAD_INPUT", f"metodo no soportado: {metodo!r} (euler, rk4)")
    t_final = num(entrada, "t_final_s")
    n_pasos = _validar_n_pasos(entrada)
    x0 = num(entrada, "x0")
    if t_final < 0:
        raise error("BAD_INPUT", "t_final_s debe ser >= 0")

    if modo == "oscilador_armonico":
        w0 = num(entrada, "omega0_rad_s")
        v0 = num(entrada, "v0")
        if w0 <= 0:
            raise error("BAD_INPUT", "omega0_rad_s debe ser > 0")

        def deriv(y: list[float]) -> list[float]:
            return [y[1], -w0 * w0 * y[0]]

        def exacta(t: float) -> float:
            return x0 * math.cos(w0 * t) + (v0 / w0) * math.sin(w0 * t)

        y_ini = [x0, v0]
    else:
        k_dec = num(entrada, "k_1_s")
        if k_dec <= 0:
            raise error("BAD_INPUT", "k_1_s debe ser > 0")

        def deriv(y: list[float]) -> list[float]:
            return [-k_dec * y[0]]

        def exacta(t: float) -> float:
            return x0 * math.exp(-k_dec * t)

        y_ini = [x0]

    def integrar(n: int) -> list[float]:
        y = list(y_ini)
        if n == 0 or t_final == 0:
            return y
        dt = t_final / n
        for _ in range(n):
            if metodo == "euler":
                d = deriv(y)
                y = [y[i] + dt * d[i] for i in range(len(y))]
            else:
                k1 = deriv(y)
                k2 = deriv([y[i] + 0.5 * dt * k1[i] for i in range(len(y))])
                k3 = deriv([y[i] + 0.5 * dt * k2[i] for i in range(len(y))])
                k4 = deriv([y[i] + dt * k3[i] for i in range(len(y))])
                y = [y[i] + dt * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0 for i in range(len(y))]
        return y

    y_n = integrar(n_pasos)
    y_2n = integrar(2 * n_pasos)
    x_bool = exacta(t_final)
    err_n = abs(y_n[0] - x_bool)
    err_2n = abs(y_2n[0] - x_bool)
    if err_2n > 0 and err_n > 0:
        orden = math.log2(err_n / err_2n)
    elif err_n == 0 and err_2n == 0:
        orden = float("inf")
    else:
        orden = 0.0
    # al nivel del redondeo doblar los pasos ya no reduce el error: eso no es una discrepancia
    verificado = err_2n <= max(err_n * 1.000001, 1e-11 * max(abs(x_bool), abs(y_ini[0]), 1e-300))
    _xs_g, _ys_g = _muestrear(lambda tt: exacta(tt), 0.0, t_final if t_final > 0 else 1.0)
    grafica_edo = _grafica_xy(
        [_serie_xy("x(t) analítica", _xs_g, _ys_g)], "t (s)", "x",
        "Solución analítica de referencia del integrador",
    )
    traza.add(
        kind="metodo", rule=f"simulacion.integrador_{metodo}",
        label=f"Estudio de convergencia ({modo}, {metodo})",
        before=f"modo={modo}, metodo={metodo}, n_pasos={n_pasos}, t_final={t_final:g} s",
        after=f"x_num={y_n[0]:.6g}, x_exacta={x_bool:.6g}, orden_observado={orden:.6g}",
        why="Integracion con paso fijo y referencia analitica exacta; el orden observado sale de duplicar la resolucion.",
    )
    return {
        "valores": {
            "x_final_numerico": y_n[0],
            "x_final_exacto": x_bool,
            "error_absoluto_final": err_n,
            "error_con_doble_resolucion": err_2n,
            "orden_observado": orden,
            "metodo": metodo, "modo": modo,
        },
        "unidades": {
            "x_final_numerico": "1", "x_final_exacto": "1",
            "error_absoluto_final": "1", "error_con_doble_resolucion": "1",
            "orden_observado": "1", "metodo": "1", "modo": "1",
        },
        "grafica": grafica_edo,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "convergencia_doble_resolucion", f"err_n={err_n:.3e}, err_2n={err_2n:.3e}"),
        "hipotesis": (
            ("solucion_analitica_de_referencia", "cumplida"),
            ("paso_fijo_uniforme", "cumplida"),
        ),
    }


def _avanzar(paso, a, b, n_pasos: int):
    """Aplica ``paso(origen, destino)`` ``n_pasos`` veces alternando los dos búferes.

    Cerca del estacionario el campo acaba repitiéndose bit a bit, fijo o alternando entre dos
    estados (último bit). Desde que se detecta, el resultado de los pasos restantes está
    determinado por la paridad y se devuelve sin calcularlos: es el mismo campo, bit a bit.
    """
    np = _numpy()
    for k in range(n_pasos):
        anterior = b.copy() if k % 64 == 63 else None
        paso(a, b)
        a, b = b, a
        if anterior is not None and np.array_equal(a, anterior):
            # estado(k+1) == estado(k-1)
            return a if (n_pasos - k - 1) % 2 == 0 else b
    return a


def simulacion_calor_1d_explicita(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calor 1D explicito FTCS en una barra con extremos Dirichlet constantes (PHY-CMP-002).

    Esquema declarado: r = alpha*dt/dx^2 = 0.4 (subpasos internos hasta
    t_final), inicial uniforme T_inicial. Segundo camino: misma simulacion
    con el doble de puntos espaciales (y dt/4 por estabilidad) y
    comparacion en el centro; ademas, contraste con el perfil lineal
    estacionario en el centro.
    """
    np = _numpy()
    alfa = num(entrada, "difusividad_m2_s")
    longitud = num(entrada, "longitud_m")
    n_raw = req(entrada, "n_puntos")
    t_inicial = num(entrada, "T_inicial_K")
    t_izq = num(entrada, "T_izquierda_K")
    t_der = num(entrada, "T_derecha_K")
    t_final = num(entrada, "t_final_s")
    if isinstance(n_raw, bool) or not isinstance(n_raw, (int, float)) or int(n_raw) != n_raw or int(n_raw) < 5:
        raise error("BAD_INPUT", f"«n_puntos» debe ser un entero >= 5, llegó {n_raw!r}")
    n_puntos = int(n_raw)
    if n_puntos > 10_001:
        raise error("BAD_INPUT", f"«n_puntos» ≤ 10001, llegó {n_puntos}")
    if alfa <= 0 or longitud <= 0 or t_final < 0:
        raise error("BAD_INPUT", "difusividad/longitud > 0 y t_final >= 0 requeridos")

    def correr(n: int) -> list[float]:
        dx = longitud / (n - 1)
        temp = np.full(n, t_inicial, dtype=float)
        temp[0], temp[-1] = t_izq, t_der
        if t_final == 0:
            return temp.tolist()
        dt_estable = 0.4 * dx * dx / alfa
        n_pasos = max(1, math.ceil(t_final / dt_estable))
        if n_pasos > 1_000_000 or n_pasos * n > 500_000_000:
            raise error("BAD_INPUT", f"la malla exige {n_pasos} subpasos con {n} puntos: reduce n_puntos, difusividad o t_final")
        dt = t_final / n_pasos
        r_coef = alfa * dt / (dx * dx)
        # dos búferes fijos (los extremos no cambian) y operaciones en el mismo orden que
        # T + r*(T_izq - 2T + T_der): mismo resultado bit a bit sin reservar memoria por paso
        a, b = temp, temp.copy()
        lap, doble = np.empty(n - 2), np.empty(n - 2)

        # las vistas de cada búfer se cortan una sola vez
        vistas = {id(m): (m[1:-1], m[:-2], m[2:]) for m in (a, b)}

        def paso(o, d):
            c, izq, der = vistas[id(o)]
            np.multiply(c, 2.0, out=doble)
            np.subtract(izq, doble, out=lap)
            np.add(lap, der, out=lap)
            np.multiply(lap, r_coef, out=lap)
            np.add(c, lap, out=vistas[id(d)][0])

        return _avanzar(paso, a, b, n_pasos).tolist()

    perfil = correr(n_puntos)
    perfil_doble = correr(2 * n_puntos - 1)
    centro = n_puntos // 2
    centro_doble = perfil_doble[2 * centro]  # el mismo punto físico en la malla fina
    diff_convergencia = abs(perfil[centro] - centro_doble)
    lineal_centro = 0.5 * (t_izq + t_der)
    verificado = diff_convergencia <= 0.01 * max(1.0, abs(perfil[centro]))
    traza.add(
        kind="metodo", rule="simulacion.calor_1d_ftcs",
        label="Calor 1D explícito FTCS con extremos Dirichlet",
        before=f"alfa={alfa:g} m^2/s, L={longitud:g} m, N={n_puntos}, t={t_final:g} s",
        after=f"T_centro={perfil[centro]:.6g} K (doble resolucion {centro_doble:.6g} K)",
        why="FTCS explicito con r=0.4 declarado; segundo camino: misma simulacion con doble resolucion espacial.",
    )
    return {
        "valores": {
            "T_centro_K": perfil[centro],
            "T_centro_doble_resolucion_K": centro_doble,
            "diferencia_convergencia_K": diff_convergencia,
            "T_centro_perfil_lineal_estacionario_K": lineal_centro,
            "T_min_K": min(perfil), "T_max_K": max(perfil),
        },
        "unidades": {
            "T_centro_K": "K", "T_centro_doble_resolucion_K": "K",
            "diferencia_convergencia_K": "K",
            "T_centro_perfil_lineal_estacionario_K": "K",
            "T_min_K": "K", "T_max_K": "K",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "convergencia_doble_resolucion_espacial", f"dT_centro={diff_convergencia:.3e} K"),
        "hipotesis": (
            ("esquema_explicito_r_menor_o_igual_0_5", "cumplida"),
            ("extremos_dirichlet_constantes", "asumida"),
            ("propiedades_constantes_sin_fuentes", "asumida"),
        ),
    }

def simulacion_calor_2d_explicita(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calor 2D explícito FTCS en placa rectangular con bordes Dirichlet (PHY-CMP-002).

    Esquema declarado: subpasos con rx+ry = 0.4 (rx = alfa*dt/dx^2), inicial
    uniforme, bordes constantes por lado. Segundo camino: misma simulación
    con doble resolución espacial (2Nx-1, 2Ny-1) y comparación en el centro;
    límite declarado de pasos (< 200000) para no explotar en runtime.
    """
    np = _numpy()
    alfa = num(entrada, "difusividad_m2_s")
    lx = num(entrada, "longitud_x_m")
    ly = num(entrada, "longitud_y_m")
    t_inicial = num(entrada, "T_inicial_K")
    t_izq = num(entrada, "T_borde_izquierda_K")
    t_der = num(entrada, "T_borde_derecha_K")
    t_arr = num(entrada, "T_borde_arriba_K")
    t_abj = num(entrada, "T_borde_abajo_K")
    t_final = num(entrada, "t_final_s")

    def _entero(clave: str, minimo: int, maximo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) \
                or int(crudo) != crudo or not (minimo <= int(crudo) <= maximo):
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero en [{minimo}, {maximo}], llegó {crudo!r}")
        return int(crudo)

    nx = _entero("n_puntos_x", 5, 61)
    ny = _entero("n_puntos_y", 5, 61)
    if alfa <= 0 or lx <= 0 or ly <= 0 or t_final < 0:
        raise error("BAD_INPUT", "difusividad/longitudes > 0 y t_final >= 0 requeridos")

    def correr(nxp: int, nyp: int) -> list[list[float]]:
        dx = lx / (nxp - 1)
        dy = ly / (nyp - 1)
        temp = np.full((nyp, nxp), t_inicial, dtype=float)
        def aplicar_bordes(m: Any) -> None:
            m[:, 0] = t_izq
            m[:, -1] = t_der
            m[0, :] = t_abj
            m[-1, :] = t_arr
            m[0, 0] = 0.5 * (t_izq + t_abj)
            m[0, -1] = 0.5 * (t_der + t_abj)
            m[-1, 0] = 0.5 * (t_izq + t_arr)
            m[-1, -1] = 0.5 * (t_der + t_arr)
        if max(nxp, nyp) > 1001:
            raise error("BAD_INPUT", "como mucho 501 puntos por eje (la comprobación dobla la resolución)")
        aplicar_bordes(temp)
        if t_final == 0:
            return temp.tolist()
        dt_max = 0.4 / (alfa * (1.0 / (dx * dx) + 1.0 / (dy * dy)))
        n_pasos = math.ceil(t_final / dt_max)
        if n_pasos > 200000:
            raise error("BAD_INPUT", f"t_final exige {n_pasos} subpasos (> 200000): reduce difusividad o t_final, o baja la resolución")
        if n_pasos * nxp * nyp > 2_000_000_000:
            raise error("BAD_INPUT", f"{n_pasos} subpasos sobre {nxp}×{nyp} puntos exceden el presupuesto: baja la resolución o t_final")
        dt = t_final / n_pasos
        rx = alfa * dt / (dx * dx)
        ry = alfa * dt / (dy * dy)
        a, b = temp, temp.copy()
        forma = (nyp - 2, nxp - 2)
        lx_, ly_, doble = np.empty(forma), np.empty(forma), np.empty(forma)

        vistas = {id(m): (m[1:-1, 1:-1], m[1:-1, :-2], m[1:-1, 2:], m[:-2, 1:-1], m[2:, 1:-1]) for m in (a, b)}

        def paso(o, d):
            c, oeste, este, sur, norte = vistas[id(o)]
            np.multiply(c, 2.0, out=doble)
            np.subtract(oeste, doble, out=lx_)
            np.add(lx_, este, out=lx_)
            np.multiply(lx_, rx, out=lx_)
            np.add(c, lx_, out=lx_)
            np.subtract(sur, doble, out=ly_)
            np.add(ly_, norte, out=ly_)
            np.multiply(ly_, ry, out=ly_)
            np.add(lx_, ly_, out=vistas[id(d)][0])

        return _avanzar(paso, a, b, n_pasos).tolist()

    perfil = correr(nx, ny)
    perfil_doble = correr(2 * nx - 1, 2 * ny - 1)
    cx, cy = nx // 2, ny // 2
    centro = perfil[cy][cx]
    centro_doble = perfil_doble[2 * cy][2 * cx]  # el mismo punto físico en la malla fina
    diff = abs(centro - centro_doble)
    plano = min(min(f) for f in perfil)
    techo = max(max(f) for f in perfil)
    verificado = diff <= 0.01 * max(1.0, abs(centro))
    traza.add(
        kind="metodo", rule="simulacion.calor_2d_ftcs",
        label="Calor 2D explícito FTCS con bordes Dirichlet",
        before=f"alfa={alfa:g}, L=({lx:g}x{ly:g}) m, N=({nx}x{ny}), t={t_final:g} s",
        after=f"T_centro={centro:.6g} K (doble resolucion {centro_doble:.6g} K)",
        why="FTCS 2D con rx+ry=0.4 declarado; segundo camino: doble resolucion espacial.",
    )
    return {
        "valores": {
            "T_centro_K": centro,
            "T_centro_doble_resolucion_K": centro_doble,
            "diferencia_convergencia_K": diff,
            "T_min_K": plano, "T_max_K": techo,
        },
        "unidades": {
            "T_centro_K": "K", "T_centro_doble_resolucion_K": "K",
            "diferencia_convergencia_K": "K", "T_min_K": "K", "T_max_K": "K",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "convergencia_doble_resolucion_2d", f"dT_centro={diff:.3e} K"),
        "hipotesis": (
            ("esquema_explicito_rx_mas_ry_menor_o_igual_0_5", "cumplida"),
            ("bordes_dirichlet_constantes", "asumida"),
            ("propiedades_constantes_sin_fuentes", "asumida"),
        ),
    }
