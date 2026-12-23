# SPDX-License-Identifier: MIT
"""Ejecuta en local, en un contenedor Docker limpio, el trabajo de Linux de un workflow de
GitHub Actions (por defecto ``.github/workflows/digital.yml``, trabajo ``dl``, sistema
``ubuntu-24.04``).

No es la CI de GitHub: es una reproducción de sus pasos, con estas diferencias declaradas:

- la imagen es ``ubuntu:<versión>`` de Docker Hub, no la imagen de GitHub (que trae más
  paquetes); lo que el workflow instala con ``apt-get`` se instala igual;
- ``actions/checkout`` → ``git archive`` del commit pedido (por defecto ``HEAD``): el árbol
  de trabajo sin confirmar no entra;
- ``actions/setup-python`` → el Python de esa versión de Ubuntu si coincide con la pedida
  (si no, falla), en un entorno virtual;
- ``sudo`` se instala (en el contenedor se es root);
- red: ``--network host`` y, si el anfitrión usa un proxy con su propia CA, se pasa el
  proxy y se monta su CA (``--ca``) para pip, git, curl y apt.

Falla cerrado: un ``uses:`` que no sabe emular, una condición ``if:`` que no sea
``runner.os == 'Linux'``/``'Windows'``/``'macOS'`` o un paso con ``continue-on-error``
abortan sin ejecutar nada. Cada paso corre con ``bash --noprofile --norc -eo pipefail``,
como en GitHub; ``GITHUB_ENV`` se aplica entre pasos. El tiempo máximo es el
``timeout-minutes`` del trabajo.

Uso: ``python tools/ci_local.py [--workflow …] [--job dl] [--os ubuntu-24.04]
[--commit HEAD] [--ca /ruta/ca.crt]``. Escribe el registro en ``--log`` y sale con el
código del trabajo.
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SO_OS = {"ubuntu-24.04": ("ubuntu:24.04", "3.12"), "ubuntu-22.04": ("ubuntu:22.04", "3.10")}


def _cond(expr: str | None, so: str) -> bool:
    if expr is None:
        return True
    e = " ".join(expr.replace("${{", "").replace("}}", "").split())
    for nombre in ("Linux", "Windows", "macOS"):
        if e in (f"runner.os == '{nombre}'", f'runner.os == "{nombre}"'):
            return nombre == "Linux"
        if e in (f"runner.os != '{nombre}'", f'runner.os != "{nombre}"'):
            return nombre != "Linux"
    raise SystemExit(f"condición no soportada (falla cerrado): {expr!r} [{so}]")


def guion(workflow: Path, job: str, so: str) -> tuple[str, int]:
    w = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    j = w["jobs"][job]
    py = SO_OS[so][1]
    entorno = {**(w.get("env") or {}), **(j.get("env") or {})}
    lineas = ["set -u", "export DEBIAN_FRONTEND=noninteractive",
              "export RUNNER_OS=Linux RUNNER_TEMP=/runner_temp GITHUB_ENV=/runner_temp/env",
              "mkdir -p /runner_temp && : > $GITHUB_ENV", "cd /repo"]
    lineas += [f"export {k}={shlex.quote(str(v))}" for k, v in entorno.items()]
    lineas += [("apt-get update -qq && apt-get install -y -qq sudo git make gcc "
                f"python{py} python{py}-venv ca-certificates curl >/dev/null")]
    n = 0
    for paso in j["steps"]:
        nombre = paso.get("name") or paso.get("uses") or "paso"
        if paso.get("continue-on-error"):
            raise SystemExit(f"continue-on-error en «{nombre}» (falla cerrado)")
        if not _cond(paso.get("if"), so):
            lineas.append(f"echo '::: omitido (if): {nombre}'")
            continue
        if "uses" in paso:
            u = paso["uses"].split("@")[0]
            if u == "actions/checkout":
                lineas.append(f"echo '::: {nombre}: git archive (ya en /repo)'")
            elif u == "actions/setup-python":
                pedido = str((paso.get("with") or {}).get("python-version", ""))
                if pedido != py:
                    raise SystemExit(f"setup-python {pedido} y la imagen trae {py}")
                lineas += [f"echo '::: {nombre}: python{py} en un venv'",
                           f"python{py} -m venv /venv && export PATH=/venv/bin:$PATH"]
            else:
                raise SystemExit(f"acción no soportada (falla cerrado): {paso['uses']}")
            continue
        n += 1
        cuerpo = paso["run"]
        lineas += [f"echo '::: paso {n}: {nombre}'",
                   (f"bash --noprofile --norc -eo pipefail -c {shlex.quote(cuerpo)} "
                    f"|| {{ echo '::: FALLÓ: {nombre}'; exit 1; }}"),
                   # GITHUB_ENV: líneas CLAVE=VALOR
                   'while IFS= read -r l; do [ -n "$l" ] && export "$l"; done < $GITHUB_ENV']
    lineas.append("echo '::: trabajo terminado sin fallos'")
    return "\n".join(lineas) + "\n", int(j.get("timeout-minutes", 360))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workflow", default=str(RAIZ / ".github/workflows/digital.yml"))
    ap.add_argument("--job", default="dl")
    ap.add_argument("--os", default="ubuntu-24.04", choices=sorted(SO_OS))
    ap.add_argument("--commit", default="HEAD")
    ap.add_argument("--ca", default=None, help="CA del proxy del anfitrión, si lo hay")
    ap.add_argument("--log", default=None)
    a = ap.parse_args()
    texto, minutos = guion(Path(a.workflow), a.job, a.os)
    imagen = SO_OS[a.os][0]
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d, "repo")
        repo.mkdir()
        arch = subprocess.run(["git", "-C", str(RAIZ), "archive", a.commit],
                              capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(repo)], input=arch, check=True)
        Path(d, "job.sh").write_text(texto, encoding="utf-8")
        cmd = ["docker", "run", "--rm", "--network", "host", "-v", f"{repo}:/repo",
               "-v", f"{d}/job.sh:/job.sh:ro"]
        for k in ("HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy",
                  "no_proxy"):
            if os.environ.get(k):
                cmd += ["-e", f"{k}={os.environ[k]}"]
        if a.ca:
            cmd += ["-v", f"{a.ca}:/ca-proxy.crt:ro"]
            for k in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "PIP_CERT", "CURL_CA_BUNDLE",
                      "GIT_SSL_CAINFO"):
                cmd += ["-e", f"{k}=/ca-proxy.crt"]
        cmd += [imagen, "timeout", f"{minutos}m", "bash", "/job.sh"]
        print("commit:", subprocess.run(["git", "-C", str(RAIZ), "rev-parse", a.commit],
                                        capture_output=True, text=True,
                                        check=True).stdout.strip(),
              "| imagen:", imagen, "| límite:", minutos, "min", flush=True)
        destino = Path(a.log) if a.log else None
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True) as p:
            for linea in p.stdout:
                if destino is None:
                    sys.stdout.write(linea)
                else:
                    with destino.open("a", encoding="utf-8") as f:
                        f.write(linea)
            codigo = p.wait()
        if codigo == 124:
            print(f"::: tiempo agotado ({minutos} min)")
        print("código de salida:", codigo)
        return codigo


if __name__ == "__main__":
    sys.exit(main())
