# SPDX-License-Identifier: MIT
"""Las formas de ejercicio de cada tema y dificultad.

Cada forma elige los números, escribe el enunciado y las pistas y dice qué hay que pedirle al motor; la solución la da siempre la
calculadora, y solo vale si sale verificada. ``ejercicios.genera`` las llama y comprueba que la solución se corrige a sí misma.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import comb, gcd
from typing import Callable

Azar = Callable[[int, int, int], int]


@dataclass(frozen=True)
class Forma:
    """Un ejercicio antes de resolverlo. ``lee`` saca la respuesta de lo que devuelve la operación ``op`` con ``entrada``."""

    id: str
    op: str
    entrada: object
    enunciado: str
    pistas: tuple[str, ...]
    tipo: str = "expresion"
    lee: Callable[[object], object] = str
    propiedad: str = ""
    pide: str = ""                                          # el encargo sin la fórmula, para cuando se dibuja aparte


# --- leer lo que devuelve cada calculadora

def _funcion(r) -> str:
    """«f(t) = … (t ≥ 0); a trozos…» o «F(s) = …; región…»: solo la expresión."""
    return re.sub(r"\s*\(t ≥ 0\)\s*$", "", str(r).split(";")[0].split("=", 1)[1]).strip()


def _lista(r) -> list[str]:
    return [str(v).strip() for v in (r if isinstance(r, (list, tuple)) else str(r).split("=", 1)[-1].split(","))]


def _una(r) -> str:
    valores = _lista(r)
    if len(valores) != 1:
        raise ValueError("más de una solución")
    return valores[0]


def _filas(r) -> list[list[str]]:
    return [[v.strip() for v in fila.split(",")] for fila in str(r).strip("[]").split(";")]


def _vector(r) -> list[list[str]]:
    dentro = re.search(r"[(\[]([^()\[\]]*)[)\]]", str(r))
    return [[v.strip() for v in dentro[1].split(",")]]


def _base(r) -> list[list[str]]:
    """Los vectores de una base; si alguno del enunciado sobraba, va detrás como nulo y el ejercicio se descarta."""
    filas = [[v.strip() for v in f.split(",")] for f in re.findall(r"\(([^()]*)\)", r["Base ortogonal"])]
    sobran = r.get("No entran, porque dependen de los anteriores", "")
    return filas + [["0"] * len(filas[0]) for _ in sobran.split(",") if sobran]


def _tras_igual(r) -> str:
    return str(r).split("=", 1)[1].split(";")[0].strip()


def _vale(r) -> str:
    return str(r).removeprefix("converge y vale ").strip()


def _clave(k: str):
    return lambda r: str(r[k])


def _congruencia(r) -> str:
    return re.search(r"≡ (-?\d+)", str(r))[1]


# --- escribir

def _mas(n: int) -> str:
    return f"+{n}" if n > 0 else str(n) if n < 0 else ""


def _por(n: int, x: str) -> str:
    return x if n == 1 else f"-{x}" if n == -1 else f"{n}*{x}"


def _signo(z: Azar, a: int, b: int, k: int) -> int:
    return z(a, b, k) * (1 if z(0, 1, k + 50) else -1)


def _distinto(z: Azar, a: int, b: int, k: int, *no: int) -> int:
    n = z(a, b, k)
    while n in no:
        n = a + (n + 1 - a) % (b - a + 1)
    return n


def _mat(m) -> str:
    return "[" + "; ".join(", ".join(map(str, f)) for f in m) + "]"


# --- límites

def _limite(eid, expr, punto, pistas, lado="") -> Forma:
    donde = {"oo": "∞"}.get(punto, punto)
    return Forma(eid, "limite", {"expr": expr, "var": "x", "punto": punto} | ({"lado": lado} if lado else {}),
                 f"Calcula el límite de {expr} cuando x → {donde}.", pistas, pide="Calcula el límite.")


def lim_directo(z: Azar) -> Forma:
    a, b, c = z(1, 6, 1), z(1, 6, 2), z(1, 4, 3)
    return _limite("lim-directo", f"(x^2+{_por(a, 'x')})/(x+{b})", str(c),
                   ("mira si el denominador se anula en ese punto", "no se anula: la función es continua ahí", f"basta con sustituir x por {c}"))


def lim_grados(z: Azar) -> Forma:
    a, b, c, d = z(1, 7, 4), z(1, 7, 5), z(1, 7, 6), z(1, 9, 7)
    return _limite("lim-grados", f"({_por(a, 'x^2')}+{_por(b, 'x')})/({_por(c, 'x^2')}+{d})", "oo",
                   ("sale ∞/∞: mira el grado de arriba y el de abajo", "divide todo entre x²", f"los términos con 1/x se van a 0 y queda {a}/{c}"))


def lim_factor(z: Azar) -> Forma:
    a, b = z(1, 7, 8), z(1, 7, 9)
    return _limite("lim-factor", f"(x^2{_mas(b - a)}{'*x' if b != a else ''}-{a * b})/(x-{a})", str(a),
                   ("sustituye: sale 0/0", f"si el numerador se anula en {a}, tiene el factor (x − {a})", f"queda x + {b} al simplificar"))


def lim_numero_e(z: Azar) -> Forma:
    a, b = z(1, 5, 10), z(1, 4, 11)
    return _limite("lim-numero-e", f"(1+{a}/x)^({_por(b, 'x')})", "oo",
                   ("sale 1^∞", "recuerda (1 + 1/n)^n → e", "el límite es e elevado al límite de (base − 1)·exponente"))


def lim_conjugado(z: Azar) -> Forma:
    a = z(1, 9, 12)
    return _limite("lim-conjugado", f"sqrt(x^2+{_por(a, 'x')})-x", "oo",
                   ("sale ∞ − ∞", "multiplica y divide por el conjugado, √(…) + x", f"arriba queda {a}·x; divide entre x"))


def lim_tercer_orden(z: Azar) -> Forma:
    a = z(1, 6, 13)
    u = _por(a, "x")
    return _limite("lim-tercer-orden", f"(sin({u})-{u})/x^3", "0",
                   ("sale 0/0, y con el primer orden no basta: se cancela", "usa sen u = u − u³/6 + …", f"con u = {u.replace('*', '·')} queda −u³/6 entre x³"))


def lim_cosenos(z: Azar) -> Forma:
    a = z(1, 6, 14)
    b = _distinto(z, 1, 6, 15, a)
    return _limite("lim-cosenos", f"(cos({_por(a, 'x')})-cos({_por(b, 'x')}))/x^2", "0",
                   ("sale 0/0", "usa cos u = 1 − u²/2 + …", f"queda ({b}² − {a}²)/2"))


# --- derivadas

def _derivada(eid, expr, pistas, orden=1) -> Forma:
    return Forma(eid, "derivar", {"expr": expr, "var": "x"} | ({"orden": orden} if orden > 1 else {}),
                 f"Deriva f(x) = {expr} respecto de x." if orden == 1 else f"Calcula la segunda derivada de f(x) = {expr}.", pistas,
                 pide="Deriva." if orden == 1 else "Calcula la segunda derivada.")


def der_polinomio(z: Azar) -> Forma:
    a, n, b = z(2, 7, 1), z(3, 6, 2), _signo(z, 1, 9, 3)
    return _derivada("der-polinomio", f"{a}*x^{n}{_mas(b)}*x", ("deriva término a término", f"la derivada de x^{n} es {n}·x^{n - 1}", f"y la de {b}·x es {b}"))


def der_seno(z: Azar) -> Forma:
    a, b = z(2, 6, 4), z(2, 6, 5)
    f = ("sin", "cos")[z(0, 1, 6)]
    return _derivada("der-seno", f"{a}*{f}({b}*x)", (f"la constante {a} se queda fuera", "deriva la función de fuera y multiplica por la derivada de lo de dentro", f"lo de dentro es {b}·x, que deriva a {b}"))


def der_logaritmo(z: Azar) -> Forma:
    n = z(2, 5, 7)
    return _derivada("der-logaritmo", f"x^{n}*ln(x)", (f"es un producto: u = x^{n}, v = ln x", "la derivada de ln x es 1/x", "aplica (uv)' = u'v + uv' y simplifica"))


def der_cociente(z: Azar) -> Forma:
    a, b = z(1, 9, 8), z(1, 9, 9)
    return _derivada("der-cociente", f"(x+{a})/(x^2+{b})", ("es un cociente", "(u/v)' = (u'v − uv')/v²", f"u' = 1 y v' = 2·x, con v = x² + {b}"))


def der_cadena_log(z: Azar) -> Forma:
    a = z(1, 9, 10)
    return _derivada("der-cadena-log", f"ln(x^2+{a})/x", ("es un cociente con un logaritmo compuesto arriba", f"la derivada de ln(x² + {a}) es 2x/(x² + {a})", "aplica la regla del cociente con v = x"))


def der_amortiguada(z: Azar) -> Forma:
    a, b = z(1, 5, 11), z(2, 6, 12)
    return _derivada("der-amortiguada", f"exp(-{a}*x)*cos({b}*x)", ("es un producto de dos funciones compuestas", f"la exponencial deriva a −{a} veces ella misma", f"cos({b}x) deriva a −{b}·sen({b}x)"))


def der_raiz(z: Azar) -> Forma:
    a, n = z(1, 9, 13), z(1, 3, 14)
    return _derivada("der-raiz", f"{_por(1, 'x') if n == 1 else f'x^{n}'}*sqrt(x^2+{a})", ("es un producto con una raíz compuesta", f"√u deriva a u'/(2√u), con u = x² + {a}", "pon las dos partes con el mismo denominador"))


def der_arcotangente(z: Azar) -> Forma:
    a, n = z(2, 6, 15), z(2, 3, 16)
    return _derivada("der-arcotangente", f"atan({a}*x^{n})", ("la derivada de arctan u es u'/(1 + u²)", f"aquí u = {a}·x^{n}", f"u' = {a * n}·x^{n - 1} y u² = {a * a}·x^{2 * n}"))


def der_segunda(z: Azar) -> Forma:
    a, n = z(2, 4, 17), z(1, 3, 18)
    return _derivada("der-segunda", f"{'x' if n == 1 else f'x^{n}'}*exp({a}*x)", ("deriva una vez, con la regla del producto", "vuelve a derivar cada sumando", f"la exponencial es factor común en todos: deja exp({a}x) fuera"), 2)


# --- integrales

def _primitiva(eid, expr, pistas) -> Forma:
    return Forma(eid, "primitiva", {"expr": expr}, f"Calcula una primitiva de f(x) = {expr}.", pistas + ("cualquier constante sumada vale: se corrige derivando lo que escribas",),
                 propiedad="primitiva", pide="Calcula una primitiva (con cualquier constante).")


def _definida(eid, f, b, pistas) -> Forma:
    return Forma(eid, "integrar", {"integrando": f, "var": "x", "desde": "0", "hasta": b}, f"Calcula la integral de {f} entre 0 y {b.replace('pi', 'π')}.", pistas, "numero", pide="Calcula la integral.")


def int_recta(z: Azar) -> Forma:
    a, c, b = z(1, 6, 1), z(1, 9, 2), z(1, 5, 3)
    return _definida("int-recta", f"{_por(a, 'x')}+{c}", str(b), ("integra cada término por separado", f"la primitiva es {a}·x²/2 + {c}·x", f"sustituye {b} y resta lo que da en 0"))


def int_polinomio(z: Azar) -> Forma:
    n, a, c = z(2, 5, 4), z(2, 9, 5), z(1, 9, 6)
    return _primitiva("int-polinomio", f"{a}*x^{n}+{c}", (f"la primitiva de x^{n} es x^{n + 1}/{n + 1}", f"la de {c} es {c}·x"))


def int_seno(z: Azar) -> Forma:
    a, b = z(2, 6, 7), z(1, 5, 8)
    return _definida("int-seno", f"{_por(b, f'sin({a}*x)')}", f"pi/{a}", (f"una primitiva de sen({a}x) es −cos({a}x)/{a}", f"en π/{a} el coseno vale −1 y en 0 vale 1", "resta con cuidado: los dos signos se suman"))


def int_suma(z: Azar) -> Forma:
    n, a, b = z(2, 4, 9), z(2, 6, 10), z(2, 6, 11)
    return _primitiva("int-suma", f"{n + 1}*x^{n}+{a}*cos({b}*x)", ("integra cada sumando por separado", f"una primitiva de cos({b}x) es sen({b}x)/{b}"))


def int_partes(z: Azar) -> Forma:
    a = z(2, 6, 12)
    f = (f"x*exp({a}*x)", f"x*cos({a}*x)", f"x*sin({a}*x)")[z(0, 2, 13)]
    return _primitiva("int-partes", f, ("por partes: ∫u dv = uv − ∫v du", "toma u = x: al derivarla desaparece"))


def int_simples(z: Azar) -> Forma:
    a, b, c = z(1, 6, 14), z(1, 6, 15), z(1, 6, 16)
    return _primitiva("int-simples", f"(x+{a})/((x-{b})*(x+{c}))", ("descompón en fracciones simples", f"busca A/(x − {b}) + B/(x + {c}); A sale dando a x el valor {b}, y B el valor −{c}", "cada una se integra como un logaritmo"))


def int_sustitucion(z: Azar) -> Forma:
    a = z(2, 6, 17)
    f = (f"2*{a}*x*cos({a}*x^2)", f"2*{a}*x*exp({a}*x^2)", f"2*x/(x^2+{a})")[z(0, 2, 18)]
    return _primitiva("int-sustitucion", f, ("busca dentro una función cuya derivada esté fuera", f"u = {'x² + ' + str(a) if '/' in f else str(a) + '·x²'}, y du ya aparece"))


def int_impropia(z: Azar) -> Forma:
    a, n = z(1, 5, 19), z(0, 2, 20)
    f = ("", "x*", "x^2*")[n] + f"exp(-{_por(a, 'x')})"
    return Forma("int-impropia", "impropia", {"expr": f, "a": "0", "b": "oo"}, f"Calcula la integral de {f} entre 0 e ∞.",
                 ("es impropia: integra hasta b y luego haz b → ∞", "la exponencial le gana a cualquier potencia" if n else "la exponencial se va a 0", f"sale {('1', '1', '2')[n]}/{a}^{n + 1}"), "numero", _vale, pide="Calcula la integral impropia.")


# --- álgebra lineal

def lin_producto(z: Azar) -> Forma:
    a = [[z(1, 5, k) for k in (1, 2)], [z(1, 5, k) for k in (3, 4)]]
    b = [[z(1, 5, k) for k in (5, 6)], [z(1, 5, k) for k in (7, 8)]]
    return Forma("lin-producto", "lineal", {"calculo": "multiplicar", "matriz": a, "B": b}, f"Calcula el producto A·B con A = {_mat(a)} y B = {_mat(b)}.",
                 ("fila por columna", f"arriba a la izquierda: {a[0][0]}·{b[0][0]} + {a[0][1]}·{b[1][0]}", "no es lo mismo A·B que B·A"), "matriz", _filas, pide="Calcula el producto de matrices.")


def lin_inversa(z: Azar) -> Forma:
    a = [[z(1, 6, k) for k in (9, 10)], [z(1, 6, k) for k in (11, 12)]]
    return Forma("lin-inversa", "lineal", {"calculo": "inversa", "matriz": a}, f"Calcula la inversa de A = {_mat(a)}.",
                 ("calcula primero el determinante", "intercambia la diagonal y cambia de signo los otros dos", "divide todo entre el determinante"), "matriz", _filas, pide="Calcula la matriz inversa.")


def lin_det3(z: Azar) -> Forma:
    a = [[z(0, 5, 13 + 3 * i + j) for j in range(3)] for i in range(3)]
    return Forma("lin-det3", "lineal", {"calculo": "determinante", "matriz": a}, f"Calcula el determinante de {_mat(a)}.",
                 ("Sarrus, o desarrolla por la fila con más ceros", "en el desarrollo los signos van + − +", "si haces ceros sumando filas, el determinante no cambia"), "numero", _tras_igual, pide="Calcula el determinante.")


def lin_autovalores(z: Azar) -> Forma:
    p, q, k = _signo(z, 1, 6, 22), _signo(z, 1, 6, 23), z(1, 3, 24)
    if p == q:
        q += 1
    # semejante a diag(p, q): así los autovalores son enteros
    a = [[p, k * (q - p)], [0, q]] if z(0, 1, 25) else [[p - k * (q - p), k * (q - p)], [-(k + 1) * (q - p), p + (k + 1) * (q - p)]]
    return Forma("lin-autovalores", "lineal", {"calculo": "autovalores", "matriz": a}, f"Calcula los autovalores de {_mat(a)}.",
                 ("son las raíces de det(A − λI) = 0", "el polinomio es λ² − (traza)·λ + det", f"la traza es {a[0][0] + a[1][1]} y el determinante {a[0][0] * a[1][1] - a[0][1] * a[1][0]}"), "conjunto", _lista, pide="Calcula los autovalores.")


def lin_sistema(z: Azar) -> Forma:
    a = [[_signo(z, 1, 4, 26 + 3 * i + j) for j in range(3)] for i in range(3)]
    x = [_signo(z, 1, 4, 36 + i) for i in range(3)]
    b = [sum(p * q for p, q in zip(f, x)) for f in a]
    lineas = "; ".join("".join((f"{v:+d}{n}" if i else f"{v}{n}") for i, (v, n) in enumerate(zip(f, "xyz"))) + f" = {t}" for f, t in zip(a, b))
    return Forma("lin-sistema", "lineal", {"calculo": "cramer", "matriz": a, "b": b}, f"Resuelve el sistema {lineas}. Da x, y, z.",
                 ("escribe la matriz ampliada", "haz ceros por debajo de la diagonal", "despeja z, luego y, luego x"), "vector", _vector)


# --- ecuaciones

def _ecuacion(eid, texto, pistas, varias=False) -> Forma:
    return Forma(eid, "resolver", texto, f"Resuelve {texto}.", pistas, "conjunto" if varias else "numero", _lista if varias else _una, pide="Resuelve en los reales." + (" Da todas las soluciones." if varias else ""))


def ecu_dos_lados(z: Azar) -> Forma:
    a, b, d = z(2, 9, 1), _signo(z, 1, 9, 2), _signo(z, 1, 9, 4)
    c = _distinto(z, 2, 9, 3, a)
    return _ecuacion("ecu-dos-lados", f"{a}*x{_mas(b)} = {c}*x{_mas(d)}", ("pasa las x a un lado y los números al otro", f"queda {a - c}·x = {d - b}", "divide"))


def ecu_segundo_grado(z: Azar) -> Forma:
    p, q, a = _signo(z, 1, 7, 5), _signo(z, 1, 7, 6), z(1, 3, 7)
    if p == q:
        q += 1 if q != -1 else 2
    b, c = -a * (p + q), a * p * q
    return _ecuacion("ecu-segundo-grado", f"{_por(a, 'x^2')}{'' if not b else _mas(b) + '*x'}{_mas(c)} = 0", ("lee a, b y c", "calcula b² − 4ac", "x = (−b ± √(b² − 4ac))/(2a)"), True)


def ecu_valor_absoluto(z: Azar) -> Forma:
    a, b, c = z(1, 4, 8), z(1, 9, 9), z(1, 9, 10)
    return _ecuacion("ecu-valor-absoluto", f"abs({_por(a, 'x')}-{b}) = {c}", ("lo de dentro puede ser positivo o negativo", f"son dos ecuaciones: igual a {c} e igual a −{c}"), True)


def ecu_exponencial(z: Azar) -> Forma:
    p = z(2, 6, 11)
    q = _distinto(z, 2, 6, 12, p)
    return _ecuacion("ecu-exponencial", f"exp(2*x)-{p + q}*exp(x)+{p * q} = 0", ("llama t a e^x: e^(2x) es t²", "resuelve la ecuación de segundo grado en t", "deshaz el cambio: x = ln t, y solo valen las t positivas"), True)


def ecu_raiz(z: Azar) -> Forma:
    x, b = z(1, 7, 13), z(1, 5, 14)
    return _ecuacion("ecu-raiz", f"sqrt(x+{(x + b) ** 2 - x}) = x+{b}", ("eleva al cuadrado los dos lados", "resuelve la de segundo grado", "comprueba las soluciones: al elevar al cuadrado aparecen falsas"))


def ecu_cubica(z: Azar) -> Forma:
    p, q, r = _signo(z, 1, 4, 15), _signo(z, 1, 4, 16), _signo(z, 1, 4, 17)
    if len({p, q, r}) < 3:
        q, r = p + 1 or 1, p - 1 or -1
    b, c, d = -(p + q + r), p * q + q * r + p * r, -p * q * r
    return _ecuacion("ecu-cubica", f"x^3{_mas(b) + '*x^2' if b else ''}{_mas(c) + '*x' if c else ''}{_mas(d)} = 0", ("busca una raíz entera entre los divisores del término independiente", "divide por Ruffini", "queda una de segundo grado"), True)


# --- espacios vectoriales

def esp_dimension(z: Azar) -> Forma:
    a = [[z(0, 3, 1 + 3 * i + j) for j in range(3)] for i in range(2)]
    a.append([x + y for x, y in zip(*a)] if z(0, 1, 9) else [z(0, 3, 10 + j) for j in range(3)])
    return Forma("esp-dimension", "lineal", {"calculo": "rango", "matriz": a}, "¿Qué dimensión tiene el subespacio generado por " + ", ".join(f"({', '.join(map(str, f))})" for f in a) + "?",
                 ("es el rango de la matriz que tiene esos vectores por filas", "haz ceros y cuenta las filas que no son nulas"), "numero", _tras_igual)


def esp_proyeccion(z: Azar) -> Forma:
    v, h = [_signo(z, 0, 5, 14 + i) for i in range(3)], [z(1, 3, 18 + i) for i in range(3)]
    return Forma("esp-proyeccion", "espacios", {"calculo": "proyeccion", "v": v, "H": [h]}, f"Proyecta v = ({', '.join(map(str, v))}) sobre la recta que genera u = ({', '.join(map(str, h))}).",
                 ("la proyección es (v·u)/(u·u)·u", f"u·u = {sum(x * x for x in h)}", f"v·u = {sum(x * y for x, y in zip(v, h))}"), "vector", _vector)


def esp_coordenadas(z: Azar) -> Forma:
    b1, b2, v = [z(1, 4, 22), z(1, 4, 23)], [z(1, 4, 24), z(1, 4, 25)], [_signo(z, 1, 6, 26), _signo(z, 1, 6, 28)]
    return Forma("esp-coordenadas", "espacios", {"calculo": "cambio_base", "coords": v, "B1": [[1, 0], [0, 1]], "B2": [b1, b2]},
                 f"Da las coordenadas de ({v[0]}, {v[1]}) en la base {{({b1[0]}, {b1[1]}), ({b2[0]}, {b2[1]})}}.",
                 ("busca α y β con α·b₁ + β·b₂ = v", "es un sistema de dos ecuaciones: los vectores de la base van en columnas"), "vector", _vector)


def esp_ortogonal(z: Azar) -> Forma:
    n = z(2, 3, 30)
    v = [[z(0, 3, 31 + 3 * i + j) for j in range(3)] for i in range(n)]
    return Forma("esp-ortogonal", "lineal", {"calculo": "gram_schmidt", "vectores": v}, "Da una base ortogonal del subespacio generado por " + ", ".join(f"({', '.join(map(str, f))})" for f in v) + ".",
                 ("Gram y Schmidt: el primero se queda como está", "a cada uno réstale su proyección sobre los anteriores", "no hace falta normalizar; vale cualquier base ortogonal del mismo subespacio"), "matriz", _base, "ortogonal")


# --- transformadas

def _laplace(eid, f, pistas) -> Forma:
    return Forma(eid, "laplace", {"calculo": "directa", "f": f, "var": "t"}, f"Calcula la transformada de Laplace de f(t) = {f}.", pistas, lee=_funcion, pide="Calcula la transformada de Laplace.")


def _inversa(eid, f, pistas) -> Forma:
    return Forma(eid, "laplace", {"calculo": "inversa", "F": f}, f"Calcula la transformada inversa de F(s) = {f}, para t ≥ 0.", pistas, lee=_funcion, pide="Calcula la transformada inversa, para t ≥ 0.")


def tra_recta(z: Azar) -> Forma:
    a, b = z(1, 9, 1), z(1, 9, 2)
    return _laplace("tra-recta", f"{a}+{_por(b, 't')}", ("es lineal: transforma cada término", "L{1} = 1/s y L{t} = 1/s²"))


def tra_exponenciales(z: Azar) -> Forma:
    a, b, c = z(1, 9, 3), z(1, 6, 4), z(1, 6, 5)
    return _laplace("tra-exponenciales", f"{_por(a, f'exp(-{_por(b, chr(116))})')}+{c}", (f"L{{exp(−a·t)}} = 1/(s + a), con a = {b}", f"L{{{c}}} = {c}/s"))


def tra_amortiguada(z: Azar) -> Forma:
    a, b = z(1, 5, 6), z(2, 6, 7)
    f = ("sin", "cos")[z(0, 1, 8)]
    return _laplace("tra-amortiguada", f"exp(-{_por(a, 't')})*{f}({b}*t)", ("multiplicar por exp(−a·t) desplaza: s pasa a s + a", f"escribe primero la de {'sen' if f == 'sin' else 'cos'}({b}t)", f"cambia s por s + {a}"))


def tra_inversa_simples(z: Azar) -> Forma:
    a, b = z(1, 9, 9), z(1, 5, 10)
    c = _distinto(z, 1, 5, 11, b)
    return _inversa("tra-inversa-simples", f"(s+{a})/((s+{b})*(s+{c}))", ("descompón en fracciones simples", f"A/(s + {b}) + B/(s + {c}): cada una es una exponencial", f"A sale tapando s + {b} y dando a s el valor −{b}"))


def tra_inversa_cuadrado(z: Azar) -> Forma:
    a, b = z(1, 4, 12), z(2, 5, 13)
    return _inversa("tra-inversa-cuadrado", f"{b}/((s+{a})^2+{b * b})", ("compáralo con b/(s² + b²)", f"el s + {a} es un desplazamiento: sale una exponencial", f"b = {b}"))


# --- números complejos

def _complejo(eid, texto, pistas) -> Forma:
    return Forma(eid, "complejo", texto, f"Calcula {texto} y déjalo como a + bi.", pistas, propiedad="complejo", pide="Calcula y déjalo como a + bi.")


def _bi(b: int) -> str:
    return f"{'+' if b > 0 else '-'}{'' if abs(b) == 1 else abs(b)}i"


def com_producto(z: Azar) -> Forma:
    a, b, c, d = z(1, 6, 1), _signo(z, 1, 6, 2), z(1, 6, 3), _signo(z, 1, 6, 4)
    return _complejo("com-producto", f"({a}{_bi(b)})*({c}{_bi(d)})", ("multiplica como dos binomios", "i² = −1"))


def com_cociente(z: Azar) -> Forma:
    a, b, c, d = z(1, 6, 5), _signo(z, 1, 6, 6), z(1, 5, 7), _signo(z, 1, 5, 8)
    return _complejo("com-cociente", f"({a}{_bi(b)})/({c}{_bi(d)})", ("multiplica arriba y abajo por el conjugado del denominador", f"abajo queda {c}² + {abs(d)}² = {c * c + d * d}"))


def com_potencia(z: Azar) -> Forma:
    a, b, n = z(1, 2, 9), _signo(z, 1, 2, 10), z(4, 9, 11)
    return _complejo("com-potencia", f"({a}{_bi(b)})^{n}", ("pásalo a forma polar, o eleva al cuadrado varias veces", f"(a + bi)² = a² − b² + 2abi, con a = {a} y b = {b}", f"escribe {n} como suma de potencias de 2"))


# --- ecuaciones diferenciales

def _pvi(eid, ec, ini, pistas) -> Forma:
    donde = " e ".join(f"y{chr(39) * k}(0) = {v}" for k, v in enumerate(ini))
    return Forma(eid, "edo", {"calculo": "pvi", "ecuacion": ec, "iniciales": [str(v) for v in ini]}, f"Resuelve {ec} con {donde}. Escribe y(t).", pistas, lee=_funcion, pide=f"Resuelve con {donde}. Escribe y(t).")


def edo_primer_orden(z: Azar) -> Forma:
    a, y0 = z(1, 6, 1), _signo(z, 1, 9, 2)
    return _pvi("edo-primer-orden", f"y'+{_por(a, 'y')}=0", (y0,), ("prueba con y = C·exp(r·t)", f"la ecuación característica es r + {a} = 0", f"C sale de y(0) = {y0}"))


def edo_segundo_orden(z: Azar) -> Forma:
    p = z(1, 5, 3)
    q = _distinto(z, 1, 5, 4, p)
    return _pvi("edo-segundo-orden", f"y''+{p + q}*y'+{p * q}*y=0", (z(0, 3, 5), z(1, 5, 6)), (f"la ecuación característica es r² + {p + q}r + {p * q} = 0", "sus dos raíces dan dos exponenciales", "las constantes salen de las dos condiciones"))


def edo_forzada(z: Azar) -> Forma:
    a = z(1, 5, 7)
    b, y0 = _distinto(z, 1, 5, 8, a), z(0, 4, 9)
    return _pvi("edo-forzada", f"y'+{_por(a, 'y')}=exp(-{_por(b, 't')})", (y0,), ("solución de la homogénea más una particular", f"prueba la particular A·exp(−{b}t)", "la constante se calcula al final, con la suma de las dos"))


def edo_oscilador(z: Azar) -> Forma:
    w, k = z(1, 5, 10), z(1, 4, 11)
    return _pvi("edo-oscilador", f"y''+{_por(w * w, 'y')}={k * w * w}", (z(0, 3, 12), z(0, 3, 13) * w), (f"las raíces son ±{w}i: senos y cosenos", f"la particular es una constante, {k}", "aplica las condiciones a la suma completa"))


# --- varias variables

def var_parcial(z: Azar) -> Forma:
    a, b, c = z(2, 5, 1), z(2, 5, 2), z(1, 9, 3)
    v = "xy"[z(0, 1, 4)]
    f = f"x^{a}*y^{b}+{c}*x*y"
    return Forma("var-parcial", "derivar", {"expr": f, "var": v}, f"Calcula la derivada parcial respecto de {v} de f(x, y) = {f}.", ("la otra variable se trata como una constante", "deriva término a término"), pide=f"Calcula la derivada parcial respecto de {v}.")


def var_direccional(z: Azar) -> Forma:
    a, b, p, q = z(1, 3, 5), z(1, 3, 6), z(1, 3, 7), z(1, 3, 8)
    u = ([3, 4], [4, 3], [5, 12], [-3, 4], [4, -3])[z(0, 4, 9)]
    f = f"x^{a + 1}*y{_mas(b)}*y^2"
    return Forma("var-direccional", "multivar", {"calculo": "direccional", "expr": f, "vars": ["x", "y"], "punto": {"x": p, "y": q}, "direccion": u},
                 f"Calcula la derivada direccional de f(x, y) = {f} en ({p}, {q}) en la dirección ({u[0]}, {u[1]}).", ("es el gradiente en el punto por el vector unitario", f"el módulo de la dirección es {round((u[0] ** 2 + u[1] ** 2) ** .5)}: divide por él"), "numero")


def var_lagrange(z: Azar) -> Forma:
    a, b, c = z(1, 4, 10), z(1, 4, 11), z(1, 9, 12)
    return Forma("var-lagrange", "multivar", {"calculo": "lagrange", "expr": "x^2+y^2", "ligadura": f"{_por(a, 'x')}+{_por(b, 'y')}-{c}", "vars": ["x", "y"]},
                 f"¿En qué punto de la recta {_por(a, 'x')} + {_por(b, 'y')} = {c} es mínimo x² + y²? Da x, y.", ("multiplicadores de Lagrange: ∇f = λ∇g", f"2x = {a}λ y 2y = {b}λ", "sustituye en la recta y despeja λ"), "vector", _vector)


# --- series

def _serie(eid, termino, n0, pistas) -> Forma:
    return Forma(eid, "serie", {"calculo": "suma", "termino": termino, "n0": n0}, f"Suma la serie de término {termino} desde n = {n0} hasta ∞.", pistas, "numero", pide="Suma la serie.")


def ser_geometrica(z: Azar) -> Forma:
    q = z(2, 7, 1)
    p = z(1, q - 1, 2)
    return _serie("ser-geometrica", f"({p}/{q})^n", z(0, 2, 3), (f"es geométrica de razón {p}/{q}", "la suma es el primer término entre 1 menos la razón"))


def ser_telescopica(z: Azar) -> Forma:
    a, n0 = z(1, 4, 4), z(1, 5, 5)
    return _serie("ser-telescopica", f"{a}/(n*(n+{a}))", n0, ("descompón en fracciones simples", "al sumar, casi todo se cancela: es telescópica", f"es 1/n − 1/(n + {a}): quedan los {a} primeros términos"))


def ser_derivada(z: Azar) -> Forma:
    q = z(2, 7, 6)
    p = z(1, q - 1, 7)
    return _serie("ser-derivada", f"n*({p}/{q})^n", 1, ("se parece a la derivada de la geométrica", "Σ n·rⁿ = r/(1 − r)²", f"con r = {p}/{q}"))


# --- probabilidad

def pro_combinaciones(z: Azar) -> Forma:
    n = z(5, 12, 1)
    k = z(2, n - 2, 2)
    return Forma("pro-combinaciones", "probabilidad", {"calculo": "combinatoria", "tipo": "combinaciones", "n": n, "k": k}, f"¿De cuántas maneras se eligen {k} personas de un grupo de {n}, sin importar el orden?",
                 ("el orden no importa: combinaciones", f"{n}!/({k}!·{n - k}!)"), "numero")


def pro_binomial(z: Azar) -> Forma:
    n, d = z(4, 8, 3), z(2, 6, 4)
    k = z(1, n - 1, 5)
    return Forma("pro-binomial", "probabilidad", {"calculo": "binomial", "n": n, "p": f"1/{d}", "k": k}, f"Un ensayo sale bien con probabilidad 1/{d}. Si se repite {n} veces, ¿cuál es la probabilidad de que salga bien exactamente {k}?",
                 ("es una binomial", f"C({n}, {k}) = {comb(n, k)}", f"multiplica por (1/{d})^{k}·({d - 1}/{d})^{n - k}"), "numero", _clave(f"P(X={k})"))


def pro_bayes(z: Azar) -> Forma:
    p, a, b = z(1, 9, 6), z(1, 9, 7), z(1, 9, 8)
    return Forma("pro-bayes", "probabilidad", {"calculo": "bayes", "previas": {"A": f"{p}/10", "B": f"{10 - p}/10"}, "verosimilitudes": {"A": f"{a}/100", "B": f"{b}/100"}},
                 f"La máquina A hace el {p * 10} % de las piezas y falla en el {a} %; la B hace el resto y falla en el {b} %. Una pieza sale mal: ¿qué probabilidad hay de que sea de A?",
                 ("es la regla de Bayes", "primero, la probabilidad total de que una pieza salga mal", "divide lo que aporta A entre ese total"), "numero", _clave("P(A | E)"))


# --- aritmética modular

def mod_inverso(z: Azar) -> Forma:
    n = (7, 11, 13, 17, 19, 23)[z(0, 5, 1)]
    a = z(2, n - 1, 2)
    return Forma("mod-inverso", "modular", {"calculo": "inverso", "a": a, "n": n}, f"Calcula el inverso de {a} módulo {n} (entre 0 y {n - 1}).", (f"busca x con {a}·x ≡ 1 (mod {n})", "con Euclides extendido sale directo"), "numero", _congruencia)


def mod_potencia(z: Azar) -> Forma:
    n = (7, 11, 13, 17, 19)[z(0, 4, 3)]
    a, e = z(2, n - 1, 4), z(20, 200, 5)
    return Forma("mod-potencia", "modular", {"calculo": "potencia", "a": a, "e": e, "n": n}, f"Calcula {a}^{e} módulo {n} (entre 0 y {n - 1}).", (f"{n} es primo: por Fermat, {a}^{n - 1} ≡ 1", f"reduce el exponente: {e} mod {n - 1} = {e % (n - 1)}"), "numero", _congruencia)


def mod_chino(z: Azar) -> Forma:
    m = ([3, 5, 7], [3, 4, 5], [2, 5, 9], [4, 5, 7], [5, 7, 8])[z(0, 4, 6)]
    r = [z(0, v - 1, 7 + i) for i, v in enumerate(m)]
    assert all(gcd(m[i], m[j]) == 1 for i in range(3) for j in range(i))
    return Forma("mod-chino", "modular", {"calculo": "chino", "restos": r, "modulos": m}, "Encuentra el menor x ≥ 0 con " + ", ".join(f"x ≡ {a} (mod {b})" for a, b in zip(r, m)) + ".",
                 ("teorema chino del resto: hay una sola solución módulo el producto", f"el producto es {m[0] * m[1] * m[2]}", "resuelve dos congruencias y combina con la tercera"), "numero", _congruencia)


#: Las formas nuevas de cada tema. Donde falta «media», las pone el propio ``ejercicios``.
FORMAS: dict[str, dict[str, tuple[Callable[[Azar], Forma], ...]]] = {
    "limites": {"facil": (lim_directo, lim_grados, lim_factor), "media": (), "dificil": (lim_numero_e, lim_conjugado, lim_tercer_orden, lim_cosenos)},
    "derivadas": {"facil": (der_polinomio, der_seno), "media": (der_logaritmo, der_cociente), "dificil": (der_cadena_log, der_amortiguada, der_raiz, der_arcotangente, der_segunda)},
    "integrales": {"facil": (int_recta, int_polinomio), "media": (int_seno, int_suma), "dificil": (int_partes, int_simples, int_sustitucion, int_impropia)},
    "algebra lineal": {"facil": (lin_producto,), "media": (lin_inversa,), "dificil": (lin_det3, lin_autovalores, lin_sistema)},
    "ecuaciones": {"facil": (), "media": (ecu_dos_lados, ecu_segundo_grado), "dificil": (ecu_valor_absoluto, ecu_exponencial, ecu_raiz, ecu_cubica)},
    "espacios vectoriales": {"facil": (esp_dimension,), "media": (esp_proyeccion,), "dificil": (esp_coordenadas, esp_ortogonal)},
    "transformadas": {"facil": (tra_recta, tra_exponenciales), "media": (), "dificil": (tra_amortiguada, tra_inversa_simples, tra_inversa_cuadrado)},
    "numeros complejos": {"facil": (com_producto,), "media": (com_cociente,), "dificil": (com_potencia,)},
    "ecuaciones diferenciales": {"facil": (edo_primer_orden,), "media": (edo_segundo_orden,), "dificil": (edo_forzada, edo_oscilador)},
    "varias variables": {"facil": (var_parcial,), "media": (var_direccional,), "dificil": (var_lagrange,)},
    "series": {"facil": (ser_geometrica,), "media": (ser_telescopica,), "dificil": (ser_derivada,)},
    "probabilidad": {"facil": (pro_combinaciones,), "media": (pro_binomial,), "dificil": (pro_bayes,)},
    "aritmetica modular": {"facil": (mod_inverso,), "media": (mod_potencia,), "dificil": (mod_chino,)},
}

__all__ = ["FORMAS", "Forma"]
