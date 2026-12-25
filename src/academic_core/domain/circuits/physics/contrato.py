# SPDX-License-Identifier: MIT
"""PHYSICS_LAB Contract & Data Structures.

Unified contract for Physics calculations following AcademicCore standards:
- Explicit physical hypotheses.
- Dual independent verification paths with honest seals.
- Step-by-step trace justifying physical laws and derivation steps.
- Unit and dimensional consistency.
"""

from __future__ import annotations

import sys

import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from academic_core.domain.circuits.mathlab.contrato import Graph
from academic_core.domain.circuits.mathlab.trace import (
    LEVELS,  # noqa: F401 - reexportado: otros módulos lo importan desde aquí
    PASO,
    Trace,
)
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,  # noqa: F401 - reexportado: otros módulos lo importan desde aquí
    Seal,
)
from academic_core.errors import UnsupportedError, ValidationError
from academic_core.domain.circuits.physics.constantes import VERSION as CONSTANTES_VERSION
from academic_core.domain.circuits.physics.unidades import (
    a_si as _a_si,
    convertir as _convertir_unidad,
    parse_unidad as _parse_unidad,
    unidad_base_de_dimension,
    convertir_salto,
    unidad_esperada_de_clave,
    unidades_posibles_de_clave,
)

CONTRACT_VERSION = "1.0"

# Tipos de solucion del spec §9.3.4 (el sello de verificacion es ortogonal).
TIPOS_SOLUCION: tuple[str, ...] = (
    "exacta",
    "analitica",
    "numerica_convergida",
    "estimacion",
    "experimental",
    "no_soportada",
)


def error(reason: str, message: str) -> ValidationError:
    """Standard validation error with reason code."""
    return ValidationError(f"{reason}: {message}")


def unsupported(message: str) -> UnsupportedError:
    """Standard unsupported capability error."""
    return UnsupportedError(f"UNSUPPORTED: {message}")


def req(entrada: Any, *claves: str) -> Any:
    """Dato obligatorio: el valor de la primera clave presente (las demás son alias).

    Sin valores por defecto: si ninguna clave está (o vale ``None``) falla con
    ``MISSING_INPUT`` y nombra lo que falta, en vez de inventar un número.
    """
    if not isinstance(entrada, dict):
        raise error("BAD_INPUT", f"se esperaba un objeto con «{claves[0]}», llegó {type(entrada).__name__}")
    for c in claves:
        if entrada.get(c) is not None:
            return entrada[c]
    alias = f" (o {', '.join(claves[1:])})" if len(claves) > 1 else ""
    raise error("MISSING_INPUT", f"falta el dato «{claves[0]}»{alias}")


def _cantidad_a_numero(valor_raw: Any, unidad: str | None, clave: str) -> float:
    """Convierte una cantidad explicita a la unidad que espera la clave (o SI si no lleva sufijo)."""
    try:
        valor = float(str(valor_raw).replace(",", ".")) if isinstance(valor_raw, str) else float(valor_raw)
    except (TypeError, ValueError):
        raise error("BAD_INPUT", f"«{clave}» debe ser un número, llegó {valor_raw!r}") from None
    if not math.isfinite(valor):
        raise error("BAD_INPUT", f"«{clave}» debe ser finito, llegó {valor_raw!r}")
    if not unidad or unidad == unidad_esperada_de_clave(clave):      # la que pide el dato: vale también para dB
        return valor
    if re.match(r"(delta|salto|incremento|gradiente|diferencia)_t(emp\w*)?(_|$)", clave.lower()) and (salto := convertir_salto(valor, unidad)) is not None:
        return salto
    destinos = unidades_posibles_de_clave(clave)
    for destino in destinos:
        convertido = _convertir_unidad(valor, unidad, destino)
        if convertido is not None:
            return convertido
    if destinos:
        raise error(
            "BAD_INPUT",
            f"dimensión incompatible para «{clave}»: «{unidad}» no es «{destinos[0]}»",
        )
    en_si = _a_si(valor, unidad)
    if en_si is None:
        raise error("BAD_INPUT", f"unidad no reconocida para «{clave}»: {unidad!r}")
    return en_si


def num(entrada: Any, *claves: str) -> float:
    """Dato numérico obligatorio (``req``) convertido a ``float`` finito.

    Acepta ademas cantidades explicitas —dict ``{valor, unidad}`` o cadena
    ``"36 km/h"``— convirtiendolas a la unidad que el sufijo de la clave
    declara (`_nm`, `_kg`, `_m_s`...) o al SI base si la clave no lleva sufijo.
    """
    v = req(entrada, *claves)
    clave_usada = claves[0]
    if isinstance(entrada, dict):
        for c in claves:
            if entrada.get(c) is not None:
                clave_usada = c
                break
    if isinstance(v, dict) and "valor" in v:
        unidad = v["unidad"] if "unidad" in v else None
        return _cantidad_a_numero(v["valor"], unidad, clave_usada)
    try:
        x = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        if isinstance(v, str) and v.strip():
            m = re.match(r"^\s*([-+]?[\d.,]+(?:[eE][-+]?\d+)?)\s*(.*?)\s*$", v)
            if m and m.group(2):
                return _cantidad_a_numero(m.group(1), m.group(2), clave_usada)
        raise error("BAD_INPUT", f"«{claves[0]}» debe ser un número, llegó {v!r}") from None
    if not math.isfinite(x):
        raise error("BAD_INPUT", f"«{claves[0]}» debe ser finito, llegó {v!r}")
    return x


def veredicto_con_redondeo(a: float, b: float, escala: float, rel: float = 1e-12, abs_tol: float = 0.0) -> str:
    """Compara ``a`` y ``b`` cuando se obtienen restando términos de magnitud ``escala``.

    Si cuadran, «verificado». Si la diferencia cabe en el error de redondeo de esos términos, la
    comparación no decide nada: «solo numérico». Solo por encima de ese margen es «discrepante».
    """
    if math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol):
        return VERIFIED
    return NUMERIC_ONLY if abs(a - b) <= 64 * sys.float_info.epsilon * abs(escala) else DISCREPANT


def _texto_sello(sello: Seal) -> str:
    """«Solo numérico» engaña cuando el resultado es una fórmula cerrada sin segundo camino."""
    if sello.verdict == NUMERIC_ONLY and sello.detail.startswith(("sin segundo camino", "la comprobación reescribe")):
        return f"{sello.mark} Sin segundo camino independiente ({sello.method})"
    return sello.as_text()


@dataclass(frozen=True)
class ModeloFisico:
    """Modelo versionado del problema (CORE-001, spec §9.3.1).

    Geometria, condiciones, hipotesis (nombre, regimen declarado),
    convenciones de unidades/signos y version del catalogo de constantes.
    Las hipotesis se validan con `validar`: cumplida, incumplida (con
    aviso de degradacion) o asumida por el usuario si no hay comprobacion.
    """

    version: str = "1.0"
    sistema: str = ""
    geometria: dict[str, Any] = field(default_factory=dict)
    dimensionalidad: str | None = None
    condiciones: dict[str, Any] = field(default_factory=dict)
    hipotesis: tuple[tuple[str, str], ...] = ()
    convenciones: dict[str, str] = field(default_factory=dict)
    constantes_version: str = CONSTANTES_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validar(
        self, comprobaciones: dict[str, bool | None]
    ) -> tuple[tuple[tuple[str, str], ...], tuple[str, ...]]:
        nombres = [n for n, _regimen in self.hipotesis]
        orden = nombres + [k for k in comprobaciones if k not in nombres]
        evaluadas: dict[str, str] = {}
        avisos: list[str] = []
        for nombre in orden:
            valor = comprobaciones[nombre] if nombre in comprobaciones else None
            if valor is True:
                evaluadas[nombre] = "cumplida"
            elif valor is False:
                evaluadas[nombre] = "incumplida"
                avisos.append(
                    f"Hipótesis incumplida: {nombre} (resultado degradado, no exacto)"
                )
            else:
                evaluadas[nombre] = "asumida"
                avisos.append(f"Hipótesis asumida por el usuario (sin verificar): {nombre}")
        return tuple(evaluadas.items()), tuple(avisos)


@dataclass(frozen=True)
class PeticionFisica:
    """Standard input request for physics operations."""

    operacion: str
    entrada: dict[str, Any]
    convenciones: dict[str, str] = field(default_factory=dict)
    nivel_detalle: str = PASO
    modelo: ModeloFisico | None = None


@dataclass(frozen=True)
class ResultadoFisica:
    """Unified result for all physics calculations."""

    operacion: str
    valores: dict[str, Any] = field(default_factory=dict)
    unidades: dict[str, str] = field(default_factory=dict)
    traza: Trace = field(default_factory=Trace)
    sello: Seal = field(default_factory=lambda: Seal(NUMERIC_ONLY, "sin comprobar", ""))
    hipotesis: tuple[tuple[str, str], ...] = ()
    grafica: Graph | None = None
    avisos: tuple[str, ...] = ()
    version: str = CONTRACT_VERSION
    incertidumbre: dict[str, float] = field(default_factory=dict)
    modelo: ModeloFisico | None = None
    tipo_solucion: str = "analitica"
    entrada: dict[str, Any] = field(default_factory=dict)

    def desarrollo(self) -> Trace:
        """Paso a paso completo (datos, fórmula, cálculo, resultados, comprobación).

        Se construye la primera vez que se pide y se guarda (lo piden la pantalla y el
        informe); :attr:`traza` sigue siendo la del motor.
        """
        from academic_core.domain.circuits.physics.guia import desarrollo

        if "_desarrollo" not in self.__dict__:
            object.__setattr__(self, "_desarrollo", desarrollo(
                self.operacion, self.entrada, self.traza, self.valores, self.unidades, self.sello))
        return self.__dict__["_desarrollo"]

    @property
    def ok(self) -> bool:
        return self.sello.verdict != DISCREPANT

    def dimensiones(self) -> dict[str, tuple[int, ...]]:
        """Dimension SI de cada magnitud con unidad reconocible (motor comun)."""
        salida: dict[str, tuple[int, ...]] = {}
        for k, u in self.unidades.items():
            info = _parse_unidad(u)
            if info is not None:
                salida[k] = info[0]
        return salida

    def valores_si(self) -> dict[str, tuple[float, str]]:
        """Valores numericos convertidos a unidades base SI: clave -> (valor, unidad_base)."""
        salida_si: dict[str, tuple[float, str]] = {}
        for k, v in self.valores.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            u = self.unidades[k] if k in self.unidades else ""
            if not u:
                salida_si[k] = (float(v), "")
                continue
            info = _parse_unidad(u)
            if info is None:
                continue
            base = unidad_base_de_dimension(info[0])
            convertido = _convertir_unidad(float(v), u, base)
            if convertido is not None:
                salida_si[k] = (convertido, base)
        return salida_si

    def como_texto(self) -> str:
        """Formatted plain-text report of the physical result."""
        lines = [
            f"operación física: {self.operacion}",
            f"versión de contrato: {self.version}",
            f"sello: {_texto_sello(self.sello)}",
            f"tipo de solución: {self.tipo_solucion}",
        ]
        if self.valores:
            lines.append("resultados:")
            for k, v in self.valores.items():
                u = f" [{self.unidades[k]}]" if k in self.unidades else ""
                inc = f" ± {self.incertidumbre[k]}" if k in self.incertidumbre else ""
                lines.append(f"  • {k}: {v}{inc}{u}")
        if self.hipotesis:
            lines.append("hipótesis físicas comprobadas:")
            for hip, estado in self.hipotesis:
                lines.append(f"  • {hip}: {estado}")
        if self.avisos:
            lines.append("avisos:")
            for a in self.avisos:
                lines.append(f"  ⚠ {a}")
        if self.grafica is not None:
            lines.append(f"gráfica: {self.grafica.describe()}")
        rendered = self.desarrollo().render()
        if rendered:
            lines.append("desarrollo analítico paso a paso:")
            lines.append(rendered)
        return "\n".join(lines)


def normalizar_entradas(entrada: dict[str, Any]) -> dict[str, Any]:
    """Normaliza cantidades explicitas de la entrada a numeros (CORE-002).

    Dicts ``{valor, unidad}`` y cadenas con unidad (``"36 km/h"``) se
    convierten a la unidad que declara el sufijo de la clave o al SI base;
    el resto de valores pasa intacto. Se aplica una vez en `calcular`,
    asi toda operacion recibe numeros aunque lea con `.get` directo.
    """
    salida: dict[str, Any] = {}
    for clave, v in entrada.items():
        if isinstance(v, dict) and "valor" in v:
            unidad = v["unidad"] if "unidad" in v else None
            salida[clave] = _cantidad_a_numero(v["valor"], unidad, clave)
        elif clave == "ecuacion":                            # «0,02·sen(…)» no es 0,02 con una unidad
            salida[clave] = v
        elif isinstance(v, str) and v.strip():
            try:
                float(v)
            except ValueError:
                m = re.match(r"^\s*([-+]?[\d.,]+(?:[eE][-+]?\d+)?)\s*(.*?)\s*$", v)
                if m and m.group(2):
                    salida[clave] = _cantidad_a_numero(m.group(1), m.group(2), clave)
                else:
                    salida[clave] = v
            else:
                salida[clave] = v
        else:
            salida[clave] = v
    return salida


def vector(entrada: Any, *claves: str, dim: int = 3) -> list[float]:
    """Vector obligatorio (``req``): lista de 1 a ``dim`` números finitos (las componentes que falten no se rellenan)."""
    v = req(entrada, *claves)
    if not isinstance(v, (list, tuple)) or not 1 <= len(v) <= dim:
        raise error("BAD_INPUT", f"«{claves[0]}» debe ser una lista de 1 a {dim} números, llegó {v!r}")
    return [num({"c": x}, "c") for x in v]


def falta(*opciones: str) -> ValidationError:
    """Error ``MISSING_INPUT`` cuando hace falta una de varias formas de dar un dato."""
    return error("MISSING_INPUT", "falta el dato " + " o ".join(f"«{o}»" for o in opciones))


def angulo_rad(entrada: Any, clave_rad: str, clave_grados: str) -> float:
    """Ángulo obligatorio en radianes, dado en ``clave_rad`` (rad) o en ``clave_grados`` (°)."""
    if isinstance(entrada, dict) and entrada.get(clave_rad) is not None:
        return num(entrada, clave_rad)
    if isinstance(entrada, dict) and entrada.get(clave_grados) is not None:
        return math.radians(num(entrada, clave_grados))
    raise falta(clave_rad, clave_grados)


def num_en(*pares: tuple[Any, str]) -> float:
    """Dato numérico obligatorio que puede venir en varios dicts: ``num_en((entrada, "n"), (perfil, "n"))``.

    Devuelve el primero presente; si no hay ninguno, ``MISSING_INPUT`` con todas las opciones.
    """
    for d, k in pares:
        if isinstance(d, dict) and d.get(k) is not None:
            return num(d, k)
    raise falta(*(k for _, k in pares))
