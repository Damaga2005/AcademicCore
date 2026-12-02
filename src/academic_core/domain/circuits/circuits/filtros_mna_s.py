# SPDX-License-Identifier: MIT
"""CI-9 (olas 21 y 24): el MNA de un circuito lineal en `s` complejo.

El motor de alterna (`ac.response`) evalúa el circuito en `s = jω`. Para
saber si un circuito es **estable** hace falta más: sus frecuencias
naturales, las raíces de `det(G + s·C) = 0`. Aquí se monta la matriz
`A(s) = G + s·C` del MNA con los mismos convenios de signo que
`ac/problem.py` (una `G` inyecta `gm·(Vcp − Vcn)` en su pin `+`) y se
resuelve en cualquier `s` complejo:

- `resuelve(s, excitacion)`: tensiones de nodo con las fuentes dadas (las
  demás anuladas). Sirve para el ruido, el offset (`s = 0`) y la excursión
  de cada op-amp.
- `polos(escala)`: el determinante es un polinomio en `s` de grado ≤ número
  de elementos reactivos; se evalúa en `M` puntos de una circunferencia de
  radio `escala` y sus coeficientes salen de la DFT inversa (exacta salvo el
  redondeo de 50 cifras). Las raíces, con Durand-Kerner; si no converge
  (raíces de módulos muy separados), Aberth desde el polígono de Newton con
  la puerta del error hacia atrás componente a componente.

Elementos: `R`, `L`, `C`, `V`, `I` (anuladas salvo que se exciten), `E`,
`G`, el op-amp ideal `O` y (CI-6, 2026-12-02) la línea de transmisión `Z`,
con su ABCD en el `s` de cada resolución (`mna.linea.abcd_s`). Con líneas
`A(s)` deja de ser polinómica (e^{−s·TD}): `resuelve` sigue valiendo, pero
la función de red y los polos se rehúsan (hay infinitas frecuencias
naturales). Otro tipo es `EntradaInvalida`.

Es un segundo camino frente a `ac.response` (escrito aparte, con otra
eliminación) y las pruebas los contrastan en `jω`; no es independiente de
las ecuaciones de Kirchhoff, que son las mismas.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.trig import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
)

__all__ = ["MnaS", "SistemaSingular"]

_CERO = Decimal(0)
_UNO = Decimal(1)
_TIPOS = ("R", "L", "C", "V", "I", "E", "G", "O", "Z")


class SistemaSingular(EntradaInvalida):
    """La matriz del MNA es singular en ese `s` (p. ej. un nodo flotante en
    continua)."""


def _c(re: Decimal, im: Decimal = _CERO) -> DecimalComplex:
    return DecimalComplex(re, im)


class MnaS:
    """`A(s) = G + s·C` de un circuito lineal y sus usos."""

    def __init__(self, circuito):
        self.nudos: dict = {}
        self.ramas: dict = {}
        componentes = list(circuito.components)
        for comp in componentes:
            tipo = comp.type.upper()
            if tipo not in _TIPOS:
                raise EntradaInvalida(
                    f"{comp.ref}: el MNA en s no admite el tipo {tipo}")
            for red in comp.pins.values():
                self._nudo(red)
            for clave in ("cp", "cn"):
                if clave in comp.parameters:
                    self._nudo(comp.parameters[clave])
        n = len(self.nudos)
        for comp in componentes:
            if comp.type.upper() in ("L", "V", "E", "O"):
                self.ramas[comp.ref] = n + len(self.ramas)
            elif comp.type.upper() == "Z":
                for pierna in (1, 2):
                    self.ramas[f"{comp.ref}:{pierna}"] = n + len(self.ramas)
        self.lineas: list = []
        self.n = n + len(self.ramas)
        self.g = [[_CERO] * self.n for _ in range(self.n)]
        self.cap = [[_CERO] * self.n for _ in range(self.n)]
        self.fuentes_v: dict = {}
        self.reactivos = 0
        for comp in componentes:
            self._estampa(comp)

    # -- montaje -----------------------------------------------------------
    def _nudo(self, red: str):
        red = str(red)
        if red == "0":
            return None
        if red not in self.nudos:
            self.nudos[red] = len(self.nudos)
        return self.nudos[red]

    def _i(self, red: str):
        return None if str(red) == "0" else self.nudos[str(red)]

    def _suma(self, matriz, f, c, valor):
        if f is not None and c is not None:
            matriz[f][c] += valor

    def _admitancia(self, matriz, a, b, y):
        self._suma(matriz, a, a, y)
        self._suma(matriz, b, b, y)
        self._suma(matriz, a, b, -y)
        self._suma(matriz, b, a, -y)

    def _estampa(self, comp):
        tipo = comp.type.upper()
        valor = None if comp.value is None else comp.value.to_base()
        if tipo == "R":
            a, b = self._i(comp.pins["1"]), self._i(comp.pins["2"])
            self._admitancia(self.g, a, b, _UNO / valor)
        elif tipo == "C":
            a, b = self._i(comp.pins["1"]), self._i(comp.pins["2"])
            self._admitancia(self.cap, a, b, valor)
            self.reactivos += 1
        elif tipo == "L":
            a, b = self._i(comp.pins["1"]), self._i(comp.pins["2"])
            k = self.ramas[comp.ref]
            self._suma(self.g, a, k, _UNO)
            self._suma(self.g, b, k, -_UNO)
            self._suma(self.g, k, a, _UNO)
            self._suma(self.g, k, b, -_UNO)
            self.cap[k][k] -= valor
            self.reactivos += 1
        elif tipo in ("V", "E"):
            a, b = self._i(comp.pins["+"]), self._i(comp.pins["-"])
            k = self.ramas[comp.ref]
            self._suma(self.g, a, k, _UNO)
            self._suma(self.g, b, k, -_UNO)
            self._suma(self.g, k, a, _UNO)
            self._suma(self.g, k, b, -_UNO)
            if tipo == "V":
                self.fuentes_v[comp.ref] = k
            else:
                cp = self._i(comp.parameters["cp"])
                cn = self._i(comp.parameters["cn"])
                self._suma(self.g, k, cp, -valor)
                self._suma(self.g, k, cn, valor)
        elif tipo == "G":
            a, b = self._i(comp.pins["+"]), self._i(comp.pins["-"])
            cp = self._i(comp.parameters["cp"])
            cn = self._i(comp.parameters["cn"])
            # Inyecta gm·(Vcp − Vcn) en "+": sale de "+" −gm·(Vcp − Vcn).
            self._suma(self.g, a, cp, -valor)
            self._suma(self.g, a, cn, valor)
            self._suma(self.g, b, cp, valor)
            self._suma(self.g, b, cn, -valor)
        elif tipo == "O":
            k = self.ramas[comp.ref]
            out = self._i(comp.pins["o"])
            self._suma(self.g, out, k, _UNO)
            self._suma(self.g, k, self._i(comp.pins["+"]), _UNO)
            self._suma(self.g, k, self._i(comp.pins["-"]), -_UNO)
        elif tipo == "Z":
            # aux i1 entra por el pin 1, i2 por el pin 3 (como `ac/problem.py`);
            # las filas de la línea dependen de s y se ponen en `matriz(s)`
            from academic_core.domain.circuits.mna.linea import parametros
            p1, p2 = self._i(comp.pins["1"]), self._i(comp.pins["2"])
            s1, s2 = self._i(comp.pins["3"]), self._i(comp.pins["4"])
            k1, k2 = self.ramas[f"{comp.ref}:1"], self.ramas[f"{comp.ref}:2"]
            self._suma(self.g, p1, k1, _UNO)
            self._suma(self.g, p2, k1, -_UNO)
            self._suma(self.g, s1, k2, _UNO)
            self._suma(self.g, s2, k2, -_UNO)
            self.lineas.append((parametros(comp), p1, p2, s1, s2, k1, k2))
        # "I": solo como excitación (anulada en la matriz).

    # -- resolución --------------------------------------------------------
    def matriz(self, s: DecimalComplex) -> list:
        m = [[_c(self.g[i][j]) + s * _c(self.cap[i][j])
              if self.cap[i][j] != 0 else _c(self.g[i][j])
              for j in range(self.n)] for i in range(self.n)]
        if self.lineas:
            from academic_core.domain.circuits.math.trig import make_context
            from academic_core.domain.circuits.mna.linea import abcd_s
            ctx = make_context()
            for p, p1, p2, s1, s2, k1, k2 in self.lineas:
                a_, b_, c_, d_ = abcd_s(p, s, ctx)
                # V1 − A·V2 + B·i2 = 0 ; i1 − C·V2 + D·i2 = 0
                for fila, col, v in ((k1, p1, _c(_UNO)), (k1, p2, _c(-_UNO)), (k1, s1, -a_),
                                     (k1, s2, a_), (k2, s1, -c_), (k2, s2, c_)):
                    if col is not None:
                        m[fila][col] = m[fila][col] + v
                m[k1][k2] = m[k1][k2] + b_
                m[k2][k1] = m[k2][k1] + _c(_UNO)
                m[k2][k2] = m[k2][k2] + d_
        return m

    def _sin_lineas(self, que: str) -> None:
        if self.lineas:
            raise EntradaInvalida(
                f"{que}: con líneas de transmisión el determinante no es un polinomio en s "
                "(lleva e^(−s·TD)); hay infinitas frecuencias naturales. La respuesta en "
                "frecuencia y el ruido sí se calculan")

    @staticmethod
    def _elimina(a: list, b: list | None):
        """Gauss con pivote parcial; devuelve `(det, x)`."""
        n = len(a)
        det = _c(_UNO)
        for k in range(n):
            piv = max(range(k, n), key=lambda i: a[i][k].squared_modulus())
            if a[piv][k].squared_modulus() == 0:
                return _c(_CERO), None
            if piv != k:
                a[k], a[piv] = a[piv], a[k]
                if b is not None:
                    b[k], b[piv] = b[piv], b[k]
                det = -det
            det = det * a[k][k]
            inv = _c(_UNO) / a[k][k]
            for i in range(k + 1, n):
                if a[i][k].squared_modulus() == 0:
                    continue
                factor = a[i][k] * inv
                fila_k = a[k]
                fila_i = a[i]
                for j in range(k, n):
                    if fila_k[j].squared_modulus() != 0:
                        fila_i[j] = fila_i[j] - factor * fila_k[j]
                if b is not None:
                    b[i] = b[i] - factor * b[k]
        if b is None:
            return det, None
        x = [_c(_CERO)] * n
        for i in range(n - 1, -1, -1):
            acc = b[i]
            for j in range(i + 1, n):
                if a[i][j].squared_modulus() != 0:
                    acc = acc - a[i][j] * x[j]
            x[i] = acc / a[i][i]
        return det, x

    def determinante(self, s: DecimalComplex) -> DecimalComplex:
        det, _x = self._elimina(self.matriz(s), None)
        return det

    def funcion_de_red(self, salida: str, fuente: str = "V1",
                       escala: Decimal | None = None) -> tuple:
        """`(num, den)` de `V(salida)/V(fuente)`, coeficientes descendentes.

        El determinante de `A(s) = G + s·C` y el numerador de Cramer son
        polinomios en `s` de grado ≤ `reactivos`. Se evalúan en
        `reactivos + 1` puntos de una circunferencia de radio `escala` y sus
        coeficientes salen de la DFT inversa (exacta salvo el redondeo de la
        precisión local). La función se normaliza por el mayor coeficiente
        del denominador; el cociente no cambia.

        `escala` (rad/s) tiene que ser positiva y no nula; si el determinante
        se anula en algún punto de la circunferencia, lanza
        `SistemaSingular` (el llamador puede probar otro radio).
        """
        self._sin_lineas("funcion_de_red")
        if salida not in self.nudos:
            raise EntradaInvalida(f"no hay nodo {salida} en el circuito")
        if fuente not in self.fuentes_v:
            raise EntradaInvalida(f"no hay fuente {fuente} en el circuito")
        if self.reactivos == 0:
            raise EntradaInvalida(
                "la función de red necesita al menos un elemento reactivo")
        if escala is None:
            escala = _UNO
        if escala <= 0:
            raise EntradaInvalida(
                "la escala de la función de red tiene que ser positiva")
        m = self.reactivos + 1
        dos_pi = Decimal(2) * decimal_pi()
        raices = []
        valores_d = []
        valores_n = []
        iout = self.nudos[salida]
        b = [_c(_CERO)] * self.n
        b[self.fuentes_v[fuente]] = _c(_UNO)
        for k in range(m):
            ang = dos_pi * Decimal(k) / Decimal(m)
            z = _c(decimal_cos(ang), decimal_sin(ang))
            raices.append(z)
            s = z * _c(escala)
            a = self.matriz(s)
            det, _x = self._elimina([fila[:] for fila in a], None)
            if det.squared_modulus() == 0:
                raise SistemaSingular(f"el MNA es singular en s = {s}")
            valores_d.append(det)
            # Cramer: la columna de la incógnita `salida` se sustituye por b.
            nmat = [fila[:] for fila in a]
            for i in range(self.n):
                nmat[i][iout] = b[i]
            det_n, _x = self._elimina(nmat, None)
            valores_n.append(det_n)
        coefs_d = []
        coefs_n = []
        for j in range(m):
            acc_d = _c(_CERO)
            acc_n = _c(_CERO)
            for k in range(m):
                peso = raices[(m - (j * k) % m) % m]
                acc_d = acc_d + valores_d[k] * peso
                acc_n = acc_n + valores_n[k] * peso
            coefs_d.append((acc_d / _c(Decimal(m))).re)
            coefs_n.append((acc_n / _c(Decimal(m))).re)
        # coefs_*[j] multiplica (s/escala)^j; se pasa a s^j.
        den = [coefs_d[j] / (escala ** j) for j in range(m)]
        num = [coefs_n[j] / (escala ** j) for j in range(m)]
        mayor = max(abs(c) for c in den)
        if mayor == 0:
            raise SistemaSingular("el denominador de la función de red es nulo")
        num = [c / mayor for c in num]
        den = [c / mayor for c in den]
        num.reverse()
        den.reverse()
        while len(num) > 1 and num[0] == 0:
            num.pop(0)
        while len(den) > 1 and den[0] == 0:
            den.pop(0)
        if len(den) == 1:
            raise EntradaInvalida(
                "la función de red no depende de s: falta un reactivo")
        return tuple(num), tuple(den)

    def funciones_de_red(self, salidas: tuple, fuente: str = "V1",
                         escala: Decimal | tuple | None = None) -> dict:
        """`{salida: (num, den)}` de `V(salida)/V(fuente)` para varios nodos.

        Lo mismo que `funcion_de_red`, pero con **una** eliminación por punto
        de la circunferencia: el numerador de Cramer de cada incógnita es
        `det(A)·x_salida` (regla de Cramer, `x = det_n/det`), así que todas
        las salidas comparten el determinante y la resolución. Sirve para
        la cascada entera de un filtro, donde hay una salida por etapa.

        Con varias escalas (tupla), cada coeficiente `c_j` se toma del radio
        `R` que minimiza su cota de redondeo `máx|P| en el círculo / R^j`: un
        solo radio pierde ~25 cifras en grado ~50 (`DecimalComplex` trabaja a
        50 cifras fijas). Num y den son los polinomios de Cramer sin
        normalizar, así que los coeficientes de radios distintos casan.
        """
        self._sin_lineas("funciones_de_red")
        if isinstance(escala, tuple):
            radios = escala
            if not radios:
                raise EntradaInvalida("hace falta al menos una escala")
            parciales = [self._coefs_cramer(salidas, fuente, r) for r in radios]

            def mezcla(clave):
                m = len(parciales[0][clave][0])
                return [min((p[clave][1][j], p[clave][0][j]) for p in parciales)[1]
                        for j in range(m)]
            return self._normaliza({s: mezcla(s) for s in salidas}, mezcla(None))
        crudos = self._coefs_cramer(salidas, fuente, escala)
        return self._normaliza({s: crudos[s][0] for s in salidas}, crudos[None][0])

    def _coefs_cramer(self, salidas: tuple, fuente: str, escala) -> dict:
        """`{salida | None: (coefs ascendentes en s, cotas M/R^j)}` en un radio.

        `None` es el determinante (denominador).
        """
        for salida in salidas:
            if salida not in self.nudos:
                raise EntradaInvalida(f"no hay nodo {salida} en el circuito")
        if fuente not in self.fuentes_v:
            raise EntradaInvalida(f"no hay fuente {fuente} en el circuito")
        if self.reactivos == 0:
            raise EntradaInvalida(
                "la función de red necesita al menos un elemento reactivo")
        if escala is None:
            escala = _UNO
        if escala <= 0:
            raise EntradaInvalida(
                "la escala de la función de red tiene que ser positiva")
        m = self.reactivos + 1
        dos_pi = Decimal(2) * decimal_pi()
        raices = []
        valores_d = []
        valores_n = {salida: [] for salida in salidas}
        for k in range(m):
            ang = dos_pi * Decimal(k) / Decimal(m)
            z = _c(decimal_cos(ang), decimal_sin(ang))
            raices.append(z)
            s = z * _c(escala)
            b = [_c(_CERO)] * self.n
            b[self.fuentes_v[fuente]] = _c(_UNO)
            det, x = self._elimina(self.matriz(s), b)
            if x is None or det.squared_modulus() == 0:
                raise SistemaSingular(f"el MNA es singular en s = {s}")
            valores_d.append(det)
            for salida in salidas:
                valores_n[salida].append(det * x[self.nudos[salida]])

        def coeficientes(valores: list) -> tuple:
            coefs = []
            for j in range(m):
                acc = _c(_CERO)
                for k in range(m):
                    acc = acc + valores[k] * raices[(m - (j * k) % m) % m]
                coefs.append((acc / _c(Decimal(m))).re)
            # coefs[j] multiplica (s/escala)^j; se pasa a s^j.
            cota = max(v.modulus() for v in valores)
            return ([coefs[j] / (escala ** j) for j in range(m)],
                    [cota / (escala ** j) for j in range(m)])

        crudos = {salida: coeficientes(valores_n[salida]) for salida in salidas}
        crudos[None] = coeficientes(valores_d)
        return crudos

    @staticmethod
    def _normaliza(nums: dict, den: list) -> dict:
        """Ascendentes sin normalizar → `{salida: (num, den)}` descendentes."""
        mayor = max(abs(c) for c in den)
        if mayor == 0:
            raise SistemaSingular("el denominador de la función de red es nulo")
        den = [c / mayor for c in den]
        den.reverse()
        while len(den) > 1 and den[0] == 0:
            den.pop(0)
        if len(den) == 1:
            raise EntradaInvalida(
                "la función de red no depende de s: falta un reactivo")
        resultado = {}
        for salida, coefs in nums.items():
            num = [c / mayor for c in coefs]
            num.reverse()
            while len(num) > 1 and num[0] == 0:
                num.pop(0)
            resultado[salida] = (tuple(num), tuple(den))
        return resultado

    def resuelve(self, s: DecimalComplex, fuentes_v: dict | None = None,
                 corrientes: tuple = ()) -> dict:
        """Tensiones de nodo en `s`.

        `fuentes_v`: `{ref: valor}` de las fuentes `V` (las demás valen 0).
        `corrientes`: `(desde, hacia, valor)`, una corriente que sale de
        `desde` y entra en `hacia` por fuera del circuito.
        """
        b = [_c(_CERO)] * self.n
        for ref, valor in (fuentes_v or {}).items():
            if ref not in self.fuentes_v:
                raise EntradaInvalida(f"no hay fuente {ref} en el circuito")
            b[self.fuentes_v[ref]] = _c(valor) if isinstance(valor, Decimal) else valor
        for desde, hacia, valor in corrientes:
            i, j = self._i(desde), self._i(hacia)
            v = _c(valor) if isinstance(valor, Decimal) else valor
            if i is not None:
                b[i] = b[i] - v
            if j is not None:
                b[j] = b[j] + v
        _det, x = self._elimina(self.matriz(s), b)
        if x is None:
            raise SistemaSingular(f"el MNA es singular en s = {s}")
        salida = {"0": _c(_CERO)}
        for red, i in self.nudos.items():
            salida[red] = x[i]
        return salida

    def coeficientes_det(self, escala: Decimal) -> list:
        """Coeficientes (ascendentes) de `det(G + s·C)` en `u = s/escala`.

        Interpolación exacta por la DFT sobre `reactivos + 1` puntos de la
        circunferencia de radio `escala` (el grado no pasa del número de
        reactivos). Sin umbral: los ceros de redondeo quedan como están.
        """
        self._sin_lineas("coeficientes_det")
        m = self.reactivos + 1
        dos_pi = Decimal(2) * decimal_pi()
        valores = []
        raices_m = []
        for k in range(m):
            ang = dos_pi * Decimal(k) / Decimal(m)
            z = _c(decimal_cos(ang), decimal_sin(ang))
            raices_m.append(z)
            valores.append(self.determinante(z * _c(escala)))
        coefs = []
        for j in range(m):
            acc = _c(_CERO)
            for k in range(m):
                acc = acc + valores[k] * raices_m[(m - (j * k) % m) % m]
            coefs.append((acc / _c(Decimal(m))).re)
        return coefs

    def polos(self, escala: Decimal, umbral: Decimal = Decimal("1e-30")) -> tuple:
        """Frecuencias naturales: raíces de `det(G + s·C)`.

        `escala` (rad/s) es el radio de la circunferencia de evaluación; los
        coeficientes de `det` menores que `umbral` veces el mayor se toman
        por cero (es redondeo). Devuelve `()` si el determinante no depende
        de `s` y lanza `SistemaSingular` si es idénticamente nulo.
        """
        self._sin_lineas("polos")
        coefs = self.coeficientes_det(escala)
        mayor = max(abs(c) for c in coefs)
        if mayor == 0:
            raise SistemaSingular("det(G + s·C) es idénticamente nulo")
        coefs = [c if abs(c) > umbral * mayor else _CERO for c in coefs]
        while coefs and coefs[-1] == 0:
            coefs.pop()
        bajo = 0
        while bajo < len(coefs) and coefs[bajo] == 0:
            bajo += 1
        ceros_origen = bajo
        utiles = coefs[bajo:]
        if len(utiles) <= 1:
            return (_c(_CERO),) * ceros_origen
        descendentes = tuple(reversed(utiles))
        resultado = durand_kerner_roots(make_polynomial(descendentes))
        if resultado.status == "completed":
            raices = resultado.roots
        else:
            # Polos muy separados (p. ej. −1/(rbb·Cπ) con rbb pequeña, gate
            # CI9-53): Aberth desde los radios del polígono de Newton.
            raices = _aberth_poligono(utiles)
            if raices is None:
                raise EntradaInvalida("Durand-Kerner no convergió en los polos del circuito "
                                      "(ni Aberth desde el polígono de Newton)")
        return (tuple(r * _c(escala) for r in raices)
                + (_c(_CERO),) * ceros_origen)


#: Error hacia atrás componente a componente que se exige a cada raíz de Aberth.
_TOL_ATRAS = Decimal("1e-30")


def _aberth_poligono(coefs: list, pasos: int = 400) -> tuple | None:
    """Raíces de `Σ coefs[i]·u^i` (Decimal, `coefs[0] ≠ 0`) por Aberth-Ehrlich.

    Arranque de Bini: por cada lado del casco convexo superior de los puntos
    `(i, log|aᵢ|)` del polígono de Newton, `j − i` puntos en la circunferencia
    de radio `(|aᵢ|/|aⱼ|)^{1/(j−i)}`; así arranca bien aunque los módulos de
    las raíces se separen muchos órdenes de magnitud (Durand-Kerner desde una
    sola circunferencia se queda sin pasos). Puerta: el error hacia atrás
    componente a componente, `|p(z)| / Σ|aᵢ|·|z|^i ≤ 1e-30` en cada raíz;
    si no la pasa (o no converge), `None`: falla cerrado."""
    n = len(coefs) - 1
    if n < 1 or coefs[0] == 0 or coefs[-1] == 0:
        return None
    puntos = [(i, abs(a).ln()) for i, a in enumerate(coefs) if a != 0]
    casco: list = []
    for p in puntos:
        while len(casco) >= 2 and ((casco[-1][1] - casco[-2][1]) * (p[0] - casco[-2][0])
                                   <= (p[1] - casco[-2][1]) * (casco[-1][0] - casco[-2][0])):
            casco.pop()
        casco.append(p)
    dos_pi = Decimal(2) * decimal_pi()
    z: list = []
    for (i, li), (j, lj) in zip(casco, casco[1:]):
        k = j - i
        radio = ((li - lj) / k).exp()
        for t in range(k):
            ang = dos_pi * t / k + Decimal("0.4") + Decimal("0.7") * len(z) / n
            z.append(_c(radio * decimal_cos(ang), radio * decimal_sin(ang)))
    deriv = [a * i for i, a in enumerate(coefs)][1:]

    def horner(cs, u):
        acc = _c(_CERO)
        for a in reversed(cs):
            acc = acc * u + _c(a)
        return acc
    for _ in range(pasos):
        maximo = _CERO
        for i in range(n):
            p = horner(coefs, z[i])
            if p.re == 0 and p.im == 0:
                continue
            cociente = horner(deriv, z[i]) / p
            suma = _c(_CERO)
            for j in range(n):
                if j != i:
                    suma = suma + _UNO / (z[i] - z[j])
            paso = _UNO / (cociente - suma)
            z[i] = z[i] - paso
            maximo = max(maximo, paso.modulus() / z[i].modulus())
        if maximo <= Decimal("1e-40"):
            break
    for u in z:
        cota = sum((abs(a) * u.modulus() ** i for i, a in enumerate(coefs)), _CERO)
        if horner(coefs, u).modulus() > _TOL_ATRAS * cota:
            return None
    return tuple(z)
