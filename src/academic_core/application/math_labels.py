# SPDX-License-Identifier: MIT
"""Cómo se llama en pantalla cada dato de una operación de Matemáticas: con palabras si las tiene, y si es un símbolo, escrito como en un libro (``mu0`` → μ₀, ``cov_xy`` → cov xy, ``EbN0_dB`` → Eb/N0 (dB))."""

from __future__ import annotations

import re

#: lo mismo en cualquier operación
WORDS = {
    "certificado": "Demostración", "elemento": "Elemento", "dominio": "Dominio", "exprs": "Expresiones", "punto_a": "Punto a", "punto_b": "Punto b", "var1": "Primera variable", "var2": "Segunda variable", "coords": "Coordenadas del vector", "B1": "Base de partida", "B2": "Base nueva",
    "imagenes": "Imágenes", "gram": "Matriz de Gram", "condicion": "Condición", "recinto": "Recinto", "ligadura": "Ligadura", "fs": "Funciones", "vertices": "Vértices", "borde": "Borde", "curvas": "Curvas", "de": "Coordenadas de partida", "iteraciones": "Iteraciones", "extremo": "Valor en el extremo", "periodo": "Periodo",
    "tasas": "Tasas", "modelo": "Modelo", "dados": "Dados", "suma": "Suma", "cov": "Matriz de covarianzas", "observadas": "Variables observadas", "varianza": "Varianza", "desviacion": "Desviación típica", "confianza": "Confianza", "cerrado": "Con los extremos", "modulacion": "Modulación", "gl": "Grados de libertad",
    "tareas": "Tareas", "pesos": "Pesos", "cantidad": "Cantidad", "clave": "Clave", "claves": "Claves", "secreto": "Secreto", "partes": "Partes", "mensaje": "Mensaje", "generador": "Generador", "bits": "Bits", "palabras": "Palabras", "coefs": "Coeficientes", "registros": "Datos", "sensibilidad": "Sensibilidad",
    "tabla": "Tabla", "longitudes": "Longitudes", "param": "Parámetro", "tasa": "Tasa", "origen": "Origen", "dirigido": "Dirigido", "igualdad": "Igualdad", "conds": "Condiciones", "pv": "Valor planificado", "ev": "Valor ganado", "ac": "Coste real", "pagos": "Pagos", "episodio": "Episodio", "inicios": "Inicios",
    "acts": "Activaciones", "lote": "Lote", "modo": "Modo", "precio": "Precio", "nodos": "Nodos", "salida": "Salida", "pulsos": "Pulsos", "realiz": "Realizaciones", "Pfa": "Probabilidad de falsa alarma", "params": "Parámetros", "caja": "Caja", "caps": "Capacidades", "proceso": "Proceso", "figura": "Figura", "forma": "Forma",
    "cap": "Capacidad", "VP": "Verdaderos positivos", "FP": "Falsos positivos", "FN": "Falsos negativos", "VN": "Verdaderos negativos", "pA": "P(A)", "pB": "P(B)", "media_x": "Media de X", "media_y": "Media de Y", "cov_xy": "Covarianza de X e Y", "cov_yy": "Varianza de Y", "var_x": "Varianza de X",
    "EbN0_dB": "Eb/N0 (dB)", "snr_media_db": "SNR media (dB)", "umbral_db": "Umbral (dB)", "t_prop": "Tiempo de propagación", "t_trama": "Tiempo de una trama", "dE_eV": "ΔE (eV)", "dT": "ΔT", "alfa": "α", "eps": "ε", "lam": "λ", "sust": "Cambio de variables", "densidad2": "Densidad de la otra",
    "sigma2": "σ²", "sigma_d2": "σ² de la señal deseada", "tand": "tan δ", "pol": "Polarización", "valor": "Valor", "pares": "Pares", "op": "Operación", "cuant": "Cuantificador", "T_sys": "Temperatura de ruido (K)", "ns": "Índices de las capas", "ds": "Grosor de las capas", "logvar": "ln σ²",
}
#: lo que solo se llama así en una operación
OF = {
    ("evaluar", "numero"): "Número", ("evaluar", "numeros"): "Números", ("estadistica", "pesos"): "Peso de cada dato", ("estadistica", "frecuencias"): "Veces que sale cada dato", ("porcentajes", "parte"): "La parte", ("porcentajes", "total"): "El total",
    ("resolver", "desde"): "Entre", ("resolver", "hasta"): "Y", ("vectores", "coeficientes"): "Número delante de cada vector", ("geometria", "D"): "Punto D", ("geometria", "O"): "Centro", ("geometria", "radio"): "Radio", ("geometria", "foco"): "Foco", ("geometria", "directriz"): "Directriz",
    ("discreta", "cuantificadores"): "Para todo (∀) y existe (∃), en orden", ("discreta", "matriz"): "Lo que se afirma", ("discreta", "parejas"): "Parejas", ("discreta", "conjunto"): "Conjunto", ("discreta", "forma"): "Forma normal", ("discreta", "sistema"): "Monedas que hay",
    ("grafo", "origen"): "Desde el punto", ("grafo", "destino"): "Hasta el punto", ("modular", "signo"): "Cuenta", ("aproximar", "con"): "Aproximar con", ("vae", "x_rec"): "Reconstrucción", ("ml_avanzado", "x_rec"): "Reconstrucción",
    ("evaluar", "decimales"): "Decimales", ("evaluar", "significativas"): "Cifras significativas", ("evaluar", "truncar"): "Cortar sin redondear",
    ("evaluar", "segundos"): "Tiempos, en segundos", ("modular", "desde"): "Desde", ("probabilidad", "dias"): "Días del año", ("geometria", "F1"): "Un foco", ("geometria", "F2"): "El otro foco", ("geometria", "a2"): "Semieje a, al cuadrado",
    ("porcentajes", "inicial"): "Al principio", ("porcentajes", "ambiente"): "Temperatura del ambiente", ("porcentajes", "momento"): "En el momento", ("porcentajes", "temperatura"): "Está a", ("porcentajes", "tiempo"): "Tiempo por el que se pregunta", ("edo", "letras"): "Nombre de cada incógnita",
    ("regresion", "desde"): "Se parte de (datos, resumen o rectas)", ("regresion", "x"): "Valores de x", ("regresion", "y"): "Valores de y", ("regresion", "frecuencias"): "Veces que sale cada pareja",
    ("regresion", "pide"): "Lo primero (yx, xy, ambas, r, r2)", ("regresion", "en_x"): "Estimar y para x =", ("regresion", "en_y"): "Estimar x para y =", ("regresion", "r"): "Correlación r", ("regresion", "covarianza"): "Covarianza",
    ("regresion", "desviacion_x"): "Desviación de X", ("regresion", "desviacion_y"): "Desviación de Y", ("regresion", "varianza_x"): "Varianza de X", ("regresion", "varianza_y"): "Varianza de Y",
    ("regresion", "yx"): "Y sobre X: a, b de y = a + b·x", ("regresion", "xy"): "X sobre Y: c, d de x = c + d·y", ("regresion", "modelo"): "Curva (recta, parabola, exponencial…)",
    ("lineal", "t"): "Número o letra que multiplica a A",
    ("vectorial", "r"): "Curva, por componentes", ("vectorial", "t0"): "En el punto", ("geometria", "m"): "Pendiente",
    ("cola_mm1", "lambda"): "Llegadas por unidad de tiempo (λ)", ("cola_mm1", "mu"): "Servicios por unidad de tiempo (μ)", ("cola_mm1", "puestos"): "Puestos que atienden", ("cola_mm1", "sitio"): "Máximo de clientes dentro", ("cola_mm1", "clientes"): "Clientes simulados",
    ("discreta", "grupos"): "Grupos", ("discreta", "a1"): "Primer término", ("discreta", "d"): "Diferencia", ("discreta", "razon"): "Razón", ("discreta", "lugar"): "Lugar del término dado", ("discreta", "termino"): "Término dado", ("discreta", "lugar2"): "Lugar del otro término", ("discreta", "termino2"): "El otro término",
    ("discreta", "terminos"): "Los números, en orden", ("discreta", "coeficientes"): "Coeficientes de los términos anteriores", ("discreta", "constante"): "Número suelto", ("discreta", "iniciales"): "Primeros valores", ("discreta", "desde"): "El primero es el de n =",
    ("finanzas", "C0"): "Capital inicial", ("finanzas", "S0"): "Precio de hoy", ("finanzas", "K"): "Precio de ejercicio", ("finanzas", "T"): "Plazo (años)", ("finanzas", "sigma"): "Volatilidad", ("finanzas", "r"): "Interés por periodo", ("finanzas", "rf"): "Interés sin riesgo", ("finanzas", "Sigma"): "Matriz de covarianzas",
    ("intervalo_confianza", "s"): "Desviación típica", ("contraste", "s"): "Desviación típica", ("contraste", "mu0"): "Media supuesta", ("contraste", "sigma2_0"): "Varianza supuesta", ("contraste", "alternativa"): "Se busca si es (distinta, mayor o menor)", ("contraste", "antes"): "Antes", ("contraste", "despues"): "Después",
    ("contraste", "grupo1"): "Primer grupo", ("contraste", "grupo2"): "Segundo grupo", ("intervalo_confianza", "grupo1"): "Primer grupo", ("intervalo_confianza", "grupo2"): "Segundo grupo", ("contraste", "varianzas_iguales"): "Se supone que las varianzas son iguales", ("intervalo_confianza", "varianzas_iguales"): "Se supone que las varianzas son iguales", ("contraste", "grupos"): "Datos de cada grupo",
    ("contraste", "p0"): "Proporción supuesta", ("intervalo_confianza", "n"): "Tamaño de la muestra", ("contraste", "n"): "Tamaño de la muestra", ("campos", "Pt"): "Potencia emitida", ("a_trozos", "punto"): "Punto de unión",
}
_GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "eps": "ε", "eta": "η", "theta": "θ", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "omega": "ω", "Sigma": "Σ", "Omega": "Ω", "Delta": "Δ"}
_SUB = dict(zip("0123456789aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ", strict=True))


def symbol(key: str) -> str:
    """``lambda_a`` → λₐ, ``r1`` → r₁, ``G_dB`` → G (dB). Lo que no es un símbolo se queda como está, sin guiones bajos."""
    unit = re.fullmatch(r"(.+)_(dB|eV)", key)
    if unit:
        return f"{symbol(unit[1])} ({unit[2]})"
    m = re.fullmatch(rf"({'|'.join(sorted(_GREEK, key=len, reverse=True))}|[A-Za-z])_?([0-9]+|_[A-Za-z]+|(?<=_)[A-Za-z]+)?", key)
    if not m:
        return key.replace("_", " ")
    head, tail = _GREEK.get(m[1], m[1]), m[2] or ""
    return head + "".join(_SUB[c] for c in tail) if len(tail) < 3 and all(c in _SUB for c in tail) else f"{head} {tail}"


def name(key: str, op: str = "") -> str:
    return OF.get((op, key)) or WORDS.get(key) or symbol(key)


__all__ = ["OF", "WORDS", "name", "symbol"]
