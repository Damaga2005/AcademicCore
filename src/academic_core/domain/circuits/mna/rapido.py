# SPDX-License-Identifier: MIT
"""CI-6 §8.15: motor numérico rápido (coma flotante, LU dispersa, sin numpy).

Los motores certificados trabajan en fracciones exactas o en `Decimal` de 50
cifras con álgebra densa: un AC de 200 puntos sobre 100 nodos pasaba de
900 s y un transitorio de 10⁴ pasos sobre 50 nodos también. Para circuitos
grandes este módulo resuelve lo mismo en `float`/`complex` (doble precisión
IEEE, como SPICE) con una factorización LU dispersa propia.

**Qué reutiliza**: la validación y los sellos estáticos de
`mna.problem.build_mna_problem(..., allow_transient=True)` (R, V, I, E, G, H,
F, O, T; C abierto; L como incógnita de corriente en corto). Encima añade:

* AC: `Y(jω) = G + jω·C` y, en la fila de cada L, `−jωL` en su diagonal.
* Transitorio de paso fijo, BE o TR, con los equivalentes de compañía de C
  (Norton) y L (en su fila de restricción), los mismos que usa
  `mna.transient`. La matriz no cambia entre pasos: **se factoriza una vez**
  y cada paso es una sustitución hacia delante y atrás.
* OP en continua (C abierto, L en corto).
* Línea de transmisión ideal `Z` (CI-6 §8.13; el elemento T de SPICE): en
  continua es su límite (transformador n = 1, lo sella `mna.problem`); en AC
  sus dos filas pasan a la matriz ABCD exacta (A = D = cos θ,
  B = jZ0·sen θ, C = j·sen θ/Z0, θ = ωTD); en transitorio, al modelo de
  Branin (método de las características): ``v1(t) − Z0·i1(t) =
  v2(t−TD) + Z0·i2(t−TD)`` y simétrico, con la historia interpolada
  linealmente (exacta si TD es múltiplo del paso). Antes de t0 la historia
  es el estado inicial (la línea en continua).

**Dominio** (lo de fuera se rehúsa con `NoSoportado`, nunca se aproxima):
elementos lineales de arriba (y la línea `Z`); fuentes con onda (`wave`) en V e I;
dispositivos no lineales D/Q/M/J (Newton en flotante de
`mna.rapido_no_lineal`, mismas fórmulas que el motor exacto, incluido el BJT
con resistencia de base modulada `Rbm`);
sin H/F controladas por una fuente de corriente (su término constante no se
separa de la excitación).

**LU dispersa**: filas como diccionarios; pivote de Markowitz con umbral: la
columna libre con menos filas candidatas (montículo perezoso; empates: la
de índice menor) y, entre las filas con
`|a| ≥ 0,1·máx|a|` de esa columna, la de menos no nulos (empates: índice
menor). Un pivote por debajo de `PIVOTE_MIN` relativo a la escala de la
matriz se declara singular (`SingularRapido`): con coma flotante un cero
exacto no se distingue de una cancelación, así que falla cerrado.

**Lo que no garantiza**: el error de redondeo de la doble precisión crece
con el condicionamiento; el motor no lo acota. Por eso quien lo usa (la
simulación) comprueba el resultado contra el sistema que ensambla otro
motor (residuo relativo) y lo dice en el informe.
"""

from __future__ import annotations

import cmath
import heapq
import math
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit

#: pivote mínimo relativo a la mayor entrada de la matriz
PIVOTE_MIN = 1e-13
#: umbral del pivote parcial (fracción del mayor módulo de la columna)
UMBRAL_PIVOTE = 0.1

_NO_LINEALES = ("D", "Q", "M", "J")


class NoSoportado(Exception):
    """El circuito o la petición quedan fuera del dominio del motor rápido."""


class SingularRapido(Exception):
    """La matriz es singular o no se distingue de una singular en coma flotante."""


#: desde cuántos nodos (sin la referencia) elige la simulación el motor rápido
UMBRAL_NUDOS = 40


def conviene(circuito: Circuit) -> tuple:
    """(sí/no, motivo): la simulación usa el motor rápido con `motor="auto"`
    cuando el circuito tiene al menos `UMBRAL_NUDOS` nodos y cae en el
    dominio de este motor. Por debajo, los motores exactos (los pasos y las
    fracciones de un ejercicio de clase) no se tocan."""
    nudos = len(circuito.nets) - 1
    if nudos < UMBRAL_NUDOS:
        return False, f"{nudos} nodos < {UMBRAL_NUDOS}: motor exacto"
    try:
        ensambla(circuito)
    except NoSoportado as exc:
        return False, f"fuera del motor rápido ({exc}): motor exacto"
    except Exception as exc:          # inválido: que lo diga el motor exacto
        return False, f"el motor rápido no lo ensambla ({type(exc).__name__}): motor exacto"
    return True, f"{nudos} nodos ≥ {UMBRAL_NUDOS}: motor rápido (coma flotante)"


# --------------------------------------------------------------- LU dispersa --


class FactorLU:
    """LU dispersa de una matriz cuadrada (filas como dicts {col: valor})."""

    __slots__ = ("n", "pasos", "u", "_pasos_t", "_u_rev", "_usos")

    def __init__(self, n: int, pasos: list, u: list) -> None:
        self.n = n
        self.pasos = pasos      # [(fila_pivote, [(fila, factor), ...]), ...]
        self.u = u              # [(col, fila_pivote, diag, [(j, v), ...]), ...] en orden
        self._pasos_t = None
        self._u_rev = None
        self._usos = 0

    def resuelve(self, b: list) -> list:
        """x tal que A x = b (b no se modifica)."""
        if self._usos == 0:
            self._usos = 1
            y = list(b)
            for p, mult in self.pasos:
                if mult:
                    bp = y[p]
                    if bp:
                        for r, f in mult:
                            y[r] -= f * bp
            x = [0.0] * self.n
            for col, p, diag, resto in reversed(self.u):
                acc = y[p]
                if resto:
                    for j, v in resto:
                        acc -= v * x[j]
                x[col] = acc / diag
            return x
        if self._pasos_t is None:
            self._pasos_t = tuple((p, tuple(mult)) for p, mult in self.pasos if mult)
            self._u_rev = tuple((col, p, diag, tuple(resto))
                                for col, p, diag, resto in reversed(self.u))
        y = list(b)
        for p, mult in self._pasos_t:
            bp = y[p]
            if bp:
                for r, f in mult:
                    y[r] -= f * bp
        x = [0.0] * self.n
        for col, p, diag, resto in self._u_rev:
            acc = y[p]
            if resto:
                for j, v in resto:
                    acc -= v * x[j]
            x[col] = acc / diag
        return x

    def signo(self) -> int:
        """Signo del determinante: el de los pivotes por la paridad de qué fila hizo de pivote en cada columna."""
        s, fila_de = 1, {}
        for col, p, diag, _resto in self.u:
            fila_de[col] = p
            if diag < 0:
                s = -s
        while fila_de:
            inicio, j = fila_de.popitem()
            while j != inicio:
                j = fila_de.pop(j)
                s = -s
        return s


def factoriza(filas: list) -> FactorLU:
    """Factoriza `filas` (lista de dicts {col: float|complex}); no las modifica."""
    n = len(filas)
    a = [dict(f) for f in filas]
    escala = 0.0
    por_col: list = [set() for _ in range(n)]
    for i, f in enumerate(a):
        for j, v in f.items():
            if j >= n or j < 0:
                raise ValueError(f"columna {j} fuera de la matriz {n}×{n}")
            m = abs(v)
            if m > escala:
                escala = m
            por_col[j].add(i)
    if n and escala == 0.0:
        raise SingularRapido("matriz nula")
    suelo = PIVOTE_MIN * escala
    libre = [True] * n
    # montículo perezoso de (candidatas, columna): una entrada vale si su cuenta
    # es la actual; así la columna de menos candidatas sale en O(log n), no O(n)
    monton = [(len(por_col[c]), c) for c in range(n)]
    heapq.heapify(monton)
    pasos: list = []
    u: list = []
    for _ in range(n):
        col = -1
        while monton:
            k, c = heapq.heappop(monton)
            if libre[c] and k == len(por_col[c]):
                col = c
                break
        if col < 0 or not por_col[col]:
            raise SingularRapido("una columna se queda sin candidatos (rango deficiente)")
        libre[col] = False
        cand = por_col[col]
        _abs_cand = [(r, abs(a[r][col])) for r in cand]
        mx = max(v for _r, v in _abs_cand)
        if mx <= suelo:
            raise SingularRapido(
                f"pivote {mx:.3g} por debajo de {PIVOTE_MIN:g}·escala ({escala:.3g}): "
                "no se distingue de una matriz singular en coma flotante")
        corte = UMBRAL_PIVOTE * mx
        p = None
        _mejor = None
        for r, av in _abs_cand:
            if av >= corte:
                _clave = (len(a[r]), r)
                if _mejor is None or _clave < _mejor:
                    _mejor = _clave
                    p = r
        fp = a[p]
        vp = fp[col]
        tocadas = set(fp)
        for j in fp:
            por_col[j].discard(p)
        mult = []
        for r in list(cand):
            fr = a[r]
            f = fr.pop(col) / vp
            por_col[col].discard(r)
            for j, v in fp.items():
                if j == col:
                    continue
                _vj = fr.get(j)
                if _vj is None:
                    fr[j] = -f * v
                    por_col[j].add(r)
                else:
                    fr[j] = _vj - f * v
            mult.append((r, f))
        for j in tocadas:
            if libre[j]:
                heapq.heappush(monton, (len(por_col[j]), j))
        pasos.append((p, mult))
        u.append((col, p, vp, [(j, v) for j, v in fp.items() if j != col]))
    return FactorLU(n, pasos, u)


def _extrae_plan(filas: list, lu: FactorLU) -> tuple:
    """Extrae el patrón de claves y el orden simbólico de pivotes de una LU."""
    patron = tuple(frozenset(f) for f in filas)
    orden = tuple(
        (col, p, tuple(r for r, _fac in mult))
        for (col, p, _vp, _resto), (_p2, mult) in zip(lu.u, lu.pasos)
    )
    return patron, orden


def _factoriza_con_plan(filas: list, plan: tuple | None,
                        comprobar_patron: bool = True) -> FactorLU | None:
    """Factoriza reutilizando el orden simbólico de pivotes `plan` si el patrón
    de dispersión es subconjunto del original y cada pivote cumple el umbral
    numérico (`UMBRAL_PIVOTE` y `PIVOTE_MIN`). Si no, devuelve `None` para caer
    limpiamente a `factoriza(filas)`."""
    if plan is None:
        return None
    patron, orden = plan
    n = len(filas)
    if n != len(patron):
        return None
    if comprobar_patron:
        for f, pat in zip(filas, patron):
            if not (f.keys() <= pat):
                return None
    a = [dict(f) for f in filas]
    _abs = abs
    escala = 0.0
    for f in a:
        if f:
            m = max(map(_abs, f.values()))
            if m > escala:
                escala = m
    if n and escala == 0.0:
        raise SingularRapido("matriz nula")
    suelo = PIVOTE_MIN * escala
    umbral = UMBRAL_PIVOTE
    pasos: list = []
    u: list = []
    for col, p, elim_rows in orden:
        fp = a[p]
        vp = fp.get(col)
        if vp is None:
            return None
        avp = _abs(vp)
        if avp <= suelo:
            return None
        if elim_rows:
            mx = avp
            for r in elim_rows:
                vr = a[r].get(col)
                if vr is not None:
                    ar = _abs(vr)
                    if ar > mx:
                        mx = ar
            if avp < umbral * mx:
                return None
        resto = [(j, v) for j, v in fp.items() if j != col]
        mult = []
        for r in elim_rows:
            fr = a[r]
            vc = fr.pop(col, None)
            if vc:
                fac = vc / vp
                for j, v in resto:
                    _vj = fr.get(j)
                    fr[j] = -fac * v if _vj is None else _vj - fac * v
                mult.append((r, fac))
        pasos.append((p, mult))
        u.append((col, p, vp, resto))
    return FactorLU(n, pasos, u)


# ------------------------------------------------------------ el sistema ----


@dataclass
class SistemaRapido:
    """El circuito ensamblado una vez: G y b estáticos, C y L aparte."""

    circuito: Circuit
    n: int
    nudos: dict            # red -> índice (la referencia no está)
    aux: dict              # ref (V/E/H/O/L, "T1:1") -> índice
    g: list                # filas estáticas {col: float}
    b: list                # término independiente en continua
    caps: list             # [(ref, i1, i2, C)] con índice None = referencia
    bobs: list             # [(ref, k, L)]
    ondas: list            # [(ref, tipo, spec, dc, (ip, im) | k)]
    fuentes: dict          # ref -> ("V", k) | ("I", ip, im)
    evaluadores: list | None = None   # onda -> función float de t (perezoso)
    lineas: list = ()      # [(ref, k1, k2, p1, p2, s1, s2, Z0, TD)] (None = referencia)
    perdidas: dict = None  # ref -> (R, G) totales de las líneas con pérdidas (2026-12-02)
    dispositivos: tuple = ()  # no lineales indexados (`rapido_no_lineal`), vacío = lineal
    _cache_tran: dict | None = field(default=None, init=False, repr=False, compare=False)

    def tension(self, x: list, red: str):
        i = self.nudos.get(red)
        return 0.0 if i is None else x[i]


def ensambla(circuito: Circuit) -> SistemaRapido:
    """Valida y ensambla; `NoSoportado` si se sale del dominio declarado."""
    from academic_core.domain.circuits.mna.problem import build_mna_problem
    from academic_core.domain.circuits.mna.transient import _validate_wave
    por_ref = {c.ref.upper(): c for c in circuito.components}
    for c in circuito.components:
        if c.type.upper() in ("H", "F"):
            ctrl = por_ref.get(str(c.parameters.get("control_ref", "")).upper())
            if ctrl is not None and ctrl.type.upper() == "I":
                raise NoSoportado(f"{c.ref}: controlada por la fuente de corriente "
                                  f"{ctrl.ref} (no se separa su término constante)")
    prob = build_mna_problem(circuito, allow_diodes=True, allow_bjts=True,
                             allow_mosfets=True, allow_jfets=True,
                             allow_diode_variants=True,
                             allow_transient=True, allow_lines=True)
    n = prob.size
    g = [{j: float(v) for j, v in enumerate(fila) if v} for fila in prob.matrix]
    b = [float(v) for v in prob.rhs]
    caps, bobs, ondas, fuentes = [], [], [], {}
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t == "C":
            caps.append((c.ref, prob.node_index.get(c.pins["1"]),
                         prob.node_index.get(c.pins["2"]), float(c.value.to_base())))
        elif t == "L":
            bobs.append((c.ref, prob.vsource_index[c.ref], float(c.value.to_base())))
        elif t in ("V", "I"):
            donde = prob.vsource_index[c.ref] if t == "V" else \
                (prob.node_index.get(c.pins["+"]), prob.node_index.get(c.pins["-"]))
            fuentes[c.ref.upper()] = ("V", donde) if t == "V" else ("I",) + donde
            spec = _validate_wave(c)
            if spec is not None and spec.get("type") != "dc":
                ondas.append((c.ref, t, spec, c.value.to_base(), donde))
    from academic_core.domain.circuits.mna.linea import parametros
    lineas, perdidas = [], {}
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        if c.type.upper() == "Z":
            pl = parametros(c)
            ni = prob.node_index.get
            lineas.append((c.ref, prob.vsource_index[f"{c.ref}:1"],
                           prob.vsource_index[f"{c.ref}:2"], ni(c.pins["1"]), ni(c.pins["2"]),
                           ni(c.pins["3"]), ni(c.pins["4"]), float(pl.z0), float(pl.td)))
            if pl.con_perdidas:
                perdidas[c.ref.upper()] = (float(pl.r), float(pl.g))
    aux = dict(prob.vsource_index)
    from academic_core.domain.circuits.mna.rapido_no_lineal import extrae_dispositivos
    dispositivos = extrae_dispositivos(circuito, prob)
    return SistemaRapido(circuito, n, dict(prob.node_index), aux, g, b, caps, bobs,
                         ondas, fuentes, None, lineas, perdidas, dispositivos)


def _suma(fila: dict, j, v) -> None:
    if j is None:
        return
    fila[j] = fila.get(j, 0) + v


def _sella_c(filas: list, i1, i2, y) -> None:
    """Admitancia `y` entre i1 e i2 (None = referencia)."""
    if i1 is not None:
        _suma(filas[i1], i1, y)
        _suma(filas[i1], i2, -y)
    if i2 is not None:
        _suma(filas[i2], i2, y)
        _suma(filas[i2], i1, -y)


# -------------------------------------------------------------------- OP ----


def _sella_bloques(filas: list, bloques) -> None:
    """Suma bloques `(filas_idx, cols_idx, matriz)` de `rapido_no_lineal`."""
    for rows_i, cols_i, mat in bloques:
        for r_i, ri in enumerate(rows_i):
            if ri is None:
                continue
            fila = filas[ri]
            for c_i, ci in enumerate(cols_i):
                if ci is None:
                    continue
                v = mat[r_i][c_i]
                if v:
                    fila[ci] = fila.get(ci, 0.0) + v


def op(sis: SistemaRapido, b: list | None = None, x0: list | None = None) -> list:
    """Punto de trabajo en continua (C abierto, L en corto).

    Sin dispositivos es la LU directa de siempre. Con dispositivos, Newton
    en flotante (`rapido_no_lineal`); si no converge, `SingularRapido` (los
    llamadores caen al motor exacto, nunca aceptan un OP sin residuo)."""
    if not sis.dispositivos:
        return factoriza(sis.g).resuelve(sis.b if b is None else b)
    from academic_core.domain.circuits.mna.rapido_no_lineal import (
        SinConvergencia,
        newton,
    )
    try:
        return newton(sis.g, sis.b if b is None else b, sis.dispositivos, x0)
    except SinConvergencia as exc:
        raise SingularRapido(f"OP no lineal en flotante: {exc}") from exc


# -------------------------------------------------------------------- AC ----


def excitacion_unitaria(sis: SistemaRapido, fuente: str) -> list:
    """Vector b con solo `fuente` activa y de valor 1 (V o A)."""
    d = sis.fuentes.get(fuente.upper())
    if d is None:
        raise NoSoportado(f"la fuente {fuente!r} no está en el circuito")
    b = [0.0] * sis.n
    if d[0] == "V":
        b[d[1]] = 1.0
    else:
        if d[1] is not None:
            b[d[1]] += 1.0
        if d[2] is not None:
            b[d[2]] -= 1.0
    return b


def _abcd_con_perdidas(z0: float, td: float, r: float, g: float, w: float) -> tuple:
    """(A, B, C) de una línea RLGC (A = D) en coma flotante, como `mna.linea.abcd`."""
    zs, yp = complex(r, w * z0 * td), complex(g, w * td / z0)
    if yp == 0:
        return 1.0, complex(r), 0j
    if zs == 0:
        return 1.0, 0j, complex(g)
    gl, zc = cmath.sqrt(zs * yp), cmath.sqrt(zs / yp)
    return cmath.cosh(gl), zc * cmath.sinh(gl), cmath.sinh(gl) / zc


def matriz_ac(sis: SistemaRapido, f_hz: float, x_op: list | None = None,
              bloques=None) -> list:
    w = 2 * math.pi * f_hz
    filas = [dict(fila) for fila in sis.g]
    if sis.dispositivos:
        # pequeña señal: bloques linealizados en el OP (continua); quien barre
        # pasa el OP ya resuelto (un Newton por barrido, no por frecuencia).
        # `bloques` permite sellar otros (p. ej. los del contraste en Decimal).
        _xo = op(sis) if x_op is None else x_op
        if bloques is None:
            from academic_core.domain.circuits.mna.rapido_no_lineal import evalua
            ev = evalua(_xo, sis.dispositivos)
            if ev is None:
                raise SingularRapido("linealización en el OP no finita para la CA rápida")
            bloques = ev[1]
        # PTF: exceso de fase sobre gm (como bjtacld.c):
        # gm' = (gm+go)*exp(-jw*tau) - go, tau = PTF(rad)*Tf (tambien con
        # bloques Decimal del contraste: gm/go se coercen a float)
        import cmath as _cm

        _ptf_por_idx = {d.idx: d for d in sis.dispositivos
                          if d.tipo == "Q" and d.p.Ptf is not None and d.p.Tf}
        if _ptf_por_idx:
            _bloques = list(bloques)
            for _bi, _bl in enumerate(_bloques):
                _rows, _cols, _mat = _bl
                d = _ptf_por_idx.get(_rows) if _rows == _cols else None
                if d is not None:
                    _tau = float(d.p.Ptf) * (math.pi / 180.0) * float(d.p.Tf)
                    _gm, _go = float(_mat[0][1]), float(_mat[0][0])
                    _delta = (_gm + _go) * (_cm.exp(-1j * w * _tau) - 1.0)
                    _bloques[_bi] = (_rows, _cols,
                                     ((_go, _gm + _delta, float(_mat[0][2]) - _delta),)
                                     + tuple(_mat[1:]))
            bloques = _bloques
        _sella_bloques(filas, bloques)
        # MOS2: capacidades de pequena senal (Meyer 2*C+solape en el OP +
        # uniones con Fc, como la pequena senal exacta)
        for d in sis.dispositivos:
            if d.tipo == "M" and d.p.con_cargas:
                from academic_core.domain.circuits.mna.rapido_no_lineal import (
                    _deplexion_f,
                    _mos1_meyer_caps_f,
                    _mos2_meyer_caps_f,
                    _v as _vv3,
                )
                _s3 = 1.0 if d.p.polarity == "NMOS" else -1.0
                _fn_meyer = (_mos2_meyer_caps_f
                             if getattr(d.p, "model", "L1") == "L2"
                             else _mos1_meyer_caps_f)
                _cmf = _fn_meyer(
                    _vv3(_xo, d.idx[0]), _vv3(_xo, d.idx[1]),
                    _vv3(_xo, d.idx[2]), _vv3(_xo, d.idx[3]), d.p)
                if _cmf is None:
                    raise SingularRapido("Meyer no finita en el OP")
                _cgs_t = 2.0 * _cmf[0] + (d.p.Cgso or 0.0) * d.p.W
                _cgd_t = 2.0 * _cmf[1] + (d.p.Cgdo or 0.0) * d.p.W
                _cgb_t = 2.0 * _cmf[2] + (d.p.Cgbo or 0.0) * d.p.Le
                if _cgs_t:
                    _sella_c(filas, d.idx[1], d.idx[2], 1j * w * _cgs_t)
                if _cgd_t:
                    _sella_c(filas, d.idx[1], d.idx[0], 1j * w * _cgd_t)
                if _cgb_t:
                    _sella_c(filas, d.idx[1], d.idx[3], 1j * w * _cgb_t)
                if d.p.Cjbd:
                    _vbd = _s3 * (_vv3(_xo, d.idx[3]) - _vv3(_xo, d.idx[0]))
                    _cbd = _deplexion_f(_vbd, d.p.Cjbd, d.p.Pb, d.p.Mj,
                                        d.p.Fc if d.p.Fc is not None else 0.5)[1]
                    if _cbd:
                        _sella_c(filas, d.idx[3], d.idx[0], 1j * w * _cbd)
                if d.p.Cjbs:
                    _vbs = _s3 * (_vv3(_xo, d.idx[3]) - _vv3(_xo, d.idx[2]))
                    _cbs = _deplexion_f(_vbs, d.p.Cjbs, d.p.Pb, d.p.Mj,
                                        d.p.Fc if d.p.Fc is not None else 0.5)[1]
                    if _cbs:
                        _sella_c(filas, d.idx[3], d.idx[2], 1j * w * _cbs)
        # JFET: capacidades de union linealizadas en el OP
        from academic_core.domain.circuits.mna.rapido_no_lineal import _jfet_cargas_f as _jcf
        for d in sis.dispositivos:
            if d.tipo == "J" and (d.p.Cgs is not None or d.p.Cgd is not None):
                from academic_core.domain.circuits.mna.rapido_no_lineal import _v as _vvj
                _chj_op = _jcf(_vvj(_xo, d.idx[0]), _vvj(_xo, d.idx[1]),
                               _vvj(_xo, d.idx[2]), d.p)
                if _chj_op is None:
                    raise SingularRapido("capacidades JFET no finitas en el OP")
                (_q1, _q2), (_cgs_op, _cgd_op) = _chj_op
                if _cgs_op:
                    _sella_c(filas, d.idx[1], d.idx[2], 1j * w * _cgs_op)
                if _cgd_op:
                    _sella_c(filas, d.idx[1], d.idx[0], 1j * w * _cgd_op)
        # diodo: capacidad linealizada (deplexion + Tt*g) entre A-K en el OP
        from academic_core.domain.circuits.mna.rapido_no_lineal import _diodo_cargas_f
        for d in sis.dispositivos:
            if d.tipo == "D" and (d.p.Tt is not None or d.p.Cjo is not None
                                 or d.p.Cjsw is not None):
                from academic_core.domain.circuits.mna.rapido_no_lineal import _v as _vv2
                _vd_op = _vv2(_xo, d.idx[0]) - _vv2(_xo, d.idx[1])
                _chd = _diodo_cargas_f(_vd_op, d.p)
                if _chd is None:
                    raise SingularRapido("capacidad del diodo no finita en el OP")
                if _chd[1]:
                    _sella_c(filas, d.idx[0], d.idx[1], 1j * w * _chd[1])
        # capacidades de union del BJT linealizadas en el OP (deplexion +
        # difusion Tf*gf / Tr*gr), como condensadores entre B-E y B-C
        from academic_core.domain.circuits.mna.rapido_no_lineal import _bjt_cargas_f, _v as _vv
        for d in sis.dispositivos:
            if d.tipo == "Q" and d.p.con_cargas:
                ch = _bjt_cargas_f(_vv(_xo, d.idx[0]), _vv(_xo, d.idx[1]),
                                   _vv(_xo, d.idx[2]), d.p)
                if ch is None:
                    raise SingularRapido("capacidades de unión no finitas en el OP")
                (_q, (cbe_q, cbc_q, cross_q)) = ch
                if cbe_q:
                    _sella_c(filas, d.idx[1], d.idx[2], 1j * w * cbe_q)
                if cbc_q:
                    _sella_c(filas, d.idx[1], d.idx[0], 1j * w * cbc_q)
                if cross_q:                     # dQbe/dVbc: filas B/E, columnas B/C (bjtacld.c, xcmcb)
                    for fila, signo in ((d.idx[1], 1), (d.idx[2], -1)):
                        if fila is not None:
                            _suma(filas[fila], d.idx[1], signo * 1j * w * cross_q)
                            _suma(filas[fila], d.idx[0], -signo * 1j * w * cross_q)
    for _ref, i1, i2, c in sis.caps:
        _sella_c(filas, i1, i2, 1j * w * c)
    for _ref, k, ind in sis.bobs:
        _suma(filas[k], k, -1j * w * ind)
    for _ref, k1, k2, p1, p2, s1, s2, z0, td in sis.lineas:
        pr = (sis.perdidas or {}).get(_ref.upper())
        if pr is None:
            th = w * td
            a, bb, cc = math.cos(th), 1j * z0 * math.sin(th), 1j * math.sin(th) / z0
        else:
            a, bb, cc = _abcd_con_perdidas(z0, td, pr[0], pr[1], w)
        # v1 − A·v2 + B·i2 = 0 ; i1 − C·v2 + D·i2 = 0 (i2 entra por el puerto 2)
        f1, f2 = {}, {k1: 1.0, k2: a}
        _suma(f1, p1, 1.0)
        _suma(f1, p2, -1.0)
        _suma(f1, s1, -a)
        _suma(f1, s2, a)
        f1[k2] = bb
        _suma(f2, s1, -cc)
        _suma(f2, s2, cc)
        filas[k1], filas[k2] = f1, f2
    return filas


def _prepara_ac_barrido(sis: SistemaRapido, x_op: list | None):
    """Precalcula una sola vez para todo el barrido AC la matriz estática G+J_op
    y las capacidades de pequeña señal de los dispositivos no lineales.
    Si hay BJT con exceso de fase PTF (conductancia dependiente de ω), devuelve
    `(None, bloques, None, None)` para que cada frecuencia use `matriz_ac`
    reutilizando `bloques`."""
    if not sis.dispositivos:
        return sis.g, None, (), ()
    from academic_core.domain.circuits.mna.rapido_no_lineal import evalua
    ev = evalua(x_op, sis.dispositivos)
    if ev is None:
        raise SingularRapido("linealización en el OP no finita para la CA rápida")
    bloques = ev[1]
    if any(d.tipo == "Q" and d.p.Ptf is not None and d.p.Tf for d in sis.dispositivos):
        return None, bloques, None, None
    g_base = [dict(fila) for fila in sis.g]
    _sella_bloques(g_base, bloques)
    caps_extra: list = []
    cross_extra: list = []
    from academic_core.domain.circuits.mna.rapido_no_lineal import (
        _bjt_cargas_f,
        _deplexion_f,
        _diodo_cargas_f,
        _jfet_cargas_f,
        _mos1_meyer_caps_f,
        _mos2_meyer_caps_f,
        _v as _vv,
    )
    for d in sis.dispositivos:
        if d.tipo == "M" and d.p.con_cargas:
            _s3 = 1.0 if d.p.polarity == "NMOS" else -1.0
            _fn_meyer = (_mos2_meyer_caps_f
                         if getattr(d.p, "model", "L1") == "L2"
                         else _mos1_meyer_caps_f)
            _cmf = _fn_meyer(
                _vv(x_op, d.idx[0]), _vv(x_op, d.idx[1]),
                _vv(x_op, d.idx[2]), _vv(x_op, d.idx[3]), d.p)
            if _cmf is None:
                raise SingularRapido("Meyer no finita en el OP")
            _cgs_t = 2.0 * _cmf[0] + (d.p.Cgso or 0.0) * d.p.W
            _cgd_t = 2.0 * _cmf[1] + (d.p.Cgdo or 0.0) * d.p.W
            _cgb_t = 2.0 * _cmf[2] + (d.p.Cgbo or 0.0) * d.p.Le
            if _cgs_t:
                caps_extra.append((d.idx[1], d.idx[2], _cgs_t))
            if _cgd_t:
                caps_extra.append((d.idx[1], d.idx[0], _cgd_t))
            if _cgb_t:
                caps_extra.append((d.idx[1], d.idx[3], _cgb_t))
            if d.p.Cjbd:
                _vbd = _s3 * (_vv(x_op, d.idx[3]) - _vv(x_op, d.idx[0]))
                _cbd = _deplexion_f(_vbd, d.p.Cjbd, d.p.Pb, d.p.Mj,
                                    d.p.Fc if d.p.Fc is not None else 0.5)[1]
                if _cbd:
                    caps_extra.append((d.idx[3], d.idx[0], _cbd))
            if d.p.Cjbs:
                _vbs = _s3 * (_vv(x_op, d.idx[3]) - _vv(x_op, d.idx[2]))
                _cbs = _deplexion_f(_vbs, d.p.Cjbs, d.p.Pb, d.p.Mj,
                                    d.p.Fc if d.p.Fc is not None else 0.5)[1]
                if _cbs:
                    caps_extra.append((d.idx[3], d.idx[2], _cbs))
        elif d.tipo == "J" and (d.p.Cgs is not None or d.p.Cgd is not None):
            _chj_op = _jfet_cargas_f(_vv(x_op, d.idx[0]), _vv(x_op, d.idx[1]),
                                     _vv(x_op, d.idx[2]), d.p)
            if _chj_op is None:
                raise SingularRapido("capacidades JFET no finitas en el OP")
            (_q1, _q2), (_cgs_op, _cgd_op) = _chj_op
            if _cgs_op:
                caps_extra.append((d.idx[1], d.idx[2], _cgs_op))
            if _cgd_op:
                caps_extra.append((d.idx[1], d.idx[0], _cgd_op))
        elif d.tipo == "D" and (d.p.Tt is not None or d.p.Cjo is not None
                                or d.p.Cjsw is not None):
            _vd_op = _vv(x_op, d.idx[0]) - _vv(x_op, d.idx[1])
            _chd = _diodo_cargas_f(_vd_op, d.p)
            if _chd is None:
                raise SingularRapido("capacidad del diodo no finita en el OP")
            if _chd[1]:
                caps_extra.append((d.idx[0], d.idx[1], _chd[1]))
        elif d.tipo == "Q" and d.p.con_cargas:
            ch = _bjt_cargas_f(_vv(x_op, d.idx[0]), _vv(x_op, d.idx[1]),
                               _vv(x_op, d.idx[2]), d.p)
            if ch is None:
                raise SingularRapido("capacidades de unión no finitas en el OP")
            (_q, (cbe_q, cbc_q, cross_q)) = ch
            if cbe_q:
                caps_extra.append((d.idx[1], d.idx[2], cbe_q))
            if cbc_q:
                caps_extra.append((d.idx[1], d.idx[0], cbc_q))
            if cross_q:
                cross_extra.append((d.idx[1], d.idx[2], d.idx[0], cross_q))
    return g_base, bloques, tuple(caps_extra), tuple(cross_extra)


def barrido_ac(sis: SistemaRapido, frecuencias, fuente: str,
               salida: str, entrada: str | None = None) -> list:
    """H(f) = V(salida)/V(entrada) (o V(salida) por unidad de la fuente si
    `entrada` es None) con solo `fuente` activa. Devuelve [(f, H complejo)]."""
    b = excitacion_unitaria(sis, fuente)
    x_op = op(sis) if sis.dispositivos else None
    g_base, bloques, caps_extra, cross_extra = _prepara_ac_barrido(sis, x_op)
    todas_caps = (tuple((i1, i2, c) for _ref, i1, i2, c in sis.caps) + caps_extra) \
        if g_base is not None else ()
    perdidas = sis.perdidas or {}
    plan = None
    out = []
    for f in frecuencias:
        f_fl = float(f)
        if g_base is None:
            matriz = matriz_ac(sis, f_fl, x_op, bloques=bloques)
        else:
            w = 2.0 * math.pi * f_fl
            matriz = [dict(fila) for fila in g_base]
            for i1, i2, c in todas_caps:
                _sella_c(matriz, i1, i2, 1j * w * c)
            for ib, ie, ic, cross_q in cross_extra:
                jw_cq = 1j * w * cross_q
                if ib is not None:
                    _suma(matriz[ib], ib, jw_cq)
                    _suma(matriz[ib], ic, -jw_cq)
                if ie is not None:
                    _suma(matriz[ie], ib, -jw_cq)
                    _suma(matriz[ie], ic, jw_cq)
            for _ref, k, ind in sis.bobs:
                _suma(matriz[k], k, -1j * w * ind)
            for _ref, k1, k2, p1, p2, s1, s2, z0, td in sis.lineas:
                pr = perdidas.get(_ref.upper())
                if pr is None:
                    th = w * td
                    a, bb, cc = math.cos(th), 1j * z0 * math.sin(th), 1j * math.sin(th) / z0
                else:
                    a, bb, cc = _abcd_con_perdidas(z0, td, pr[0], pr[1], w)
                f1, f2 = {}, {k1: 1.0, k2: a}
                _suma(f1, p1, 1.0)
                _suma(f1, p2, -1.0)
                _suma(f1, s1, -a)
                _suma(f1, s2, a)
                f1[k2] = bb
                _suma(f2, s1, -cc)
                _suma(f2, s2, cc)
                matriz[k1], matriz[k2] = f1, f2
        lu = _factoriza_con_plan(
            matriz, plan,
            comprobar_patron=(g_base is None or bool(sis.lineas) or f_fl == 0.0))
        if lu is None:
            lu = factoriza(matriz)
            plan = _extrae_plan(matriz, lu)
        x = lu.resuelve(b)
        num = sis.tension(x, salida)
        if entrada is None:
            out.append((f, complex(num)))
            continue
        den = sis.tension(x, entrada)
        if den == 0:
            raise SingularRapido(f"V({entrada}) = 0 a {f} Hz: la ganancia no está definida")
        out.append((f, complex(num) / complex(den)))
    return out


# ---------------------------------------------------------- transitorio ----


@dataclass
class TrazaRapida:
    tiempos: list          # float, s
    estados: list          # una lista de float por instante (x completo)
    sistema: SistemaRapido
    final: tuple = ({}, {}, {})    # (corriente de cada C, tensión de cada L, historia
    #                                de cada línea: (ts, v1, i1, v2, i2)) al final

    def corriente_l(self, ref: str) -> list:
        k = self.sistema.aux[next(r for r in self.sistema.aux if r.upper() == ref.upper())]
        return [x[k] for x in self.estados]

    def nudo(self, red: str) -> list:
        i = self.sistema.nudos.get(red)
        return [0.0] * len(self.tiempos) if i is None else [x[i] for x in self.estados]


def _valor_onda(spec: dict, dc: Decimal, t: float, ctx) -> float:
    from academic_core.domain.circuits.mna.transient import _wave_value
    return float(_wave_value(spec, dc, Decimal(repr(t)), ctx))


#: ondas ya evaluadas: ``{onda: {t: valor}}``. El disparo del régimen permanente recorre los mismos instantes en cada
#: periodo y ensambla de nuevo cada trozo; el seno en Decimal es lo más caro de un circuito pequeño.
_ONDAS: dict = {}


def _memoria_de(spec: dict, dc: Decimal) -> dict:
    clave = repr((sorted(spec.items(), key=lambda kv: kv[0]), dc))
    if clave not in _ONDAS:
        while len(_ONDAS) >= 8:
            _ONDAS.pop(next(iter(_ONDAS)))
        _ONDAS[clave] = {}
    return _ONDAS[clave]


def _evaluador(spec: dict, dc: Decimal):
    """La onda como función float de t: directa para `step` y `pwl` sin
    repetición (lo que queda en cada trozo de `sim_transitorio`, afín), por
    `mna.transient._wave_value` en Decimal para las demás."""
    tipo = spec["type"]
    if tipo == "step":
        t0, v1, v2 = float(spec["t0"]), float(spec["v1"]), float(spec["v2"])
        return lambda t: v1 if t < t0 else v2
    if tipo == "pwl" and spec.get("r") is None:
        pts = [(float(a), float(v)) for a, v in spec["points"]]

        def pwl(t: float) -> float:
            if t <= pts[0][0]:
                return pts[0][1]
            for (ta, va), (tb, vb) in zip(pts, pts[1:]):
                if t < tb:
                    return va + (vb - va) * ((t - ta) / (tb - ta))
            return pts[-1][1]
        return pwl
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    hechos = _memoria_de(spec, dc)

    def onda(t: float) -> float:
        v = hechos.get(t)
        if v is None:
            if len(hechos) > 50_000:
                hechos.clear()
            v = hechos[t] = _valor_onda(spec, dc, t, ctx)
        return v
    return onda


def _b_en(sis: SistemaRapido, t: float, ctx) -> list:
    b = list(sis.b)
    if sis.evaluadores is None:
        sis.evaluadores = [_evaluador(spec, dc) for _r, _t, spec, dc, _d in sis.ondas]
    for (_ref, tipo, spec, dc, donde), ev in zip(sis.ondas, sis.evaluadores):
        dv = ev(t) - float(dc)
        if tipo == "V":
            b[donde] += dv
        else:
            if donde[0] is not None:
                b[donde[0]] += dv
            if donde[1] is not None:
                b[donde[1]] -= dv
    return b


def _historia_en(hist: tuple, t: float, cursor: list | None = None) -> tuple:
    """(v1, i1, v2, i2) de la historia de una línea en `t`, interpolada
    linealmente; antes del primer instante, el primero (el estado inicial se
    extiende hacia atrás). `cursor` (lista de un entero) acelera la búsqueda
    cuando `t` crece de una llamada a otra."""
    ts = hist[0]
    if t <= ts[0]:
        return tuple(h[0] for h in hist[1:])
    j = cursor[0] if cursor is not None else 0
    if j >= len(ts) - 1 or ts[j] > t:
        j = 0
    while j < len(ts) - 1 and ts[j + 1] < t:
        j += 1
    if cursor is not None:
        cursor[0] = j
    if j >= len(ts) - 1:
        return tuple(h[-1] for h in hist[1:])
    ta, tb = ts[j], ts[j + 1]
    u = (t - ta) / (tb - ta)
    return tuple(h[j] + (h[j + 1] - h[j]) * u for h in hist[1:])


def _sella_branin(filas: list, linea: tuple) -> None:
    """Filas de la línea en transitorio: v1 − Z0·i1 = E1, v2 − Z0·i2 = E2."""
    _ref, k1, k2, p1, p2, s1, s2, z0, _td = linea
    f1, f2 = {k1: -z0}, {k2: -z0}
    _suma(f1, p1, 1.0)
    _suma(f1, p2, -1.0)
    _suma(f2, s1, 1.0)
    _suma(f2, s2, -1.0)
    filas[k1], filas[k2] = f1, f2


def _atenuaciones(sis: SistemaRapido) -> dict:
    """e^(−αℓ) de cada línea con pérdidas **sin distorsión** (R/L = G/C), con la que
    Branin sigue siendo exacto; una con distorsión no la integra este motor."""
    atenua = {}
    for ref, (r_, g_) in (sis.perdidas or {}).items():
        z0 = next(ln[7] for ln in sis.lineas if ln[0].upper() == ref)
        if not math.isclose(r_, g_ * z0 * z0, rel_tol=1e-12):
            raise NoSoportado(f"línea {ref} con pérdidas y distorsión (R/L ≠ G/C): el "
                              "transitorio rápido es Branin; `sim_transitorio` la parte en "
                              "celdas")
        atenua[ref] = math.exp(-math.sqrt(r_ * g_))
    return atenua


def _fuentes_branin(hist: tuple, t: float, z0: float, td: float, cursor=None) -> tuple:
    """(E1, E2) en `t`: la onda que llega a cada puerto salió del otro TD antes."""
    v1, i1, v2, i2 = _historia_en(hist, t - td, cursor)
    return v2 + z0 * i2, v1 + z0 * i1


def _estado_linea(x: list, linea: tuple) -> tuple:
    _ref, k1, k2, p1, p2, s1, s2, _z0, _td = linea

    def v(i):
        return 0.0 if i is None else x[i]
    return v(p1) - v(p2), x[k1], v(s1) - v(s2), x[k2]


def _con_fugas(sis: SistemaRapido, filas: list, b: list) -> list:
    """Newton con una fuga a masa en cada terminal de los dispositivos, que se va quitando («gmin stepping» de
    SPICE): partiendo de cero, los MOS están cortados y sus nodos quedan al aire. La última vuelta es sin fuga."""
    from academic_core.domain.circuits.mna.rapido_no_lineal import SinConvergencia, newton
    nudos = {i for d in sis.dispositivos for i in d.idx if i is not None}
    x = None
    for fuga in (1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8, 1e-9, 1e-10, 1e-12, 0.0):
        con = [dict(f) for f in filas]
        for i in nudos if fuga else ():
            _suma(con[i], i, fuga)
        try:
            x = newton(con, b, sis.dispositivos, x)
        except SinConvergencia:
            return _subiendo_fuentes(sis, filas, b)
    return x


def _subiendo_fuentes(sis: SistemaRapido, filas: list, b: list) -> list:
    """Newton subiendo todas las fuentes (y las tensiones impuestas) de cero a su valor, a trozos que se ajustan."""
    from academic_core.domain.circuits.mna.rapido_no_lineal import SinConvergencia, newton
    x, hecho, trozo = None, 0.0, 0.1
    while hecho < 1.0:
        meta = min(1.0, hecho + trozo)
        try:
            x = newton(filas, [meta * v for v in b], sis.dispositivos, x)
        except SinConvergencia:
            trozo /= 4.0
            if trozo < 1e-3:
                raise
            continue
        hecho, trozo = meta, trozo * 1.5
    return x


def estado_inicial(sis: SistemaRapido, modo: str = "dc", vc: dict | None = None,
                   il: dict | None = None, t0: float = 0.0,
                   hist: dict | None = None) -> tuple:
    """(x0, ic, vl): solución en t0, corriente de cada C y tensión de cada L.

    Como `mna.transient` en t = 0: las fuentes valen lo que su onda en t0;
    cada C con tensión dada (`vc`, por ref) es una fuente de tensión y cada C
    sin ella está abierto (iC = 0); cada L con corriente dada (`il`) es una
    fuente de corriente y cada L sin ella está en corto (vL = 0).
    `modo="dc"` ignora `vc`/`il` (punto de trabajo: todas abiertas/en corto);
    `modo="estado"` las usa. Cada línea con historia (`hist`, por ref, en
    modo "estado") va con sus filas de Branin en t0; sin ella, en continua.
    """
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    b = _b_en(sis, t0, ctx)
    if modo not in ("dc", "estado"):
        raise NoSoportado(f"estado inicial {modo!r}: dc o estado")
    vc = {} if modo == "dc" else {k.upper(): float(v) for k, v in (vc or {}).items()}
    il = {} if modo == "dc" else {k.upper(): float(v) for k, v in (il or {}).items()}
    n = sis.n
    fijas = [(ref, i1, i2) for ref, i1, i2, _c in sis.caps if ref.upper() in vc]
    filas = [dict(f) for f in sis.g] + [dict() for _ in fijas]
    bb = list(b) + [0.0] * len(fijas)
    for m, (ref, i1, i2) in enumerate(fijas):
        k = n + m
        if i1 is not None:
            _suma(filas[i1], k, 1.0)
            _suma(filas[k], i1, 1.0)
        if i2 is not None:
            _suma(filas[i2], k, -1.0)
            _suma(filas[k], i2, -1.0)
        bb[k] = vc[ref.upper()]
    for ref, k, _ind in sis.bobs:
        if ref.upper() in il:
            filas[k] = {k: 1.0}
            bb[k] = il[ref.upper()]
    hist = {} if modo == "dc" else {k.upper(): v for k, v in (hist or {}).items()}
    for linea in sis.lineas:
        h = hist.get(linea[0].upper())
        if h is not None:
            _sella_branin(filas, linea)
            e1, e2 = _fuentes_branin(h, t0, linea[7], linea[8])
            k_at = _atenuaciones(sis).get(linea[0].upper(), 1.0)
            bb[linea[1]], bb[linea[2]] = k_at * e1, k_at * e2
    if sis.dispositivos:
        # el mismo sistema extendido, resuelto con el Newton flotante
        from academic_core.domain.circuits.mna.rapido_no_lineal import (
            SinConvergencia,
            newton,
        )
        try:
            x = newton(filas, bb, sis.dispositivos, congelar=(modo == "estado"))
        except SinConvergencia as exc:
            try:
                x = _con_fugas(sis, filas, bb)
            except SinConvergencia:
                raise SingularRapido(
                    f"estado inicial no lineal sin solución única: {exc}") from None
    else:
        try:
            x = factoriza(filas).resuelve(bb)
        except SingularRapido as exc:
            raise SingularRapido(f"estado inicial sin solución única (C en lazo con fuentes "
                                 f"V o L en corte con fuentes I): {exc}") from None
    ic = {ref.upper(): 0.0 for ref, *_r in sis.caps}
    for m, (ref, _i1, _i2) in enumerate(fijas):
        ic[ref.upper()] = x[n + m]
    vl = {}
    for ref, k, _ind in sis.bobs:
        c = next(c for c in sis.circuito.components if c.ref == ref)
        vl[ref.upper()] = sis.tension(x, c.pins["1"]) - sis.tension(x, c.pins["2"]) \
            if ref.upper() in il else 0.0
    return x[:n], ic, vl


def transitorio(sis: SistemaRapido, h: float, pasos: int, metodo: str = "TR",
                inicio: tuple | None = None, t0: float = 0.0,
                h_final: float | None = None) -> TrazaRapida:
    """Paso fijo `h`, `pasos` pasos desde `t0` y, si se da, un último paso
    `h_final` (otra factorización). `inicio` = (x0, ic, vl) de
    `estado_inicial` (por defecto, el punto de trabajo en t0)."""
    traza = _integra(sis, h, pasos, metodo, inicio, t0)
    if h_final is None:
        return traza
    x = traza.estados[-1]
    ic, vl, hist = traza.final[:3]
    dyn_qf = traza.final[3] if len(traza.final) > 3 else None
    _qp_cola = traza.final[4] if len(traza.final) > 4 else None
    cola = _integra(sis, h_final, 1, metodo, (x, ic, vl, hist, dyn_qf, _qp_cola),
                    traza.tiempos[-1])
    return TrazaRapida(traza.tiempos + cola.tiempos[1:], traza.estados + cola.estados[1:],
                       sis, cola.final)


def _integra(sis: SistemaRapido, h: float, pasos: int, metodo: str,
             inicio: tuple | None, t0: float) -> TrazaRapida:
    from academic_core.domain.circuits.math.trig import make_context
    if metodo not in ("BE", "TR"):
        raise NoSoportado(f"método {metodo!r}: el motor rápido hace BE y TR")
    atenua = _atenuaciones(sis)
    if not (h > 0 and pasos >= 1):
        raise ValueError("h > 0 y pasos ≥ 1")
    ctx = make_context()
    inicio = inicio if inicio is not None else estado_inicial(sis, "dc", t0=t0)
    x, ic, vl = inicio[:3]
    hist0 = {k.upper(): v for k, v in (inicio[3] if len(inicio) > 3 else {}).items()}
    dyn_qf_in = inicio[4] if len(inicio) > 4 else None
    dyn_qp_in = inicio[5] if len(inicio) > 5 else None
    dyn_qp_f: dict = {}
    k_c = (2.0 if metodo == "TR" else 1.0) / h
    cache = sis._cache_tran
    if cache is None:
        cache = {}
        sis._cache_tran = cache
    clave_lu = (metodo, h)
    entrada_lu = cache.get(clave_lu)
    if entrada_lu is not None:
        filas, caps, bobs, lu = entrada_lu
    else:
        filas = [dict(f) for f in sis.g]
        caps = [(ref.upper(), i1, i2, k_c * c) for ref, i1, i2, c in sis.caps]
        for _ref, i1, i2, gc in caps:
            _sella_c(filas, i1, i2, gc)
        bobs = []
        for ref, k, ind in sis.bobs:
            c = next(c for c in sis.circuito.components if c.ref == ref)
            r_l = k_c * ind
            _suma(filas[k], k, -r_l)
            bobs.append((ref.upper(), k, r_l, sis.nudos.get(c.pins["1"]), sis.nudos.get(c.pins["2"])))
        for linea in sis.lineas:
            if h > linea[8] * (1 + 1e-12):
                # la onda que llega en t salió en t − TD > t − h: haría falta el
                # estado del propio paso (extrapolar); se rehúsa (SPICE limita h ≤ TD)
                raise NoSoportado(f"{linea[0]}: paso {h:g} s > TD = {linea[8]:g} s")
            _sella_branin(filas, linea)
        lu = None if sis.dispositivos else factoriza(filas)
        if len(cache) > 8:
            cache.clear()
        cache[clave_lu] = (filas, caps, bobs, lu)
    tr = 1.0 if metodo == "TR" else 0.0
    # §8.15: estado en listas por índice; la referencia es la casilla n (siempre 0)
    # de b y de x, así no hay comprobaciones de None en el bucle de cada paso
    n = sis.n
    x = list(x) + [0.0]
    refs_c = [ref for ref, *_r in caps]
    c1 = [n if i1 is None else i1 for _r, i1, _i2, _g in caps]
    c2 = [n if i2 is None else i2 for _r, _i1, i2, _g in caps]
    gcs = [g for *_r, g in caps]
    rng_c = range(len(caps))
    vcap = [x[c1[j]] - x[c2[j]] for j in rng_c]
    icap = [ic.get(refs_c[j], 0.0) for j in rng_c]
    refs_l = [ref for ref, *_r in bobs]
    lk = [k for _r, k, *_x in bobs]
    rls = [r for _r, _k, r, *_x in bobs]
    l1 = [n if p is None else p for *_r, p, _m in bobs]
    l2 = [n if m is None else m for *_r, _p, m in bobs]
    rng_l = range(len(bobs))
    il = [x[lk[j]] for j in rng_l]
    vlv = [vl.get(refs_l[j], 0.0) for j in rng_l]
    # líneas: historia (ts, v1, i1, v2, i2) en listas que crecen; sin historia
    # previa, el estado inicial (la línea en continua) en t0
    lineas = list(sis.lineas)
    hists = []
    for linea in lineas:
        previa = hist0.get(linea[0].upper())
        hists.append(tuple(list(c) for c in previa) if previa is not None else
                     ([t0],) + tuple([v] for v in _estado_linea(x, linea)))
    cursores = [[0] for _ in lineas]
    estatico = not sis.ondas
    b_fijo = list(sis.b) + [0.0]
    tiempos = [t0]
    estados = [x]
    x_ant = None
    resuelve = lu.resuelve if lu is not None else None
    newton_nl = None
    SinConvNL = None
    lu_nl = None
    # cargas de union de los BJT (historia por dispositivo: (Qbe, Qbc, Ibe, Ibc)
    # en signo forward; se siembra del estado inicial, corrientes 0)
    dyn_qf: dict = {}
    extra_cargas = None
    if sis.dispositivos:
        from academic_core.domain.circuits.mna.rapido_no_lineal import (
            _bjt_cargas_f,
            _v as _vvf,
        )
        _idx_cargas = [i for i, d in enumerate(sis.dispositivos)
                       if (d.tipo == "Q" and d.p.con_cargas)
                       or (d.tipo == "D" and (d.p.Tt is not None or d.p.Cjo is not None
                                               or d.p.Cjsw is not None))
                       or (d.tipo == "M" and d.p.con_cargas)
                       or (d.tipo == "J" and (d.p.Cgs is not None
                                              or d.p.Cgd is not None))]
        if _idx_cargas:
            _a0c = (2.0 if metodo == "TR" else 1.0) / h

            def _en(xx):
                out = {}
                for i in _idx_cargas:
                    d = sis.dispositivos[i]
                    prev = dyn_qf.get(i)
                    if d.tipo == "D":
                        from academic_core.domain.circuits.mna.rapido_no_lineal import (
                            _diodo_cargas_f,
                        )
                        vd_ = _vvf(xx, d.idx[0]) - _vvf(xx, d.idx[1])
                        ch = _diodo_cargas_f(vd_, d.p)
                        if ch is None:
                            return None
                        q_, c_ = ch
                        if prev is None:
                            hist_q = 0.0
                        elif metodo == "TR":
                            hist_q = -_a0c * prev[0] - prev[1]
                        else:
                            hist_q = -prev[0] / h
                        out[i] = (q_, _a0c * q_ + hist_q, c_)
                        continue
                    if d.tipo == "M":
                        from academic_core.domain.circuits.mna.rapido_no_lineal import (
                            _mos_charge_state_f,
                        )
                        _st = _mos_charge_state_f(
                            _vvf(xx, d.idx[0]), _vvf(xx, d.idx[1]),
                            _vvf(xx, d.idx[2]), _vvf(xx, d.idx[3]), d.p, prev)
                        if _st is None:
                            return None
                        (_qs_, _sums_, _cm_, _vsn_) = _st
                        if prev is None:
                            _hs = (0.0, 0.0, 0.0, 0.0, 0.0)
                        elif metodo == "TR":
                            _hs = tuple(-_a0c * prev[k] - prev[5 + k] for k in range(5))
                        else:
                            _hs = tuple(-prev[k] / h for k in range(5))
                        _is_ = tuple(_a0c * _qs_[k] + _hs[k] for k in range(5))
                        out[i] = (*_qs_, *_is_, *_vsn_, *_cm_,
                                  _sums_[3], _sums_[4],
                                  _sums_[0], _sums_[1], _sums_[2])
                        continue
                    if d.tipo == "J":
                        from academic_core.domain.circuits.mna.rapido_no_lineal import (
                            _jfet_cargas_f,
                        )
                        _chj = _jfet_cargas_f(_vvf(xx, d.idx[0]), _vvf(xx, d.idx[1]),
                                              _vvf(xx, d.idx[2]), d.p)
                        if _chj is None:
                            return None
                        (_qgs_j, _qgd_j), (_cgs_j, _cgd_j) = _chj
                        if prev is None:
                            _hgs_j = _hgd_j = 0.0
                        elif metodo == "TR":
                            _hgs_j = -_a0c * prev[0] - prev[2]
                            _hgd_j = -_a0c * prev[1] - prev[3]
                        else:
                            _hgs_j = -prev[0] / h
                            _hgd_j = -prev[1] / h
                        out[i] = (_qgs_j, _qgd_j,
                                  _a0c * _qgs_j + _hgs_j,
                                  _a0c * _qgd_j + _hgd_j, (_cgs_j, _cgd_j))
                        continue
                    ch = _bjt_cargas_f(_vvf(xx, d.idx[0]), _vvf(xx, d.idx[1]),
                                       _vvf(xx, d.idx[2]), d.p)
                    if ch is None:
                        return None
                    (qbe_, qbc_), _c = ch
                    if prev is None:
                        hist_be = hist_bc = 0.0
                    elif metodo == "TR":
                        hist_be = -_a0c * prev[0] - prev[2]
                        hist_bc = -_a0c * prev[1] - prev[3]
                    else:
                        hist_be = -prev[0] / h
                        hist_bc = -prev[1] / h
                    ibe_ = _a0c * qbe_ + hist_be
                    ibc_ = _a0c * qbc_ + hist_bc
                    if d.p.Ptf is not None and d.p.Tf is not None:
                        from academic_core.domain.circuits.mna.rapido_no_lineal import (
                            _ptf_delta_f,
                        )
                        _prev_p = dyn_qp_f.get(i)
                        if _prev_p is None:
                            return None
                        _wd = _ptf_delta_f(_vvf(xx, d.idx[0]), _vvf(xx, d.idx[1]),
                                           _vvf(xx, d.idx[2]), d.p, _prev_p, h,
                                           _prev_p[2])
                        if _wd is None:
                            return None
                        out[i] = (qbe_, qbc_, ibe_, ibc_, _c,
                                  _wd[0], _wd[1], _wd[2], _wd[3])
                        continue
                    out[i] = (qbe_, qbc_, ibe_, ibc_, _c)
                return out

            def extra_cargas(xx):
                estados = _en(xx)
                if estados is None:
                    return None, None
                aportes: dict = {}
                bloques_c = []

                def _sum(idx, val):
                    if idx is not None:
                        aportes[idx] = aportes.get(idx, 0.0) + val

                for i, est in estados.items():
                    d = sis.dispositivos[i]
                    if d.tipo == "D":
                        _q_, iq_, c_ = est
                        _sum(d.idx[0], iq_)
                        _sum(d.idx[1], -iq_)
                        g_ = _a0c * c_
                        if g_:
                            bloques_c.append(((d.idx[0], d.idx[1]),
                                              (d.idx[0], d.idx[1]),
                                              ((g_, -g_), (-g_, g_))))
                        continue
                    if d.tipo == "M":
                        sgn = 1.0 if d.p.polarity == "NMOS" else -1.0
                        (_q1, _q2, _q3, _q4, _q5,
                         igs_, igd_, igb_, ibd_, ibs_,
                         _v1, _v2, _v3, _v4, _v5,
                         _c1, _c2, _c3, cbd_, cbs_,
                         sum_gs, sum_gd, sum_gb) = est
                        _sum(d.idx[1], sgn * (igs_ + igd_ + igb_))
                        _sum(d.idx[2], -sgn * igs_ - sgn * ibs_)
                        _sum(d.idx[0], -sgn * igd_ - sgn * ibd_)
                        _sum(d.idx[3], -sgn * igb_ + sgn * (ibd_ + ibs_))
                        for (ip_, in_), ceq_ in (
                                ((d.idx[1], d.idx[2]), sum_gs),
                                ((d.idx[1], d.idx[0]), sum_gd),
                                ((d.idx[1], d.idx[3]), sum_gb),
                                ((d.idx[3], d.idx[0]), cbd_),
                                ((d.idx[3], d.idx[2]), cbs_)):
                            g_ = _a0c * ceq_
                            if g_:
                                bloques_c.append(((ip_, in_), (ip_, in_),
                                                  ((g_, -g_), (-g_, g_))))
                        continue
                    if d.tipo == "J":
                        (_qgs2, _qgd2, igs_j, igd_j, (_cgs2, _cgd2)) = est
                        _sgn_j = 1.0 if d.p.polarity == "NCHAN" else -1.0
                        _sum(d.idx[1], _sgn_j * (igs_j + igd_j))
                        _sum(d.idx[2], -_sgn_j * igs_j)
                        _sum(d.idx[0], -_sgn_j * igd_j)
                        for (ip_, in_), ceq_ in (((d.idx[1], d.idx[2]), _cgs2),
                                                 ((d.idx[1], d.idx[0]), _cgd2)):
                            g_ = _a0c * ceq_
                            if g_:
                                bloques_c.append(((ip_, in_), (ip_, in_),
                                                  ((g_, -g_), (-g_, g_))))
                        continue
                    (qbe_, qbc_, ibe_, ibc_, _c) = est[:5]
                    sgn = 1.0 if d.p.polarity == "NPN" else -1.0
                    if len(est) > 5:
                        _wd0, _wd1, _wd2 = est[5], est[6], est[7]
                        _sum(d.idx[0], sgn * _wd0)
                        _sum(d.idx[2], -sgn * _wd0)
                        bloques_c.append(((d.idx[0], d.idx[2]),
                                          (d.idx[0], d.idx[1], d.idx[2]),
                                          ((-_wd2, _wd1 + _wd2, -_wd1),
                                           (_wd2, -(_wd1 + _wd2), _wd1))))
                    _sum(d.idx[1], sgn * (ibe_ + ibc_))
                    _sum(d.idx[2], -sgn * ibe_)
                    _sum(d.idx[0], -sgn * ibc_)
                    (cbe_, cbc_, cross_) = _c
                    for (ip_, in_), ceq_ in (((d.idx[1], d.idx[2]), cbe_),
                                             ((d.idx[1], d.idx[0]), cbc_)):
                        g_ = _a0c * ceq_
                        if g_:
                            bloques_c.append(((ip_, in_), (ip_, in_),
                                              ((g_, -g_), (-g_, g_))))
                    if cross_:
                        # transcapacidad XTF dQbe/dVbc: filas B/E, columnas B/C
                        g_ = _a0c * cross_
                        bloques_c.append(((d.idx[1], d.idx[2]), (d.idx[1], d.idx[0]),
                                          ((g_, -g_), (-g_, g_))))
                return aportes, bloques_c

            for i in _idx_cargas:
                d = sis.dispositivos[i]
                if dyn_qf_in and d.ref in dyn_qf_in:
                    # la historia guardada solo vale si casa con el estado
                    # inicial de este trozo: en un quiebro real el
                    # estado_inicial salta (como el OP del exacto) y la
                    # carga debe resembrarse de x0, no venir del trozo previo
                    _prev_q = tuple(dyn_qf_in[d.ref])
                    if d.tipo == "D":
                        from academic_core.domain.circuits.mna.rapido_no_lineal import (
                            _diodo_cargas_f,
                        )
                        _ch0 = _diodo_cargas_f(_vvf(x, d.idx[0]) - _vvf(x, d.idx[1]), d.p)
                        if _ch0 is not None and abs(_ch0[0] - _prev_q[0]) <= 1e-9 * max(1e-30, abs(_ch0[0])):
                            dyn_qf[i] = _prev_q
                            continue
                    else:
                        # BJT: la continuación manda (como en el exacto con
                        # cargas GP): la historia guardada es la física y el
                        # primer paso la reconcilia con x0 por el Newton
                        dyn_qf[i] = _prev_q
                        continue
                if d.tipo == "D":
                    from academic_core.domain.circuits.mna.rapido_no_lineal import (
                        _diodo_cargas_f,
                    )
                    ch0 = _diodo_cargas_f(_vvf(x, d.idx[0]) - _vvf(x, d.idx[1]), d.p)
                    if ch0 is None:
                        raise SingularRapido("cargas de unión no finitas en el estado inicial")
                    dyn_qf[i] = (ch0[0], 0.0)
                    continue
                if d.tipo == "M":
                    from academic_core.domain.circuits.mna.rapido_no_lineal import (
                        _mos_charge_state_f,
                    )
                    _st0 = _mos_charge_state_f(
                        _vvf(x, d.idx[0]), _vvf(x, d.idx[1]),
                        _vvf(x, d.idx[2]), _vvf(x, d.idx[3]), d.p, None)
                    if _st0 is None:
                        raise SingularRapido("cargas MOS no finitas en el estado inicial")
                    (_qs0, _sums0, _cm0, _vsn0) = _st0
                    dyn_qf[i] = (*_qs0, 0.0, 0.0, 0.0, 0.0, 0.0, *_vsn0,
                                 *_cm0, _sums0[3], _sums0[4])
                    continue
                if d.tipo == "J":
                    from academic_core.domain.circuits.mna.rapido_no_lineal import (
                        _jfet_cargas_f,
                    )
                    _chj0 = _jfet_cargas_f(_vvf(x, d.idx[0]), _vvf(x, d.idx[1]),
                                          _vvf(x, d.idx[2]), d.p)
                    if _chj0 is None:
                        raise SingularRapido("cargas JFET no finitas en el estado inicial")
                    dyn_qf[i] = (_chj0[0][0], _chj0[0][1], 0.0, 0.0)
                    continue
                ch0 = _bjt_cargas_f(_vvf(x, d.idx[0]), _vvf(x, d.idx[1]),
                                    _vvf(x, d.idx[2]), d.p)
                if ch0 is None:
                    raise SingularRapido("cargas de unión no finitas en el estado inicial")
                dyn_qf[i] = (ch0[0][0], ch0[0][1], 0.0, 0.0)
    for i, d in enumerate(sis.dispositivos):
        if d.tipo == "Q" and d.p.Ptf is not None and d.p.Tf is not None:
            if dyn_qp_in and d.ref in dyn_qp_in:
                dyn_qp_f[i] = list(dyn_qp_in[d.ref])
                continue
            from academic_core.domain.circuits.mna.rapido_no_lineal import (
                _bjt_inyeccion_f,
                _inversa_qb_f,
            )
            _iny0 = _bjt_inyeccion_f(_vvf(x, d.idx[0]), _vvf(x, d.idx[1]),
                                     _vvf(x, d.idx[2]), d.p)
            if _iny0 is None:
                raise SingularRapido("estado PTF no finito en el estado inicial")
            _vf0, _vr0, _if0, _ir0, _gf0, _gr0 = _iny0
            _inv0 = _inversa_qb_f(_vf0, _vr0, _if0, _ir0, _gf0, _gr0, d.p)
            if _inv0 is None:
                raise SingularRapido("estado PTF no finito en el estado inicial")
            _s0 = _if0 * _inv0[0]
            dyn_qp_f[i] = [_s0, _s0, h]
    if sis.dispositivos:
        from academic_core.domain.circuits.mna.rapido_no_lineal import SinConvergencia as _SC
        from academic_core.domain.circuits.mna.rapido_no_lineal import newton as _newton_nl
        newton_nl, SinConvNL = _newton_nl, _SC
    rng_n = range(n)
    for paso in range(1, pasos + 1):
        t = t0 + paso * h
        b = list(b_fijo) if estatico else _b_en(sis, t, ctx) + [0.0]
        for j in rng_c:
            ieq = gcs[j] * vcap[j] + tr * icap[j]
            b[c1[j]] += ieq
            b[c2[j]] -= ieq
        for j in rng_l:
            b[lk[j]] -= rls[j] * il[j] + tr * vlv[j]
        for linea, hl, cur in zip(lineas, hists, cursores):
            e1, e2 = _fuentes_branin(hl, t, linea[7], linea[8], cur)
            k_at = atenua.get(linea[0].upper(), 1.0)
            b[linea[1]], b[linea[2]] = k_at * e1, k_at * e2
        if newton_nl is not None:
            try:
                # predictor: extrapola el paso anterior (arranque casi en la raíz)
                b.pop()
                x0_nl = x[:n] if x_ant is None else [
                    2.0 * x[i] - x_ant[i] for i in rng_n]
                xn, lu_nl, _its = newton_nl(filas, b, sis.dispositivos, x0_nl,
                                            congelar=True, lu_previa=lu_nl,
                                            devolver_lu=True, extra=extra_cargas,
                                            aceptar_delta=True)
                x_ant, x = x, xn + [0.0]
                if extra_cargas is not None:
                    _est = _en(x)
                    if _est is not None:
                        for i, _e in _est.items():
                            if sis.dispositivos[i].tipo == "M":
                                dyn_qf[i] = _e[:20]
                            elif len(_e) > 5:
                                dyn_qf[i] = _e[:4]
                                dyn_qp_f[i] = [_e[8], dyn_qp_f[i][0], h]
                            else:
                                dyn_qf[i] = _e[:-1]
            except SinConvNL as exc:
                raise SingularRapido(
                    f"paso {paso} del transitorio rápido sin convergencia: {exc}") from None
        else:
            x = resuelve(b)
            x.append(0.0)
        for linea, hl in zip(lineas, hists):
            hl[0].append(t)
            for col, val in zip(hl[1:], _estado_linea(x, linea)):
                col.append(val)
        for j in rng_c:
            v = x[c1[j]] - x[c2[j]]
            icap[j] = gcs[j] * (v - vcap[j]) - tr * icap[j]
            vcap[j] = v
        for j in rng_l:
            il[j] = x[lk[j]]
            vlv[j] = x[l1[j]] - x[l2[j]]
        tiempos.append(t)
        estados.append(x)
    icap = {refs_c[j]: icap[j] for j in rng_c}
    vlv = {refs_l[j]: vlv[j] for j in rng_l}
    # solo hace falta la historia de los últimos TD (más el punto anterior)
    hist = {}
    for linea, hl in zip(lineas, hists):
        corte = tiempos[-1] - linea[8]
        j = 0
        while j < len(hl[0]) - 1 and hl[0][j + 1] <= corte:
            j += 1
        hist[linea[0].upper()] = tuple(tuple(c[j:]) for c in hl)
    return TrazaRapida(tiempos, estados, sis,
                       (dict(icap), dict(vlv), hist,
                        {sis.dispositivos[i].ref: dyn_qf[i] for i in dyn_qf},
                        {sis.dispositivos[i].ref: tuple(dyn_qp_f[i])
                         for i in dyn_qp_f}))


# ------------------------------------------------- OP repetido (Monte Carlo) --


class OpRepetido:
    """Tensión de un nodo en el OP de muchas variantes del mismo circuito.

    La primera variante se ensambla entera y es la **base**. En las demás,
    las piezas que son el mismo objeto que en la base no han cambiado (las
    copias de `mna.analysis.substitute` conservan las no tocadas); si todas
    las cambiadas son R, V o I con los mismos pines, solo se corrigen sus
    sellos (copiando las filas afectadas); si no, se ensambla entera.
    """

    def __init__(self, nudo: str) -> None:
        self.nudo = nudo
        self.base = None          # (sistema, {REF: componente})
        self.reensamblados = 0
        self.incrementales = 0
        self._plan_lu = None

    def __call__(self, circuito: Circuit) -> float:
        if self.base is None:
            sis = ensambla(circuito)
            self.base = (sis, {c.ref.upper(): c for c in circuito.components})
            self.reensamblados += 1
            if not sis.dispositivos:
                lu = factoriza(sis.g)
                self._plan_lu = _extrae_plan(sis.g, lu)
                return sis.tension(lu.resuelve(sis.b), self.nudo)
            return sis.tension(op(sis), self.nudo)
        sis, por_ref = self.base
        cambiadas = [c for c in circuito.components if por_ref.get(c.ref.upper()) is not c]
        if len(circuito.components) != len(por_ref) or any(
                c.type.upper() not in ("R", "V", "I") or c.ref.upper() not in por_ref
                or por_ref[c.ref.upper()].pins != c.pins
                or (c.type.upper() in ("V", "I") and c.parameters.get("wave"))
                for c in cambiadas):
            s2 = ensambla(circuito)
            self.reensamblados += 1
            return s2.tension(op(s2), self.nudo)
        self.incrementales += 1
        g = list(sis.g)
        b = list(sis.b)
        copiadas: set = set()

        def fila(i: int) -> dict:
            if i not in copiadas:
                g[i] = dict(g[i])
                copiadas.add(i)
            return g[i]

        for c in cambiadas:
            t = c.type.upper()
            viejo = float(por_ref[c.ref.upper()].value.to_base())
            nuevo = float(c.value.to_base())
            if t == "R":
                dg = 1.0 / nuevo - 1.0 / viejo
                i1, i2 = sis.nudos.get(c.pins["1"]), sis.nudos.get(c.pins["2"])
                if i1 is not None:
                    _suma(fila(i1), i1, dg)
                    _suma(fila(i1), i2, -dg)
                if i2 is not None:
                    _suma(fila(i2), i2, dg)
                    _suma(fila(i2), i1, -dg)
            elif t == "V":
                b[sis.aux[c.ref]] += nuevo - viejo
            else:
                ip, im = sis.nudos.get(c.pins["+"]), sis.nudos.get(c.pins["-"])
                if ip is not None:
                    b[ip] += nuevo - viejo
                if im is not None:
                    b[im] -= nuevo - viejo
        if sis.dispositivos:
            from academic_core.domain.circuits.mna.rapido_no_lineal import SinConvergencia, newton
            try:
                x, lu_previa, _its = newton(
                    g, b, sis.dispositivos, getattr(self, "_x_previa", None),
                    congelar=True, lu_previa=getattr(self, "_lu_previa", None),
                    devolver_lu=True)
            except SinConvergencia as exc:
                raise SingularRapido(f"OP no lineal en flotante (Monte Carlo): {exc}") from exc
            self._x_previa = x
            self._lu_previa = lu_previa
            return sis.tension(x, self.nudo)
        lu = _factoriza_con_plan(g, self._plan_lu)
        if lu is None:
            lu = factoriza(g)
            self._plan_lu = _extrae_plan(g, lu)
        return sis.tension(lu.resuelve(b), self.nudo)


# ------------------------------------------------------------- verificación --


def residuo_relativo(filas: list, x: list, b: list) -> float:
    """‖A x − b‖∞ / (‖A‖∞·‖x‖∞ + ‖b‖∞): error hacia atrás (adimensional)."""
    r = 0.0
    a_n = 0.0
    for i, fila in enumerate(filas):
        acc = -b[i]
        for j, v in fila.items():
            acc += v * x[j]
            m = abs(v)
            if m > a_n:
                a_n = m
        if abs(acc) > r:
            r = abs(acc)
    x_n = max((abs(v) for v in x), default=0.0)
    b_n = max((abs(v) for v in b), default=0.0)
    esc = a_n * x_n + b_n
    return 0.0 if esc == 0 else r / esc


__all__ = ["NoSoportado", "SingularRapido", "FactorLU", "factoriza", "SistemaRapido",
           "ensambla", "op", "barrido_ac", "matriz_ac", "excitacion_unitaria",
           "estado_inicial", "transitorio", "TrazaRapida", "residuo_relativo",
           "PIVOTE_MIN", "UMBRAL_PIVOTE", "OpRepetido", "UMBRAL_NUDOS",
           "conviene"]
