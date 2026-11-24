# SPDX-License-Identifier: MIT
"""CI-16 D7: sin telemetría del contenido de los diseños (§19.1).

Dos pruebas independientes:

* **estática** (``ast``): ningún módulo de Circuitos importa una biblioteca de red ni el
  cliente de Ollama; la única excepción, el tutor, solo toma ``LLMRequest`` y
  ``NullProvider``;
* **dinámica**: con los sockets bloqueados, la aplicación arranca, resuelve un circuito, lo
  explica y contesta una pregunta que no tiene plantilla (la vía del modelo de lenguaje)
  sin abrir ninguna conexión, y el tutor de la aplicación queda con ``NullProvider``.

Límites: no vigila los procesos externos (ngspice y kicad-cli, que se lanzan en local con
el circuito como fichero) ni la carpeta de datos del usuario, que puede estar en OneDrive:
eso lo sincroniza el sistema, no la aplicación.
"""

from __future__ import annotations

import ast
import socket
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "academic_core"

RED = ("socket", "urllib.request", "http.client", "requests", "httpx", "aiohttp", "ftplib",
       "smtplib", "webbrowser", "PySide6.QtNetwork", "academic_core.engines.ai", "academic_core.engines",
       "academic_core.pdf.stirling")
#: El tutor importa de ``infrastructure.llm`` solo esto (sin proveedor real).
PERMITIDO_LLM = {"LLMRequest", "NullProvider"}


#: Fuera del escaneo, con su motivo.
EXCLUIDOS = {
    "ui/windows.py": "QLocalServer/QLocalSocket: tubería con nombre para la instancia única, sin red",
}


def modulos_de_circuitos() -> list[Path]:
    """El dominio y los servicios de Circuitos y **toda** la interfaz (las páginas de
    Circuitos usan diálogos y gráficas de ``ui/`` que no llevan «circuits» en el nombre)."""
    todos = [*(SRC / "domain" / "circuits").rglob("*.py"),
             *(SRC / "application").glob("circuits*.py"),
             *(SRC / "ui").rglob("*.py")]
    return sorted(p for p in todos if p.relative_to(SRC).as_posix() not in EXCLUIDOS)


def importaciones_de_red(fuente: str) -> list[str]:
    malas = []
    for nodo in ast.walk(ast.parse(fuente)):
        if isinstance(nodo, ast.Import):
            nombres = [a.name for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            if nodo.module == "academic_core.infrastructure.llm":
                extra = {a.name for a in nodo.names} - PERMITIDO_LLM
                malas += [f"infrastructure.llm.{n}" for n in sorted(extra)]
                continue
            if nodo.module == "academic_core.infrastructure":
                extra = {a.name for a in nodo.names} - PERMITIDO_LLM
                malas += [f"infrastructure.{n}" for n in sorted(extra) if "Provider" in n]
                continue
            nombres = [nodo.module] + [f"{nodo.module}.{a.name}" for a in nodo.names]
        else:
            continue
        malas += [n for n in nombres if any(n == r or n.startswith(r + ".") for r in RED)]
    return malas


def test_el_inventario_no_esta_vacio():
    assert len(modulos_de_circuitos()) > 100


def test_ningun_modulo_de_circuitos_importa_red():
    malos = {p.relative_to(SRC).as_posix(): m for p in modulos_de_circuitos()
             if (m := importaciones_de_red(p.read_text(encoding="utf-8")))}
    assert malos == {}


@pytest.mark.parametrize("fuente, esperado", [
    ("import urllib.request", ["urllib.request"]),
    ("from socket import create_connection", ["socket", "socket.create_connection"]),
    ("from academic_core.infrastructure.llm import OllamaProvider", ["infrastructure.llm.OllamaProvider"]),
    ("from academic_core.infrastructure.llm import LLMRequest, NullProvider", []),
    ("from urllib.parse import urlsplit", []),
])
def test_contraejemplos_del_escaner(fuente, esperado):
    assert importaciones_de_red(fuente) == esperado


NET = "br\nV1 A 0 12\nR1 A B 1k\nR2 B 0 2k\nR3 B C 3k\nR4 C 0 1k\nR5 A C 4k\n.end\n"


@pytest.fixture()
def sin_red(monkeypatch):
    intentos = []

    def bloquea(*args, **kwargs):
        intentos.append(args[:2])
        raise OSError("CI-16 D7: red bloqueada en esta prueba")

    monkeypatch.setattr(socket.socket, "connect", bloquea)
    monkeypatch.setattr(socket.socket, "connect_ex", bloquea)
    monkeypatch.setattr(socket, "create_connection", bloquea)
    monkeypatch.setattr(socket, "getaddrinfo", bloquea)
    return intentos


def test_el_bloqueo_detecta_una_conexion(sin_red):
    import urllib.request
    with pytest.raises(OSError):
        urllib.request.urlopen("http://127.0.0.1:9/", timeout=1)
    assert sin_red


def test_resolver_explicar_y_preguntar_no_abren_conexiones(sin_red, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "d"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.infrastructure.llm import NullProvider

    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    tutor = app.circuit_tutor
    assert isinstance(tutor.proveedor, NullProvider)
    assert not tutor.proveedor.metadata().available

    informe = tutor.resuelve_dc(NET)
    explicacion = tutor.explica(informe)
    respuesta = tutor.pregunta(informe, "¿qué opinas del diseño de R3 en este circuito?")
    assert explicacion
    assert respuesta["origen"] in ("plantilla", "ninguno")
    assert sin_red == []


def test_cada_exclusion_sigue_haciendo_falta():
    for ruta in EXCLUIDOS:
        assert importaciones_de_red((SRC / ruta).read_text(encoding="utf-8")), ruta
