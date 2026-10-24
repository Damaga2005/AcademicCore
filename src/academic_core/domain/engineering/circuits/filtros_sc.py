# SPDX-License-Identifier: MIT
"""CI-9 (ola 22): filtros de condensadores conmutados, simulados por cargas.

Las secciones SC se diseñan en `filtros_topologias.py` por su equivalente
continuo (`R = 1/(fclk·Cs)`). Ese equivalente es una aproximación: un SC es
un sistema en tiempo **discreto**. Aquí se calcula su respuesta exacta (con
interruptores y op-amps ideales y asentamiento completo en cada fase) sin
usar el equivalente:

1. **Red**: condensadores, interruptores de las fases φ1 y φ2 y op-amps
   ideales. Cada rama conmutada tiene sus dos placas como nudos propios.
2. **Una fase**: los interruptores cerrados juntan nudos en grupos. Cada
   grupo sin tierra, sin entrada y sin salida de op-amp **conserva su
   carga**; cada op-amp iguala sus dos entradas. Eso da un sistema lineal
   cuadrado y `x_nuevo = A_f·x_viejo + b_f·u`.
3. **Un periodo** (φ1 y luego φ2, la entrada muestreada y mantenida durante
   el periodo): `x[k] = A·x[k−1] + B·u[k]`, `A = A2·A1`, `B = A2·b1 + b2`;
   la salida se lee al final de φ2.
4. **Respuesta**: `H(z) = c·A·(zI − A)⁻¹·B + c·B` en `z = e^{jωT}`, sobre el
   estado reducido a los nudos que guardan memoria.

Lo que se declara: la entrada se muestrea y mantiene (S/H) a `fclk`; la
respuesta es periódica en `fclk` y simétrica respecto de `fclk/2`, así que
una señal en `fclk − f` sale igual que una en `f` (aliasing) y hace falta un
filtro antialiasing continuo delante; interruptores sin resistencia ni
inyección de carga; op-amps ideales que asientan en cada fase.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
from academic_core.domain.engineering.circuits.filtros_topologias import (
    RAMAS_SC,
    Etapa,
    conductancias_sc,
)
from academic_core.domain.engineering.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
)

__all__ = ["RedSC", "estabilidad_sc", "red_de_etapas", "respuesta_sc"]

_CERO = Decimal(0)
_UNO = Decimal(1)


@dataclass(frozen=True)
class RedSC:
    """Red conmutada: `condensadores (a, b, C)`, `interruptores (a, b, fase)`
    y `opamps (+, −, salida)`; `entrada` es la fuente y `salida` el nudo que
    se lee."""

    condensadores: tuple
    interruptores: tuple
    opamps: tuple
    entrada: str = "in"
    salida: str = "out"
    #: Periodos de retardo puro que añaden los muestreos entre etapas.
    retardo: int = 0

    @property
    def nudos(self) -> tuple:
        vistos = []
        for a, b, _c in self.condensadores:
            vistos += [a, b]
        for a, b, _f in self.interruptores:
            vistos += [a, b]
        for mas, menos, out in self.opamps:
            vistos += [mas, menos, out]
        vistos.append(self.entrada)
        salida = []
        for n in vistos:
            if n != "0" and n not in salida:
                salida.append(n)
        return tuple(salida)


def red_de_etapas(etapas: tuple, entrada: str = "in") -> RedSC:
    """La red conmutada de una cascada de secciones `sc-1`/`sc-biquad`.

    Entre etapas va un muestreo y retención ideal (dos condensadores y dos
    seguidores): la sección siguiente necesita su entrada constante durante
    el periodo, que es la hipótesis con la que se diseña cada una. Cuesta un
    periodo de retardo por etapa (`z⁻¹`): el módulo no cambia.

    Cada conductancia `G` es un condensador `Cs` con sus dos placas `L` y `R`:
    si `G > 0` (inversora, sin retardo), en φ1 `L` va a la fuente y `R` a la
    tierra virtual, y en φ2 las dos a tierra; si `G < 0` (no inversora), en
    φ1 `L` a la fuente y `R` a tierra, y en φ2 `L` a tierra y `R` a la
    tierra virtual.
    """
    condensadores = []
    interruptores = []
    opamps = []
    nudo_entrada = entrada
    salida = entrada
    for i, etapa in enumerate(etapas, start=1):
        t = etapa.topologia
        if t not in RAMAS_SC:
            raise EntradaInvalida(f"la etapa {i} ({t}) no es de condensadores conmutados")
        v = etapa.magnitudes
        p = f"e{i}"
        n = {1: f"{p}n1", 2: f"{p}n2"}
        out = {1: f"{p}v1", 2: f"{p}v2"}
        condensadores.append((n[1], out[1], v["C1"]))
        opamps.append(("0", n[1], out[1]))
        if t == "sc-biquad":
            condensadores.append((n[2], out[2], v["C2"]))
            opamps.append(("0", n[2], out[2]))
        if "Cb" in v:
            condensadores.append((nudo_entrada, n[2 if t == "sc-biquad" else 1],
                                  v["Cb"]))
        g = conductancias_sc(t, v, etapa.extra)
        fuente = {"in": nudo_entrada, "v1": out[1], "v2": out[2]}
        for nombre, desde, k in RAMAS_SC[t]:
            if nombre not in g:
                continue
            placa_l, placa_r = f"{p}{nombre}L", f"{p}{nombre}R"
            condensadores.append((placa_l, placa_r, v[nombre]))
            interruptores += [(placa_l, fuente[desde], 1), (placa_l, "0", 2)]
            if g[nombre] > 0:
                interruptores += [(placa_r, n[k], 1), (placa_r, "0", 2)]
            else:
                interruptores += [(placa_r, "0", 1), (placa_r, n[k], 2)]
        salida = out[2] if t == "sc-biquad" else out[1]
        nudo_entrada = salida
        if i < len(etapas):
            # Muestreo y retención entre etapas: Ch1 sigue la salida en φ2 y
            # la guarda en φ1; Ch2 la recoge en φ1 y la guarda en φ2. Así la
            # etapa siguiente ve una entrada constante en todo el periodo (la
            # del final del periodo anterior: un retardo z⁻¹).
            h1, a, h2, b = f"{p}h1", f"{p}ha", f"{p}h2", f"{p}hb"
            ch = v["C1"]
            condensadores += [(h1, "0", ch), (h2, "0", ch)]
            interruptores += [(salida, h1, 2), (a, h2, 1)]
            opamps += [(h1, a, a), (h2, b, b)]
            nudo_entrada = b
    return RedSC(tuple(condensadores), tuple(interruptores), tuple(opamps),
                 entrada, salida, retardo=len(etapas) - 1)


def _resuelve_real(m: list, rhs: list) -> list:
    """`m·X = rhs` (rhs con varias columnas) por Gauss con pivote parcial."""
    n = len(m)
    a = [fila[:] for fila in m]
    b = [fila[:] for fila in rhs]
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(a[i][k]))
        if a[piv][k] == 0:
            raise EntradaInvalida("la red conmutada es singular en una fase "
                                  "(un grupo de nudos sin condensadores)")
        a[k], a[piv] = a[piv], a[k]
        b[k], b[piv] = b[piv], b[k]
        for i in range(k + 1, n):
            if a[i][k] == 0:
                continue
            f = a[i][k] / a[k][k]
            for j in range(k, n):
                a[i][j] -= f * a[k][j]
            for j in range(len(b[i])):
                b[i][j] -= f * b[k][j]
    x = [[_CERO] * len(b[0]) for _ in range(n)]
    for i in range(n - 1, -1, -1):
        for j in range(len(b[0])):
            acc = b[i][j]
            for k in range(i + 1, n):
                acc -= a[i][k] * x[k][j]
            x[i][j] = acc / a[i][i]
    return x


def _mapa_fase(red: RedSC, fase: int) -> tuple:
    """`(A_f, b_f)`: `x_nuevo = A_f·x_viejo + b_f·u` en una fase."""
    nudos = red.nudos
    indice = {n: i for i, n in enumerate(nudos)}
    padre = {n: n for n in (*nudos, "0")}

    def raiz(n):
        while padre[n] != n:
            padre[n] = padre[padre[n]]
            n = padre[n]
        return n

    for a, b, f in red.interruptores:
        if f == fase:
            ra, rb = raiz(a), raiz(b)
            if ra != rb:
                padre[ra] = rb
    grupos: dict = {}
    for n in (*nudos, "0"):
        grupos.setdefault(raiz(n), []).append(n)
    salidas = {out for _m, _n, out in red.opamps}
    tipo = {}
    for g, miembros in grupos.items():
        fijos = [m for m in miembros if m in ("0", red.entrada)]
        motores = [m for m in miembros if m in salidas]
        if len(fijos) + len(motores) > 1:
            raise EntradaInvalida(
                f"fase {fase}: el grupo {sorted(miembros)} junta dos nudos "
                "impuestos (tierra, entrada o salida de op-amp)")
        if "0" in miembros:
            tipo[g] = "tierra"
        elif red.entrada in miembros:
            tipo[g] = "entrada"
        elif motores:
            tipo[g] = "op-amp"
        else:
            tipo[g] = "flotante"
    incognitas = [g for g in grupos if tipo[g] in ("op-amp", "flotante")]
    col = {g: i for i, g in enumerate(incognitas)}
    filas_m = []
    filas_r = []     # columnas: nudos viejos y, al final, u
    ncol = len(nudos) + 1

    def termino(fila_m, fila_r, grupo, coef):
        """Suma `coef·V_nuevo(grupo)` al lado izquierdo."""
        if tipo[grupo] == "tierra":
            return
        if tipo[grupo] == "entrada":
            fila_r[-1] -= coef
            return
        fila_m[col[grupo]] += coef

    for g in incognitas:
        if tipo[g] != "flotante":
            continue
        fila_m = [_CERO] * len(incognitas)
        fila_r = [_CERO] * ncol
        for a, b, c in red.condensadores:
            ga, gb = raiz(a), raiz(b)
            if ga == gb:
                continue
            for propio, otro, ga_, gb_ in ((a, b, ga, gb), (b, a, gb, ga)):
                if ga_ != g:
                    continue
                termino(fila_m, fila_r, g, c)
                termino(fila_m, fila_r, gb_, -c)
                if propio != "0":
                    fila_r[indice[propio]] += c
                if otro != "0":
                    fila_r[indice[otro]] -= c
        filas_m.append(fila_m)
        filas_r.append(fila_r)
    for mas, menos, _out in red.opamps:
        fila_m = [_CERO] * len(incognitas)
        fila_r = [_CERO] * ncol
        termino(fila_m, fila_r, raiz(mas), _UNO)
        termino(fila_m, fila_r, raiz(menos), -_UNO)
        filas_m.append(fila_m)
        filas_r.append(fila_r)
    if len(filas_m) != len(incognitas):
        raise EntradaInvalida(
            f"fase {fase}: {len(filas_m)} ecuaciones para {len(incognitas)} "
            "incógnitas")
    sol = _resuelve_real(filas_m, filas_r) if incognitas else []
    a_f = []
    b_f = []
    for n in nudos:
        g = raiz(n)
        if tipo[g] == "tierra":
            a_f.append([_CERO] * len(nudos))
            b_f.append(_CERO)
        elif tipo[g] == "entrada":
            a_f.append([_CERO] * len(nudos))
            b_f.append(_UNO)
        else:
            fila = sol[col[g]]
            a_f.append(list(fila[:-1]))
            b_f.append(fila[-1])
    return a_f, b_f


def _producto(a: list, b: list) -> list:
    n, m, p = len(a), len(b), len(b[0])
    return [[sum((a[i][k] * b[k][j] for k in range(m) if a[i][k] != 0), _CERO)
             for j in range(p)] for i in range(n)]


def _periodo(red: RedSC) -> tuple:
    """`(A, B, nudos)` del periodo completo (φ1 y después φ2)."""
    a1, b1 = _mapa_fase(red, 1)
    a2, b2 = _mapa_fase(red, 2)
    a = _producto(a2, a1)
    b = [sum((a2[i][k] * b1[k] for k in range(len(b1))), _CERO) + b2[i]
         for i in range(len(b2))]
    return a, b, red.nudos


def _reducido(red: RedSC) -> tuple:
    a, b, nudos = _periodo(red)
    memoria = [j for j in range(len(nudos)) if any(a[i][j] != 0 for i in range(len(nudos)))]
    out = nudos.index(red.salida)
    c_a = [a[out][j] for j in memoria]
    a_rr = [[a[i][j] for j in memoria] for i in memoria]
    b_r = [b[i] for i in memoria]
    return a_rr, b_r, c_a, b[out]


def respuesta_sc(red: RedSC, fclk: Decimal, frecuencias: tuple) -> list:
    """`H(e^{jωT})` de la red en cada frecuencia (Hz), `T = 1/fclk`."""
    a_rr, b_r, c_a, d = _reducido(red)
    n = len(a_rr)
    dos_pi = Decimal(2) * decimal_pi()
    salida = []
    for f in frecuencias:
        ang = dos_pi * f / fclk
        z = DecimalComplex(decimal_cos(ang), decimal_sin(ang))
        m = [[(z if i == j else DecimalComplex(_CERO, _CERO))
              - DecimalComplex(a_rr[i][j], _CERO) for j in range(n)]
             for i in range(n)]
        rhs = [DecimalComplex(x, _CERO) for x in b_r]
        if n:
            _det, w = MnaS._elimina(m, rhs)
            if w is None:
                raise EntradaInvalida(f"zI − A singular en f = {f} Hz")
            acc = DecimalComplex(d, _CERO)
            for cj, wj in zip(c_a, w):
                if cj != 0:
                    acc = acc + DecimalComplex(cj, _CERO) * wj
        else:
            acc = DecimalComplex(d, _CERO)
        salida.append(acc)
    return salida


def estabilidad_sc(red: RedSC) -> tuple:
    """Los polos en `z` (valores propios de la matriz del periodo reducida).

    `det(zI − A)` se evalúa en una circunferencia de radio 2 y sus
    coeficientes salen de la DFT inversa; las raíces, por Durand-Kerner.
    """
    a_rr, _b, _c, _d = _reducido(red)
    n = len(a_rr)
    if n == 0:
        return ()
    m = n + 1
    radio = Decimal(2)
    dos_pi = Decimal(2) * decimal_pi()
    puntos = []
    valores = []
    for k in range(m):
        ang = dos_pi * Decimal(k) / Decimal(m)
        u = DecimalComplex(decimal_cos(ang), decimal_sin(ang))
        z = u * DecimalComplex(radio, _CERO)
        mat = [[(z if i == j else DecimalComplex(_CERO, _CERO))
                - DecimalComplex(a_rr[i][j], _CERO) for j in range(n)]
               for i in range(n)]
        det, _x = MnaS._elimina(mat, None)
        puntos.append(u)
        valores.append(det)
    coefs = []
    for j in range(m):
        acc = DecimalComplex(_CERO, _CERO)
        for k in range(m):
            acc = acc + valores[k] * puntos[(m - (j * k) % m) % m]
        coefs.append((acc / DecimalComplex(Decimal(m), _CERO)).re)
    mayor = max(abs(c) for c in coefs)
    coefs = [c if abs(c) > Decimal("1e-30") * mayor else _CERO for c in coefs]
    while coefs and coefs[-1] == 0:
        coefs.pop()
    origen = 0
    while origen < len(coefs) and coefs[origen] == 0:
        origen += 1
    utiles = coefs[origen:]
    raices = ()
    if len(utiles) > 1:
        resultado = durand_kerner_roots(make_polynomial(tuple(reversed(utiles))))
        if resultado.status != "completed":
            raise EntradaInvalida("Durand-Kerner no convergió en los polos en z")
        raices = tuple(r * DecimalComplex(radio, _CERO) for r in resultado.roots)
    return raices + (DecimalComplex(_CERO, _CERO),) * origen


def es_sc(etapa: Etapa) -> bool:
    return etapa.topologia in RAMAS_SC
