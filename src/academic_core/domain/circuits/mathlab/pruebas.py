# SPDX-License-Identifier: MIT
"""ML-29: comprobador de CERTIFICADOS, no demostrador automático (HUECO #6).

Este módulo NO es un demostrador de teoremas general. Es un *kernel* pequeño y
honesto: recibe un certificado ya escrito y **vuelve a derivar cada paso** con
las reglas del motor. No acepta nunca el ``despues`` que trae el certificado
como prueba: lo recalcula y compara por una ruta exacta. Si cualquier paso no
se puede re-derivar, se rechaza con ``DISCREPANT`` (fail closed).

Lenguaje de certificados
------------------------
Un certificado es un dict::

    {
      "tesis": "(x+1)^2 = x^2+2*x+1",
      "hipotesis": ["a = b", "b = c"],
      "pasos": [
        {"regla": "identidad", "antes": "(x+1)^2", "despues": "x^2+2*x+1",
         "justificacion": "binomio del cuadrado"},
        ...
      ],
      "teoremas": {"t": <ResultadoTeorema ya comprobado>},   # opcional
    }

Cada ``antes`` / ``despues`` / hipótesis / tesis puede ser:

* una **expresión** suelta (``"x^2+2*x+1"``), o
* una **igualdad** con un solo ``=`` (``"a = b"``), o
* un booleano (``"verdadero"``/``"falso"`` o ``True``/``False``) y los
  enunciados finitos ``Pert(...)`` / ``ParaTodo(...)`` de las dos reglas nuevas.

Un paso produce una *conclusión*: ``(lhs, rhs)`` para las reglas algebraicas, o
un valor lógico para las dos reglas finitas. El certificado sólo se acepta si
la conclusión del último paso coincide con la tesis (por ruta exacta en el
caso algebraico, y con el enunciado re-derivado en el finito). No hay
auto-tautologías: un paso que repite ``antes`` como ``despues`` se rechaza, una
lista vacía en el cuantificador también, y una regla desconocida o ausente
también.

Reglas implementadas (re-derivación exacta en cada una)
-------------------------------------------------------
``identidad``      re-comprueba ``antes ≡ despues`` con ``check_equivalence``
                   (forma normal exacta; si el método no es exacto, falla);
``sustitucion``    aplica ``mx.substitute(antes, var, valor)`` y compara;
``transitividad``  toma dos conclusiones anteriores A=B y B=C y rederive A=C;
``hipotesis``      ``despues`` debe coincidir con una hipótesis declarada;
``teorema``        invoca un ``ResultadoTeorema`` **suministrado por quien
                   llama**, verificando que su sello sea ``verificado``;
``pertenencia_finita``   re-deriva ``Pert(x, [v1, ...])`` sobre una lista
                   explícita de racionales (≤64) y compara con el booleano
                   declarado;
``cuantificador_finito`` re-deriva ``ParaTodo(var, [v1, ...], L, R)``
                   instancia a instancia (≤500), con igualdad exacta en cada
                   una; una lista vacía se rechaza (sin auto-tautologías).
``desigualdad_cadena`` re-deriva cada eslabón de una cadena de racionales
                   exactos (``1/2 < 2/3 <= 3/4``): 2..16 términos, relaciones
                   ``< <= > >= =``, dirección MONÓTONA obligatoria, y concluye
                   la relación entre el primero y el último (estricta si hay
                   algún eslabón estricto, ``=`` si todos lo son, ``<=``/``>=``
                   en caso contrario). Sólo racionales: π, raíces y símbolos se
                   rechazan. Una dirección no monótona (``<`` seguido de ``>``)
                   se rechaza aunque pudiera ser válida: es un límite del
                   kernel, documentado aquí, no un teorema falso.
``congruencia``    decide ``a ≡ b (mod n)`` (o ``a = b (mod n)``) con enteros
                   exactos, ``n ≥ 2``, ``|a|,|b|,n ≤ 10**12``. Con un enunciado
                   re-deriva ``(a-b) % n == 0``; con DOS enunciados del MISMO
                   módulo re-deriva la transitividad ``a ≡ b, b ≡ c ⇒ a ≡ c``.
                   Cadenas de longitud distinta de 1 o 2 se rechazan: no hay
                   álgebra de anillos cociente más allá de esas dos formas.
``por_casos``      conclusión ya verificada en cada caso de una partición FINITA
                   declarada: 1..64 valores racionales exactos distintos, una
                   referencia por caso a pasos ANTERIORES, y un ``dominio``
                   explícito que debe ser exactamente ``valores``. Comprueba
                   que TODAS las conclusiones previas coinciden con ``despues``
                   por ruta exacta. NO prueba exhaustividad sobre ℝ ni sobre un
                   dominio infinito: sólo reutiliza casos cerrados.
``induccion_polinomica``  re-deriva una identidad polinómica acotada ``L(n)=R(n)``:
                    ``antes`` = {var, base, L, R}; 1..4 bases enteras distintas en
                    0..8 comprobadas con sustitución y comparación exacta, más el
                    PASO simbólico ``L(n+1)=R(n+1)`` como identidad polinómica.
                    Sólo polinomios en ``var``, sin constantes libres (π,e,i) ni
                    nodos Root/Call, de grado ≤ 8. El paso es MÁS FUERTE que la
                    hipótesis inductiva usual (prueba la identidad desplazada por
                    separado), y ``despues`` nunca se toma como prueba: se exige
                    «verdadero» o la propia igualdad re-derivada. No hay inducción
                    anidada ni cuantificadores infinitos.
``induccion_suma``  (2026-12-07) re-deriva ``Σ_{k=base}^{n} t(k) = F(n)`` para
                    todo entero n ≥ base: ``antes`` = {var, indice, base, termino,
                    cerrada}; base F(base) = t(base) y paso F(n+1) = F(n) + t(n+1)
                    como identidad polinómica exacta. t y F polinomios de grado ≤ 8,
                    una base entera en 0..8; «despues» y tesis sólo «verdadero».
``induccion_producto`` (2026-12-07) re-deriva ``Π_{k=inicio}^{n} t(k) R F(n)``
                    (R en = ≥ ≤ > <) para todo entero n ≥ base: base por producto
                    exacto y paso decidiendo EXACTAMENTE el signo de
                    G(n) = F(n)·t(n+1) − F(n+1) (y t(n+1) > 0 en las desigualdades)
                    en todos los enteros n ≥ base, con la cota de Cauchy de las
                    raíces. t y F cocientes de polinomios racionales de grado ≤ 16.
``absurdo``        re-deriva una contradicción de ORDEN RACIONAL EXACTO: ``antes``
                    es una lista de 2..8 cadenas con la sintaxis de
                    ``desigualdad_cadena`` (racionales exactos, 2..16 términos),
                    leídas como HIPÓTESIS (no se exige que cada eslabón sea cierto).
                    Se construyen las restricciones ``< <= =`` entre literales y
                    se detecta inconsistencia por comparación exacta de extremos
                    (ciclo estricto, ``a=b`` con ``a<b``, ...). Sólo si el conjunto
                    es inconsistente se deriva «falso»; un conjunto consistente,
                    un término simbólico o >8 cadenas se rechazan. NO es refutación
                    general de teoremas: sólo orden racional cerrado.

``recurrencia_lineal``  re-deriva una recurrencia lineal de orden 1 con
                    coeficientes racionales exactos. ``antes`` = {var, inicio,
                    recurrencia, cerrada}: la recurrencia se escribe
                    ``a(n+1) = r*a(n) + s`` (r, s racionales literales; el signo
                    de ``s`` puede ir separado, p. ej. ``3*a(n) - 1``), ``inicio``
                    es un dict índice→valor racional (1..8 entradas, índices
                    enteros en 0..64) y ``cerrada`` ``a(n) = <expr>``. Se (1)
                    sustituye cada índice inicial en la forma cerrada y se
                    compara con el valor declarado por ruta exacta, y (2) se
                    re-deriva el paso ``F(n+1) = r*F(n)+s``: primero con el
                    comparador exacto ``check_equivalence`` y, si éste no tiene
                    forma normal común (caso típico de ``2^n``), con una forma
                    normal ACOTADA de sumas ``c·b^n·n^k`` (b racional positivo,
                    k ≤ 8) sobre coeficientes ``Fraction`` y expansión binomial.
                    Sólo si ambas cosas pasan se deriva «verdadero». Esta regla
                    verifica que la forma cerrada SATISFACE la recurrencia y la
                    condición inicial; NO prueba unicidad para funciones
                    arbitrarias (no hay cuantificador sobre funciones).
``raiz_exacta``     re-deriva una igualdad de raíz cuadrada ``sqrt(E) = R`` (o
                    ``E^(1/2) = R``). Recalcula ``R²`` y lo compara CON ``E`` por
                    ruta exacta (mismo comparador que ``induccion_polinomica``,
                    con decididor auxiliar de diferencia polinómica), y además
                    decide el signo de ``R`` de forma exacta: racional no negativo
                    o raíz principal cerrada de radicando ≥ 0 da «verdadero»;
                    racional negativo da «falso»; signo indecidible se rechaza
                    (fail closed). ``E`` y ``R`` son polinomios/racionales con
                    ≤ 1 variable, sin nodos de cálculo, grado ≤ 8; en ``R`` se
                    admite como átomo una única raíz cuadrada cerrada exacta
                    (p. ej. ``sqrt(2)``), nunca raíces anidadas ni símbolos.
                    Caso especial acotado: si ``R`` es EXACTAMENTE ``abs(S)``
                    (un único nodo abs, sin envoltorios) y ``abs(S)² ≡ E`` se
                    re-deriva por la misma ruta exacta, se acepta la identidad
                    clásica ``sqrt(S²) = |S|`` sin decidir el signo de ``S``.
                    La no negatividad de ``|S|`` NO se calcula: es una REGLA
                    SEMÁNTICA DECLARADA del kernel (el nodo abs significa valor
                    absoluto, ≥ 0 por definición), anotada también en la traza.
                    ``S`` queda bajo el MISMO dominio acotado (≤ 1 variable,
                    grado ≤ 8, sin funciones, cálculo ni raíces anidadas);
                    cualquier otra forma con abs o signo ambiguo se rechaza.

``division_polinomica``  re-deriva una división euclídea acotada ``A = B·Q + R``.
                    ``antes`` = {var, A, B, Q, R}: los cuatro son polinomios en la
                    única variable ``var``, con coeficientes racionales exactos,
                    sin constantes libres (π, e, i) ni nodos de cálculo/Root/Call,
                    de grado ≤ 8. El kernel exige que ``B`` no sea el polinomio
                    cero, que ``deg(R) < deg(B)`` (con la convención ``deg(0) = -1``,
                    de modo que un divisor constante exige resto nulo) y re-deriva
                    la identidad ``A ≡ B·Q + R`` con el MISMO comparador exacto que
                    ``induccion_polinomica`` (cualquier método numérico se rechaza).
                    Nunca lee el cociente o el resto declarados como prueba: todo
                    se calcula aquí. No ejecuta el algoritmo de división ni afirma
                    unicidad: sólo comprueba la identidad y la cota de grado.

Los enunciados finitos ``Pert``/``ParaTodo``, las cadenas de desigualdad y las
congruencias son azúcar sintáctico con semántica deliberadamente acotada: NO
son lógica de predicados general, no se pueden anidar, y sus valores son
literales exactos (racionales o enteros, según la regla).

Lo que NO se afirma: que esto sea un probador automático, que cubra lógica de
predicados, cuantificadores infinitos, razonamiento libre o refutación simbólica
arbitraria (incluida la exhaustividad de un ``por_casos`` fuera de su lista
declarada o la corrección de una identidad polinómica cualquiera), ni que valide
las 6 trazas axiomáticas de ``teoremas_calculo.py`` (son texto de manual: véase
:func:`clasifica_traza`). Cada regla acotada sólo re-deriva la forma descrita
arriba; las ocho últimas no son probadores generales. En particular
``raiz_exacta`` NO resuelve raíces simbólicas en general: acepta la identidad
clásica ``sqrt(S²)=|S|`` SÓLO en la forma acotada declarada arriba (abs único
como lado derecho, ``S`` polinómico acotado, no negatividad de ``|S|``
declarada por la semántica del nodo, NO calculada); cualquier otra forma con
abs o cualquier signo simbólico se rechaza (fail closed). Tampoco se afirma
que ``recurrencia_lineal`` pruebe unicidad ni que cubra recurrencias de orden
superior, coeficientes simbólicos ni formas cerradas fuera del dominio
``c·b^n·n^k`` acotado. Tampoco se afirma que ``division_polinomica`` ejecute la
división euclídea ni que pruebe unicidad del cociente y el resto: sólo re-deriva
la identidad ``A = B·Q + R`` y la cota ``deg(R) < deg(B)`` bajo el dominio
polinómico acotado declarado (una variable, coeficientes racionales, grado ≤ 8).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction
from math import comb

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V

#: reglas que el kernel sabe re-derivar. Nada más es aceptado.
REGLAS = (
    "identidad", "sustitucion", "transitividad", "hipotesis", "teorema",
    "pertenencia_finita", "cuantificador_finito",
    "desigualdad_cadena", "congruencia", "por_casos",
    "induccion_polinomica", "absurdo",
    "recurrencia_lineal", "raiz_exacta", "division_polinomica",
    "induccion_suma", "induccion_producto",
)

#: topes duros del dominio de cada regla (no prueban corrección por sí solos).
LIMITE_PERT = 64
LIMITE_PARATODO = 500
#: desigualdad_cadena: 2..16 términos racionales por cadena.
LIMITE_CADENA = 16
#: congruencia: |a|, |b| y n como máximo 10**12; n ≥ 2; 1 o 2 enunciados.
LIMITE_CONG = 10 ** 12
#: por_casos: 1..64 valores en la partición finita declarada.
LIMITE_CASOS = 64
#: induccion_polinomica: grado ≤ 8 en la variable; 1..4 bases en 0..8.
LIMITE_GRADO = 8
LIMITE_BASES = 4
LIMITE_BASE_VALOR = 8
#: absurdo: 2..8 cadenas racionales (cada una con ≤ LIMITE_CADENA términos).
LIMITE_ABSURDO = 8
#: recurrencia_lineal: 1..8 condiciones iniciales, índices enteros en 0..64,
#: forma cerrada ``c·b^n·n^k`` con b racional positivo, k ≤ LIMITE_GRADO y
#: coeficientes/base con ≤ 256 bits (cota de tamaño, no de corrección).
LIMITE_INICIO = 8
LIMITE_INDICE_INICIO = 64
LIMITE_BITS_EXP = 256
LIMITE_TERMINOS_EXP = 64
#: raiz_exacta: misma cota de grado que induccion_polinomica (≤ 8); en el lado
#: derecho se admite una única raíz cuadrada cerrada como átomo. El caso
#: acotado ``sqrt(S²)=|S|`` usa un único nodo abs como lado derecho y sujetaba
#: ``S`` a esta misma cota de grado (sin contar el abs como raíz ni como átomo).
LIMITE_RAIZ_ATOMOS = 1
#: division_polinomica: A, B, Q y R comparten la cota de grado de
#: induccion_polinomica (≤ 8) en una sola variable; B ≠ 0 y deg(R) < deg(B)
#: (con deg(0) = -1). No hay cota nueva: se reutiliza LIMITE_GRADO.

#: sellos de un ResultadoTeorema que NO pueden servir de justificación.
_SELLOS_RECHAZADOS = ("invalido", "no_aplicable", "solo_numerico")


@dataclass(frozen=True)
class PertStmt:
    """``Pert(x, [v1, ...])`` ya re-leído: valor y lista exactos."""

    x: Fraction
    valores: tuple[Fraction, ...]


@dataclass(frozen=True)
class ParaTodoStmt:
    """``ParaTodo(var, [v1, ...], L, R)`` ya re-leído; el cuerpo es ``L = R``."""

    var: str
    valores: tuple[Fraction, ...]
    L: mx.Expr
    R: mx.Expr


@dataclass(frozen=True)
class _Booleano:
    """Conclusión lógica de una regla finita.

    ``enunciado`` guarda la regla re-derivada (``PertStmt``/``ParaTodoStmt``/
    ``CongStmt``) para que la tesis pueda ser el propio enunciado re-derivado.
    Un literal ``verdadero``/``falso`` usado como tesis lo tiene a ``None``.
    """

    valor: bool
    enunciado: object = None


@dataclass(frozen=True)
class _Desigualdad:
    """Relación re-derivada entre el primero y el último término de una cadena.

    ``lhs``/``rhs`` son ``Fraction`` exactos y ``relacion`` uno de
    ``< <= > >= =``. Es el tipo de conclusión de ``desigualdad_cadena`` y también
    el de su tesis (se escribe como ``"1/2 < 3/4"``).
    """

    lhs: Fraction
    relacion: str
    rhs: Fraction


@dataclass(frozen=True)
class CongStmt:
    """``a ≡ b (mod n)`` ya re-leída: a, b, n enteros exactos con n ≥ 2."""

    a: int
    b: int
    n: int


@dataclass(frozen=True)
class _Induccion:
    """Identidad polinómica re-derivada por ``induccion_polinomica``.

    Guarda los ``L``/``R`` exactos ya validados para que la tesis pueda ser la
    igualdad ``L = R`` (se comparan lado a lado por ruta exacta) o un booleano.
    """

    L: mx.Expr
    R: mx.Expr
    var: str


@dataclass(frozen=True)
class _Absurdo:
    """Contradicción de orden racional re-derivada por ``absurdo``.

    ``restricciones`` son los eslabones exactos leídos de las cadenas y
    ``hip_igualdades`` las igualdades declaradas como hipótesis: por ``ex falso``
    acotado la tesis puede ser «falso» o una de esas igualdades, nunca otra.
    """

    restricciones: tuple[tuple[Fraction, str, Fraction], ...]
    hip_igualdades: tuple[tuple[mx.Expr, mx.Expr], ...]


@dataclass(frozen=True)
class _Recurrencia:
    """Forma cerrada re-derivada por ``recurrencia_lineal``.

    Guarda la forma cerrada ``F`` y el lado izquierdo declarado ``a(n)`` para
    que la tesis pueda ser la igualdad ``a(n) = F`` o el booleano «verdadero».
    NO afirma unicidad: sólo que ``F`` satisface la recurrencia y el inicio.
    """

    var: str
    F: mx.Expr
    cerrada_izq: mx.Expr
    r: Fraction
    s: Fraction
    inicial: tuple[tuple[int, Fraction], ...]


@dataclass(frozen=True)
class _Raiz:
    """Igualdad de raíz re-derivada por ``raiz_exacta``.

    ``lhs`` es el nodo ``Root(2, E)`` leído de ``sqrt(E)`` / ``E^(1/2)``;
    ``R`` es el lado derecho; ``valor`` es el valor lógico re-derivado para la
    igualdad ``lhs = R`` (nunca se toma del certificado).
    """

    lhs: mx.Expr
    E: mx.Expr
    R: mx.Expr
    valor: bool


@dataclass(frozen=True)
class _Division:
    """División euclídea re-derivada por ``division_polinomica``.

    Guarda los cuatro polinomios exactos ya validados y ``identidad`` (el lado
    derecho ``B·Q + R`` construido por el kernel) para que la tesis pueda ser la
    igualdad ``A = B·Q + R``, comparada lado a lado por ruta exacta, o un
    booleano. NO afirma unicidad ni ejecuta el algoritmo de división: sólo que
    la identidad se re-deriva y que ``deg(R) < deg(B)`` con ``B ≠ 0``.
    """

    A: mx.Expr
    B: mx.Expr
    Q: mx.Expr
    R: mx.Expr
    var: str
    identidad: mx.Expr


def _rechazar(motivo: str) -> None:
    """Todo fallo de un paso se reporta como DISCREPANT (nunca como éxito)."""
    raise C.error("DISCREPANT", motivo)


def _divide_args(cuerpo: str) -> list[str]:
    """Divide por comas de nivel 0 respetando paréntesis Y corchetes.

    No se usa ``mx.parse`` para los enunciados finitos: ``normaliza_entrada``
    convertiría los ``[]`` en ``()`` y ``Pert``/``ParaTodo`` no son funciones
    registradas. Aquí se leen como lo que son: enunciados del kernel.
    """
    out: list[str] = []
    nivel, inicio = 0, 0
    for i, ch in enumerate(cuerpo):
        if ch in "([":
            nivel += 1
        elif ch in ")]":
            nivel -= 1
            if nivel < 0:
                _rechazar("paréntesis o corchetes desbalanceados en el enunciado")
        elif ch == "," and nivel == 0:
            out.append(cuerpo[inicio:i].strip())
            inicio = i + 1
    out.append(cuerpo[inicio:].strip())
    if nivel != 0:
        _rechazar("paréntesis o corchetes sin cerrar en el enunciado")
    return out


def _lista_racional(texto: str, *, tope: int, que: str) -> tuple[Fraction, ...]:
    """Lista explícita ``[v1, ...]`` de racionales exactos, con tope duro."""
    t = texto.strip()
    if not (t.startswith("[") and t.endswith("]")):
        _rechazar(f"{que}: la lista debe ir entre corchetes [v1, v2, ...] («{texto}»)")
    cuerpo = t[1:-1].strip()
    items = [] if not cuerpo else _divide_args(cuerpo)
    if len(items) > tope:
        _rechazar(f"{que}: lista de {len(items)} valores supera el tope de {tope}")
    valores: list[Fraction] = []
    for item in items:
        try:
            expr = mx.parse(item)
            valor = mx.exact_value(expr)
        except Exception as exc:  # noqa: BLE001 - un valor ilegible nunca prueba nada
            _rechazar(f"{que}: no se lee el valor «{item}» ({exc})")
        if valor is None:
            _rechazar(f"{que}: «{item}» no es un racional exacto")
        valores.append(valor)
    return tuple(valores)


def _parse_pert(texto: str, *, que: str) -> PertStmt:
    """``Pert(x, [v1, ...])``: x y la lista se re-leen de forma exacta."""
    cuerpo = texto[len("Pert("):-1]
    args = _divide_args(cuerpo)
    if len(args) != 2:
        _rechazar(f"{que}: Pert(x, [v1, ...]) necesita 2 argumentos; llegaron {len(args)}")
    try:
        valor = mx.exact_value(mx.parse(args[0]))
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: no se lee x «{args[0]}» ({exc})")
    if valor is None:
        _rechazar(f"{que}: x «{args[0]}» debe ser un racional exacto")
    return PertStmt(valor, _lista_racional(args[1], tope=LIMITE_PERT, que=que))


def _parse_paratodo(texto: str, *, que: str) -> ParaTodoStmt:
    """``ParaTodo(var, [v1, ...], L, R)``: cuerpo = una sola igualdad ``L = R``."""
    cuerpo = texto[len("ParaTodo("):-1]
    args = _divide_args(cuerpo)
    if len(args) != 4:
        _rechazar(f"{que}: ParaTodo(var, [v1, ...], L, R) necesita 4 argumentos; "
                  f"llegaron {len(args)}")
    var = args[0].strip()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var}» no es un nombre de variable válido")
    valores = _lista_racional(args[1], tope=LIMITE_PARATODO, que=que)
    if not valores:
        _rechazar(f"{que}: lista vacía (cuantificador de 0 instancias) — "
                  "sin instancias no hay nada re-derivado")
    try:
        # mx.parse rechaza '=' y también Pert/ParaTodo anidados: el cuerpo queda
        # forzado a ser una única igualdad entre dos expresiones.
        izq, der = mx.parse(args[2]), mx.parse(args[3])
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: el cuerpo L = R no se lee ({exc})")
    return ParaTodoStmt(var, valores, izq, der)


# --- helpers de las tres reglas nuevas -------------------------------------

def _racional_literal(texto: str, *, que: str) -> Fraction:
    """Lee un literal racional exacto. π, raíces y símbolos se rechazan (fail closed)."""
    t = texto.strip()
    if not t:
        _rechazar(f"{que}: falta un literal racional")
    try:
        valor = mx.exact_value(mx.parse(t))
    except Exception as exc:  # noqa: BLE001 - un literal ilegible nunca prueba nada
        _rechazar(f"{que}: «{t}» no es un racional exacto legible ({exc})")
    if valor is None:
        _rechazar(f"{que}: «{t}» no es un racional exacto")
    return valor


def _racional_python(valor: object, *, que: str) -> Fraction:
    """Lee un racional que llega ya como objeto Python (str/int/Fraction)."""
    if isinstance(valor, bool) or not isinstance(valor, (str, int, Fraction)):
        _rechazar(f"{que}: «{valor!r}» no es un literal racional")
    try:
        expr = mx.parse(valor) if isinstance(valor, str) else mx.Num(valor)
        exacto = mx.exact_value(expr)
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: «{valor!r}» no se lee como racional exacto ({exc})")
    if exacto is None:
        _rechazar(f"{que}: «{valor!r}» no es un racional exacto")
    return exacto


#: los operadores de relación se parten en orden: «<=» antes que «<», etc.
_RELOP_TOKEN = re.compile(r"(<=|>=|<|>|=)")
_RELOPS_ORDEN = ("<", "<=", ">", ">=", "=")


def _cumple_rel(izq: Fraction, der: Fraction, relacion: str) -> bool:
    """Comprueba un eslabón con comparación exacta de ``Fraction``."""
    if relacion == "<":
        return izq < der
    if relacion == "<=":
        return izq <= der
    if relacion == ">":
        return izq > der
    if relacion == ">=":
        return izq >= der
    return izq == der  # «=»


def _texto_desig(d: _Desigualdad) -> str:
    return f"{d.lhs} {d.relacion} {d.rhs}"


def _parse_desigualdad(texto: object, *, que: str) -> _Desigualdad:
    """Parte y RE-DERIVA una cadena de racionales; devuelve su conclusión.

    2..16 términos, relaciones ``< <= > >= =``, dirección monótona (todas
    no-decrecientes o todas no-crecientes) y cada eslabón verificado con
    ``Fraction``. La conclusión es la relación entre el primero y el último:
    estricta si aparece algún eslabón estricto, ``=`` si todos son ``=``, y
    ``<=``/``>=`` en el resto de los casos.
    """
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: la cadena de desigualdades debe ser texto no vacío")
    partes = _RELOP_TOKEN.split(texto.strip())
    terminos, rels = partes[0::2], partes[1::2]
    if len(terminos) < 2:
        _rechazar(f"{que}: la cadena necesita al menos 2 términos (llegaron {len(terminos)})")
    if len(terminos) > LIMITE_CADENA:
        _rechazar(f"{que}: cadena de {len(terminos)} términos supera el tope de "
                  f"{LIMITE_CADENA}")
    if len(rels) != len(terminos) - 1 or any(r not in _RELOPS_ORDEN for r in rels):
        _rechazar(f"{que}: la cadena de relaciones está mal formada")
    valores = tuple(_racional_literal(t, que=que) for t in terminos)
    for idx, (a, b, rel) in enumerate(zip(valores, valores[1:], rels), start=1):
        if not _cumple_rel(a, b, rel):
            _rechazar(f"{que}: el eslabón {idx} ({a} {rel} {b}) no se cumple")
    creciente = all(r in ("<", "<=", "=") for r in rels)
    decreciente = all(r in (">", ">=", "=") for r in rels)
    if not creciente and not decreciente:
        _rechazar(f"{que}: dirección no monótona en {list(rels)}; el kernel sólo "
                  f"encadena una dirección (documentado en el docstring)")
    if all(r == "=" for r in rels):
        relacion = "="
    elif creciente:
        relacion = "<" if "<" in rels else "<="
    else:
        relacion = ">" if ">" in rels else ">="
    return _Desigualdad(valores[0], relacion, valores[-1])


#: «a ≡ b (mod n)», también «a = b (mod n)». Los grupos 1 y 3 no llevan
#: paréntesis, ≡ ni =; el módulo va entre paréntesis detrás de «mod».
_CONG_RE = re.compile(
    r"^\s*([^()≡=]+?)\s*(≡|=)\s*([^()≡=]+?)\s*\(\s*mod\s+([^()]+?)\s*\)\s*$",
    re.IGNORECASE,
)


def _entero_acotado(texto: str, *, que: str, nombre: str) -> int:
    """Lee un entero exacto y comprueba el tope duro |valor| ≤ 10**12."""
    valor = _racional_literal(texto, que=f"{que} ({nombre})")
    if valor.denominator != 1:
        _rechazar(f"{que}: {nombre} debe ser un entero exacto (llegó {valor})")
    entero = int(valor)
    if abs(entero) > LIMITE_CONG:
        _rechazar(f"{que}: |{nombre}| supera el tope de {LIMITE_CONG}")
    return entero


def _parse_cong(texto: object, *, que: str) -> CongStmt:
    """Lee y acota ``a ≡ b (mod n)``; rechaza no enteros, módulos y sintaxis malos."""
    if not isinstance(texto, str):
        _rechazar(f"{que}: el enunciado de congruencia debe ser texto")
    m = _CONG_RE.fullmatch(texto.strip())
    if not m:
        _rechazar(f"{que}: se esperaba «a ≡ b (mod n)» o «a = b (mod n)»; "
                  f"llegó «{texto}»")
    a = _entero_acotado(m.group(1), que=que, nombre="a")
    b = _entero_acotado(m.group(3), que=que, nombre="b")
    n = _entero_acotado(m.group(4), que=que, nombre="n")
    if n < 2:
        _rechazar(f"{que}: el módulo n debe ser ≥ 2 (llegó {n})")
    return CongStmt(a, b, n)


# --- helpers de induccion_polinomica ----------------------------------------

#: nodos permitidos en un polinomio acotado: aritmética exacta de mx, sin
#: constantes ni llamadas (Root/Call y objetos de cálculo se rechazan).
_NODOS_POLI = (mx.Num, mx.Sym, mx.Add, mx.Sub, mx.Mul, mx.Div, mx.Pow, mx.Neg)


def _estructura_polinomio(e: mx.Expr) -> bool:
    """Sólo átomos y aritmética; rechaza Root, Call, Const y objetos de cálculo."""
    if isinstance(e, (mx.Num, mx.Sym)):
        return True
    if isinstance(e, mx.Neg):
        return _estructura_polinomio(e.arg)
    if isinstance(e, mx.Pow):
        return _estructura_polinomio(e.base) and _estructura_polinomio(e.exponent)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return _estructura_polinomio(e.left) and _estructura_polinomio(e.right)
    return False


def _grado_polinomio(e: mx.Expr, var: str) -> int | None:
    """Grado exacto con los coeficientes racionales del motor; None si no lo es."""
    coefs = mx._coeficientes(e, var)
    if coefs is None:
        return None
    while len(coefs) > 1 and coefs[-1] == 0:
        coefs.pop()
    return len(coefs) - 1


def _expr_polinomica(texto, var: str, *, que: str) -> mx.Expr:
    """Lee y acota una expresión polinómica en la única variable ``var``."""
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: L y R deben ser expresiones textuales")
    try:
        e = mx.parse(texto)
    except Exception as exc:  # noqa: BLE001 - un parseo ajeno no prueba nada
        _rechazar(f"{que}: «{texto}» no se lee como expresión ({exc})")
    try:
        libres = mx.variables(e)
        constantes = mx.constants(e)
        estructura_ok = _estructura_polinomio(e)
        grado = _grado_polinomio(e, var)
    except Exception as exc:  # noqa: BLE001 - cualquier duda se rechaza (fail closed)
        _rechazar(f"{que}: no se puede acotar «{texto}» como polinomio ({exc})")
    if libres - {var}:
        _rechazar(f"{que}: «{texto}» usa variables distintas de «{var}»")
    if constantes:
        _rechazar(f"{que}: «{texto}» contiene constantes libres (π, e, i); fail closed")
    if not estructura_ok:
        _rechazar(f"{que}: «{texto}» contiene nodos no aritméticos (raíz, función, cálculo)")
    if grado is None or grado > LIMITE_GRADO:
        _rechazar(f"{que}: «{texto}» no es un polinomio en «{var}» de grado ≤ "
                  f"{LIMITE_GRADO}")
    return e


def _bases_induccion(crudos, *, que: str) -> tuple[int, ...]:
    """1..4 bases enteras exactas, distintas y en 0..8."""
    if not isinstance(crudos, (list, tuple)) or not (1 <= len(crudos) <= LIMITE_BASES):
        _rechazar(f"{que}: «base» debe tener entre 1 y {LIMITE_BASES} valores")
    bases = []
    for crudo in crudos:
        valor = _racional_python(crudo, que=que)
        if valor.denominator != 1:
            _rechazar(f"{que}: cada base debe ser un entero literal (llegó {valor})")
        entero = int(valor)
        if not 0 <= entero <= LIMITE_BASE_VALOR:
            _rechazar(f"{que}: la base {entero} está fuera de 0..{LIMITE_BASE_VALOR}")
        bases.append(entero)
    if len(set(bases)) != len(bases):
        _rechazar(f"{que}: hay bases duplicadas")
    return tuple(bases)


def _induccion_rederivada(antes, *, que: str) -> _Induccion:
    """Re-deriva L(n)=R(n): bases exactas y paso simbólico n→n+1.

    Nunca lee ``despues``: el resultado se calcula aquí. El paso prueba
    ``L(n+1)=R(n+1)`` como identidad polinómica INDEPENDIENTEMENTE (más fuerte
    que usar ``L(n)=R(n)`` como hipótesis inductiva: es una identidad global que
    también fuerza L≡R; se documenta, no se oculta).
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, base, L, R}}")
    if set(antes) != {"var", "base", "L", "R"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, base, L y R "
                  "(sin campos anidados: no hay inducción anidada)")
    var = antes.get("var")
    if not isinstance(var, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var!r}» no es un nombre de variable válido")
    if var in ("pi", "e", "i", "j", "gamma"):
        _rechazar(f"{que}: «{var}» es un nombre reservado, no una variable")
    L = _expr_polinomica(antes.get("L"), var, que=f"{que} (L)")
    R = _expr_polinomica(antes.get("R"), var, que=f"{que} (R)")
    bases = _bases_induccion(antes.get("base"), que=f"{que} (base)")
    for base in bases:
        literal = mx.Num(Fraction(base))
        li = mx.substitute(L, var, literal)
        ri = mx.substitute(R, var, literal)
        _exactos(li, ri, f"{que}: base n={base}")
    n_mas_uno = mx.Add(mx.Sym(var), mx.Num(Fraction(1)))
    paso_L = mx.substitute(L, var, n_mas_uno)
    paso_R = mx.substitute(R, var, n_mas_uno)
    _exactos(paso_L, paso_R, f"{que}: paso n→n+1")
    return _Induccion(L, R, var)


@dataclass(frozen=True)
class _InduccionSuma:
    """Σ_{k=base}^{n} t(k) = F(n) re-derivada por ``induccion_suma`` (2026-12-07)."""

    termino: mx.Expr
    cerrada: mx.Expr
    var: str
    indice: str
    base: int


def _induccion_suma_rederivada(antes, *, que: str) -> _InduccionSuma:
    """Re-deriva Σ_{k=base}^{n} t(k) = F(n) para todo entero n ≥ base.

    ``antes`` = {var, indice, base, termino, cerrada}. Caso base: F(base) = t(base)
    por ruta exacta. Paso: F(n+1) = F(n) + t(n+1) como identidad polinómica en n
    (comparador exacto de ``induccion_polinomica``). t y F son polinomios de
    grado ≤ 8 con coeficientes racionales. Nunca lee ``despues``. No hay sumas
    dobles, ni términos no polinómicos, ni límites superiores distintos de n.
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, indice, base, termino, cerrada}}")
    if set(antes) != {"var", "indice", "base", "termino", "cerrada"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, indice, base, termino y "
                  "cerrada")
    var, indice = antes.get("var"), antes.get("indice")
    for nombre in (var, indice):
        if not isinstance(nombre, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nombre):
            _rechazar(f"{que}: «{nombre!r}» no es un nombre de variable válido")
        if nombre in ("pi", "e", "i", "j", "gamma"):
            _rechazar(f"{que}: «{nombre}» es un nombre reservado, no una variable")
    if var == indice:
        _rechazar(f"{que}: el índice de la suma y la variable deben ser distintos")
    termino = _expr_polinomica(antes.get("termino"), indice, que=f"{que} (termino)")
    cerrada = _expr_polinomica(antes.get("cerrada"), var, que=f"{que} (cerrada)")
    (base,) = _bases_induccion([antes.get("base")], que=f"{que} (base)")
    literal = mx.Num(Fraction(base))
    _exactos(mx.substitute(cerrada, var, literal), mx.substitute(termino, indice, literal),
             f"{que}: base {var}={base}")
    n_mas_uno = mx.Add(mx.Sym(var), mx.Num(Fraction(1)))
    _exactos(mx.substitute(cerrada, var, n_mas_uno),
             mx.Add(cerrada, mx.substitute(termino, indice, n_mas_uno)),
             f"{que}: paso F({var}+1) = F({var}) + t({var}+1)")
    return _InduccionSuma(termino, cerrada, var, indice, base)


#: induccion_producto: grados de los polinomios racionales y cota de Cauchy que
#: se recorre entero a entero (coste, no corrección).
LIMITE_GRADO_RACIONAL = 16
LIMITE_COTA_SIGNO = 10 ** 5
_RELACIONES_PRODUCTO = ("=", ">=", "<=", ">", "<")


def _racional_de(e: mx.Expr, var: str, *, que: str) -> tuple[list, list]:
    """(P, Q) con e = P/Q como polinomios en ``var`` con coeficientes racionales.

    Solo + − · / potencias enteras, racionales y la variable; cualquier otra cosa
    (constantes π/e/i, raíces, funciones) se rechaza.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    uno = [Fraction(1)]

    def rec(n):
        if isinstance(n, mx.Num):
            return [Fraction(n.value)], uno
        if isinstance(n, mx.Sym):
            if n.name != var:
                _rechazar(f"{que}: «{n.name}» no es la variable «{var}»")
            return [Fraction(0), Fraction(1)], uno
        if isinstance(n, mx.Neg):
            p, q = rec(n.arg)
            return PA.escala(p, -1), q
        if isinstance(n, (mx.Add, mx.Sub)):
            (p1, q1), (p2, q2) = rec(n.left), rec(n.right)
            a, b = PA.mul(p1, q2), PA.mul(p2, q1)
            return (PA.suma(a, b) if isinstance(n, mx.Add) else PA.resta(a, b)), PA.mul(q1, q2)
        if isinstance(n, mx.Mul):
            (p1, q1), (p2, q2) = rec(n.left), rec(n.right)
            return PA.mul(p1, p2), PA.mul(q1, q2)
        if isinstance(n, mx.Div):
            (p1, q1), (p2, q2) = rec(n.left), rec(n.right)
            if PA.es_cero(p2):
                _rechazar(f"{que}: división por cero")
            return PA.mul(p1, q2), PA.mul(q1, p2)
        if isinstance(n, mx.Pow) and isinstance(n.exponent, mx.Num) and \
                Fraction(n.exponent.value).denominator == 1:
            k = int(Fraction(n.exponent.value))
            if abs(k) > LIMITE_GRADO_RACIONAL:
                _rechazar(f"{que}: exponente {k} fuera de alcance")
            p, q = rec(n.base)
            if k < 0:
                if PA.es_cero(p):
                    _rechazar(f"{que}: división por cero")
                p, q, k = q, p, -k
            P_, Q_ = uno, uno
            for _ in range(k):
                P_, Q_ = PA.mul(P_, p), PA.mul(Q_, q)
            return P_, Q_
        _rechazar(f"{que}: solo cocientes de polinomios en «{var}» (llegó {mx.text(n)})")

    P_, Q_ = rec(e)
    P_, Q_ = PA.norm(P_), PA.norm(Q_)
    if len(P_) - 1 > LIMITE_GRADO_RACIONAL or len(Q_) - 1 > LIMITE_GRADO_RACIONAL:
        _rechazar(f"{que}: grado mayor que {LIMITE_GRADO_RACIONAL}")
    return P_, Q_


def _evalua_pol(p: list, x: Fraction) -> Fraction:
    t = Fraction(0)
    for c in reversed(p):
        t = t * x + c
    return t


def _signo_entero_desde(H: list, desde: int, *, que: str) -> set:
    """Conjunto de signos (−1, 0, 1) que toma el polinomio H en los enteros n ≥ desde.

    Exacto: por encima de la cota de Cauchy de las raíces el signo es el del
    coeficiente principal; por debajo se evalúa cada entero.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    H = PA.norm(H)
    if PA.es_cero(H):
        return {0}
    lider = H[-1]
    cota = 1 + max((abs(c / lider) for c in H[:-1]), default=Fraction(0))
    tope = int(cota) + 1
    if tope - desde > LIMITE_COTA_SIGNO:
        _rechazar(f"{que}: la cota de las raíces ({tope}) obliga a recorrer demasiados enteros")
    signos = set()
    for n in range(desde, max(desde, tope) + 1):
        v = _evalua_pol(H, Fraction(n))
        signos.add((v > 0) - (v < 0))
    signos.add(1 if lider > 0 else -1)
    return signos


def _separa_cota(e: mx.Expr, var: str, *, que: str):
    """F(n) = R(n)·bⁿ·(n!)ᵐ: separa de los factores de primer nivel (· / −) las
    potencias b^(n + c) con b racional > 0 y c entero, y los factoriales n!
    (2026-12-07). Devuelve (resto, b, m, constante) con F = resto·constante·bⁿ·(n!)ᵐ."""
    b, m, cte = Fraction(1), 0, Fraction(1)

    def es_n(x):
        return isinstance(x, mx.Sym) and x.name == var

    def rec(x, signo):
        nonlocal b, m, cte
        if isinstance(x, mx.Mul):
            return mx.Mul(rec(x.left, signo), rec(x.right, signo))
        if isinstance(x, mx.Div):
            return mx.Div(rec(x.left, signo), rec(x.right, -signo))
        if isinstance(x, mx.Neg):
            return mx.Neg(rec(x.arg, signo))
        if isinstance(x, mx.Pow) and isinstance(x.base, mx.Num) and var in mx.variables(x.exponent):
            # b^(α·n + β) con α, β enteros = (b^α)ⁿ · b^β
            try:
                eP, eQ = _racional_de(x.exponent, var, que=que)
            except Exception:  # noqa: BLE001
                eP, eQ = [], []
            if len(eQ) != 1 or len(eP) != 2 or any(Fraction(c / eQ[0]).denominator != 1
                                                    for c in eP):
                _rechazar(f"{que}: en b^(α·n + β) hacen falta α, β enteros")
            beta, alfa = (int(c / eQ[0]) for c in eP)
            base = Fraction(x.base.value)
            if base <= 0:
                _rechazar(f"{que}: en b^(α·n + β) hace falta b > 0")
            b *= base ** (alfa * signo)
            cte *= base ** (beta * signo)
            return mx.Num(Fraction(1))
        fact = x
        k = 1
        if isinstance(x, mx.Pow) and isinstance(x.exponent, mx.Num) and \
                Fraction(x.exponent.value).denominator == 1:
            fact, k = x.base, int(Fraction(x.exponent.value))
        if isinstance(fact, mx.Call) and fact.name == "factorial" and len(fact.args) == 1 \
                and var in mx.variables(fact.args[0]):
            # (n + c)! = n!·(n+1)⋯(n+c) (c > 0) o n!/(n(n−1)⋯(n+c+1)) (c < 0)
            try:
                aP, aQ = _racional_de(fact.args[0], var, que=que)
            except Exception:  # noqa: BLE001
                aP, aQ = [], []
            if aQ != [Fraction(1)] or len(aP) != 2 or aP[1] != 1 or aP[0].denominator != 1 \
                    or abs(aP[0]) > 4:
                _rechazar(f"{que}: solo (n + c)! con c entero, |c| ≤ 4")
            c = int(aP[0])
            m += k * signo
            if abs(m) > 4 or abs(k) > 4:
                _rechazar(f"{que}: (n!)^m con |m| > 4 fuera de alcance")
            n_ = mx.Sym(var)
            poli = mx.Num(Fraction(1))
            for j in (range(1, c + 1) if c > 0 else range(0, c, -1)):
                poli = mx.Mul(poli, mx.Add(n_, mx.Num(Fraction(j))))
            exp_ = k if c >= 0 else -k
            return mx.Pow(poli, mx.Num(Fraction(exp_))) if exp_ != 1 else poli
        return x

    resto = rec(e, 1)
    return resto, b, m, cte


@dataclass(frozen=True)
class _InduccionProducto:
    """Π_{k=inicio}^{n} t(k) R F(n) para todo n ≥ base, re-derivada (2026-12-07)."""

    relacion: str


def _induccion_producto_rederivada(antes, *, que: str) -> _InduccionProducto:
    """Re-deriva Π_{k=inicio}^{n} t(k) R F(n) (R en = ≥ ≤ > <) para todo entero n ≥ base.

    ``antes`` = {var, indice, inicio, base, termino, cota, relacion}; t es cociente
    de polinomios racionales y F(n) = R(n)·bⁿ·(n!)ᵐ con R racional, b > 0 racional
    y m entero (|m| ≤ 4); bⁿ y n! solo como factores de primer nivel. Base: el producto de inicio a base se
    calcula exactamente y se compara con F(base). Paso: con G(n) = F(n)·t(n+1) −
    F(n+1), se decide EXACTAMENTE el signo de G en todos los enteros n ≥ base
    (cota de Cauchy de las raíces + evaluación entera), y para las desigualdades
    también t(n+1) > 0 (multiplicar por t no invierte la relación). «=» exige G ≡ 0.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    claves = {"var", "indice", "inicio", "base", "termino", "cota", "relacion"}
    if not isinstance(antes, dict) or set(antes) != claves:
        _rechazar(f"{que}: «antes» debe tener exactamente {', '.join(sorted(claves))}")
    var, indice = antes["var"], antes["indice"]
    for nombre in (var, indice):
        if not isinstance(nombre, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nombre) \
                or nombre in ("pi", "e", "i", "j", "gamma"):
            _rechazar(f"{que}: «{nombre!r}» no es un nombre de variable válido")
    if var == indice:
        _rechazar(f"{que}: el índice y la variable deben ser distintos")
    relacion = antes["relacion"]
    if relacion not in _RELACIONES_PRODUCTO:
        _rechazar(f"{que}: relación {relacion!r} no admitida")
    inicio = _racional_python(antes["inicio"], que=f"{que} (inicio)")
    (base,) = _bases_induccion([antes["base"]], que=f"{que} (base)")
    if inicio.denominator != 1 or not 0 <= inicio <= base:
        _rechazar(f"{que}: «inicio» debe ser un entero en 0..base")
    for clave in ("termino", "cota"):
        if not isinstance(antes[clave], str):
            _rechazar(f"{que}: «{clave}» debe ser texto")
    try:
        t_expr, f_expr = mx.parse(antes["termino"]), mx.parse(antes["cota"])
    except Exception as exc:  # noqa: BLE001 - un parseo ajeno no prueba nada
        _rechazar(f"{que}: no se lee ({exc})")
    tP, tQ = _racional_de(t_expr, indice, que=f"{que} (termino)")
    resto_f, b_exp, m_fact, cte_f = _separa_cota(f_expr, var, que=f"{que} (cota)")
    fP, fQ = _racional_de(resto_f, var, que=f"{que} (cota)")
    fP = PA.escala(fP, cte_f)

    def val(P_, Q_, x):
        d = _evalua_pol(Q_, Fraction(x))
        if d == 0:
            _rechazar(f"{que}: denominador nulo en {x}")
        return _evalua_pol(P_, Fraction(x)) / d

    # denominadores sin ceros en el dominio (t en k ≥ inicio, F en n ≥ base)
    if 0 in _signo_entero_desde(tQ, int(inicio), que=f"{que} (termino)") or \
            0 in _signo_entero_desde(fQ, base, que=f"{que} (cota)"):
        _rechazar(f"{que}: un denominador se anula en el dominio")
    # base
    prod = Fraction(1)
    for k in range(int(inicio), base + 1):
        prod *= val(tP, tQ, k)
    fb = val(fP, fQ, base) * b_exp ** base * Fraction(math.factorial(base)) ** m_fact
    ok_base = {"=": prod == fb, ">=": prod >= fb, "<=": prod <= fb,
               ">": prod > fb, "<": prod < fb}[relacion]
    if not ok_base:
        _rechazar(f"{que}: base n={base}: producto {prod} no cumple {relacion} {fb}")
    # paso: G(n) = F(n)·t(n+1) − F(n+1), como P/Q en n
    n1 = [Fraction(1), Fraction(1)]                      # n + 1

    def compone(p):                                      # p(n + 1)
        out = [Fraction(0)]
        for c in reversed(p):
            out = PA.suma(PA.mul(out, n1), [c])
        return out
    tP1, tQ1 = compone(tP), compone(tQ)
    fP1, fQ1 = compone(fP), compone(fQ)
    # F(n+1) = bⁿ(n!)ᵐ · [b·(n+1)ᵐ·R(n+1)]: el factor común bⁿ(n!)ᵐ > 0 no cambia el signo
    fP1 = PA.escala(fP1, b_exp)
    for _ in range(max(m_fact, 0)):
        fP1 = PA.mul(fP1, n1)
    for _ in range(max(-m_fact, 0)):
        fQ1 = PA.mul(fQ1, n1)
    num = PA.resta(PA.mul(PA.mul(fP, tP1), fQ1), PA.mul(fP1, PA.mul(fQ, tQ1)))
    den = PA.mul(PA.mul(fQ, tQ1), fQ1)
    signo_G = _signo_entero_desde(PA.mul(num, den), base, que=f"{que} (paso)")
    if relacion == "=":
        if not PA.es_cero(PA.norm(num)):
            _rechazar(f"{que}: paso: F(n)·t(n+1) ≠ F(n+1)")
    else:
        signo_t = _signo_entero_desde(PA.mul(tP1, tQ1), base, que=f"{que} (termino)")
        if signo_t != {1}:
            _rechazar(f"{que}: t(n+1) no es positivo para todo n ≥ {base}")
        if relacion in (">=", ">") and -1 in signo_G:
            _rechazar(f"{que}: paso: F(n)·t(n+1) < F(n+1) para algún n ≥ {base}")
        if relacion in ("<=", "<") and 1 in signo_G:
            _rechazar(f"{que}: paso: F(n)·t(n+1) > F(n+1) para algún n ≥ {base}")
    return _InduccionProducto(relacion)


# --- helpers de division_polinomica -----------------------------------------

def _poli_div(texto, var: str, *, que: str) -> mx.Expr:
    """Lee uno de A/B/Q/R bajo el MISMO dominio que ``induccion_polinomica``.

    Reutiliza ``_expr_polinomica`` (una variable, racionales, sin constantes ni
    nodos de cálculo/Root/Call, grado ≤ LIMITE_GRADO); sólo cambia el mensaje de
    error para que nombre el campo leído en lugar de «L y R».
    """
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: debe ser una expresión polinómica textual")
    return _expr_polinomica(texto, var, que=que)


def _coefs_normalizados(e: mx.Expr, var: str, *, que: str) -> list[Fraction]:
    """Coeficientes exactos ascendentes, recortando los ceros de más a la derecha."""
    try:
        coefs = mx._coeficientes(e, var)
    except Exception as exc:  # noqa: BLE001 - cualquier duda se rechaza (fail closed)
        _rechazar(f"{que}: no se pueden leer los coeficientes ({exc})")
    if coefs is None:
        _rechazar(f"{que}: no es un polinomio en «{var}»")
    while len(coefs) > 1 and coefs[-1] == 0:
        coefs.pop()
    return coefs


def _grado_div(coefs: list[Fraction]) -> int:
    """Grado con la convención ``deg(0) = -1`` (necesaria para divisor const.)."""
    return -1 if (len(coefs) == 1 and coefs[0] == 0) else len(coefs) - 1


def _division_rederivada(antes, *, que: str) -> _Division:
    """Re-deriva ``A = B·Q + R`` con ``B ≠ 0`` y ``deg(R) < deg(B)``.

    Nunca lee el cociente o el resto declarados como prueba: construye ``B·Q+R``
    y lo compara con ``A`` por la ruta exacta de ``_exactos`` (mismo helper que
    ``induccion_polinomica``, que rechaza métodos numéricos). Los grados se leen
    de los coeficientes exactos de ``mx``, no de una evaluación en puntos.
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, A, B, Q, R}}")
    if set(antes) != {"var", "A", "B", "Q", "R"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, A, B, Q y R "
                  "(sin campos anidados)")
    var = antes.get("var")
    if not isinstance(var, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var!r}» no es un nombre de variable válido")
    if var in ("pi", "e", "i", "j", "gamma"):
        _rechazar(f"{que}: «{var}» es un nombre reservado, no una variable")
    A = _poli_div(antes.get("A"), var, que=f"{que} (A)")
    B = _poli_div(antes.get("B"), var, que=f"{que} (B)")
    Q = _poli_div(antes.get("Q"), var, que=f"{que} (Q)")
    R = _poli_div(antes.get("R"), var, que=f"{que} (R)")

    grado_B = _grado_div(_coefs_normalizados(B, var, que=f"{que} (B)"))
    if grado_B < 0:
        _rechazar(f"{que}: el divisor B no puede ser el polinomio cero")
    grado_R = _grado_div(_coefs_normalizados(R, var, que=f"{que} (R)"))
    if grado_R >= grado_B:
        _rechazar(f"{que}: el resto debe tener grado menor que el divisor "
                  f"(grado R = {grado_R}, grado B = {grado_B})")

    identidad = mx.Add(mx.Mul(B, Q), R)
    _exactos(A, identidad, f"{que}: A = B*Q + R por ruta exacta")
    return _Division(A, B, Q, R, var, identidad)


# --- helpers de recurrencia_lineal y raiz_exacta -----------------------------

def _equiv_triestado(a: mx.Expr, b: mx.Expr, motivo: str) -> bool:
    """Igualdad decidida por ``check_equivalence`` (mismo helper exacto).

    ``True``: el comparador encontró una ruta exacta. ``False``: no encontró
    forma normal común (NO es una desigualdad probada; quien llama debe decidir
    por otra ruta exacta). Un método numérico se rechaza SIEMPRE, aunque el
    comparador diga que coinciden: aquí nunca se acepta un muestreo.
    """
    try:
        igual, metodo, _detalle = V.check_equivalence(a, b)
    except Exception as exc:  # noqa: BLE001 - un comparador que revienta no prueba
        _rechazar(f"{motivo}: el comparador exacto falló ({exc})")
    if any(k in metodo for k in ("numér", "puntos", "muestre")):
        _rechazar(f"{motivo}: el método no es exacto ({metodo}); se rechaza")
    return bool(igual)


def _exacto_seguro(e: mx.Expr) -> Fraction | None:
    """``mx.exact_value`` sin lanzar: cualquier duda se convierte en ``None``."""
    try:
        return mx.exact_value(e)
    except Exception:  # noqa: BLE001
        return None


# -- recurrencia_lineal: sintaxis y forma normal acotada c·b^n·n^k -----------

#: sintaxis literal y explícita de la recurrencia y de la forma cerrada. El
#: función es siempre ``a``, el desplazamiento siempre +1 y la variable debe
#: coincidir con el campo ``var``; ``s`` puede escribirse con signo separado.
_REC_RE = re.compile(
    r"^\s*a\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\+\s*1\s*\)\s*=\s*"
    r"(.+?)\s*\*\s*a\(\s*\1\s*\)\s*([+-])\s*(.+?)\s*$"
)
_CERRADA_RE = re.compile(
    r"^\s*a\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)\s*=\s*(.+?)\s*$"
)

#: término ``(base, k)`` de la forma normal: coeficiente · base^n · n^k.
#: ``base = 1`` es la parte polinómica (1^n = 1). Todo coeficiente es Fraction.
_Termino = tuple[Fraction, int]


def _bits_acotados(v: Fraction) -> bool:
    return (v.numerator.bit_length() <= LIMITE_BITS_EXP and
            v.denominator.bit_length() <= LIMITE_BITS_EXP)


def _canon_limpio(out: dict[_Termino, Fraction], que: str) -> dict[_Termino, Fraction] | None:
    limpio = {k: v for k, v in out.items() if v != 0}
    if len(limpio) > LIMITE_TERMINOS_EXP or any(not _bits_acotados(v) for v in limpio.values()):
        return None
    return limpio


def _canon_mul(a: dict[_Termino, Fraction] | None,
               b: dict[_Termino, Fraction] | None,
               que: str) -> dict[_Termino, Fraction] | None:
    if a is None or b is None:
        return None
    out: dict[_Termino, Fraction] = {}
    for (base1, k1), c1 in a.items():
        for (base2, k2), c2 in b.items():
            k = k1 + k2
            if k > LIMITE_GRADO:
                return None
            base = base1 * base2
            if base <= 0 or not _bits_acotados(base):
                return None
            out[(base, k)] = out.get((base, k), Fraction(0)) + c1 * c2
    return _canon_limpio(out, que)


def _canon_exp(e: mx.Expr, var: str, que: str, presupuesto: list[int]
               ) -> dict[_Termino, Fraction] | None:
    """Normaliza ``Σ c·b^n·n^k`` con Fraction, o ``None`` si sale del dominio.

    Es una forma normal ACOTADA, no un probador general: b racional positivo,
    exponente entero de n acotado, k ≤ LIMITE_GRADO y presupuesto de nodos.
    Ninguna ruta usa números de coma flotante.
    """
    presupuesto[0] -= 1
    if presupuesto[0] < 0:
        return None
    if isinstance(e, mx.Num):
        return {(Fraction(1), 0): e.value} if _bits_acotados(e.value) else None
    if isinstance(e, mx.Sym):
        return {(Fraction(1), 1): Fraction(1)} if e.name == var else None
    if isinstance(e, mx.Neg):
        hijo = _canon_exp(e.arg, var, que, presupuesto)
        return None if hijo is None else {k: -v for k, v in hijo.items()}
    if isinstance(e, (mx.Add, mx.Sub)):
        izq = _canon_exp(e.left, var, que, presupuesto)
        der = _canon_exp(e.right, var, que, presupuesto)
        if izq is None or der is None:
            return None
        signo = Fraction(1) if isinstance(e, mx.Add) else Fraction(-1)
        out = dict(izq)
        for k, v in der.items():
            out[k] = out.get(k, Fraction(0)) + signo * v
        return _canon_limpio(out, que)
    if isinstance(e, mx.Mul):
        return _canon_mul(_canon_exp(e.left, var, que, presupuesto),
                          _canon_exp(e.right, var, que, presupuesto), que)
    if isinstance(e, mx.Div):
        denominador = _exacto_seguro(e.right)
        if denominador is None or denominador == 0 or not _bits_acotados(denominador):
            return None
        hijo = _canon_exp(e.left, var, que, presupuesto)
        if hijo is None:
            return None
        return _canon_limpio({k: v / denominador for k, v in hijo.items()}, que)
    if isinstance(e, mx.Pow):
        exp = e.exponent
        if isinstance(exp, mx.Num):
            m = exp.value
            if m.denominator != 1 or not 0 <= m <= LIMITE_GRADO:
                return None
            base = _canon_exp(e.base, var, que, presupuesto)
            if base is None:
                return None
            out: dict[_Termino, Fraction] = {(Fraction(1), 0): Fraction(1)}
            for _ in range(int(m)):
                out = _canon_mul(out, base, que)
                if out is None:
                    return None
            return out
        if isinstance(exp, mx.Sym) and exp.name == var:
            base = _exacto_seguro(e.base)
            if base is None or base <= 0 or not _bits_acotados(base):
                return None
            return {(base, 0): Fraction(1)}
        if isinstance(exp, mx.Add):
            if isinstance(exp.left, mx.Sym) and exp.left.name == var and \
                    isinstance(exp.right, mx.Num):
                m = exp.right.value
            elif isinstance(exp.right, mx.Sym) and exp.right.name == var and \
                    isinstance(exp.left, mx.Num):
                m = exp.left.value
            else:
                return None
        elif isinstance(exp, mx.Sub) and isinstance(exp.left, mx.Sym) and \
                exp.left.name == var and isinstance(exp.right, mx.Num):
            m = -exp.right.value
        else:
            return None
        if m.denominator != 1 or abs(m) > LIMITE_GRADO:
            return None
        base = _exacto_seguro(e.base)
        if base is None or base <= 0 or not _bits_acotados(base):
            return None
        return {(base, 0): base ** int(m)}
    return None


def _canon_sucede(canon: dict[_Termino, Fraction], que: str
                  ) -> dict[_Termino, Fraction] | None:
    """C(n) → C(n+1): bⁿ·nᵏ ↦ b·bⁿ·Σⱼ C(k,j)·nʲ (binomial exacto)."""
    out: dict[_Termino, Fraction] = {}
    for (base, k), coef in canon.items():
        for j in range(k + 1):
            out[(base, j)] = out.get((base, j), Fraction(0)) + coef * base * comb(k, j)
    return _canon_limpio(out, que)


def _canon_afin(canon: dict[_Termino, Fraction], r: Fraction, s: Fraction, que: str
                ) -> dict[_Termino, Fraction] | None:
    """C(n) → r·C(n) + s en la misma forma normal acotada."""
    out: dict[_Termino, Fraction] = {k: v * r for k, v in canon.items()}
    out[(Fraction(1), 0)] = out.get((Fraction(1), 0), Fraction(0)) + s
    return _canon_limpio(out, que)


def _cerrada_acotada(texto, var: str, *, que: str) -> mx.Expr:
    """Lee la forma cerrada y exige que entre en el dominio ``c·b^n·n^k``."""
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: la forma cerrada debe ser texto «a({var}) = <expr>»")
    try:
        e = mx.parse(texto)
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: «{texto}» no se lee como expresión ({exc})")
    libres = mx.variables(e)
    if libres - {var}:
        _rechazar(f"{que}: la forma cerrada usa variables distintas de «{var}»")
    if mx.constants(e):
        _rechazar(f"{que}: la forma cerrada contiene constantes libres (π, e, i)")
    if _canon_exp(e, var, que, [LIMITE_TERMINOS_EXP * 4]) is None:
        _rechazar(f"{que}: forma cerrada fuera del dominio acotado c·b^n·n^k "
                  f"(b racional positivo, grado ≤ {LIMITE_GRADO}, sin raíces ni funciones)")
    return e


def _recurrencia_rederivada(antes, *, que: str) -> _Recurrencia:
    """Re-deriva la condición inicial y el paso n→n+1; nunca lee ``despues``.

    NOTA de honestidad: verifica que la forma cerrada SATISFACE la recurrencia
    y los datos iniciales. NO prueba unicidad para funciones arbitrarias: no
    hay cuantificador sobre funciones en este certificado.
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, inicio, recurrencia, cerrada}}")
    if set(antes) != {"var", "inicio", "recurrencia", "cerrada"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, inicio, recurrencia y "
                  f"cerrada (sin campos anidados)")
    var = antes.get("var")
    if not isinstance(var, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var!r}» no es un nombre de variable válido")
    if var in ("pi", "e", "i", "j", "gamma"):
        _rechazar(f"{que}: «{var}» es un nombre reservado, no una variable")

    rec_texto = antes.get("recurrencia")
    if not isinstance(rec_texto, str):
        _rechazar(f"{que}: «recurrencia» debe ser texto «a(n+1) = r*a(n) + s»")
    m = _REC_RE.fullmatch(rec_texto)
    if not m:
        _rechazar(f"{que}: la recurrencia debe escribirse literalmente "
                  f"«a({var}+1) = r*a({var}) + s» (r, s racionales exactos)")
    if m.group(1) != var:
        _rechazar(f"{que}: la variable de la recurrencia es «{m.group(1)}», no «{var}»")
    r = _racional_literal(m.group(2), que=f"{que} (r)")
    s = _racional_literal(m.group(4), que=f"{que} (s)")
    if m.group(3) == "-":
        s = -s

    crudo = antes.get("inicio")
    if not isinstance(crudo, dict) or not 1 <= len(crudo) <= LIMITE_INICIO:
        _rechazar(f"{que}: «inicio» debe tener entre 1 y {LIMITE_INICIO} entradas")
    inicial: list[tuple[int, Fraction]] = []
    for clave, valor in crudo.items():
        if not isinstance(clave, str) or not re.fullmatch(r"[0-9]+", clave.strip()):
            _rechazar(f"{que}: el índice inicial «{clave!r}» debe ser un entero literal")
        indice = int(clave.strip())
        if indice > LIMITE_INDICE_INICIO:
            _rechazar(f"{que}: el índice inicial {indice} supera {LIMITE_INDICE_INICIO}")
        inicial.append((indice, _racional_python(valor, que=f"{que} (inicio)")))
    if len({i for i, _ in inicial}) != len(inicial):
        _rechazar(f"{que}: hay índices iniciales duplicados")
    inicial.sort()

    mc = _CERRADA_RE.fullmatch(antes.get("cerrada") if isinstance(antes.get("cerrada"), str) else "")
    if not mc:
        _rechazar(f"{que}: «cerrada» debe ser texto «a({var}) = <expr>»")
    if mc.group(1) != var:
        _rechazar(f"{que}: la variable de la cerrada es «{mc.group(1)}», no «{var}»")
    F = _cerrada_acotada(mc.group(2), var, que=f"{que} (cerrada)")

    # (1) condición(es) inicial(es): sustituir y comparar por ruta exacta.
    for indice, valor in inicial:
        sustituida = mx.substitute(F, var, mx.Num(Fraction(indice)))
        _exactos(sustituida, mx.Num(valor), f"{que}: condición inicial n={indice}")

    # (2) paso simbólico n→n+1. Primero el mismo comparador exacto que usa
    # induccion_polinomica; cuando no hay forma normal común (2^n) se decide con
    # la forma normal acotada de arriba, también sin ningún método numérico.
    n_mas_uno = mx.Add(mx.Sym(var), mx.Num(Fraction(1)))
    paso_F = mx.substitute(F, var, n_mas_uno)
    objetivo = mx.Add(mx.Mul(mx.Num(r), F), mx.Num(s))
    if not _equiv_triestado(paso_F, objetivo, f"{que}: paso n→n+1"):
        canon = _canon_exp(F, var, que, [LIMITE_TERMINOS_EXP * 4])
        derivado = _canon_sucede(canon, que) if canon is not None else None
        declarado = _canon_afin(canon, r, s, que) if canon is not None else None
        if canon is None or derivado is None or declarado is None or derivado != declarado:
            _rechazar(f"{que}: el paso n→n+1 no satisface la recurrencia declarada")
    return _Recurrencia(var, F, mx.Call("a", (mx.Sym(var),)), r, s, tuple(inicial))


# -- raiz_exacta: dominio acotado, signo decidible y cuadrado exacto ----------

def _estructura_raiz(e: mx.Expr, *, permitir_raiz: bool,
                     contador: list[int] | None = None) -> bool:
    """Aritmética exacta; como mucho una sqrt cerrada como átomo en ``R``."""
    if isinstance(e, (mx.Num, mx.Sym)):
        return True
    if isinstance(e, mx.Neg):
        return _estructura_raiz(e.arg, permitir_raiz=permitir_raiz, contador=contador)
    if isinstance(e, mx.Pow):
        return (_estructura_raiz(e.base, permitir_raiz=permitir_raiz, contador=contador) and
                _estructura_raiz(e.exponent, permitir_raiz=permitir_raiz, contador=contador))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return (_estructura_raiz(e.left, permitir_raiz=permitir_raiz, contador=contador) and
                _estructura_raiz(e.right, permitir_raiz=permitir_raiz, contador=contador))
    if permitir_raiz and isinstance(e, mx.Root):
        if contador is not None:
            contador[0] += 1
            if contador[0] > LIMITE_RAIZ_ATOMOS:
                return False
        return e.degree == 2 and isinstance(e.radicand, mx.Num)
    return False


def _tiene_raiz(e: mx.Expr) -> bool:
    return any(isinstance(n, mx.Root) for n in mx._walk(e))


def _raiz_bloque(e: mx.Expr, var: str | None, *, permitir_raiz: bool, que: str) -> None:
    """Acota E/R a polinomios de grado ≤ 8 en ≤ 1 variable, sin cálculo."""
    if mx.constants(e):
        _rechazar(f"{que}: contiene constantes libres (π, e, i)")
    if not _estructura_raiz(e, permitir_raiz=permitir_raiz, contador=[0]):
        _rechazar(f"{que}: sólo aritmética exacta; se rechazan funciones (abs, ln, ...), "
                  f"constantes, nodos de cálculo, raíces no cerradas y más de "
                  f"{LIMITE_RAIZ_ATOMOS} raíz en R")
    libres = mx.variables(e)
    if var is None and libres:
        _rechazar(f"{que}: aparece una variable fuera del dominio cerrado")
    if var is not None and libres - {var}:
        _rechazar(f"{que}: usa variables distintas de «{var}»")
    if libres and _tiene_raiz(e):
        _rechazar(f"{que}: raíz con variable: el signo y el grado no son acotables")
    if libres:
        try:
            grado = _grado_polinomio(e, var)
        except Exception as exc:  # noqa: BLE001
            _rechazar(f"{que}: no se puede acotar el grado ({exc})")
        if grado is None or grado > LIMITE_GRADO:
            _rechazar(f"{que}: no es un polinomio de grado ≤ {LIMITE_GRADO} en «{var}» "
                      f"(o usa división por la variable)")


def _signo_raiz(R: mx.Expr, *, que: str) -> bool | None:
    """True = ≥ 0 decidido, False = < 0 decidido, None = indecidible.

    La raíz principal de radicando no negativo es no negativa (raíz par); un
    número exacto se decide por ``Fraction``. Todo lo demás fail closed.
    """
    valor = _exacto_seguro(R)
    if valor is not None:
        return valor >= 0
    if isinstance(R, mx.Root) and R.degree % 2 == 0:
        radicando = _exacto_seguro(R.radicand)
        if radicando is not None and radicando >= 0:
            return True
    return None


def _diferencia_exacta(a: mx.Expr, b: mx.Expr, var: str | None, que: str
                       ) -> bool | None:
    """True = igual, False = distinto, None = indecidible, por forma normal."""
    diff = mx.Sub(a, b)
    if var is None:
        valor = _exacto_seguro(diff)
        if valor is not None:
            return valor == 0
        return None
    try:
        coefs = mx._coeficientes(diff, var)
    except Exception:  # noqa: BLE001
        return None
    if coefs is None:
        return None
    return all(c == 0 for c in coefs)


def _raiz_rederivada(antes, *, que: str) -> _Raiz:
    """Re-deriva ``sqrt(E) = R``; devuelve su valor lógico, nunca lo lee.

    No hay invocación anidada de reglas: ``antes`` es una sola igualdad y sus
    lados son expresiones ``mx``. Las raíces anidadas se rechazan por la cota
    estructural (una raíz cerrada como átomo en R, ninguna en E).

    Dos rutas, ambas sin métodos numéricos:

    1. la general, que exige decidir el signo de ``R`` por ruta exacta;
    2. el caso acotado ``sqrt(S²) = |S|``, en el que el signo de ``S`` es
       indecidible pero el de ``|S|`` NO necesita decidirse: es una REGLA
       SEMÁNTICA DECLARADA del kernel (el nodo ``abs`` denota el valor absoluto,
       que es ≥ 0 por definición). No es un cómputo ni un muestreo; se anota
       también en la traza de la calculadora.
    """
    stmt = _term(antes, que=que)
    if not isinstance(stmt, tuple):
        _rechazar(f"{que}: se esperaba una igualdad «sqrt(E) = R» en «antes»")
    lhs, R = stmt
    if not isinstance(lhs, mx.Root) or lhs.degree != 2:
        _rechazar(f"{que}: el lado izquierdo debe ser sqrt(E) o E^(1/2)")
    E = lhs.radicand
    libres = mx.variables(E) | mx.variables(R)
    if len(libres) > 1:
        _rechazar(f"{que}: E y R pueden usar a lo sumo una variable")
    var = next(iter(libres)) if libres else None

    # --- caso acotado sqrt(S²) = |S| ----------------------------------------
    # Sólo si el lado derecho es EXACTAMENTE el nodo abs de un único argumento:
    # un envoltorio (Neg(abs(...)), abs(...)+1, ...) NO activa la excepción y
    # cae en la ruta general, que rechaza el nodo abs (fail closed). Lo mismo
    # vale para un abs con aridad distinta de 1.
    es_abs = isinstance(R, mx.Call) and R.name == "abs" and len(R.args) == 1
    if es_abs:
        S = R.args[0]
        # S queda sujeta al MISMO dominio acotado que E/R en la regla general:
        # ≤ 1 variable (ya comprobada arriba), grado ≤ 8, sin nodos de cálculo,
        # sin funciones (en particular, sin abs anidado) y sin raíces (ni
        # siquiera una cerrada: |sqrt(2)| no es una forma admitida aquí).
        # El orden S → E sólo hace más claro el motivo de rechazo para el
        # caso «abs de grado > 8»; ambas deben pasar.
        _raiz_bloque(S, var, permitir_raiz=False, que=f"{que} (S en abs)")
        _raiz_bloque(E, var, permitir_raiz=False, que=f"{que} (E)")
        cuadrado = mx.Pow(R, mx.Num(Fraction(2)))
        # |S|² ≡ S² se RE-DERIVA con el comparador exacto (mismo helper que el
        # resto del kernel); se rechaza cualquier método numérico. Como E debe
        # equivaler a |S|², esto fuerza E ≡ S² (cubre «S·S» y «S^2» y descarta
        # cualquier otro radicando por ruta exacta).
        if not _equiv_triestado(cuadrado, E, f"{que}: cuadrado del valor absoluto"):
            _rechazar(f"{que}: |S|² no coincide con E por ruta exacta; fail closed")
        # Declaración semántica, NO cómputo: por definición del nodo abs del
        # kernel, |S| ≥ 0 para todo S real. Es el mismo tipo de regla declarada
        # que «raíz principal de radicando ≥ 0 es no negativa» en _signo_raiz.
        # No se decide el signo de S y no se evalúa numéricamente ningún punto.
        return _Raiz(lhs, E, R, True)

    # --- ruta general: signo decidible por ruta exacta ----------------------
    _raiz_bloque(E, var, permitir_raiz=False, que=f"{que} (E)")
    _raiz_bloque(R, var, permitir_raiz=True, que=f"{que} (R)")

    cuadrado = mx.Pow(R, mx.Num(Fraction(2)))
    if not _equiv_triestado(cuadrado, E, f"{que}: cuadrado de la raíz"):
        decidido = _diferencia_exacta(cuadrado, E, var, que)
        if decidido is None:
            _rechazar(f"{que}: no se puede decidir por ruta exacta si R² coincide con E")
        if decidido is False:
            # Si sqrt(E) = R entonces R² = E; como R² ≠ E, la igualdad es falsa.
            return _Raiz(lhs, E, R, False)

    signo = _signo_raiz(R, que=que)
    if signo is None:
        _rechazar(f"{que}: el signo de R no es decidible exactamente; fail closed")
    return _Raiz(lhs, E, R, bool(signo))


# --- helpers de absurdo -----------------------------------------------------

def _cadena_a_restricciones(texto, *, que: str):
    """Lee una cadena como HIPÓTESIS: eslabones exactos, sin exigir que se cumplan.

    Reutiliza el mismo partidor de relaciones y el mismo lector de racionales que
    ``desigualdad_cadena`` (no duplica la lógica ``Fraction``), pero NO valida
    cada eslabón ni la monotonía: aquí la cadena es una hipótesis, no un hecho
    ya verificado. Devuelve ``(a, '<'|'<=|'=', b)`` con a, b ``Fraction`` exactos.
    """
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: cada cadena debe ser texto no vacío")
    partes = _RELOP_TOKEN.split(texto.strip())
    terminos, rels = partes[0::2], partes[1::2]
    if len(terminos) < 2:
        _rechazar(f"{que}: la cadena necesita al menos 2 términos (llegaron {len(terminos)})")
    if len(terminos) > LIMITE_CADENA:
        _rechazar(f"{que}: cadena de {len(terminos)} términos supera el tope de "
                  f"{LIMITE_CADENA}")
    if len(rels) != len(terminos) - 1 or any(r not in _RELOPS_ORDEN for r in rels):
        _rechazar(f"{que}: la cadena de relaciones está mal formada")
    valores = tuple(_racional_literal(t, que=que) for t in terminos)
    salida = []
    for a, b, rel in zip(valores, valores[1:], rels):
        if rel == ">":
            a, b, rel = b, a, "<"
        elif rel == ">=":
            a, b, rel = b, a, "<="
        salida.append((a, rel, b))
    return salida


def _contradiccion_racional(restricciones) -> bool:
    """Inconsistencia de ORDEN sobre racionales exactos (no refutación general).

    Construye clases de igualdad (unión por aristas ``=``) y el cierre transitivo
    de las relaciones ``<``/``<=``; cada relación implicada se compara con el
    valor ``Fraction`` exacto de sus extremos. Si alguna falla, el conjunto es
    inconsistente (ciclo estricto, ``a=b`` con ``a<b``, extremos invertidos, ...).
    """
    nodos = sorted({x for a, _, b in restricciones for x in (a, b)})
    idx = {valor: i for i, valor in enumerate(nodos)}
    n = len(nodos)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # «a = b» con valores exactos distintos contradice ya el orden de ℚ.
    for a, rel, b in restricciones:
        if rel == "=":
            if a != b:
                return True
            union(idx[a], idx[b])
    raices = sorted({find(i) for i in range(n)})
    rpos = {raiz: i for i, raiz in enumerate(raices)}
    vals = [nodos[raiz] for raiz in raices]
    m = len(raices)
    NONE, LE, LT = 0, 1, 2

    def compose(x: int, y: int) -> int:
        if x == NONE or y == NONE:
            return NONE
        return LT if x == LT or y == LT else LE

    R = [[LE if i == j else NONE for j in range(m)] for i in range(m)]
    for a, rel, b in restricciones:
        if rel == "=":
            continue
        i, j = rpos[find(idx[a])], rpos[find(idx[b])]
        if i == j and rel == "<":
            return True  # a < a: ciclo estricto de longitud 1
        R[i][j] = max(R[i][j], LT if rel == "<" else LE)
    for k in range(m):
        for i in range(m):
            for j in range(m):
                R[i][j] = max(R[i][j], compose(R[i][k], R[k][j]))
    for i in range(m):
        for j in range(m):
            if R[i][j] == NONE:
                continue
            # MISMA comparación exacta de Fraction que desigualdad_cadena.
            relacion = "<" if R[i][j] == LT else "<="
            if not _cumple_rel(vals[i], vals[j], relacion):
                return True
    return False


def _misma_conclusion(obtenida, esperada, motivo: str) -> None:
    """Compara una conclusión previa con la declarada, por ruta exacta."""
    if isinstance(esperada, _Booleano):
        if not isinstance(obtenida, _Booleano) or obtenida.valor != esperada.valor:
            _rechazar(f"{motivo}: la conclusión lógica no coincide con la declarada")
        # Un «verdadero»/«falso» literal declara sólo el valor: no exige el mismo
        # enunciado (pueden ser Pert/ParaTodo distintos, todos ya verificados).
        if esperada.enunciado is not None and obtenida.enunciado != esperada.enunciado:
            _rechazar(f"{motivo}: el enunciado re-derivado no coincide con el declarado")
        return
    if isinstance(esperada, tuple):
        if not isinstance(obtenida, tuple):
            _rechazar(f"{motivo}: formas de conclusión distintas")
        _exactos(obtenida[0], esperada[0], motivo + " (lado izquierdo)")
        _exactos(obtenida[1], esperada[1], motivo + " (lado derecho)")
        return
    _rechazar(f"{motivo}: conclusión inutilizable")


def _term(texto: object, *, que: str):
    """Parsea un enunciado: Expr, igualdad, booleano o enunciado del kernel.

    Además de ``Pert(...)``/``ParaTodo(...)`` y de los literales lógicos, aquí
    se leen las cadenas de desigualdad (contienen ``<`` o ``>``, o más de un
    ``=``) y las congruencias ``a ≡ b (mod n)``. Van antes que ``mx.parse`` para
    que ``(mod n)`` y los operadores de orden no se confundan con expresiones.
    Un ``=`` suelto sigue siendo la igualdad de siempre; dos o más son una
    cadena con todas las relaciones ``=``.
    """
    if isinstance(texto, bool):
        return _Booleano(texto)
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que} vacío o no textual")
    t = texto.strip()
    if _CONG_RE.fullmatch(t):
        return _parse_cong(t, que=que)
    if t.startswith("Pert(") and t.endswith(")"):
        return _parse_pert(t, que=que)
    if t.startswith("ParaTodo(") and t.endswith(")"):
        return _parse_paratodo(t, que=que)
    if "<" in t or ">" in t:
        return _parse_desigualdad(t, que=que)
    if t.lower() in ("verdadero", "falso"):
        return _Booleano(t.lower() == "verdadero")
    trozos = texto.split("=")
    if len(trozos) > 2:
        return _parse_desigualdad(texto, que=que)
    if len(trozos) == 2:
        # `a(n)` es el símbolo fijo de recurrencia_lineal, no una función
        # registrada en mx: se lee como una llamada simple, y nada más (nunca
        # una función desconocida cualquiera, para no relajar el parser).
        izq = _simbolo_a(trozos[0])
        if izq is not None:
            return izq, mx.parse(trozos[1])
    try:
        if len(trozos) == 2:
            return mx.parse(trozos[0]), mx.parse(trozos[1])
        return mx.parse(texto.strip())
    except Exception as exc:  # noqa: BLE001 - parser ajeno: no decidimos
        _rechazar(f"no se lee {que} «{texto}»: {exc}")


def _simbolo_a(texto: str) -> mx.Call | None:
    """Lee exactamente ``a(var)`` como ``mx.Call``; si no encaja, devuelve None."""
    m = re.fullmatch(r"\s*a\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)\s*", texto)
    if m is None:
        return None
    return mx.Call("a", (mx.Sym(m.group(1)),))


def _exactos(a: mx.Expr, b: mx.Expr, motivo: str) -> bool:
    """Igualdad por ruta EXACTA. Nunca usa muestreo numérico (fail closed)."""
    try:
        igual, metodo, detalle = V.check_equivalence(a, b)
    except Exception as exc:  # noqa: BLE001 - un checker que revienta no prueba
        _rechazar(f"{motivo}: el comparador exacto falló ({exc})")
    if not igual:
        _rechazar(f"{motivo}: «{mx.text(a)}» y «{mx.text(b)}» no son iguales "
                  f"({detalle})")
    if any(k in metodo for k in ("numér", "puntos", "muestre")):
        _rechazar(f"{motivo}: el método no es exacto ({metodo})")
    return True


def _equiv(a: mx.Expr, b: mx.Expr) -> bool:
    """Igualdad exacta sin lanzar (para probar varias hipótesis candidatas)."""
    try:
        igual, metodo, _ = V.check_equivalence(a, b)
        if not igual or any(k in metodo for k in ("numér", "puntos", "muestre")):
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _mismo_termino(obtenido, esperado, motivo: str) -> None:
    """Compara un término re-derivado con el declarado, componente a componente."""
    if isinstance(esperado, tuple) and isinstance(obtenido, tuple):
        _exactos(obtenido[0], esperado[0], motivo + " (lado izquierdo)")
        _exactos(obtenido[1], esperado[1], motivo + " (lado derecho)")
        return
    if isinstance(esperado, mx.Expr) and isinstance(obtenido, mx.Expr):
        _exactos(obtenido, esperado, motivo)
        return
    _rechazar(f"{motivo}: formas distintas (igualdad frente a expresión)")


def _conclusion_de_paso(antes, despues, motivo: str) -> tuple[mx.Expr, mx.Expr]:
    """Conclusión de un paso que transforma ``antes`` en ``despues``.

    Con expresiones sueltas la conclusión es la igualdad ``antes = despues``
    (no un par reflexivo); con igualdades, es la igualdad declarada en
    ``despues``, ya re-derivada por la regla correspondiente.
    """
    if isinstance(antes, mx.Expr) and isinstance(despues, mx.Expr):
        return antes, despues
    return _conclusion(despues, motivo=motivo)


def _conclusion(termino, *, motivo: str) -> tuple[mx.Expr, mx.Expr]:
    """Conclusión ``(lhs, rhs)`` atribuida a un enunciado."""
    if isinstance(termino, tuple):
        return termino
    if isinstance(termino, mx.Expr):
        return termino, termino
    _rechazar(f"{motivo}: enunciado inutilizable")


def _no_es_repeticion(antes, despues, motivo: str) -> None:
    """Anti-tautología: rechaza el paso que sólo repite su punto de partida."""
    if isinstance(antes, tuple) and isinstance(despues, tuple):
        repetido = mx.text(antes[0]) == mx.text(despues[0]) and \
            mx.text(antes[1]) == mx.text(despues[1])
    elif isinstance(antes, mx.Expr) and isinstance(despues, mx.Expr):
        repetido = mx.text(antes) == mx.text(despues)
    else:
        repetido = False
    if repetido:
        _rechazar(f"{motivo}: el paso repite «antes» como «despues» (tautología)")


def _sello_de(teorema) -> str:
    """Lee el sello de un ResultadoTeorema (dataclass o dict comprobado)."""
    if isinstance(teorema, dict):
        return str(teorema.get("sello", ""))
    return str(getattr(teorema, "sello", ""))


def _tesis_de(teorema) -> object:
    if isinstance(teorema, dict):
        return teorema.get("tesis")
    return getattr(teorema, "tesis", None)


def verifica(certificado: object) -> dict:
    """Re-deriva cada paso del certificado y comprueba que alcance la tesis.

    Devuelve ``{"verdict": "probada", "pasos_verificados": n, "detalle": str}``.
    Cualquier fallo lanza ``C.error("DISCREPANT", "paso k: motivo")``.
    """
    if not isinstance(certificado, dict):
        _rechazar("el certificado debe ser un diccionario")
    tesis_texto = certificado.get("tesis")
    tesis = _term(tesis_texto, que="la tesis")
    hip_textos = certificado.get("hipotesis", [])
    if not isinstance(hip_textos, (list, tuple)):
        _rechazar("«hipotesis» debe ser una lista de enunciados")
    hipotesis = [_term(h, que=f"la hipótesis {i + 1}")
                 for i, h in enumerate(hip_textos)]
    pasos = certificado.get("pasos")
    if not isinstance(pasos, (list, tuple)):
        _rechazar("«pasos» debe ser una lista")
    if not pasos:
        _rechazar("el certificado no tiene pasos: no hay nada que verificar")
    teoremas = certificado.get("teoremas") or {}

    conclusiones: list[tuple[mx.Expr, mx.Expr]] = []
    for k, paso in enumerate(pasos, start=1):
        if not isinstance(paso, dict):
            _rechazar(f"paso {k}: no es un diccionario")
        regla = paso.get("regla")
        if regla not in REGLAS:
            _rechazar(f"paso {k}: regla desconocida o ausente {regla!r}")
        antes = paso.get("antes")
        despues = paso.get("despues")
        if despues is None:
            _rechazar(f"paso {k}: falta «despues»")

        if regla == "identidad":
            if antes is None:
                _rechazar(f"paso {k}: falta «antes»")
            a, d = _term(antes, que=f"el «antes» del paso {k}"), \
                _term(despues, que=f"el «despues» del paso {k}")
            _no_es_repeticion(a, d, f"paso {k} (identidad)")
            if isinstance(a, tuple) or isinstance(d, tuple):
                if not (isinstance(a, tuple) and isinstance(d, tuple)):
                    _rechazar(f"paso {k}: «antes» y «despues» deben tener la misma forma")
            _mismo_termino(a, d, f"paso {k} (identidad)")
            conclusiones.append(_conclusion_de_paso(a, d, f"paso {k}"))

        elif regla == "sustitucion":
            if antes is None:
                _rechazar(f"paso {k}: falta «antes»")
            var, valor = paso.get("var"), paso.get("valor")
            if not isinstance(var, str) or not var.strip():
                _rechazar(f"paso {k}: la sustitución necesita «var»")
            if valor is None:
                _rechazar(f"paso {k}: la sustitución necesita «valor»")
            a = _term(antes, que=f"el «antes» del paso {k}")
            d = _term(despues, que=f"el «despues» del paso {k}")
            valor_expr = mx.parse(valor) if isinstance(valor, str) else valor
            if not isinstance(valor_expr, mx.Expr):
                _rechazar(f"paso {k}: «valor» no es una expresión")
            if isinstance(a, tuple):
                derivado = (mx.substitute(a[0], var, valor_expr),
                            mx.substitute(a[1], var, valor_expr))
            else:
                derivado = mx.substitute(a, var, valor_expr)
            _no_es_repeticion(a, d, f"paso {k} (sustitución)")
            _mismo_termino(derivado, d, f"paso {k} (sustitución)")
            if isinstance(a, tuple):
                conclusiones.append(_conclusion(d, motivo=f"paso {k}"))
            else:
                conclusiones.append((derivado, d))

        elif regla == "transitividad":
            refs = antes
            if not isinstance(refs, (list, tuple)) or len(refs) != 2 or \
                    any(not isinstance(i, int) for i in refs):
                _rechazar(f"paso {k}: «antes» debe ser [i, j] con dos índices de pasos")
            i, j = refs
            if i < 0 or j < 0 or i >= k - 1 or j >= k - 1:
                _rechazar(f"paso {k}: los índices {refs} no son pasos anteriores")
            a_concl, b_concl = conclusiones[i], conclusiones[j]
            _exactos(a_concl[1], b_concl[0],
                     f"paso {k} (transitividad): el término medio no coincide")
            derivado = (a_concl[0], b_concl[1])
            d = _term(despues, que=f"el «despues» del paso {k}")
            _mismo_termino(derivado, d, f"paso {k} (transitividad)")
            conclusiones.append(derivado)

        elif regla == "hipotesis":
            if not hipotesis:
                _rechazar(f"paso {k}: no hay hipótesis declaradas")
            d = _term(despues, que=f"el «despues» del paso {k}")
            encontro = False
            for h in hipotesis:
                if isinstance(h, tuple) and isinstance(d, tuple):
                    if _equiv(h[0], d[0]) and _equiv(h[1], d[1]):
                        encontro = True
                        break
                elif isinstance(h, mx.Expr) and isinstance(d, mx.Expr):
                    if _equiv(h, d):
                        encontro = True
                        break
            if not encontro:
                _rechazar(f"paso {k}: «{despues}» no es una hipótesis declarada")
            conclusiones.append(_conclusion(d, motivo=f"paso {k}"))

        elif regla == "pertenencia_finita":
            if antes is None:
                _rechazar(f"paso {k}: pertenencia_finita necesita un «antes» Pert(...)")
            stmt = _term(antes, que=f"el «antes» del paso {k}")
            if not isinstance(stmt, PertStmt):
                _rechazar(f"paso {k}: pertenencia_finita necesita un enunciado "
                          f"Pert(x, [v1, ...]) en «antes»")
            derivado = stmt.x in stmt.valores
            d = _term(despues, que=f"el «despues» del paso {k}")
            if not isinstance(d, _Booleano):
                _rechazar(f"paso {k}: el «despues» de pertenencia_finita debe ser "
                          f"«verdadero», «falso» o True/False")
            if d.valor != derivado:
                _rechazar(f"paso {k}: pertenencia re-derivada {derivado}, declarada "
                          f"{d.valor}; el «despues» no se acepta como prueba")
            conclusiones.append(_Booleano(derivado, stmt))

        elif regla == "cuantificador_finito":
            if antes is None:
                _rechazar(f"paso {k}: cuantificador_finito necesita un «antes» ParaTodo(...)")
            stmt = _term(antes, que=f"el «antes» del paso {k}")
            if not isinstance(stmt, ParaTodoStmt):
                _rechazar(f"paso {k}: cuantificador_finito necesita un enunciado "
                          f"ParaTodo(var, [v1, ...], L, R) en «antes»")
            # Instancia a instancia: se sustituye y se re-comprueba con la misma
            # ruta exacta que cualquier otra igualdad del kernel. Nunca se
            # acepta un muestreo ni el «despues» declarado como atajo.
            for idx, valor in enumerate(stmt.valores, start=1):
                literal = mx.Num(valor)
                li = mx.substitute(stmt.L, stmt.var, literal)
                ri = mx.substitute(stmt.R, stmt.var, literal)
                try:
                    igual, metodo, detalle = V.check_equivalence(li, ri)
                except Exception as exc:  # noqa: BLE001
                    _rechazar(f"paso {k}: instancia {idx} ({stmt.var} = {valor}): "
                              f"el comparador exacto falló ({exc})")
                if not igual:
                    _rechazar(f"paso {k}: instancia {idx} ({stmt.var} = {valor}) no "
                              f"satisface L = R ({detalle})")
                if any(m in metodo for m in ("numér", "puntos", "muestre")):
                    _rechazar(f"paso {k}: instancia {idx} ({stmt.var} = {valor}) sólo "
                              f"comprobada por muestreo ({metodo}); no es prueba")
            d = _term(despues, que=f"el «despues» del paso {k}")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de un cuantificador finito "
                          f"verificado debe ser «verdadero»")
            conclusiones.append(_Booleano(True, stmt))

        elif regla == "desigualdad_cadena":
            if antes is None:
                _rechazar(f"paso {k}: desigualdad_cadena necesita una cadena en «antes»")
            # La cadena se re-derivaba completa en _parse_desigualdad: cada eslabón
            # se compara con Fraction y la relación final se calcula, nunca se lee
            # del certificado. El «despues» se re-deriva como cadena de 2 términos.
            derivada = _parse_desigualdad(antes, que=f"paso {k} (antes)")
            declarada = _parse_desigualdad(despues, que=f"paso {k} (despues)")
            if derivada != declarada:
                _rechazar(f"paso {k}: la relación declarada «{_texto_desig(declarada)}» no "
                          f"coincide con la re-derivada «{_texto_desig(derivada)}»")
            conclusiones.append(derivada)

        elif regla == "congruencia":
            if antes is None:
                _rechazar(f"paso {k}: congruencia necesita un enunciado en «antes»")
            if isinstance(antes, (list, tuple)):
                if len(antes) > LIMITE_CADENA:
                    _rechazar(f"paso {k}: cadena de {len(antes)} congruencias supera el "
                              f"tope de {LIMITE_CADENA}")
                if len(antes) not in (1, 2):
                    _rechazar(f"paso {k}: sólo se admiten una o dos congruencias; no hay "
                              f"álgebra de anillos cociente más allá de esas dos formas")
                stmts = [_parse_cong(x, que=f"paso {k} (antes[{i}])")
                         for i, x in enumerate(antes)]
            else:
                stmts = [_parse_cong(antes, que=f"paso {k} (antes)")]
            d = _term(despues, que=f"paso {k} (despues)")
            if len(stmts) == 1:
                stmt = stmts[0]
                cumple = (stmt.a - stmt.b) % stmt.n == 0
                if isinstance(d, _Booleano):
                    if d.valor != cumple:
                        _rechazar(f"paso {k}: congruencia re-derivada {cumple}, declarada "
                                  f"{d.valor}; el «despues» no se acepta como prueba")
                    conclusiones.append(_Booleano(cumple, stmt))
                elif isinstance(d, CongStmt):
                    if not cumple or d != stmt:
                        _rechazar(f"paso {k}: la congruencia declarada no coincide con la "
                                  f"re-derivada (o ésta no se cumple)")
                    conclusiones.append(stmt)
                else:
                    _rechazar(f"paso {k}: el «despues» de congruencia debe ser un enunciado "
                              f"CongStmt o un booleano")
            else:
                s1, s2 = stmts
                if s1.n != s2.n:
                    _rechazar(f"paso {k}: los módulos no coinciden ({s1.n} frente a {s2.n})")
                if s1.b != s2.a:
                    _rechazar(f"paso {k}: las congruencias no encadenan ({s1.b} frente a "
                              f"{s2.a}); falta el término medio")
                if (s1.a - s1.b) % s1.n or (s2.a - s2.b) % s2.n:
                    _rechazar(f"paso {k}: alguna congruencia premisa no se cumple")
                derivada = CongStmt(s1.a, s2.b, s1.n)
                if (derivada.a - derivada.b) % derivada.n:
                    _rechazar(f"paso {k}: la conclusión por transitividad no se cumple")
                if not isinstance(d, CongStmt) or d != derivada:
                    _rechazar(f"paso {k}: la congruencia declarada no coincide con la "
                              f"derivada por transitividad")
                conclusiones.append(derivada)

        elif regla == "por_casos":
            if not isinstance(antes, dict):
                _rechazar(f"paso {k}: «antes» de por_casos debe ser un diccionario "
                          f"{{var, valores, referencias, dominio}}")
            var = antes.get("var")
            if not isinstance(var, str) or not re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_]*", var.strip()):
                _rechazar(f"paso {k}: por_casos necesita «var» con un nombre válido")
            crudos, refs = antes.get("valores"), antes.get("referencias")
            dominio = antes.get("dominio", paso.get("dominio"))
            if not isinstance(crudos, (list, tuple)) or not isinstance(refs, (list, tuple)):
                _rechazar(f"paso {k}: «valores» y «referencias» deben ser listas")
            if not (1 <= len(crudos) <= LIMITE_CASOS):
                _rechazar(f"paso {k}: el número de casos debe estar entre 1 y {LIMITE_CASOS}")
            if len(refs) < 1 or len(refs) != len(crudos):
                _rechazar(f"paso {k}: hace falta una referencia por caso (al menos 1)")
            if dominio is None:
                _rechazar(f"paso {k}: falta declarar «dominio»: una partición finita no "
                          f"afirma exhaustividad sobre ℝ")
            if not isinstance(dominio, (list, tuple)) or len(dominio) != len(crudos):
                _rechazar(f"paso {k}: «dominio» no coincide en longitud con «valores»")
            valores = tuple(_racional_python(v, que=f"paso {k} (valores)") for v in crudos)
            dominio_vals = tuple(_racional_python(v, que=f"paso {k} (dominio)")
                                 for v in dominio)
            if dominio_vals != valores:
                _rechazar(f"paso {k}: el «dominio» declarado no es exactamente «valores»")
            if len(set(valores)) != len(valores):
                _rechazar(f"paso {k}: hay valores duplicados en la partición de casos")
            d = _term(despues, que=f"paso {k} (despues)")
            objetivo = d if isinstance(d, _Booleano) else _conclusion(
                d, motivo=f"paso {k} (despues)")
            representante = None
            for idx, (valor, ref) in enumerate(zip(valores, refs)):
                if isinstance(ref, bool) or not isinstance(ref, int) or \
                        ref < 0 or ref >= k - 1:
                    _rechazar(f"paso {k}: la referencia {ref!r} está fuera de rango "
                              f"(pasos anteriores: 0..{k - 2})")
                previa = conclusiones[ref]
                _misma_conclusion(previa, objetivo,
                                  f"paso {k}: caso {idx + 1} (x = {valor})")
                if representante is None and isinstance(previa, _Booleano):
                    representante = previa
            # Para una conclusión lógica se conserva el enunciado re-derivado de
            # uno de los casos: la tesis booleana no se acepta sin él.
            conclusiones.append(representante if isinstance(objetivo, _Booleano)
                                and representante is not None else objetivo)

        elif regla == "induccion_polinomica":
            # Todo se re-deriva en _induccion_rederivada: ni el «despues» ni la
            # tesis se creen. Sólo se acepta «verdadero» o la propia igualdad.
            induccion = _induccion_rederivada(
                antes, que=f"paso {k} (induccion_polinomica)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor is not True:
                    _rechazar(f"paso {k}: la inducción re-derivada es verdadera; el "
                              f"«despues» declarado no coincide y no se acepta como prueba")
            elif isinstance(d, tuple):
                _exactos(d[0], induccion.L, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], induccion.R, f"paso {k} (despues, lado derecho)")
            else:
                _rechazar(f"paso {k}: el «despues» de induccion_polinomica debe ser "
                          f"«verdadero»/True o la igualdad L = R re-derivada")
            conclusiones.append(induccion)

        elif regla == "absurdo":
            if not isinstance(antes, (list, tuple)):
                _rechazar(f"paso {k}: absurdo necesita una lista de 2.."
                          f"{LIMITE_ABSURDO} cadenas en «antes»")
            if not 2 <= len(antes) <= LIMITE_ABSURDO:
                _rechazar(f"paso {k}: absurdo necesita entre 2 y {LIMITE_ABSURDO} "
                          f"cadenas (llegaron {len(antes)})")
            restricciones = []
            for idx, cadena in enumerate(antes):
                restricciones.extend(_cadena_a_restricciones(
                    cadena, que=f"paso {k} (absurdo, cadena {idx + 1})"))
            if not _contradiccion_racional(restricciones):
                _rechazar(f"paso {k}: el conjunto de cadenas es consistente; no se "
                          f"deriva «falso» (sólo orden racional cerrado)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not False:
                _rechazar(f"paso {k}: el «despues» de absurdo debe ser «falso»/False; "
                          f"el «despues» no se acepta como prueba")
            # ex falso acotado: la tesis puede ser «falso» o una igualdad ya
            # declarada como hipótesis, nunca una igualdad cualquiera.
            hip_igualdades = tuple(h for h in hipotesis if isinstance(h, tuple))
            conclusiones.append(_Absurdo(tuple(restricciones), hip_igualdades))

        elif regla == "recurrencia_lineal":
            # Todo se re-deriva en _recurrencia_rederivada: ni el «despues» ni
            # la tesis se creen. Sólo se acepta «verdadero» o la igualdad cerrada.
            rec = _recurrencia_rederivada(
                antes, que=f"paso {k} (recurrencia_lineal)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor is not True:
                    _rechazar(f"paso {k}: la recurrencia re-derivada satisface la "
                              f"condición inicial y el paso; el «despues» declarado no "
                              f"coincide y no se acepta como prueba")
            elif isinstance(d, tuple):
                _exactos(d[0], rec.cerrada_izq, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], rec.F, f"paso {k} (despues, forma cerrada)")
            else:
                _rechazar(f"paso {k}: el «despues» de recurrencia_lineal debe ser "
                          f"«verdadero»/True o la igualdad a(n) = F re-derivada")
            conclusiones.append(rec)

        elif regla == "raiz_exacta":
            rz = _raiz_rederivada(antes, que=f"paso {k} (raiz_exacta)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor != rz.valor:
                    _rechazar(f"paso {k}: el valor de la raíz re-derivado es {rz.valor}, "
                              f"declarado {d.valor}; el «despues» no se acepta como prueba")
            elif isinstance(d, tuple):
                if rz.valor is not True:
                    _rechazar(f"paso {k}: la igualdad de la raíz re-derivada es falsa; "
                              f"no se puede declarar como conclusión")
                _exactos(d[0], rz.lhs, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], rz.R, f"paso {k} (despues, lado derecho)")
            else:
                _rechazar(f"paso {k}: el «despues» de raiz_exacta debe ser "
                          f"«verdadero»/«falso», un booleano o la igualdad re-derivada")
            conclusiones.append(rz)

        elif regla == "division_polinomica":
            # Todo se re-deriva en _division_rederivada: ni el «despues» ni el
            # cociente/resto declarados se creen. Sólo se acepta «verdadero» o
            # la propia identidad A = B·Q + R re-derivada.
            div = _division_rederivada(
                antes, que=f"paso {k} (division_polinomica)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor is not True:
                    _rechazar(f"paso {k}: la división re-derivada es verdadera; el "
                              f"«despues» declarado no coincide y no se acepta como prueba")
            elif isinstance(d, tuple):
                _exactos(d[0], div.A, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], div.identidad, f"paso {k} (despues, lado derecho)")
            else:
                _rechazar(f"paso {k}: el «despues» de division_polinomica debe ser "
                          f"«verdadero»/True o la igualdad A = B·Q + R re-derivada")
            conclusiones.append(div)

        elif regla == "induccion_suma":
            # Todo se re-deriva en _induccion_suma_rederivada; sólo se acepta
            # «verdadero» como «despues» (la suma no es una expresión del motor).
            suma = _induccion_suma_rederivada(antes, que=f"paso {k} (induccion_suma)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de induccion_suma debe ser "
                          f"«verdadero»/True")
            conclusiones.append(suma)

        elif regla == "induccion_producto":
            prod = _induccion_producto_rederivada(antes, que=f"paso {k} (induccion_producto)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de induccion_producto debe ser "
                          f"«verdadero»/True")
            conclusiones.append(prod)

        else:  # regla == "teorema": el llamador suministra el dato comprobado
            ref = paso.get("referencia", paso.get("teorema"))
            if not isinstance(ref, str) or ref not in teoremas:
                _rechazar(f"paso {k}: no se suministró el resultado del teorema «{ref}»")
            res = teoremas[ref]
            sello = _sello_de(res)
            if sello in _SELLOS_RECHAZADOS or sello != "verificado":
                _rechazar(f"paso {k}: el sello del teorema es {sello!r}: no sirve "
                          f"como justificación de una prueba")
            tesis_t = _term(_tesis_de(res), que=f"la tesis del teorema «{ref}»")
            d = _term(despues, que=f"el «despues» del paso {k}")
            _mismo_termino(tesis_t, d, f"paso {k} (teorema)")
            conclusiones.append(_conclusion(d, motivo=f"paso {k}"))

    # La cadena debe terminar EN la tesis. No basta con que un paso cualquiera
    # la haya mencionado: el último eslabón es el que cuenta.
    final = conclusiones[-1]
    if isinstance(final, _Booleano):
        if isinstance(tesis, _Booleano):
            if final.enunciado is None or final.valor != tesis.valor:
                _rechazar("la cadena no alcanza la tesis (valor lógico)")
        elif isinstance(tesis, (PertStmt, ParaTodoStmt, CongStmt)):
            if final.valor is not True or final.enunciado != tesis:
                _rechazar("la cadena no alcanza la tesis (enunciado finito)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Desigualdad):
        if isinstance(tesis, _Desigualdad):
            if final != tesis:
                _rechazar("la cadena no alcanza la tesis (relación de desigualdad)")
        elif isinstance(tesis, tuple) and final.relacion == "=":
            # conclusión «=» de una cadena toda de igualdades frente a una tesis
            # escrita como igualdad suelta: se comparan los racionales exactos.
            _exactos(mx.Num(final.lhs), tesis[0],
                     "la cadena no alcanza la tesis (lado izquierdo)")
            _exactos(mx.Num(final.rhs), tesis[1],
                     "la cadena no alcanza la tesis (lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, CongStmt):
        if not isinstance(tesis, CongStmt) or final != tesis:
            _rechazar("la cadena no alcanza la tesis (congruencia)")
    elif isinstance(final, _Induccion):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not True:
                _rechazar("la cadena no alcanza la tesis (inducción: se esperaba «verdadero»)")
        elif isinstance(tesis, tuple):
            _exactos(final.L, tesis[0], "la cadena no alcanza la tesis (L, lado izquierdo)")
            _exactos(final.R, tesis[1], "la cadena no alcanza la tesis (R, lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _InduccionProducto):
        if not isinstance(tesis, _Booleano) or tesis.valor is not True:
            _rechazar("la cadena no alcanza la tesis (producto por inducción: se esperaba "
                      "«verdadero»)")
    elif isinstance(final, _InduccionSuma):
        if not isinstance(tesis, _Booleano) or tesis.valor is not True:
            _rechazar("la cadena no alcanza la tesis (suma por inducción: se esperaba "
                      "«verdadero»)")
    elif isinstance(final, _Absurdo):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not False:
                _rechazar("la cadena no alcanza la tesis (absurdo: se esperaba «falso»)")
        elif isinstance(tesis, tuple):
            if not any(_equiv(h[0], tesis[0]) and _equiv(h[1], tesis[1])
                       for h in final.hip_igualdades):
                _rechazar("la cadena no alcanza la tesis "
                          "(la igualdad no es una hipótesis declarada)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Recurrencia):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not True:
                _rechazar("la cadena no alcanza la tesis "
                          "(recurrencia: se esperaba «verdadero»)")
        elif isinstance(tesis, tuple):
            _exactos(final.cerrada_izq, tesis[0],
                     "la cadena no alcanza la tesis (recurrencia, lado izquierdo)")
            _exactos(final.F, tesis[1],
                     "la cadena no alcanza la tesis (recurrencia, forma cerrada)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Raiz):
        if isinstance(tesis, _Booleano):
            if tesis.valor != final.valor:
                _rechazar("la cadena no alcanza la tesis (raíz: valor lógico distinto)")
        elif isinstance(tesis, tuple):
            if final.valor is not True:
                _rechazar("la cadena no alcanza la tesis "
                          "(raíz: la igualdad re-derivada es falsa)")
            _exactos(final.lhs, tesis[0], "la cadena no alcanza la tesis (raíz, lado izquierdo)")
            _exactos(final.R, tesis[1], "la cadena no alcanza la tesis (raíz, lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Division):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not True:
                _rechazar("la cadena no alcanza la tesis "
                          "(división: se esperaba «verdadero»)")
        elif isinstance(tesis, tuple):
            _exactos(final.A, tesis[0],
                     "la cadena no alcanza la tesis (división, lado izquierdo)")
            _exactos(final.identidad, tesis[1],
                     "la cadena no alcanza la tesis (división, lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(tesis, tuple):
        _exactos(final[0], tesis[0], "la cadena no alcanza la tesis (lado izquierdo)")
        _exactos(final[1], tesis[1], "la cadena no alcanza la tesis (lado derecho)")
    elif isinstance(tesis, mx.Expr):
        _exactos(final[0], tesis, "la cadena no alcanza la tesis")
        _exactos(final[1], tesis, "la cadena no alcanza la tesis")
    else:
        _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")

    n = len(conclusiones)
    return {
        "verdict": "probada",
        "pasos_verificados": n,
        "detalle": (f"{n} paso(s) re-derivados por el kernel; la conclusión final "
                    f"coincide con la tesis por ruta exacta"),
    }


def clasifica_traza(obj: object) -> dict:
    """Clasifica una traza axiomática citada con honestidad.

    Las 6 trazas de ``teoremas_calculo.py`` son texto de manual: el motor no
    comprueba sus pasos. Nunca se etiqueta como verificada mecánicamente.
    """
    comun = {
        "tipo": "traza_citada",
        "verificada_mecanicamente": False,
        "motivo": "texto de manual; el motor no comprueba los pasos",
        "veredicto": "NO VERIFICADO",
        "sello": V.NUMERIC_ONLY,
    }
    if obj is None:
        return dict(comun, id_teorema="", nombre="", referencia="", num_pasos=0,
                    conclusion="")
    return dict(
        comun,
        id_teorema=str(getattr(obj, "id_teorema", "")),
        nombre=str(getattr(obj, "nombre", "")),
        referencia=str(getattr(obj, "referencia", "")),
        num_pasos=len(getattr(obj, "pasos", ()) or ()),
        conclusion=str(getattr(obj, "conclusion", "")),
    )
