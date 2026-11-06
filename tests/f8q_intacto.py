"""Guarda «el motor digital F8-Q certificado no ha cambiado» tras el renombrado CI-R.

El certificado es `0cf3554`, con el paquete en `domain/engineering/digital`. CI-R lo movió a
`domain/circuits/digital` y cambió sus imports, así que `git diff 0cf3554 -- <ruta nueva>` ve
todos los ficheros como nuevos. Aquí se compara fichero a fichero el texto certificado con el
actual, admitiendo **solo** la sustitución del prefijo del paquete; cualquier otro cambio, un
fichero que falte o uno añadido cuenta como cambio.
"""
import os
import subprocess

CERT = "0cf3554"
ANTES = "src/academic_core/domain/engineering/digital"
AHORA = "src/academic_core/domain/circuits/digital"
_RENOMBRADO = ("academic_core.domain.engineering.", "academic_core.domain.circuits.")


def _git(root, *args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8",
                          cwd=root, check=False)


def cambios_f8q(root):
    """Ficheros del paquete digital que difieren del certificado más allá del renombrado.

    Devuelve `None` si git o el commit certificado no están disponibles (la prueba debe
    omitirse, no darse por buena).
    """
    lista = _git(root, "ls-tree", "-r", "--name-only", f"{CERT}:{ANTES}")
    if lista.returncode != 0:
        return None
    certificados = set(lista.stdout.split())
    actuales = {os.path.relpath(os.path.join(d, f), os.path.join(root, AHORA)).replace("\\", "/")
                for d, _, fs in os.walk(os.path.join(root, AHORA)) for f in fs
                if "__pycache__" not in d and not f.endswith(".pyc")}
    cambios = sorted(certificados ^ actuales)
    for nombre in sorted(certificados & actuales):
        viejo = _git(root, "show", f"{CERT}:{ANTES}/{nombre}")
        if viejo.returncode != 0:
            return None
        esperado = viejo.stdout.replace("\r\n", "\n").replace(*_RENOMBRADO)
        with open(os.path.join(root, AHORA, nombre), encoding="utf-8", newline="") as fh:
            actual = fh.read().replace("\r\n", "\n")
        if actual != esperado:
            cambios.append(nombre)
    return cambios
