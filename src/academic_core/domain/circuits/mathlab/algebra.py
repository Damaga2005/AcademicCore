# SPDX-License-Identifier: MIT
"""ML-3: álgebra lineal exacta sobre ℚ — autovalores, Gram-Schmidt y mínimos cuadrados.

Lo que ya estaba (lineal.py, cuerpo como parámetro; complejos.py) no se toca:
aquí van las piezas que faltaban de MATH_LAB §4.3/§15.1 con pasos y segundo
camino propios:

- autovalores exactos hasta 6×6 con multiplicidad: característico por
  Faddeev-Leverrier, raíces racionales por Ruffini y el factor cuadrático que
  quede en ℚ(√r) o como par complejo conjugado exacto; un factor irreducible de
  grado ≥ 3 se rechaza y el calculador da los valores numéricos (NUMERIC_ONLY);
- autovectores como núcleo de (A−λI) con el motor lineal, solo para λ racional;
- diagonalización A = PDP⁻¹ comprobada por A·P = P·D;
- Gram-Schmidt clásico exacto con comprobación de ortogonalidad dos a dos;
- Cramer pedagógico (cada xᵢ = det(Aᵢ)/det(A), verificado por sustitución);
- mínimos cuadrados por ecuaciones normales y pseudoinversa de Moore-Penrose
  de cualquier rango (factorización A = C·R), con las cuatro condiciones de
  Penrose comprobadas.

Todo en Fraction exactos; la traza lleva cada paso con su «por qué».
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _a_frac(M) -> list[list[Fraction]]:
    return [[Fraction(x) for x in fila] for fila in M]


def _cuadrada(A) -> int:
    n = len(A)
    if n == 0 or any(len(f) != n for f in A):
        raise _error("NOT_SQUARE", "se necesita una matriz cuadrada")
    return n


MAX_N = 6


def polinomio_caracteristico(A, trace: Trace | None = None) -> list[Fraction]:
    """Coeficientes [c0..cn] del mónico det(λI − A), exactos (Faddeev-Leverrier)."""
    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    if n > MAX_N:
        raise _no(f"característico de {n}×{n}: hasta {MAX_N}×{MAX_N}")
    coefs = _leverrier(A)
    trace.regla("algebra.caracteristico", f"p(λ) = {_texto_poli(coefs)}",
                why="Faddeev-Leverrier exacto: Mₖ = A·Mₖ₋₁ + cₙ₋ₖ₊₁·I, cₙ₋ₖ = −tr(A·Mₖ)/k")
    if coefs[0] != (-1) ** n * _det_frac(A):
        raise _error("INTERNAL", "p(0) ≠ (−1)ⁿ·det(A)")
    return coefs


def _leverrier(A) -> list[Fraction]:
    n = len(A)
    c = [Fraction(0)] * (n + 1)
    c[n] = Fraction(1)
    Mk = [[Fraction(0)] * n for _ in range(n)]
    for k in range(1, n + 1):
        AM = [[sum(A[i][t] * Mk[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        Mk = [[AM[i][j] + (c[n - k + 1] if i == j else 0) for j in range(n)] for i in range(n)]
        AMk = [[sum(A[i][t] * Mk[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        c[n - k] = -sum(AMk[i][i] for i in range(n)) / k
    return c


def _texto_poli(coefs: list[Fraction]) -> str:
    partes = []
    for k in range(len(coefs) - 1, -1, -1):
        c = coefs[k]
        if c == 0:
            continue
        if k == 0:
            partes.append(f"{c}")
        elif k == 1:
            partes.append(f"{c}·λ" if c not in (1, -1) else ("λ" if c == 1 else "−λ"))
        else:
            partes.append(f"{c}·λ^{k}" if c not in (1, -1)
                          else (f"λ^{k}" if c == 1 else f"−λ^{k}"))
    return " + ".join(partes).replace("+ −", "− ").replace("+ -", "− ")


@dataclass(frozen=True)
class Autovalor:
    valor: object  # Fraction, mx.Expr real o (re, im) complejo
    multiplicidad: int

    def texto(self) -> str:
        base = texto_autovalor(self.valor)
        return base if self.multiplicidad == 1 else f"{base} (mult. {self.multiplicidad})"


def texto_autovalor(v) -> str:
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    def t(x):
        return str(x) if isinstance(x, Fraction) else mx.pretty(x)
    if isinstance(v, tuple):
        re, im = v
        neg = (im < 0) if isinstance(im, Fraction) else isinstance(im, mx.Neg)
        mag = (-im if isinstance(im, Fraction) else im.arg) if neg else im
        mag_t = "" if mag == 1 else t(mag) + "·"
        pre = "" if re == 0 else f"{t(re)} "
        return f"{pre}{'−' if neg else ('+' if pre else '')}{' ' if pre else ''}{mag_t}i"
    return t(v)


def _quitar_racionales(p: list[Fraction]) -> tuple[list[Fraction], list[Fraction]]:
    """Raíces racionales con multiplicidad (regla de Ruffini) y el cociente restante."""
    import math

    from academic_core.domain.circuits.mathlab import raices as RZ

    raices: list[Fraction] = []
    while p[0] == 0 and len(p) > 1:
        p = p[1:]
        raices.append(Fraction(0))
    if len(p) > 1:
        comun = math.lcm(*[c.denominator for c in p])
        enteros = [int(c * comun) for c in p]
        candidatos = sorted({Fraction(s * a, b) for a in RZ._divisores(enteros[0])
                             for b in RZ._divisores(enteros[-1]) for s in (1, -1)})
        for r in candidatos:
            while len(p) > 1 and RZ._eval(p, r) == 0:
                p, _ = RZ._divmod(p, [-r, Fraction(1)])
                raices.append(r)
    return raices, p


def _cuadratica_exacta(q: list[Fraction]) -> list:
    """Las dos raíces exactas de c + b·λ + a·λ² sin raíces racionales."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    c, b, a = q
    disc = b * b - 4 * a * c
    re = -b / (2 * a)
    k, libre = RZ._raiz_simplificada(abs(disc))
    rk = k / (2 * a)
    if disc > 0:
        return sorted([RZ._mas_raiz(re, rk, libre), RZ._mas_raiz(re, -rk, libre)],
                      key=lambda e: _float(e))
    im = RZ._mas_raiz(Fraction(0), abs(rk), libre)
    if libre == 1:
        im = abs(rk)
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    return [(re, im), (re, -im if isinstance(im, Fraction) else mx.Neg(im))]


def _float(v) -> float:
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    return float(v) if isinstance(v, Fraction) else float(mx.valor_real(v, {}))


def autovalores(A, trace: Trace | None = None) -> list:
    """Espectro exacto, con multiplicidad (cada λ repetido tantas veces como su
    multiplicidad algebraica): racionales (Fraction), reales en ℚ(√r) (mx.Expr) y
    complejos como (re, im) con im ≠ 0. Si queda un factor irreducible de grado ≥ 3
    no hay forma exacta sencilla: UNSUPPORTED (ver ``autovalores_numericos``)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    _cuadrada(A)
    coefs = polinomio_caracteristico(A, trace)
    racionales, resto = _quitar_racionales(list(coefs))
    if racionales:
        trace.regla("algebra.ruffini", "raíces racionales: " + ", ".join(
            str(v) for v in racionales), why="regla de las raíces racionales y Ruffini exacto")
    vals: list = sorted(racionales)
    if len(resto) > 1:
        # parte libre de cuadrados: cada factor irreducible repetido se trata una vez
        g = RZ._mcd(resto, RZ._deriv(resto)) if len(resto) > 2 else [Fraction(1)]
        libre = RZ._divmod(resto, g)[0] if len(g) > 1 else resto
        libre = [x / libre[-1] for x in libre]
        mult = (len(resto) - 1) // (len(libre) - 1)
        if len(libre) in (4, 5):
            # cúbica (Cardano o forma trigonométrica) y cuártica (Ferrari): forma exacta
            # en radicales; antes salía solo el número (auditoría 2026-10-12)
            from academic_core.domain.circuits.mathlab import cubica as CU

            try:
                trozos = CU.raices(libre) if len(libre) == 4 else CU.raices_cuartica(libre)
            except UnsupportedError:
                trozos = None
            if trozos is not None:
                exactas: list = []
                for t in trozos:
                    if t[0] == "real":
                        exactas.append(t[1])
                    else:
                        from academic_core.domain.circuits.mathlab import mvexpr as mx

                        exactas.extend([(t[1], t[2]), (t[1], mx.Neg(t[2]))])
                trace.regla("algebra.cardano" if len(libre) == 4 else "algebra.ferrari",
                            f"{_texto_poli(libre)} = 0 sin raíces racionales: "
                            + ("Cardano / forma trigonométrica" if len(libre) == 4 else "Ferrari"),
                            why="el característico de grado 3 o 4 se resuelve por radicales; "
                                "la forma trigonométrica evita los complejos cuando las tres "
                                "raíces son reales")
                for v in exactas:
                    vals.extend([v] * mult)
                trace.regla("algebra.autovalores", "λ = " + ", ".join(texto_autovalor(v) for v in vals))
                _verifica_autovalores(A, coefs, vals, trace)
                return vals
        if len(libre) != 3:
            raise _no(f"factor irreducible de grado {len(libre) - 1} sin raíces racionales: "
                      "sin forma exacta; usa los autovalores numéricos")
        pares = _cuadratica_exacta(libre)
        trace.regla("algebra.cuadratica", f"{_texto_poli(libre)} = 0 → λ = " + ", ".join(
            texto_autovalor(v) for v in pares) + (f" (mult. {mult})" if mult > 1 else ""),
            why="discriminante " + ("> 0: reales en ℚ(√r)" if not isinstance(pares[0], tuple)
                                    else "< 0: par complejo conjugado exacto"))
        for v in pares:
            vals.extend([v] * mult)
    trace.regla("algebra.autovalores", "λ = " + ", ".join(texto_autovalor(v) for v in vals))
    _verifica_autovalores(A, coefs, vals, trace)
    return vals


def autovalores_numericos(A) -> list[complex]:
    """Todas las raíces de p(λ) en coma flotante (Durand-Kerner), para el caso sin
    forma exacta; el llamador sella NUMERIC_ONLY."""
    return raices_complejas(polinomio_caracteristico(A))


def raices_complejas(p) -> list[complex]:
    """Durand-Kerner sobre un polinomio MÓNICO (coeficientes de grado 0 en adelante)."""
    coefs = [float(c) for c in p]
    n = len(coefs) - 1
    z = [complex(0.4, 0.9) ** k for k in range(n)]

    def p(x):
        t = 0j
        for c in reversed(coefs):
            t = t * x + c
        return t
    for _ in range(2000):
        nuevo = []
        for i, zi in enumerate(z):
            den = 1 + 0j
            for j, zj in enumerate(z):
                if i != j:
                    den *= zi - zj
            nuevo.append(zi - p(zi) / den if den != 0 else zi + 1e-9)
        if max(abs(a - b) for a, b in zip(nuevo, z)) < 1e-15:
            z = nuevo
            break
        z = nuevo
    z = [complex(round(w.real, 12), round(w.imag, 12)) for w in z]
    return sorted(z, key=lambda w: (w.real, w.imag))


def _verifica_autovalores(A, coefs, vals, trace) -> None:
    """Segundo camino: Σλ = traza(A) y Πλ = det(A) (exacto si todos son racionales,
    en coma flotante compleja si no) y cada λ racional anula p(λ)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    n = len(A)
    if len(vals) != n:
        raise _error("INTERNAL", f"{len(vals)} autovalores para una {n}×{n}")
    for v in vals:
        if isinstance(v, Fraction) and RZ._eval(coefs, v) != 0:
            raise _error("INTERNAL", f"λ = {v} no anula el característico")
    traza_a = sum(A[i][i] for i in range(n))
    det_a = _det_frac(A)
    if all(isinstance(v, Fraction) for v in vals):
        prod = Fraction(1)
        for v in vals:
            prod *= v
        if sum(vals) != traza_a or prod != det_a:
            raise _error("INTERNAL", "Σλ ≠ traza o Πλ ≠ det")
    else:
        zs = [complex(_float(v[0]), _float(v[1])) if isinstance(v, tuple) else complex(_float(v))
              for v in vals]
        prod = 1 + 0j
        for z in zs:
            prod *= z
        escala = max(1.0, max(abs(z) for z in zs)) ** n
        if abs(sum(zs) - float(traza_a)) > 1e-9 * escala or \
                abs(prod - float(det_a)) > 1e-9 * escala:
            raise _error("INTERNAL", "Σλ ≠ traza o Πλ ≠ det")
        for z in zs:
            pz = 0j
            for c in reversed(coefs):
                pz = pz * z + float(c)
            if abs(pz) > 1e-8 * escala:
                raise _error("INTERNAL", "un λ no anula el característico")
    trace.verificacion("algebra.traza_det", "Σλ = traza, Πλ = det y p(λ) = 0 para cada λ")


def _det_frac(A) -> Fraction:
    from academic_core.domain.circuits.mathlab import lineal as L

    K = L.cuerpo("Q")
    M = [[K.de(x) for x in fila] for fila in A]
    return L.determinante(M, K)


def autovectores(A, lam, trace: Trace | None = None) -> list[list[Fraction]]:
    """Base del núcleo de (A − λI) con el motor lineal; λ tiene que ser racional."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    try:
        lam = Fraction(lam)
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise _error("BAD_INPUT", f"λ = {lam}: tiene que ser racional exacto") from exc
    M = [[L.cuerpo("Q").de(A[i][j] - (lam if i == j else 0)) for j in range(n)]
         for i in range(n)]
    K = L.cuerpo("Q")
    base = L.nucleo([list(f) for f in M], K, trace)
    if not base:
        raise _error("DEFECTIVE", f"λ = {lam} no tiene autovector (¿multiplicidad mal?)")
    trace.regla("algebra.autovectores", f"dim ker(A − {lam}I) = {len(base)}",
                why="autovector = núcleo de (A − λI) por Gauss exacto")
    for v in base:
        Av = [sum(A[i][j] * v[j] for j in range(n)) for i in range(n)]
        if any(Av[i] != lam * v[i] for i in range(n)):
            raise _error("INTERNAL", "A·v ≠ λ·v")
    trace.verificacion("algebra.av_sub", "A·v = λ·v para cada vector de la base")
    return [[Fraction(x) for x in v] for v in base]


# ---------------------------------------------------------------------------
# autovectores exactos sobre una extensión cuadrática ℚ(√d)
# ---------------------------------------------------------------------------
# Los autovalores irracionales de grado 2 que devuelve ``autovalores`` salen de
# ``raices._mas_raiz``: un racional más/minus un múltiplo racional de √r. Eso se
# puede leer de vuelta en una torre ℚ(√d) de ``algebraico`` y resolver
# ker(A − λI) con la inversa exacta de ``Elem``; los vectores se convierten a
# mx.Expr con ``primitivas._raiz_a_mx``. Cualquier otra forma (complejos,
# Cardano, Ferrari, raíces anidadas) NO se intenta: cierra en UNSUPPORTED.


def _num_mx(e):
    """El Fraction de un mx.Num (o de su Neg), o None si no es un racional escrito."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    if isinstance(e, mx.Num):
        return e.value
    if isinstance(e, mx.Neg) and isinstance(e.arg, mx.Num):
        return -e.arg.value
    return None


def _raiz_mx(e):
    """(coef, d) si e = coef·√d con coef ∈ ℚ y d ∈ ℚ⁺; si no, None."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    signo = Fraction(1)
    while isinstance(e, mx.Neg):
        signo = -signo
        e = e.arg
    if isinstance(e, mx.Root) and e.degree == 2:
        d = _num_mx(e.radicand)
        return None if d is None or d <= 0 else (signo, d)
    if isinstance(e, mx.Mul):
        a, b = _num_mx(e.left), _num_mx(e.right)
        if a is not None and b is None:
            r, escalar = _raiz_mx(e.right), a
        elif b is not None and a is None:
            r, escalar = _raiz_mx(e.left), b
        else:
            return None
        return None if r is None else (signo * escalar * r[0], r[1])
    return None


def _cuad_mx(v):
    """(p, q, d) con v = p + q·√d y d entero positivo; None si no es de esa forma."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    if isinstance(v, (mx.Add, mx.Sub)):
        p = _num_mx(v.left)
        r = _raiz_mx(v.right) if p is not None else None
        if r is None:
            return None
        coef, d = (-r[0] if isinstance(v, mx.Sub) else r[0]), r[1]
    else:
        p = Fraction(0)
        r = _raiz_mx(v)
        if r is None:
            return None
        coef, d = r
    if d.denominator != 1:
        # √(a/b) = √(a·b)/b: el radicando de la torre se deja como entero
        coef, d = coef / d.denominator, d.numerator * d.denominator
    return (p, coef, d)


def _nucleo_torre(M, K) -> list[list]:
    """Base de ker(M) por eliminación gaussiana exacta sobre la torre K (Elem)."""
    from academic_core.domain.circuits.mathlab import algebraico as ALG

    n = len(M)
    A = [list(fila) for fila in M]
    cero = ALG.Elem.racional(K, 0)
    pivotes, fila = [], 0
    for col in range(n):
        piv = next((r for r in range(fila, n) if bool(A[r][col])), None)
        if piv is None:
            continue
        A[fila], A[piv] = A[piv], A[fila]
        inv = A[fila][col].inversa()
        A[fila] = [x * inv for x in A[fila]]
        for r in range(n):
            if r != fila and bool(A[r][col]):
                f = A[r][col]
                A[r] = [x - f * y for x, y in zip(A[r], A[fila])]
        pivotes.append(col)
        fila += 1
    base = []
    for libre in (j for j in range(n) if j not in pivotes):
        v = [cero] * n
        v[libre] = ALG.Elem.racional(K, 1)
        for k, c in enumerate(pivotes):
            v[c] = -A[k][libre]
        base.append(v)
    for v in base:
        for f in M:
            s = cero
            for a, b in zip(f, v):
                s = s + a * b
            if bool(s):
                raise _error("INTERNAL", "un vector del núcleo no se anula en la torre")
    return base


def _verifica_col(A, v, lam, K, j) -> None:
    """A·v = λ·v exacto: sobre ℚ si K es None, sobre la torre si no.

    Como D es diagonal, verificar columna a columna equivale a A·P = P·D y no
    exige meter raíces de extensiones distintas en una sola torre.
    """
    from academic_core.domain.circuits.mathlab import algebraico as ALG

    n = len(A)
    if K is None:
        for i in range(n):
            if sum(A[i][k] * v[k] for k in range(n)) != lam * v[i]:
                raise _error("DISCREPANT", f"A·P ≠ P·D en la columna {j + 1} sobre ℚ")
        return
    cero = ALG.Elem.racional(K, 0)
    for i in range(n):
        Av = cero
        for k in range(n):
            Av = Av + ALG.Elem.racional(K, A[i][k]) * v[k]
        if Av != lam * v[i]:
            raise _error("DISCREPANT", f"A·P ≠ P·D en la columna {j + 1} sobre {K}")


def _diagonalizar_cuadratica(A, vals, trace) -> tuple:
    """(P, D) exactos cuando el espectro vive en ℚ y/o extensiones cuadráticas.

    Cada autoespacio se calcula como ker(A − λI) con Gauss exacto sobre la torre
    de su λ, se convierte a mx.Expr con raíces y se comprueba A·v = λ·v antes de
    devolverlo. Los espectros de grado ≥ 3 y los complejos se rechazan: no se
    inventa una forma «exacta» que no esté implementada.
    """
    from academic_core.domain.circuits.mathlab import algebraico as ALG
    from academic_core.domain.circuits.mathlab import primitivas as PR

    n = len(A)
    claves, datos, campos = [], {}, []
    for v in vals:
        rac = v if isinstance(v, Fraction) else _num_mx(v)
        if rac is not None:
            clave = ("Q", rac)
            if clave not in datos:
                datos[clave] = {"tipo": "Q", "valor": rac}
        else:
            if isinstance(v, tuple):
                raise _no("espectro complejo: los autovectores exactos sobre ℚ(√d) "
                          "no están implementados; fuera del alcance cuadrático real")
            c = _cuad_mx(v)
            if c is None:
                raise _no("espectro de grado superior (cúbico/cuártico o raíces "
                          "anidadas): los autovectores exactos solo están "
                          "implementados sobre una extensión cuadrática ℚ(√d)")
            p, q, d = c
            if q == 0:
                clave = ("Q", p)
                if clave not in datos:
                    datos[clave] = {"tipo": "Q", "valor": p}
            else:
                K, campo = ALG.Torre(d), f"ℚ(√{d})"
                clave = ("K", p, q, d)
                if clave not in datos:
                    datos[clave] = {"tipo": "K", "valor": v, "K": K,
                                    "lam": ALG.Elem(K, p, q), "campo": campo}
                    if campo not in campos:
                        campos.append(campo)
        claves.append(clave)

    if campos:
        trace.regla("algebra.extension_cuadratica",
                    "autovectores exactos sobre " + ", ".join(campos),
                    why="cada λ irracional de grado 2 genera su torre ℚ(√d); el núcleo "
                        "de (A − λI) se resuelve por Gauss exacto con la inversa de Elem, "
                        "sin pasar por coma flotante")

    for clave, m in {c: claves.count(c) for c in set(claves)}.items():
        d0 = datos[clave]
        if d0["tipo"] == "Q":
            lam, K = d0["valor"], None
            base = autovectores(A, lam, trace)
        else:
            K, lam = d0["K"], d0["lam"]
            M = [[ALG.Elem.racional(K, A[i][j]) - (lam if i == j else 0)
                  for j in range(n)] for i in range(n)]
            base = _nucleo_torre(M, K)
        if len(base) < m:
            raise _error("DEFECTIVE", f"λ = {texto_autovalor(d0['valor'])}: mult. "
                         f"geométrica {len(base)} < algebraica {m}: no diagonaliza")
        d0["base"], d0["cuerpo"] = base, K

    P_cols, D = [], []
    usados = dict.fromkeys(datos, 0)
    for j, clave in enumerate(claves):
        d0 = datos[clave]
        v = d0["base"][usados[clave]]
        usados[clave] += 1
        _verifica_col(A, v, d0["lam"] if d0["tipo"] == "K" else d0["valor"],
                      d0["cuerpo"], j)
        P_cols.append([PR._raiz_a_mx(x, d0["K"]) for x in v] if d0["tipo"] == "K"
                      else [Fraction(x) for x in v])
        D.append(d0["valor"])
    P = [[P_cols[j][i] for j in range(n)] for i in range(n)]
    trace.regla("algebra.diagonalizar",
                "D = diag(" + ", ".join(texto_autovalor(x) for x in D) + ")",
                why="P por columnas de autovectores; A·v = λ·v en cada cuerpo implica "
                    "A·P = P·D término a término")
    trace.verificacion("algebra.diag_sub",
                       "A·P = P·D comprobado exactamente en ℚ y en cada ℚ(√d)")
    return P, D


def diagonalizar(A, trace: Trace | None = None) -> tuple:
    """(P, D): A·P = P·D comprobado; si no hay base de autovectores, con su motivo."""
    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    vals = autovalores(A, trace)
    if any(not isinstance(v, Fraction) for v in vals):
        return _diagonalizar_cuadratica(A, vals, trace)
    if len(set(vals)) != n and any(vals.count(v) > 1 for v in set(vals)):
        mults = {v: vals.count(v) for v in set(vals)}
        total = 0
        vecs: dict = {}
        for v, m in mults.items():
            vecs[v] = autovectores(A, v, trace)
            total += len(vecs[v])
            if len(vecs[v]) < m:
                raise _error("DEFECTIVE", f"λ = {v}: mult. geométrica {len(vecs[v])} < "
                             f"algebraica {m}: no diagonaliza")
        if total != n:
            raise _error("DEFECTIVE", "faltan autovectores: no diagonaliza")
    else:
        vecs = {v: autovectores(A, v, trace) for v in vals}
    P_cols, D = [], []
    for v in vals:
        P_cols.append(vecs[v].pop(0))
        D.append(v)
    P = [[P_cols[j][i] for j in range(n)] for i in range(n)]
    AP = [[sum(A[i][k] * P[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    PD = [[P[i][j] * D[j] for j in range(n)] for i in range(n)]
    if AP != PD:
        raise _error("INTERNAL", "A·P ≠ P·D")
    trace.regla("algebra.diagonalizar", f"D = diag({', '.join(str(v) for v in D)})",
                why="P por columnas de autovectores; A·P = P·D término a término")
    trace.verificacion("algebra.diag_sub", "A·P = P·D comprobado")
    return P, D


def criterio_sylvester(G, trace: Trace | None = None) -> tuple[bool, list[Fraction]]:
    """Comprueba si G es simétrica definida positiva calculando sus menores principales Δₖ."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    G = _a_frac(G)
    n = _cuadrada(G)
    for i in range(n):
        for j in range(i + 1, n):
            if G[i][j] != G[j][i]:
                raise _error("NOT_SYMMETRIC", f"la matriz no es simétrica: G[{i}][{j}] = {G[i][j]} ≠ G[{j}][{i}] = {G[j][i]}")
    K = L.cuerpo("Q")
    menores: list[Fraction] = []
    for k in range(1, n + 1):
        sub = [[K.de(G[i][j]) for j in range(k)] for i in range(k)]
        det_k = L.determinante(sub, K)
        menores.append(Fraction(det_k))
    es_pos = all(m > 0 for m in menores)
    trace.regla("algebra.sylvester", f"menores principales Δ = {menores} → " +
                ("definida positiva (es métrica)" if es_pos else "NO definida positiva"),
                why="Criterio de Sylvester: G define un producto escalar si y solo si todos sus menores principales son estrictamente positivos")
    return es_pos, menores


def gram_schmidt(vects, G=None, trace: Trace | None = None) -> list[list[Fraction]]:
    """Base ortogonal exacta (sin normalizar) bajo métrica habitual o matriz de Gram G."""
    if isinstance(G, Trace):
        # la firma antigua era gram_schmidt(vects, trace): pasar la traza en la
        # posición de G daba un TypeError opaco dentro de _a_frac
        raise _error("BAD_INPUT", "gram_schmidt(vects, G=None, trace=None): la traza va por nombre")
    trace = trace if trace is not None else Trace()
    V = _a_frac(vects)
    if not V or not V[0]:
        raise _error("BAD_INPUT", "conjunto de vectores no vacío")
    dim = len(V[0])
    if any(len(v) != dim for v in V):
        raise _error("BAD_INPUT", "todos los vectores con la misma dimensión")
    if G is not None:
        G = _a_frac(G)
        if len(G) != dim or any(len(f) != dim for f in G):
            raise _error("BAD_INPUT", f"la matriz de Gram debe ser {dim}×{dim}")
        es_pos, _ = criterio_sylvester(G, trace)
        if not es_pos:
            raise _error("NOT_POSITIVE_DEFINITE", "la matriz G no define un producto escalar (no es definida positiva)")

    def dot(a, b):
        if G is None:
            return sum(x * y for x, y in zip(a, b))
        return sum(a[i] * G[i][j] * b[j] for i in range(dim) for j in range(dim))

    orto: list[list[Fraction]] = []
    for i, v in enumerate(V):
        u = list(v)
        for w in orto:
            num = dot(v, w)
            den = dot(w, w)
            if den == 0:
                raise _error("BAD_INPUT", "vector nulo en la entrada")
            u = [a - num * b / den for a, b in zip(u, w)]
        if all(c == 0 for c in u):
            raise _error("DEPENDENT", f"v_{i + 1} es combinación de los anteriores: la familia es ligada")
        orto.append(u)
        trace.regla("algebra.gram_schmidt", f"u_{i + 1} = v_{i + 1} − Σ proy",
                    why="se resta la proyección sobre cada u anterior con la métrica dada")
    for i in range(len(orto)):
        for j in range(i + 1, len(orto)):
            if dot(orto[i], orto[j]) != 0:
                raise _error("INTERNAL", "la base no es ortogonal")
    trace.verificacion("algebra.ortogonalidad", "⟨uᵢ, uⱼ⟩_G = 0 para i ≠ j, exacto")
    return orto


def simetria_hiperplano(n_vec, G=None, trace: Trace | None = None) -> list[list[Fraction]]:
    """Matriz de la simetría ortogonal respecto al hiperplano n^T G x = 0 (Householder):
    H = I - 2 * (n * n^T * G) / (n^T * G * n). Verifica H^2 = I y H^T G H = G."""
    trace = trace if trace is not None else Trace()
    n_vec = [Fraction(x) for x in n_vec]
    d = len(n_vec)
    if G is not None:
        G = _a_frac(G)
        criterio_sylvester(G, trace)
    else:
        G = [[Fraction(1 if i == j else 0) for j in range(d)] for i in range(d)]

    Gn = [sum(G[i][j] * n_vec[j] for j in range(d)) for i in range(d)]
    nGn = sum(n_vec[i] * Gn[i] for i in range(d))
    if nGn == 0:
        raise _error("BAD_INPUT", "el vector normal tiene norma cero")

    H = [[Fraction(1 if i == j else 0) - Fraction(2) * n_vec[i] * Gn[j] / nGn for j in range(d)] for i in range(d)]

    # Invariantes:
    H2 = [[sum(H[i][k] * H[k][j] for k in range(d)) for j in range(d)] for i in range(d)]
    if any(H2[i][j] != Fraction(1 if i == j else 0) for i in range(d) for j in range(d)):
        raise _error("INTERNAL", "la matriz de simetría no es una involución (H² ≠ I)")

    Ht = [[H[j][i] for j in range(d)] for i in range(d)]
    HtG = [[sum(Ht[i][k] * G[k][j] for k in range(d)) for j in range(d)] for i in range(d)]
    HtGH = [[sum(HtG[i][k] * H[k][j] for k in range(d)) for j in range(d)] for i in range(d)]
    if any(HtGH[i][j] != G[i][j] for i in range(d) for j in range(d)):
        raise _error("INTERNAL", "la transformación no conserva la métrica (Hᵀ G H ≠ G)")

    trace.regla("algebra.householder", "H = I − 2·(n·nᵀ·G)/(nᵀ·G·n)",
                why="Transformación de Householder: simetría ortogonal respecto al hiperplano n^⊥")
    trace.verificacion("algebra.householder_inv", "H² = I y Hᵀ G H = G comprobado")
    return H


def cramer(A, b, trace: Trace | None = None) -> list[Fraction]:
    """xᵢ = det(Aᵢ)/det(A) con cada determinante por Gauss+Laplace; det = 0, motivo."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    b = [Fraction(x) for x in b]
    n = _cuadrada(A)
    if len(b) != n:
        raise _error("BAD_INPUT", "b con tantas componentes como filas A")
    K = L.cuerpo("Q")
    det = L.determinante([[K.de(x) for x in fila] for fila in A], K, trace)
    if det == 0:
        raise _error("SINGULAR", "det(A) = 0: Cramer no vale (sistema no determinado)")
    sol = []
    for j in range(n):
        Aj = [list(fila) for fila in A]
        for i in range(n):
            Aj[i][j] = b[i]
        dj = L.determinante([[K.de(x) for x in fila] for fila in Aj], K)
        sol.append(dj / det)
        trace.regla("algebra.cramer", f"x_{j + 1} = det(A_{j + 1})/det(A) = {sol[-1]}",
                    why="se sustituye la columna j por b y se divide por det(A) ≠ 0")
    for i in range(n):
        if sum(A[i][j] * sol[j] for j in range(n)) != b[i]:
            raise _error("INTERNAL", "Cramer no cumple A·x = b")
    trace.verificacion("algebra.cramer_sub", "A·x = b sustituido")
    return sol


def minimos_cuadrados(A, b, trace: Trace | None = None) -> tuple[list[Fraction], Fraction]:
    """x̂ = (AᵀA)⁻¹Aᵀb por ecuaciones normales; residuo ‖r‖² exacto."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    b = [Fraction(x) for x in b]
    m, n = len(A), len(A[0])
    AtA = [[sum(A[k][i] * A[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
    Atb = [sum(A[k][i] * b[k] for k in range(m)) for i in range(n)]
    K = L.cuerpo("Q")
    try:
        inv = L.inversa([[K.de(x) for x in fila] for fila in AtA], K, trace)
    except Exception as exc:
        raise _error("RANK", f"AᵀA singular: columnas ligadas ({exc})") from None
    x = [sum(inv[i][j] * Atb[j] for j in range(n)) for i in range(n)]
    x = [Fraction(v) for v in x]
    r2 = sum((sum(A[i][j] * x[j] for j in range(n)) - b[i]) ** 2 for i in range(m))
    trace.regla("algebra.minimos", f"x̂ = (AᵀA)⁻¹Aᵀb = {x}, ‖r‖² = {r2}",
                why="ecuaciones normales: el residuo es ortogonal a cada columna")
    for i in range(n):
        if sum(AtA[i][j] * x[j] for j in range(n)) != Atb[i]:
            raise _error("INTERNAL", "no cumple AᵀAx̂ = Aᵀb")
    trace.verificacion("algebra.mmcc_sub", "AᵀAx̂ = Aᵀb sustituido")
    return x, r2


def pseudoinversa(A, trace: Trace | None = None) -> list[list[Fraction]]:
    """Moore-Penrose exacta para cualquier rango: con A = C·R (C las columnas
    pivote de A, R las filas no nulas de su escalonada reducida, ambas de rango
    completo) es A⁺ = Rᵀ(RRᵀ)⁻¹(CᵀC)⁻¹Cᵀ. Con rango columna completo se reduce a
    (AᵀA)⁻¹Aᵀ. Se comprueban las cuatro condiciones de Penrose."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    if not A or not A[0] or any(len(f) != len(A[0]) for f in A):
        raise _error("BAD_INPUT", "matriz rectangular no vacía")
    m, n = len(A), len(A[0])
    K = L.cuerpo("Q")
    esc = L.escalonar([[K.de(x) for x in fila] for fila in A], K)
    r = esc.rango
    if r == 0:
        trace.regla("algebra.pseudoinversa", "A = 0 ⇒ A⁺ = 0 (n×m)")
        return [[Fraction(0)] * m for _ in range(n)]
    C = [[A[i][c] for c in esc.pivotes] for i in range(m)]
    R = [[Fraction(x) for x in esc.matriz[k]] for k in range(r)]

    def prod(X, Y):
        return [[sum(X[i][k] * Y[k][j] for k in range(len(Y))) for j in range(len(Y[0]))]
                for i in range(len(X))]

    def t(X):
        return [list(c) for c in zip(*X)]

    def inv(X):
        return [[Fraction(v) for v in f] for f in
                L.inversa([[K.de(x) for x in f] for f in X], K)]
    P = prod(prod(t(R), inv(prod(R, t(R)))), prod(inv(prod(t(C), C)), t(C)))
    trace.regla("algebra.pseudoinversa", f"rango {r}: A = C·R, A⁺ = Rᵀ(RRᵀ)⁻¹(CᵀC)⁻¹Cᵀ",
                why="factorización de rango completo: CᵀC y RRᵀ son invertibles (r×r)")
    _verifica_moore_penrose(A, P, trace)
    return P


def _verifica_moore_penrose(A, P, trace) -> None:
    def prod(X, Y):
        return [[sum(X[i][k] * Y[k][j] for k in range(len(Y))) for j in range(len(Y[0]))]
                for i in range(len(X))]

    def t(X):
        return [list(c) for c in zip(*X)]
    AP, PA = prod(A, P), prod(P, A)
    if prod(AP, A) != A or prod(PA, P) != P or AP != t(AP) or PA != t(PA):
        raise _error("INTERNAL", "no cumple las cuatro condiciones de Penrose")
    trace.verificacion("algebra.penrose", "AA⁺A = A, A⁺AA⁺ = A⁺, (AA⁺)ᵀ = AA⁺, (A⁺A)ᵀ = A⁺A")


def _prod(X, Y):
    return [[sum(X[i][k] * Y[k][j] for k in range(len(Y))) for j in range(len(Y[0]))]
            for i in range(len(X))]


def _t(X):
    return [list(c) for c in zip(*X)]


def _identidad(n: int) -> list[list[Fraction]]:
    return [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]


def proyector(generadores, trace: Trace | None = None) -> dict:
    """Proyector ortogonal sobre W = ⟨generadores⟩ y la simetría respecto de W.

    Con A cuyas columnas generan W, P = A·A⁺ (vale para cualquier rango: si A
    tiene rango columna completo es A(AᵀA)⁻¹Aᵀ). Q = I − P proyecta sobre W⊥ y
    S = 2P − I es la reflexión respecto de W. Se comprueban P² = P, Pᵀ = P,
    P·A = A, S² = I y traza P = dim W.
    """
    trace = trace if trace is not None else Trace()
    V = _a_frac(generadores)
    if not V or not V[0] or any(len(v) != len(V[0]) for v in V):
        raise _error("BAD_INPUT", "los generadores son vectores de la misma dimensión")
    if all(x == 0 for v in V for x in v):
        raise _error("BAD_INPUT", "W = {0}: hace falta algún generador no nulo")
    A = _t(V)                       # los generadores, como columnas
    n = len(A)
    P = _prod(A, pseudoinversa(A, trace))
    trace.regla("algebra.proyector", "P = A·A⁺ (columnas de A = generadores de W)",
                why="A·A⁺ es el proyector ortogonal sobre la imagen de A; con rango "
                    "columna completo es la fórmula del curso A(AᵀA)⁻¹Aᵀ")
    I = _identidad(n)
    Q = [[I[i][j] - P[i][j] for j in range(n)] for i in range(n)]
    S = [[2 * P[i][j] - I[i][j] for j in range(n)] for i in range(n)]
    dim = sum(P[i][i] for i in range(n))
    if _prod(P, P) != P or P != _t(P) or _prod(P, A) != A or _prod(S, S) != I \
            or dim.denominator != 1:
        raise _error("INTERNAL", "el proyector no cumple P² = P, Pᵀ = P, PA = A o S² = I")
    trace.verificacion("algebra.proyector_prop",
                       f"P² = P, Pᵀ = P, P·A = A, S² = I, traza P = dim W = {dim}")
    return {"P": P, "Q": Q, "S": S, "dim": int(dim)}


def analiza_proyector(M, trace: Trace | None = None) -> dict:
    """Propiedades de una matriz cuadrada dada: ¿proyector (M² = M), ortogonal
    (además Mᵀ = M), simetría (M² = I) y, si lo es, ortogonal (Mᵀ = M)?"""
    trace = trace if trace is not None else Trace()
    M = _a_frac(M)
    n = _cuadrada(M)
    I = _identidad(n)
    M2 = _prod(M, M)
    sim = M == _t(M)
    idem = M2 == M
    invol = M2 == I
    r = {"idempotente": idem, "simetrica": sim, "involutiva": invol,
         "proyector_ortogonal": idem and sim, "simetria_ortogonal": invol and sim}
    if idem:
        r["rango"] = int(sum(M[i][i] for i in range(n)))  # traza de un proyector
    trace.verificacion("algebra.analiza_proyector",
                       f"M² = M: {idem}; Mᵀ = M: {sim}; M² = I: {invol}")
    return r


def nilpotente(A, trace: Trace | None = None) -> dict:
    """¿Es A nilpotente? Índice m (mínimo con Aᵐ = 0) y estructura de Jordan.

    Por las potencias: rangos r_j = rg(Aʲ); el número de bloques de Jordan de
    tamaño ≥ j es r_{j−1} − r_j. Segundo camino: un nilpotente tiene polinomio
    característico λⁿ (todos los autovalores nulos) y la suma de los tamaños de
    bloque es n.
    """
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    K = L.cuerpo("Q")

    def rg(X):
        return L.rango([[K.de(x) for x in f] for f in X], K)

    rangos = [n]
    P = A
    m = None
    for j in range(1, n + 1):
        rangos.append(rg(P))
        trace.regla("algebra.nilpotente", f"rg(A^{j}) = {rangos[-1]}")
        if rangos[-1] == 0:
            m = j
            break
        P = _prod(P, A)
    caract = polinomio_caracteristico(A)
    solo_cero = all(c == 0 for c in caract[:-1])      # mónico: p(λ) = λⁿ
    if (m is not None) != solo_cero:
        raise _error("INTERNAL", "el índice de nilpotencia y el característico no concuerdan")
    if m is None:
        trace.verificacion("algebra.nilpotente_no", "Aⁿ ≠ 0: no es nilpotente "
                           "(algún autovalor no nulo)")
        return {"nilpotente": False}
    al_menos = [rangos[j - 1] - rangos[j] for j in range(1, m + 1)]   # bloques de tamaño ≥ j
    bloques = {j: al_menos[j - 1] - (al_menos[j] if j < m else 0) for j in range(1, m + 1)}
    bloques = {j: c for j, c in bloques.items() if c}
    if sum(j * c for j, c in bloques.items()) != n:
        raise _error("INTERNAL", "los bloques de Jordan no suman n")
    trace.verificacion("algebra.nilpotente_si",
                       f"A^{m} = 0 y A^{m - 1} ≠ 0; característico λ^{n}; bloques "
                       + ", ".join(f"{c}×J{j}" for j, c in sorted(bloques.items())))
    return {"nilpotente": True, "indice": m, "rangos": rangos, "bloques": bloques}


def _raiz_txt(q: Fraction) -> str:
    """√q exacta y simplificada como texto: √(a/b) = √(a·b)/b, sacando cuadrados."""
    import math as _m

    a, b = q.numerator * q.denominator, q.denominator
    fuera, dentro = 1, a
    k = 2
    while k * k <= dentro:
        while dentro % (k * k) == 0:
            dentro //= k * k
            fuera *= k
        k += 1
    c = Fraction(fuera, b)
    if dentro == 1:
        return str(c)
    return f"{c}*sqrt({dentro})" if c != 1 else f"sqrt({dentro})"


def svd(A, trace: Trace | None = None) -> dict:
    """SVD reducida exacta A = U·Σ·Vᵀ (r = rango) cuando AᵀA tiene espectro racional.

    σᵢ = √λᵢ con λᵢ los autovalores no nulos de AᵀA; vᵢ, base ortonormal de cada
    autoespacio (Gram-Schmidt exacto y normalización con raíces); uᵢ = A·vᵢ/σᵢ.
    Segundo camino: con los valores numéricos, U·Σ·Vᵀ = A, UᵀU = I y VᵀV = I.
    """
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    if not A or not A[0] or any(len(f) != len(A[0]) for f in A):
        raise _error("BAD_INPUT", "matriz rectangular no vacía")
    m, n = len(A), len(A[0])
    B = _prod(_t(A), A)
    vals = autovalores(B, trace)
    if any(not isinstance(v, Fraction) for v in vals):
        return _svd_cuadratica(A, B, vals, trace)
    distintos = sorted({v for v in vals if v > 0}, reverse=True)
    trace.regla("algebra.svd_ata", f"AᵀA = {B}; λ = " + ", ".join(map(str, sorted(vals, reverse=True))),
                why="los valores singulares son las raíces de los autovalores de AᵀA")
    sig, Vt, Ut = [], [], []          # textos exactos
    sig_n, V_n, U_n = [], [], []      # valores numéricos para la comprobación
    for lam in distintos:
        base = autovectores(B, lam, trace)
        orto = gram_schmidt(base, trace=trace) if len(base) > 1 else base
        for v in orto:
            nv = sum(x * x for x in v)
            s_txt = _raiz_txt(lam)
            v_txt = [f"({x})/({_raiz_txt(nv)})" for x in v]
            Av = [sum(A[i][j] * v[j] for j in range(n)) for i in range(m)]
            # u = A·v/(‖v‖·σ), con ‖v‖σ = √(nv·λ)
            u_txt = [f"({x})/({_raiz_txt(nv * lam)})" for x in Av]
            sig.append(mx.text(MI._limpio(MI.leer(s_txt))))
            Vt.append([mx.text(MI._limpio(MI.leer(t))) for t in v_txt])
            Ut.append([mx.text(MI._limpio(MI.leer(t))) for t in u_txt])
            sig_n.append(float(lam) ** 0.5)
            V_n.append([float(x) / float(nv) ** 0.5 for x in v])
            U_n.append([float(x) / float(nv * lam) ** 0.5 for x in Av])
    r = len(sig)
    for i in range(m):
        for j in range(n):
            val = sum(U_n[k][i] * sig_n[k] * V_n[k][j] for k in range(r))
            if abs(val - float(A[i][j])) > 1e-9:
                raise _error("INTERNAL", "U·Σ·Vᵀ ≠ A")
    for X in (U_n, V_n):
        for a in range(r):
            for b in range(r):
                if abs(sum(x * y for x, y in zip(X[a], X[b])) - (1.0 if a == b else 0.0)) > 1e-9:
                    raise _error("INTERNAL", "U o V no tienen columnas ortonormales")
    trace.verificacion("algebra.svd_ok", f"U·Σ·Vᵀ = A, UᵀU = VᵀV = I (r = {r})")
    return {"sigma": sig, "U": Ut, "V": Vt, "rango": r}


def svd_completa(A, trace: Trace | None = None) -> dict:
    """SVD completa A = U·Σ·Vᵀ con U m×m y V n×n (2026-12-07, MIT 18.06SC Lect. 29).

    Parte de la reducida (:func:`svd`) y completa V con una base ortonormal de
    N(A) y U con una de N(Aᵀ). Los dos núcleos son racionales aunque el
    espectro no lo sea (A es racional), así que se calculan exactos con
    ``autovectores(AᵀA, 0)`` y ``autovectores(AAᵀ, 0)``, Gram-Schmidt exacto y
    normalización con raíces. Los signos de las columnas nuevas son un convenio
    (multiplican σ = 0). Comprobación: U, V ortogonales y U·Σ·Vᵀ = A, en coma
    flotante sobre las expresiones exactas.
    """
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    trace = trace if trace is not None else Trace()
    r = svd(A, trace)
    A = _a_frac(A)
    m, n = len(A), len(A[0])

    def completa(M, dim: int) -> list[list[str]]:
        if dim == 0:
            return []
        base = autovectores(M, 0, trace)
        orto = gram_schmidt(base, trace=trace) if len(base) > 1 else base
        if len(orto) != dim:
            raise _error("INTERNAL", f"núcleo de dimensión {len(orto)}, se esperaba {dim}")
        cols = []
        for v in orto:
            nv = sum(x * x for x in v)
            cols.append([mx.text(MI._limpio(MI.leer(f"({x})/({_raiz_txt(nv)})"))) for x in v])
        return cols

    rango = r["rango"]
    V_extra = completa(_prod(_t(A), A), n - rango)
    U_extra = completa(_prod(A, _t(A)), m - rango)
    U = r["U"] + U_extra
    V = r["V"] + V_extra

    def num(cols):
        out = []
        for c in cols:
            fila = []
            for t in c:
                val = mx.valor_real(mx.parse(t), {})
                if val is None:
                    raise _error("DISCREPANT", f"columna no evaluable: {t}")
                fila.append(float(val))
            out.append(fila)
        return out
    Un, Vn = num(U), num(V)
    sig = [float(mx.valor_real(mx.parse(s), {})) for s in r["sigma"]]
    for X, d in ((Un, m), (Vn, n)):
        if len(X) != d:
            raise _error("INTERNAL", "la base completada no tiene la dimensión del espacio")
        for a in range(d):
            for b in range(d):
                if abs(sum(x * y for x, y in zip(X[a], X[b])) - (1.0 if a == b else 0.0)) > 1e-9:
                    raise _error("DISCREPANT", "U o V completas no son ortogonales")
    for i in range(m):
        for j in range(n):
            val = sum(Un[k][i] * sig[k] * Vn[k][j] for k in range(rango))
            if abs(val - float(A[i][j])) > 1e-9:
                raise _error("DISCREPANT", "U·Σ·Vᵀ ≠ A con las bases completadas")
    trace.verificacion("algebra.svd_completa_ok",
                       f"U ({m}×{m}) y V ({n}×{n}) ortogonales; U·Σ·Vᵀ = A")
    return {**r, "U": U, "V": V, "completa": True}


def _svd_cuadratica(A, B, vals, trace) -> dict:
    """SVD reducida exacta cuando AᵀA tiene espectro real de grado ≤ 2.

    Cada λ = p + q√d abre su torre ℚ(√d): el autoespacio se resuelve con
    ``_nucleo_torre``, se ortonormaliza por Gram-Schmidt exacto y se normaliza
    con ``primitivas._radical`` —la raíz de vᵀv puede salir de ℚ(√d) y esa
    extensión es la que se escribe. σ = √λ se toma en su propia torre y
    u = A·v/(‖v‖·σ) se deja como producto de expresiones de grado ≤ 4 (el
    producto de las dos raíces viviría en una torre de grado 8, que
    ``primitivas._raiz_a_mx`` no sabe imprimir). Antes de devolver se comprueban
    AᵀA·V = V·Σ², ‖v‖² = vᵀv, σ² = λ y UᵀU = I exactamente en la torre común,
    además del oráculo numérico de :func:`svd`. Espectro complejo o de grado
    superior: UNSUPPORTED, nunca un U,V numérico disfrazado de exacto.
    """
    from academic_core.domain.circuits.mathlab import algebraico as ALG
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab import primitivas as PR

    m, n = len(A), len(B)

    def dot(v, w, K):
        """Producto escalar exacto: sobre ℚ con Fractions, sobre ℚ(√d) con Elem."""
        if K is None:
            return sum(a * b for a, b in zip(v, w))
        s = ALG.Elem.racional(K, 0)
        for a, b in zip(v, w):
            s = s + a * b
        return s

    def orto(base, K):
        """Gram-Schmidt exacto dentro de un mismo autoespacio."""
        salida = []
        for v in base:
            u = list(v)
            for w in salida:
                den = dot(w, w, K)
                if not bool(den):
                    raise _error("DISCREPANT", "norma cero al ortonormalizar V en la torre")
                f = dot(v, w, K) / den
                u = [x - f * y for x, y in zip(u, w)]
            nulo = all((not bool(x)) if K is not None else x == 0 for x in u)
            if nulo:
                raise _error("DEFECTIVE", "autovectores ligados al ortonormalizar V")
            for w in salida:
                if bool(dot(u, w, K)):
                    raise _error("DISCREPANT", "V no es ortogonal dentro del autoespacio")
            salida.append(u)
        return salida

    def num_ex(e):
        val = mx.valor_real(e, {})
        if val is None:
            raise _error("DISCREPANT", "expresión exacta de la SVD no evaluable")
        return float(val)

    # -- clasificar el espectro, cerrando en UNSUPPORTED lo que no es grado 2 --
    datos, orden = {}, []
    for v in vals:
        rac = v if isinstance(v, Fraction) else _num_mx(v)
        if rac is not None:
            clave = ("Q", rac)
            if clave not in datos:
                datos[clave] = {"tipo": "Q", "valor": rac, "mult": 0, "campo": "ℚ"}
        else:
            if isinstance(v, tuple):
                raise _no("SVD exacta: AᵀA tiene espectro complejo; U y V exactos "
                          "solo están implementados sobre ℚ(√d) real")
            c = _cuad_mx(v)
            if c is None:
                raise _no("SVD exacta: AᵀA tiene espectro de grado superior (cúbico, "
                          "cuártico o raíces anidadas); solo se implementa el grado 2")
            p, q, d = c
            K = ALG.Torre(d)
            lam = ALG.Elem(K, p, q)
            clave = ("K", p, q, d)
            if clave not in datos:
                datos[clave] = {"tipo": "K", "valor": v, "K": K, "lam": lam,
                                "mult": 0, "campo": f"ℚ(√{d})"}
        datos[clave]["mult"] += 1
        if clave not in orden:
            orden.append(clave)

    orden.sort(key=lambda k: _float(datos[k]["valor"]), reverse=True)
    campos = []
    for k in orden:
        if datos[k]["campo"] not in campos:
            campos.append(datos[k]["campo"])
    trace.regla("algebra.svd_torre", "V y U exactos sobre " + ", ".join(campos),
                why="cada λ irracional de AᵀA genera su torre ℚ(√d); V se ortonormaliza "
                    "con Gauss y Gram-Schmidt exactos y ‖v‖ se toma en la extensión "
                    "cuadrática que haga falta, sin pasar por coma flotante")
    trace.regla("algebra.svd_ata", f"AᵀA = {B}; λ = " + ", ".join(
        texto_autovalor(datos[k]["valor"]) for k in orden),
        why="los valores singulares son las raíces de los autovalores de AᵀA")

    sig, Vt, Ut = [], [], []            # textos exactos
    sig_n, V_n, U_n = [], [], []        # oráculo numérico
    for j, clave in enumerate(orden):
        d0 = datos[clave]
        tipo, mult = d0["tipo"], d0["mult"]
        lam = d0["lam"] if tipo == "K" else d0["valor"]
        K = d0["K"] if tipo == "K" else None
        if tipo == "Q":
            if lam <= 0:
                continue                # SVD reducida: se descartan los λ = 0
        elif not PR._positivo(lam):
            raise _error("DISCREPANT", "AᵀA semidefinida positiva con autovalor no positivo")

        if tipo == "Q":
            base = autovectores(B, lam, trace)
        else:
            M = [[ALG.Elem.racional(K, B[i][k]) - (lam if i == k else 0)
                  for k in range(n)] for i in range(n)]
            base = _nucleo_torre(M, K)
        if len(base) < mult:
            raise _error("DEFECTIVE", f"λ = {texto_autovalor(d0['valor'])}: mult. "
                         f"geométrica {len(base)} < algebraica {mult}: no diagonaliza")
        base = orto(base[:mult], K)
        for v in base:
            if tipo == "Q":
                _verifica_col(B, v, lam, None, j)
                nv = sum(x * x for x in v)
                Av = [sum(A[i][k] * v[k] for k in range(n)) for i in range(m)]
                if sum(x * x for x in Av) != nv * lam:
                    raise _error("DISCREPANT", "‖A·v‖² ≠ ‖v‖²·λ sobre ℚ")
                sig.append(mx.text(MI._limpio(MI.leer(_raiz_txt(lam)))))
                Vt.append([mx.text(MI._limpio(MI.leer(f"({x})/({_raiz_txt(nv)})"))) for x in v])
                Ut.append([mx.text(MI._limpio(MI.leer(f"({x})/({_raiz_txt(nv * lam)})")))
                           for x in Av])
                sig_n.append(float(lam) ** 0.5)
                V_n.append([float(x) / float(nv) ** 0.5 for x in v])
                U_n.append([float(x) / float(nv * lam) ** 0.5 for x in Av])
                continue

            # -- torre: AᵀA·v = λv, ortonormalidad y raíces exactas ------------
            _verifica_col(B, v, lam, K, j)
            nv = dot(v, v, K)
            if not bool(nv) or not PR._positivo(nv):
                raise _error("DISCREPANT", "‖v‖² no es positivo en la torre")
            s, K2 = PR._radical(nv, K)
            ss, Ksig = PR._radical(lam, K)
            if s is None or ss is None or K2.grado > 4 or Ksig.grado > 4:
                raise _error("DISCREPANT", "raíz exacta de ‖v‖² o de λ fuera de alcance")
            s_txt = mx.valor_real(PR._raiz_a_mx(s, K2), {})
            ss_val = mx.valor_real(PR._raiz_a_mx(ss, Ksig), {})
            if s_txt is None or ss_val is None:
                raise _error("DISCREPANT", "raíz exacta de la SVD no evaluable")
            if s_txt < 0:
                s = -s                  # ‖v‖ > 0: fija el signo de la columna V
            if ss_val < 0:
                ss = -ss                # σ > 0: los u cambian con él, UΣVᵀ no
                ss_val = -ss_val
            s_ex = PR._raiz_a_mx(s, K2)
            ss_ex = PR._raiz_a_mx(ss, Ksig)

            # Verificación exacta en la torre común de v, ‖v‖ y σ (grado ≤ 8).
            nv_square, lam_square = (K2 == K), (Ksig == K)
            if not nv_square and not lam_square:
                Kc = ALG.Torre(d, nv.p, nv.q, (lam.p, lam.q, 0, 0))
                s_c = ALG.Elem(Kc, *(list(s.v) + [Fraction(0)] * 4))
                # ℚ(√d, √λ) se encaja en {1, √d, √nv, √d√nv, √λ, …}: el √λ
                # de Ksig es el TERCER generador de Kc, no el segundo
                ss_c = ALG.Elem(Kc, ss.p, ss.q, 0, 0, ss.r, ss.s, 0, 0)
                v_c = [PR._traslada(x, Kc) for x in v]
            elif not nv_square:
                Kc = K2
                s_c = s
                ss_c = PR._traslada(ss, Kc)
                v_c = [PR._traslada(x, Kc) for x in v]
            elif not lam_square:
                Kc = Ksig
                s_c = PR._traslada(s, Kc)
                ss_c = ss
                v_c = [PR._traslada(x, Kc) for x in v]
            else:
                Kc, s_c, ss_c, v_c = K, s, ss, v
            if s_c * s_c != PR._traslada(nv, Kc) or ss_c * ss_c != PR._traslada(lam, Kc):
                raise _error("DISCREPANT", "‖v‖² o σ² no cuadran en la torre")
            Av_c = [sum(ALG.Elem.racional(Kc, A[i][k]) * v_c[k] for k in range(n))
                    for i in range(m)]
            if dot(Av_c, Av_c, Kc) != (ss_c * ss_c) * (s_c * s_c):
                raise _error("DISCREPANT", "‖A·v‖² ≠ ‖v‖²·λ en la torre")
            u_c = [Av_c[i] / (s_c * ss_c) for i in range(m)]
            if dot(u_c, u_c, Kc) != ALG.Elem.racional(Kc, 1):
                raise _error("DISCREPANT", "UᵀU ≠ I en la torre")

            # -- salida: cada raíz se imprime en su torre de grado ≤ 4 ---------
            AvK = [sum(ALG.Elem.racional(K, A[i][k]) * v[k] for k in range(n))
                   for i in range(m)]
            v_ex = [PR._raiz_a_mx(PR._traslada(v[i], K2) / s, K2) for i in range(n)]
            u_ex = [(mx.Num(Fraction(0)) if not bool(AvK[i]) else
                     mx.Div(PR._raiz_a_mx(AvK[i], K), mx.Mul(s_ex, ss_ex)))
                    for i in range(m)]
            sig.append(mx.text(ss_ex))
            Vt.append([mx.text(x) for x in v_ex])
            Ut.append([mx.text(x) for x in u_ex])
            sig_n.append(ss_val)
            V_n.append([num_ex(x) for x in v_ex])
            U_n.append([num_ex(x) for x in u_ex])

    r = len(sig)
    for i in range(m):
        for k in range(n):
            val = sum(U_n[t][i] * sig_n[t] * V_n[t][k] for t in range(r))
            if abs(val - float(A[i][k])) > 1e-9:
                raise _error("DISCREPANT", "U·Σ·Vᵀ ≠ A")
    for X in (U_n, V_n):
        for a in range(r):
            for b in range(r):
                if abs(sum(x * y for x, y in zip(X[a], X[b])) - (1.0 if a == b else 0.0)) > 1e-9:
                    raise _error("DISCREPANT", "U o V no tienen columnas ortonormales")
    trace.verificacion("algebra.svd_sub",
                       f"AᵀA·V = V·Σ² y UᵀU = VᵀV = I exactos en la torre; "
                       f"U·Σ·Vᵀ = A numérico (r = {r})")
    return {"sigma": sig, "U": Ut, "V": Vt, "rango": r}


def matriz_proyeccion_columnas(M, trace: Trace | None = None) -> list[list[Fraction]]:
    """Matriz de proyección ortogonal sobre Col(M) mediante pseudoinversa: P = M · M⁺.
    Verifica idempotencia P² = P y simetría Pᵀ = P."""
    trace = trace if trace is not None else Trace()
    M = _a_frac(M)
    P_inv = pseudoinversa(M, trace)
    m = len(M)
    P = [[sum(M[i][k] * P_inv[k][j] for k in range(len(P_inv))) for j in range(m)] for i in range(m)]

    P2 = [[sum(P[i][k] * P[k][j] for k in range(m)) for j in range(m)] for i in range(m)]
    if any(P2[i][j] != P[i][j] for i in range(m) for j in range(m)):
        raise _error("INTERNAL", "el operador no es idempotente (P² ≠ P)")
    if any(P[i][j] != P[j][i] for i in range(m) for j in range(m)):
        raise _error("INTERNAL", "el proyector no es simétrico (Pᵀ ≠ P)")

    trace.regla("algebra.proyector_strang", "P = M·M⁺",
                why="Proyector ortogonal sobre el subespacio columna Col(M)")
    trace.verificacion("algebra.proyector_idemp", "P² = P y Pᵀ = P comprobado")
    return P


@dataclass
class SVDResultado:
    dimensiones: tuple[int, int]
    rango: int
    valores_singulares: list[float]
    U: list[list[float]]
    Sigma: list[list[float]]
    V: list[list[float]]

    def verificar_ortogonalidad(self) -> bool:
        m, n = self.dimensiones
        for i in range(m):
            for j in range(m):
                val = sum(self.U[k][i] * self.U[k][j] for k in range(m))
                esperado = 1.0 if i == j else 0.0
                if abs(val - esperado) > 1e-5:
                    return False
        for i in range(n):
            for j in range(n):
                val = sum(self.V[k][i] * self.V[k][j] for k in range(n))
                esperado = 1.0 if i == j else 0.0
                if abs(val - esperado) > 1e-5:
                    return False
        return True

    def verificar_reconstruccion(self, M) -> bool:
        m, n = self.dimensiones
        SigVt = [[sum(self.Sigma[i][k] * self.V[j][k] for k in range(n)) for j in range(n)] for i in range(m)]
        rec = [[sum(self.U[i][k] * SigVt[k][j] for k in range(m)) for j in range(n)] for i in range(m)]
        for i in range(m):
            for j in range(n):
                if abs(rec[i][j] - float(M[i][j])) > 1e-5:
                    return False
        return True

    def verificar_pseudoinversa(self, M) -> bool:
        m, n = self.dimensiones
        Sig_inv = [[0.0] * m for _ in range(n)]
        for k in range(self.rango):
            s = float(self.valores_singulares[k])
            if s > 1e-12:
                Sig_inv[k][k] = 1.0 / s
        SigUt = [[sum(Sig_inv[i][k] * self.U[j][k] for k in range(m)) for j in range(m)] for i in range(n)]
        M_plus = [[sum(self.V[i][k] * SigUt[k][j] for k in range(n)) for j in range(m)] for i in range(n)]
        MMp = [[sum(float(M[i][k]) * M_plus[k][j] for k in range(n)) for j in range(m)] for i in range(m)]
        recM = [[sum(MMp[i][k] * float(M[k][j]) for k in range(m)) for j in range(n)] for i in range(m)]
        for i in range(m):
            for j in range(n):
                if abs(recM[i][j] - float(M[i][j])) > 1e-5:
                    return False
        return True


def descomposicion_svd(M, trace: Trace | None = None) -> SVDResultado:
    """Descomposición en valores singulares completa M = U · Σ · Vᵀ para matriz rectangular m×n.
    U (m×m) y V (n×n) ortogonales completas; Σ (m×n) diagonal con valores singulares decrecientes.
    Comprueba ortogonalidad UᵀU = I, VᵀV = I, reconstrucción M = UΣVᵀ y pseudoinversa de Moore-Penrose."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    M = _a_frac(M)
    if not M or not M[0]:
        raise _error("BAD_INPUT", "matriz rectangular no vacía")
    m, n = len(M), len(M[0])

    AtA = [[sum(M[k][i] * M[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
    vals = autovalores(AtA, trace)
    vals_reales = []
    for v in vals:
        if isinstance(v, Fraction):
            vals_reales.append(float(v))
        else:
            from academic_core.domain.circuits.mathlab import mvexpr as mx
            vals_reales.append(float(mx.valor_real(v, {})))

    agrupados: dict[float, list[int]] = {}
    for idx, vr in enumerate(vals_reales):
        clave = round(vr, 7)
        agrupados.setdefault(clave, []).append(idx)

    V_cols: list[list[float]] = []
    sigmas: list[float] = []

    for clave in sorted(agrupados.keys(), reverse=True):
        indices = agrupados[clave]
        mult = len(indices)
        lam_val = vals[indices[0]]
        if isinstance(lam_val, Fraction):
            base_vecs = autovectores(AtA, lam_val)
        else:
            K = L.cuerpo("R")
            N_mat = [[float(AtA[i][j]) - (clave if i == j else 0.0) for j in range(n)] for i in range(n)]
            base_vecs = [[Fraction(round(x, 6)).limit_denominator(1000) for x in f]
                         for f in L.nucleo([[K.de(x) for x in f] for f in N_mat], K)]

        if len(base_vecs) > 1:
            base_vecs = gram_schmidt(base_vecs)
        
        for vec in base_vecs[:mult]:
            norma = math.sqrt(sum(float(x) ** 2 for x in vec))
            if norma > 0:
                V_cols.append([float(x) / norma for x in vec])
                s = math.sqrt(max(0.0, clave))
                sigmas.append(s)

    while len(V_cols) < n:
        for cand in [[1.0 if i == k else 0.0 for i in range(n)] for k in range(n)]:
            u = list(cand)
            for w in V_cols:
                proj = sum(u[k] * w[k] for k in range(n))
                u = [u[k] - proj * w[k] for k in range(n)]
            norma = math.sqrt(sum(x ** 2 for x in u))
            if norma > 1e-6:
                V_cols.append([x / norma for x in u])
                sigmas.append(0.0)
                break

    V = [[V_cols[j][i] for j in range(n)] for i in range(n)]

    r = sum(1 for s in sigmas if s > 1e-8)
    U_cols: list[list[float]] = []
    for i in range(r):
        si = sigmas[i]
        vi = [V_cols[i][k] for k in range(n)]
        Mvi = [sum(float(M[j][k]) * vi[k] for k in range(n)) for j in range(m)]
        U_cols.append([x / si for x in Mvi])

    Mt = [[M[j][i] for j in range(m)] for i in range(n)]
    K = L.cuerpo("Q")
    nul_Mt = L.nucleo([[K.de(x) for x in fila] for fila in Mt], K)
    if nul_Mt:
        orto_Mt = gram_schmidt(nul_Mt)
        for vec in orto_Mt:
            norma = math.sqrt(sum(float(x) ** 2 for x in vec))
            if norma > 0:
                U_cols.append([float(x) / norma for x in vec])

    while len(U_cols) < m:
        for cand in [[1.0 if i == k else 0.0 for i in range(m)] for k in range(m)]:
            u = list(cand)
            for w in U_cols:
                proj = sum(u[k] * w[k] for k in range(m))
                u = [u[k] - proj * w[k] for k in range(m)]
            norma = math.sqrt(sum(x ** 2 for x in u))
            if norma > 1e-6:
                U_cols.append([x / norma for x in u])
                break

    U = [[U_cols[j][i] for j in range(m)] for i in range(m)]

    Sigma = [[0.0] * n for _ in range(m)]
    for i in range(r):
        Sigma[i][i] = sigmas[i]

    res = SVDResultado(
        dimensiones=(m, n),
        rango=r,
        valores_singulares=sigmas[:r],
        U=U,
        Sigma=Sigma,
        V=V
    )

    if not res.verificar_ortogonalidad():
        raise _error("INTERNAL", "U o V no son matrices ortogonales")
    if not res.verificar_reconstruccion(M):
        raise _error("INTERNAL", "reconstrucción SVD M ≠ U·Σ·Vᵀ")

    trace.regla("algebra.svd", f"M = U·Σ·Vᵀ con rango {r}, σ = {[round(s, 4) for s in sigmas[:r]]}",
                why="Descomposición en valores singulares: V autovectores de MᵀM, U completada con Nul(Mᵀ)")
    trace.verificacion("algebra.svd_verif", "UᵀU = I_m, VᵀV = I_n y M = U·Σ·Vᵀ comprobado")
    return res


# ---------------------------------------------------------------------------
# espectro no racional y matrices defectivas: ℚ(α) exacto y forma de Jordan
# ---------------------------------------------------------------------------


def _p_divmod(a: list[Fraction], b: list[Fraction]):
    from academic_core.domain.circuits.mathlab import raices as RZ

    return RZ._divmod(a, b)


def _p_recorta(p: list[Fraction]) -> list[Fraction]:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def _p_mul(a, b):
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _p_gcd(a, b):
    a, b = _p_recorta(a), _p_recorta(b)
    while any(b):
        _, r = _p_divmod(a, b)
        a, b = b, _p_recorta(r) if r else [Fraction(0)]
    return [c / a[-1] for c in a]


class Extension:
    """ℚ(α) = ℚ[x]/(q) con q mónico irreducible; elementos = tuplas de grado < d.
    Se usa como cuerpo del motor lineal (núcleo exacto de A − αI)."""

    nombre = "ℚ(α)"

    def __init__(self, q: list[Fraction]):
        self.q = [c / q[-1] for c in q]
        self.d = len(q) - 1

    def de(self, valor):
        return self._red([Fraction(valor)])

    def cero(self):
        return self._red([Fraction(0)])

    def uno(self):
        return self._red([Fraction(1)])

    def alfa(self):
        return self._red([Fraction(0), Fraction(1)])

    def _red(self, p):
        p = list(p)
        for k in range(len(p) - 1, self.d - 1, -1):
            c = p[k]
            if c:
                for i in range(self.d + 1):
                    p[k - self.d + i] -= c * self.q[i]
        p = (p + [Fraction(0)] * self.d)[:self.d]
        return tuple(p)

    def suma(self, a, b):
        return tuple(x + y for x, y in zip(a, b))

    def resta(self, a, b):
        return tuple(x - y for x, y in zip(a, b))

    def mul(self, a, b):
        return self._red(_p_mul(list(a), list(b)))

    def inv(self, a):
        # Euclides extendido: s·a + t·q = 1
        r0, r1 = list(self.q), _p_recorta(list(a))
        s0, s1 = [Fraction(0)], [Fraction(1)]
        while _p_recorta(r1) != [Fraction(0)] and len(_p_recorta(r1)) > 1:
            cociente, resto = _p_divmod(r0, r1)
            resto = _p_recorta(resto) if resto else [Fraction(0)]
            r0, r1 = r1, resto
            prod = _p_mul(cociente, s1)
            s0, s1 = s1, [x - y for x, y in zip(
                s0 + [Fraction(0)] * (len(prod) - len(s0)), prod + [Fraction(0)] * (len(s0) - len(prod)))]
        c = _p_recorta(r1)[0]
        if c == 0:
            raise ZeroDivisionError("no invertible en ℚ(α)")
        return self._red([x / c for x in s1])

    def es_cero(self, a) -> bool:
        return all(x == 0 for x in a)

    def igual(self, a, b) -> bool:
        return a == b

    def preparar(self, M) -> None:
        pass

    def elegir_pivote(self, M, desde: int, c: int):
        return next((i for i in range(desde, len(M)) if not self.es_cero(M[i][c])), None)

    def texto(self, a) -> str:
        return _texto_en_alfa(a)


def _texto_en_alfa(a, nombre: str = "λ") -> str:
    partes = []
    for k, c in enumerate(a):
        if c == 0:
            continue
        pot = "" if k == 0 else nombre if k == 1 else f"{nombre}^{k}"
        if not pot:
            partes.append(str(c))
        elif c == 1:
            partes.append(pot)
        elif c == -1:
            partes.append("-" + pot)
        else:
            partes.append(f"{c}·{pot}")
    return " + ".join(partes).replace("+ -", "- ") or "0"


def factores_irreducibles(p: list[Fraction]) -> list[tuple[list[Fraction], int]]:
    """p ∈ ℚ[λ] = c·∏ qᵢ^mᵢ con qᵢ mónicos irreducibles. Racionales por Ruffini; el
    resto se parte libre de cuadrados (mcd con p′) y cada parte se trocea probando
    productos de sus raíces numéricas: un factor solo se acepta si DIVIDE
    exactamente (con coeficientes racionales) — nunca por aproximación."""
    p = _p_recorta([Fraction(c) for c in p])
    racionales, resto = _quitar_racionales(p)
    salida: dict[tuple, int] = {}
    for r in racionales:
        clave = (-r, Fraction(1))
        salida[clave] = salida.get(clave, 0) + 1
    resto = _p_recorta(resto)
    if len(resto) <= 1:
        return [(list(k), m) for k, m in salida.items()]
    resto = [c / resto[-1] for c in resto]
    der = [k * resto[k] for k in range(1, len(resto))]
    g = _p_gcd(resto, der)
    libre = _p_recorta(_p_divmod(resto, g)[0]) if len(g) > 1 else resto
    for q in _trocea(libre):
        m, actual = 0, resto
        while True:
            cociente, r = _p_divmod(actual, q)
            if r and any(_p_recorta(r)):
                break
            m, actual = m + 1, _p_recorta(cociente)
            if len(actual) <= 1:
                break
        salida[tuple(q)] = salida.get(tuple(q), 0) + m
    return [(list(k), m) for k, m in salida.items()]


def _trocea(p: list[Fraction]) -> list[list[Fraction]]:
    """p mónico libre de cuadrados sin raíces racionales → factores irreducibles."""
    import itertools

    p = [c / p[-1] for c in p]
    n = len(p) - 1
    if n <= 3:
        return [p]
    raices = _raices_complejas(p)
    for k in range(2, n // 2 + 1):
        for sub in itertools.combinations(range(n), k):
            poli = [complex(1)]
            for i in sub:
                poli = [a - raices[i] * b for a, b in
                        zip([0j] + poli, poli + [0j])]
            if any(abs(c.imag) > 1e-7 for c in poli):
                continue
            cand = [Fraction(c.real).limit_denominator(10 ** 6) for c in poli]
            cociente, resto = _p_divmod(p, cand)
            if resto and any(_p_recorta(resto)):
                continue
            return _trocea(cand) + _trocea(_p_recorta(cociente))
    return [p]


def _raices_complejas(p: list[Fraction]) -> list[complex]:
    coefs = [float(c) for c in p]
    n = len(coefs) - 1
    z = [complex(0.4, 0.9) ** k for k in range(n)]

    def ev(x):
        t = 0j
        for c in reversed(coefs):
            t = t * x + c
        return t
    for _ in range(3000):
        nuevo = []
        for i, zi in enumerate(z):
            den = 1 + 0j
            for j, zj in enumerate(z):
                if i != j:
                    den *= zi - zj
            nuevo.append(zi - ev(zi) / den if den != 0 else zi + 1e-9)
        listo = max(abs(a - b) for a, b in zip(nuevo, z)) < 1e-15
        z = nuevo
        if listo:
            break
    return z


def _matriz_menos(A, lam, K):
    n = len(A)
    return [[K.resta(K.de(A[i][j]), lam) if i == j else K.de(A[i][j]) for j in range(n)]
            for i in range(n)]


def _mat_mul(X, Y, K):
    n, m, p = len(X), len(Y), len(Y[0])
    out = []
    for i in range(n):
        fila = []
        for j in range(p):
            t = K.cero()
            for k in range(m):
                t = K.suma(t, K.mul(X[i][k], Y[k][j]))
            fila.append(t)
        out.append(fila)
    return out


def _cadenas(A, lam, m: int, K, trace) -> list[list]:
    """Cadenas de Jordan de λ (multiplicidad algebraica m) sobre K: listas
    [N^{k−1}v, …, Nv, v] con N = A − λI."""
    from academic_core.domain.circuits.mathlab import lineal as L

    n = len(A)
    N = _matriz_menos(A, lam, K)
    potencias = [None, N]
    nucleos = [[], L.nucleo([list(f) for f in N], K, Trace())]
    while len(nucleos[-1]) < m:
        potencias.append(_mat_mul(potencias[-1], N, K))
        nucleos.append(L.nucleo([list(f) for f in potencias[-1]], K, Trace()))
        if len(potencias) > n + 1:
            raise _error("INTERNAL", "la cadena de núcleos no se estabiliza")
    s = len(nucleos) - 1
    cadenas: list[list] = []

    def rango(vs):
        if not vs:
            return 0
        return L.rango([list(v) for v in vs], K, Trace())

    for k in range(s, 0, -1):
        cubiertos = list(nucleos[k - 1])
        for c in cadenas:
            if len(c) > k:
                cubiertos.append(c[k - 1])
        r = rango(cubiertos)
        for v in nucleos[k]:
            if rango(cubiertos + [v]) > r:
                cadena = [v]
                for _ in range(k - 1):
                    cadena.insert(0, [_dot_k(f, cadena[0], K) for f in N])
                cadenas.append(cadena)
                cubiertos.append(v)
                r += 1
    if sum(len(c) for c in cadenas) != m:
        raise _error("INTERNAL", "las cadenas de Jordan no suman la multiplicidad")
    return cadenas


def _dot_k(f, v, K):
    t = K.cero()
    for a, b in zip(f, v):
        t = K.suma(t, K.mul(a, b))
    return t


@dataclass
class Bloque:
    valor: str          # texto del autovalor
    tamano: int
    veces: int = 1      # un bloque «genérico» por cada raíz de un factor de grado ≥ 3


@dataclass
class Descomposicion:
    """A = P·J·P⁻¹: J diagonal si diagonaliza; columnas de P como textos."""

    diagonaliza: bool
    bloques: list
    columnas: list      # textos de cada columna de P (mismo orden que los bloques)
    sobre: str          # «ℚ», «ℝ» o «ℂ»
    notas: list

    def texto(self) -> str:
        if self.diagonaliza:
            vals = [b.valor + (f" (×{b.veces})" if b.veces > 1 else "") for b in self.bloques]
            t = f"D = diag({', '.join(vals)})"
        else:
            t = "no diagonaliza; forma de Jordan J = " + " ⊕ ".join(
                (f"J{b.tamano}({b.valor})" if b.tamano > 1 else f"({b.valor})")
                + (f" (×{b.veces})" if b.veces > 1 else "")
                for b in self.bloques)
        t += "; P = [" + " | ".join(self.columnas) + "]"
        if self.sobre != "ℚ":
            t += f" (sobre {self.sobre})"
        if self.notas:
            t += "; " + "; ".join(self.notas)
        return t


def _raices_cuadratica(q):
    """q = λ² + bλ + c mónico: raíces a ± b′√D (a, b′ ∈ ℚ, D libre de cuadrados)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    c, b = q[0], q[1]
    disc = b * b - 4 * c
    k, libre = RZ._raiz_simplificada(abs(disc))
    D = libre if disc > 0 else -libre
    return [(-b / 2, k / 2, D), (-b / 2, -k / 2, D)]


def _en_raiz(a, raiz):
    """Σ cₖαᵏ evaluado en α = r + s√D: (x, y) con x + y√D."""
    r, s, D = raiz
    x, y = Fraction(0), Fraction(0)
    px, py = Fraction(1), Fraction(0)
    for c in a:
        x += c * px
        y += c * py
        px, py = px * r + py * s * D, px * s + py * r
    return x, y


def _texto_cuad(x, y, D) -> str:
    if y == 0:
        return str(x)
    rad = f"√{abs(D)}" if abs(D) != 1 else ""
    unidad = (rad + ("·i" if rad else "i")) if D < 0 else rad
    mag = abs(y)
    coef = "" if mag == 1 else f"{mag}·"
    if D > 0 and mag != 1 and mag.denominator != 1:
        coef = f"({mag})·"
    cuerpo = coef + unidad
    if x == 0:
        return ("-" if y < 0 else "") + cuerpo
    return f"{x} {'-' if y < 0 else '+'} {cuerpo}"


def descomponer(A, trace: Trace | None = None) -> Descomposicion:
    """Diagonalización exacta sobre ℚ, ℝ o ℂ (autovalores en ℚ(√D)) o, si no
    diagonaliza, la forma de Jordan con su base de cadenas; A·P = P·J comprobado
    exactamente en el cuerpo ℚ(α) de cada factor irreducible."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A = _a_frac(A)
    n = _cuadrada(A)
    coefs = polinomio_caracteristico(A, trace)
    factores = factores_irreducibles(coefs)
    trace.regla("algebra.factores", "p(λ) = " + " · ".join(
        f"({_texto_poli(q)})" + (f"^{m}" if m > 1 else "") for q, m in factores),
        why="Ruffini para las raíces racionales; el resto, en factores irreducibles "
            "sobre ℚ comprobados por división exacta")
    bloques, columnas, notas = [], [], []
    sobre = "ℚ"
    diagonaliza = True
    for q, m in sorted(factores, key=lambda t: (len(t[0]), [float(c) for c in t[0]])):
        d = len(q) - 1
        K = L.cuerpo("Q") if d == 1 else Extension(q)
        lam = K.de(-q[0]) if d == 1 else K.alfa()
        cadenas = _cadenas(A, lam, m, K, trace)
        if any(len(c) > 1 for c in cadenas):
            diagonaliza = False
        # comprobación exacta en K: A·v₁ = λv₁ y A·vₖ = λvₖ + vₖ₋₁
        for c in cadenas:
            for i, v in enumerate(c):
                Av = [_dot_k([K.de(x) for x in f], v, K) for f in A]
                esperado = [K.mul(lam, x) for x in v]
                if i:
                    esperado = [K.suma(a, b) for a, b in zip(esperado, c[i - 1])]
                if any(not K.igual(a, b) for a, b in zip(Av, esperado)):
                    raise _error("INTERNAL", "A·P ≠ P·J en ℚ(α)")
        if d == 1:
            val = str(-q[0])
            for c in cadenas:
                bloques.append(Bloque(val, len(c)))
                columnas.extend("(" + ", ".join(str(x) for x in v) + ")" for v in c)
        elif d == 2:
            for raiz in _raices_cuadratica(q):
                if raiz[2] < 0:
                    sobre = "ℂ"
                elif sobre == "ℚ":
                    sobre = "ℝ"
                val = _texto_cuad(raiz[0], raiz[1], raiz[2])
                for c in cadenas:
                    bloques.append(Bloque(val, len(c)))
                    columnas.extend("(" + ", ".join(
                        _texto_cuad(*_en_raiz(x, raiz), raiz[2]) for x in v) + ")" for v in c)
        else:
            sobre = "ℂ" if any(abs(z.imag) > 1e-9 for z in _raices_complejas(q)) else (
                "ℝ" if sobre == "ℚ" else sobre)
            texto_q = _texto_poli(q)
            notas.append(f"λ recorre las {d} raíces de {texto_q} = 0 (sin radicales "
                         "sencillos: se dejan en función de λ)")
            for c in cadenas:
                bloques.append(Bloque(f"λ [{texto_q} = 0]", len(c), d))
                columnas.extend("(" + ", ".join(_texto_en_alfa(x) for x in v) + ")" for v in c)
    if sum(b.tamano * b.veces for b in bloques) != n:
        raise _error("INTERNAL", "los bloques no suman n")
    trace.regla("algebra.jordan" if not diagonaliza else "algebra.diagonalizar",
                ("A diagonaliza" if diagonaliza else
                 "A no diagonaliza: alguna multiplicidad geométrica < algebraica") +
                f" sobre {sobre}",
                why="núcleos de (A − λI)ᵏ exactos en ℚ(λ); cada cadena v, Nv, … da un "
                    "bloque de Jordan")
    trace.verificacion("algebra.jordan_sub", "A·P = P·J comprobado exactamente en ℚ(λ) "
                       "(A·v₁ = λv₁, A·vₖ = λvₖ + vₖ₋₁)")
    return Descomposicion(diagonaliza, bloques, columnas, sobre, notas)


def indice_nilpotencia(M, trace: Trace | None = None) -> int | None:
    """Índice de nilpotencia k de una matriz cuadrada M (mínimo k tal que M^k = 0, k <= n).
    Devuelve None si M no es nilpotente."""
    from academic_core.domain.circuits.mathlab import espacios as EV

    trace = trace if trace is not None else Trace()
    bandera = EV.nucleos_iterados(M, trace)
    n = len(M)
    if len(bandera[-1]) == n:
        return len(bandera)
    return None


@dataclass(frozen=True)
class ConicaResultado:
    tipo: str               # "elipse", "hiperbola", "parabola", "rectas_secantes", "rectas_paralelas", "punto", "vacia"
    degenerada: bool        # True si I3 == 0
    I1: Fraction
    I2: Fraction
    I3: Fraction
    centro: list[Fraction] | None
    autovalores: list
    ejes_principales: list[list[Fraction]]
    ecuacion_reducida: str
    sello: str = "verificado"


def clasificar_conica(
    A_coef, B_coef, C_coef, D_coef, E_coef, F_coef,
    trace: Trace | None = None
) -> ConicaResultado:
    """Clasificación afín y métrica de la cónica general en ℝ²:
    Ax² + 2Bxy + Cy² + 2Dx + 2Ey + F = 0.
    Calcula:
    1. Invariantes métricos: I₁ = tr(A₃₃), I₂ = det(A₃₃), I₃ = det(M).
    2. Centro de la cónica si I₂ ≠ 0.
    3. Autovalores y ejes principales de A₃₃.
    4. Ecuación reducida normalizada.
    Doble vía: Invariantes métricos vs Diagonalización explícita y traslación."""
    trace = trace if trace is not None else Trace()
    A, B, C = Fraction(str(A_coef)), Fraction(str(B_coef)), Fraction(str(C_coef))
    D, E, F = Fraction(str(D_coef)), Fraction(str(E_coef)), Fraction(str(F_coef))

    A33 = [
        [A, B],
        [B, C],
    ]

    I1 = A + C
    I2 = A * C - B * B
    I3 = (
        A * (C * F - E * E)
        - B * (B * F - E * D)
        + D * (B * E - C * D)
    )

    trace.regla("conica.invariantes",
                f"I₁ = tr(A₃₃) = {I1}, I₂ = det(A₃₃) = {I2}, I₃ = det(M) = {I3}",
                why="los invariantes ortogonales caracterizan unívocamente la cónica euclídea")

    degenerada = (I3 == 0)
    centro: list[Fraction] | None = None
    ejes: list[list[Fraction]] = []
    autovs = autovalores(A33, trace)

    if I2 != 0:
        # Cónica con centro único: A33 * [x0, y0]^T = -[D, E]^T
        x0 = (-D * C - (-E) * B) / I2
        y0 = (A * (-E) - B * (-D)) / I2
        centro = [x0, y0]
        trace.regla("conica.centro", f"Centro C = ({x0}, {y0})",
                    why="resolución exacta de gradiente = 0: A₃₃·X₀ + [D, E]ᵀ = 0")

        # Comprobación de traslación (Camino Dual): F' = D·x0 + E·y0 + F == I3 / I2
        F_prima = D * x0 + E * y0 + F
        if F_prima != I3 / I2:
            raise _error("INTERNAL", "discrepancia en término independiente: F' ≠ I₃/I₂")
        trace.verificacion("conica.termino_independiente", f"F' = D·x₀ + E·y₀ + F = {F_prima} == I₃/I₂ comprobado")

        if I2 > 0:
            if degenerada:
                tipo = "punto"
            elif (I1 * I3) < 0:
                tipo = "elipse"
            else:
                tipo = "vacia"
        else:
            tipo = "rectas_secantes" if degenerada else "hiperbola"

        l1, l2 = autovs[0], autovs[1]
        ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + {I3 / I2} = 0"

        for lam in set(autovs):
            try:
                base_propia = autovectores(A33, lam, trace)
                for v in base_propia:
                    ejes.append([Fraction(x) for x in v])
            except Exception:
                pass
    else:
        centro = None
        if not degenerada:
            tipo = "parabola"
            ecuacion_red = "Y^2 = 2*p*X con p^2 = -I₃ / I₁^3"
        else:
            tipo = "rectas_paralelas"
            ecuacion_red = "rectas paralelas o coincidentes"

    return ConicaResultado(
        tipo=tipo,
        degenerada=degenerada,
        I1=I1,
        I2=I2,
        I3=I3,
        centro=centro,
        autovalores=autovs,
        ejes_principales=ejes,
        ecuacion_reducida=ecuacion_red,
    )


@dataclass(frozen=True)
class CuadricaResultado:
    tipo: str               # "elipsoide", "esfera", "hiperboloide_1_hoja", "hiperboloide_2_hojas",
                            # "cono", "paraboloide_eliptico", "paraboloide_hiperbolico",
                            # "cilindro_eliptico", "cilindro_hiperbolico", "cilindro_parabolico",
                            # "planos_secantes", "planos_paralelos", "punto", "vacia"
    degenerada: bool        # True si I4 == 0 (cono, cilindro con base degenerada, planos, punto)
    I1: Fraction            # tr(A44)
    I2: Fraction            # suma menores 2x2 principales de A44
    I3: Fraction            # det(A44)
    I4: Fraction            # det(M)
    centro: list[Fraction] | None
    autovalores: list
    direcciones_principales: list[list[Fraction]]
    ecuacion_reducida: str
    sello: str = "verificado"


def clasificar_cuadrica(
    *args,
    trace: Trace | None = None,
    **kwargs
) -> CuadricaResultado:
    """Clasificación afín y métrica de la cuádrica general en ℝ³:
    Ax² + By² + Cz² + 2Dxy + 2Exz + 2Fyz + 2Gx + 2Hy + 2Iz + J = 0.

    Acepta:
    - O bien los 10 coeficientes ordenados: (A, B, C, D, E, F, G, H, I, J)
    - O bien la matriz afín 4×4 simétrica M.

    Calcula:
    1. Invariantes métricos: I₁ = tr(A₄₄), I₂ = suma menores 2×2, I₃ = det(A₄₄), I₄ = det(M).
    2. Centro de la cuádrica si I₃ ≠ 0.
    3. Autovalores y direcciones principales ortogonales de A₄₄.
    4. Ecuación reducida normalizada.

    Doble vía: Invariantes métricos euclídeos vs Diagonalización espectral y traslación exacta."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()

    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        mat = args[0]
        if len(mat) != 4 or any(len(row) != 4 for row in mat):
            raise _error("BAD_INPUT", "la matriz de la cuádrica debe ser 4×4")
        for i in range(4):
            for j in range(4):
                if Fraction(str(mat[i][j])) != Fraction(str(mat[j][i])):
                    raise _error("NOT_SYMMETRIC", f"la matriz M de la cuádrica debe ser simétrica (M[{i}][{j}] ≠ M[{j}][{i}])")
        A, D, E, G = [Fraction(str(x)) for x in mat[0]]
        _, B, F, H = [Fraction(str(x)) for x in mat[1]]
        _, _, C, I = [Fraction(str(x)) for x in mat[2]]
        _, _, _, J = [Fraction(str(x)) for x in mat[3]]
    elif len(args) == 10:
        A, B, C, D, E, F, G, H, I, J = [Fraction(str(x)) for x in args]
    elif "M" in kwargs:
        mat = kwargs["M"]
        if len(mat) != 4 or any(len(row) != 4 for row in mat):
            raise _error("BAD_INPUT", "la matriz de la cuádrica debe ser 4×4")
        for i in range(4):
            for j in range(4):
                if Fraction(str(mat[i][j])) != Fraction(str(mat[j][i])):
                    raise _error("NOT_SYMMETRIC", f"la matriz M de la cuádrica debe ser simétrica (M[{i}][{j}] ≠ M[{j}][{i}])")
        A, D, E, G = [Fraction(str(x)) for x in mat[0]]
        _, B, F, H = [Fraction(str(x)) for x in mat[1]]
        _, _, C, I = [Fraction(str(x)) for x in mat[2]]
        _, _, _, J = [Fraction(str(x)) for x in mat[3]]
    elif all(k in kwargs for k in ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J")):
        A = Fraction(str(kwargs["A"]))
        B = Fraction(str(kwargs["B"]))
        C = Fraction(str(kwargs["C"]))
        D = Fraction(str(kwargs["D"]))
        E = Fraction(str(kwargs["E"]))
        F = Fraction(str(kwargs["F"]))
        G = Fraction(str(kwargs["G"]))
        H = Fraction(str(kwargs["H"]))
        I = Fraction(str(kwargs["I"]))
        J = Fraction(str(kwargs["J"]))
    else:
        raise _error("BAD_INPUT", "clasificar_cuadrica requiere 10 coeficientes (A..J) o matriz simétrica 4×4 M")

    A44 = [
        [A, D, E],
        [D, B, F],
        [E, F, C],
    ]
    M = [
        [A, D, E, G],
        [D, B, F, H],
        [E, F, C, I],
        [G, H, I, J],
    ]

    def _det3(m):
        return (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
        )

    I1 = A + B + C
    I2 = (A * B - D * D) + (A * C - E * E) + (B * C - F * F)
    I3 = _det3(A44)
    I4 = _det_frac(M)

    trace.regla("cuadrica.invariantes",
                f"I₁ = {I1}, I₂ = {I2}, I₃ = {I3}, I₄ = {I4}",
                why="los invariantes ortogonales caracterizan unívocamente la clase métrica de la cuádrica")

    degenerada = (I4 == 0)
    centro: list[Fraction] | None = None
    direcciones: list[list[Fraction]] = []
    autovs = autovalores(A44, trace)

    # Direcciones principales ortogonales
    vistos = set()
    for lam in autovs:
        if lam in vistos:
            continue
        vistos.add(lam)
        if isinstance(lam, Fraction):
            try:
                base_propia = autovectores(A44, lam, trace)
                if len(base_propia) > 1:
                    base_propia = gram_schmidt(base_propia)
                for v in base_propia:
                    direcciones.append([Fraction(x) for x in v])
            except Exception:
                pass

    if len(direcciones) == 3:
        for i in range(3):
            for j in range(i + 1, 3):
                prod = sum(direcciones[i][k] * direcciones[j][k] for k in range(3))
                if prod != 0:
                    raise _error("INTERNAL", f"direcciones principales {i} y {j} no son ortogonales")
        trace.verificacion("cuadrica.direcciones_ortogonales",
                           "direcciones principales mutuamente ortogonales comprobadas")

    if I3 != 0:
        # Cuádrica con centro único: A44 * [x0, y0, z0]^T = -[G, H, I]^T
        mx = [[-G, D, E], [-H, B, F], [-I, F, C]]
        my = [[A, -G, E], [D, -H, F], [E, -I, C]]
        mz = [[A, D, -G], [D, B, -H], [E, F, -I]]
        x0 = _det3(mx) / I3
        y0 = _det3(my) / I3
        z0 = _det3(mz) / I3
        centro = [x0, y0, z0]
        trace.regla("cuadrica.centro", f"Centro C = ({x0}, {y0}, {z0})",
                    why="resolución exacta del gradiente nulo: A₄₄·X₀ + [G, H, I]ᵀ = 0")

        # Comprobación de traslación (Camino Dual): J' = G·x0 + H·y0 + I·z0 + J == I4 / I3
        J_prima = G * x0 + H * y0 + I * z0 + J
        if J_prima != I4 / I3:
            raise _error("INTERNAL", "discrepancia en término independiente: J' ≠ I₄/I₃")
        trace.verificacion("cuadrica.termino_independiente",
                           f"J' = G·x₀ + H·y₀ + I·z₀ + J = {J_prima} == I₄/I₃ comprobado")

        l1, l2, l3 = autovs[0], autovs[1], autovs[2]

        if degenerada:
            signos = [1 if _float(v) > 0 else (-1 if _float(v) < 0 else 0) for v in autovs]
            if all(s > 0 for s in signos) or all(s < 0 for s in signos):
                tipo = "punto"
            else:
                tipo = "cono"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + {texto_autovalor(l3)}*Z^2 = 0"
        else:
            q1 = -_float(l1) / float(J_prima)
            q2 = -_float(l2) / float(J_prima)
            q3 = -_float(l3) / float(J_prima)
            positivos = sum(1 for q in (q1, q2, q3) if q > 0)

            if positivos == 3:
                if l1 == l2 == l3:
                    tipo = "esfera"
                else:
                    tipo = "elipsoide"
            elif positivos == 0:
                tipo = "vacia"
            elif positivos == 2:
                tipo = "hiperboloide_1_hoja"
            elif positivos == 1:
                tipo = "hiperboloide_2_hojas"
            else:
                tipo = "cuadrica_con_centro"

            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + {texto_autovalor(l3)}*Z^2 + {J_prima} = 0"

    elif I2 != 0:
        centro = None
        no_nulos = [v for v in autovs if _float(v) != 0]
        l1 = no_nulos[0] if len(no_nulos) > 0 else Fraction(0)
        l2 = no_nulos[1] if len(no_nulos) > 1 else Fraction(0)

        if not degenerada:
            if I2 > 0:
                tipo = "paraboloide_eliptico"
            else:
                tipo = "paraboloide_hiperbolico"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + 2*p*Z = 0 con p² = -I₄ / I₂"
        else:
            if I2 > 0:
                tipo = "cilindro_eliptico"
            else:
                tipo = "cilindro_hiperbolico"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + C' = 0"
    else:
        centro = None
        no_nulos = [v for v in autovs if _float(v) != 0]
        l1 = no_nulos[0] if len(no_nulos) > 0 else Fraction(0)
        K = L.cuerpo("Q")
        r_M = L.rango([[K.de(x) for x in fila] for fila in M], K)
        if r_M >= 3:
            tipo = "cilindro_parabolico"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + 2*p*Y = 0"
        elif r_M == 2 or r_M == 1:
            tipo = "planos_paralelos"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + C' = 0"
        else:
            tipo = "degenerada"
            ecuacion_red = "sin terminos cuadraticos"

    return CuadricaResultado(
        tipo=tipo,
        degenerada=degenerada,
        I1=I1,
        I2=I2,
        I3=I3,
        I4=I4,
        centro=centro,
        autovalores=autovs,
        direcciones_principales=direcciones,
        ecuacion_reducida=ecuacion_red,
    )


def potencia_simbolica(A, trace=None):
    """Calcula la potencia simbólica A^n para exponente natural n (vía matrices_avanzadas)."""
    from academic_core.domain.circuits.mathlab import matrices_avanzadas as MA
    return MA.potencia_simbolica(A, trace=trace)




# ---------------------------------------------------------------------------
# curvas de nivel f(x, y) = k de un polinomio de grado 2 (auditoría 2026-12-07)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CurvasNivel:
    forma_canonica: str          # f = A(x − x₀)² + C(y − y₀)² + m  (B = 0) o con la rotación
    centro: list[Fraction]
    valor_centro: Fraction       # m = f(x₀, y₀)
    familias: list[tuple[str, str]]   # (condición sobre k, tipo de curva)
    radio: str | None            # √((k − m)/A) cuando son circunferencias
    conica: "ConicaResultado"


def curvas_nivel(f: str, variables=("x", "y"), k: str = "k",
                 trace: Trace | None = None) -> CurvasNivel:
    """Las curvas f(x, y) = k de un polinomio de grado 2 con centro (I₂ ≠ 0):
    completa cuadrados (exacto), da el centro, el valor m = f(centro), el tipo de
    curva según k y, si son circunferencias, el radio. La forma canónica se
    comprueba como identidad de polinomios exacta. Sin centro (familias
    parabólicas) se declara no soportado."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab import poly as P
    from academic_core.domain.circuits.mathlab import sistemas as SI

    trace = trace if trace is not None else Trace()
    x, y = (str(v) for v in variables)
    e = mx.parse(str(f))
    libres = mx.variables(e) - {x, y}
    if libres:
        raise _error("BAD_INPUT", f"letras sin valor en f: {', '.join(sorted(libres))}")
    try:
        p = SI._a_exp(P.as_poly(e), [x, y])
    except (ValidationError, UnsupportedError) as exc:
        raise _no(f"f no es un polinomio en {x}, {y}: {exc}") from None
    if any(sum(m) > 2 for m in p) or not any(sum(m) == 2 for m in p):
        raise _no("f no es un polinomio de grado exactamente 2: sus curvas de nivel no son "
                  "cónicas")
    c = lambda i, j: p.get((i, j), Fraction(0))  # noqa: E731
    A, B, C_ = c(2, 0), c(1, 1) / 2, c(0, 2)
    D, E, F0 = c(1, 0) / 2, c(0, 1) / 2, c(0, 0)
    trace.regla("nivel.coeficientes", f"f = {A}{x}² + {2 * B}{x}{y} + {C_}{y}² + {2 * D}{x} + "
                                      f"{2 * E}{y} + {F0}",
                why="f = k es la cónica A x² + 2B xy + C y² + 2D x + 2E y + (F − k) = 0: "
                    "solo el término independiente depende de k")
    con = clasificar_conica(A, B, C_, D, E, F0, trace=trace)
    if con.centro is None:
        raise _no("las curvas de nivel no tienen centro (I₂ = 0, familia parabólica): "
                  "la forma canónica por completación de cuadrados no está implementada")
    x0, y0 = con.centro
    m = A * x0 ** 2 + 2 * B * x0 * y0 + C_ * y0 ** 2 + 2 * D * x0 + 2 * E * y0 + F0

    def _t(v: Fraction) -> str:
        return f"({v})" if v.denominator != 1 or v < 0 else str(v)

    def _desp(var: str, v: Fraction) -> str:
        return var if v == 0 else (f"({var} - {_t(v)})" if v > 0 else f"({var} + {_t(-v)})")

    X, Y = _desp(x, x0), _desp(y, y0)
    canon = ""
    for coef, cuerpo in ((A, f"{X}^2"), (2 * B, f"{X}*{Y}"), (C_, f"{Y}^2"), (m, "")):
        if coef == 0:
            continue
        mag = abs(coef)
        termino = (str(mag) if not cuerpo else
                   cuerpo if mag == 1 else
                   f"{mag}*{cuerpo}" if mag.denominator == 1 else f"({mag})*{cuerpo}")
        canon += (("-" if coef < 0 else "") + termino if not canon else
                  (" - " if coef < 0 else " + ") + termino)
    dif = P.as_poly(mx.Sub(mx.parse(canon), e))
    if any(cf != 0 for cf in dif.values()):
        raise _error("DISCREPANT", f"la forma canónica {canon} no coincide con f")
    trace.regla("nivel.cuadrados", f"f = {canon}",
                why="completar cuadrados es trasladar al centro, donde se anula el gradiente; "
                    "el término que queda es m = f(centro)")
    trace.verificacion("nivel.identidad", "f − (forma canónica) = 0 como polinomio (exacto)")
    I2 = A * C_ - B * B
    circ = A == C_ and B == 0
    radio = None
    if I2 > 0:
        pos = A > 0
        mayor, menor = (">", "<") if pos else ("<", ">")
        nombre = "circunferencias" if circ else "elipses"
        familias = [(f"{k} {mayor} {m}", nombre), (f"{k} = {m}", f"el punto ({x0}, {y0})"),
                    (f"{k} {menor} {m}", "vacío")]
        if circ:
            dentro = f"{k} - {m}" if m > 0 else (f"{k} + {-m}" if m < 0 else k)
            radio = f"sqrt({dentro})" if A == 1 else f"sqrt(({dentro})/{_t(A)})"
            rv = mx.valor_real(mx.parse(radio), {k: float(m) + 7.0})
            if rv is None or abs(rv * rv * float(A) - 7.0) > 1e-9:
                raise _error("DISCREPANT", f"radio {radio} incoherente con la forma canónica")
    else:
        familias = [(f"{k} ≠ {m}", "hipérbolas"),
                    (f"{k} = {m}", "dos rectas que se cortan en el centro")]
    trace.regla("nivel.familias", "; ".join(f"{cond}: {tipo}" for cond, tipo in familias)
                + (f"; radio = {radio}" if radio else ""),
                why="en la forma canónica, f = k equivale a la cuadrática del centro igual a "
                    "k − m: su signo frente a la signatura decide el tipo")
    return CurvasNivel(canon, [x0, y0], m, familias, radio, con)
