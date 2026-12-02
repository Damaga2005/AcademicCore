#!/usr/bin/env bash
# Reproduce en Linux los jobs `test` (ubuntu) y `slow` de .github/workflows/ci.yml,
# sin GitHub Actions (p. ej. en una sesión en la nube). NO sustituye a los jobs de
# Windows ni al `release`: esos solo se comprueban en un runner Windows.
#
# Uso:
#   tools/ci_local.sh [gate|slow|todo] [versiones de Python...]
#   tools/ci_local.sh gate 3.13 3.12      # por defecto: gate con 3.13 y 3.12
#
# Variables: CI_VENVS (dir de los venvs, por defecto .ci-venvs), CI_PROCESOS
# (procesos de pytest-xdist, por defecto el nº de CPU; 1 = en serie como el
# workflow; las `perf` siempre en serie). Informes: $CI_VENVS/informe-<modo>-<versión>-<tanda>.{log,xml}.
set -euo pipefail

modo="${1:-gate}"; shift || true
versiones=("$@"); [ ${#versiones[@]} -eq 0 ] && versiones=(3.13 3.12)
case "$modo" in
  gate) marca="not external and not slow" ;;
  slow) marca="slow and not external" ;;
  todo) marca="not external" ;;
  *) echo "modo desconocido: $modo (gate|slow|todo)" >&2; exit 2 ;;
esac

raiz="$(cd "$(dirname "$0")/.." && pwd)"
venvs="${CI_VENVS:-$raiz/.ci-venvs}"
procesos="${CI_PROCESOS:-$(nproc)}"
export QT_QPA_PLATFORM=offscreen PYTHONUTF8=1 PIP_DISABLE_PIP_VERSION_CHECK=1
cd "$raiz"
mkdir -p "$venvs"

estado=0
for v in "${versiones[@]}"; do
  py="$venvs/py$v/bin/python"
  if [ ! -x "$py" ]; then
    "python$v" -m venv "$venvs/py$v"
    "$py" -m pip install -q --upgrade pip
    "$py" -m pip install -q -r requirements-lock.txt
    "$py" -m pip install -q -e . --no-deps
    "$py" -m pip install -q -r requirements-test-oracles.txt
    "$py" -m pip install -q pytest-xdist   # solo para repartir; el workflow va en serie
  fi
  "$py" -m compileall -q src
  extra=()
  [ "$procesos" != 1 ] && extra=(-n "$procesos")
  # Las `perf` miden tiempos: en paralelo se estorban (un fotograma de 33,9 ms con tope 33,3
  # bajo -n 4, 12–16 ms solo). Van después y en serie, como en el workflow.
  for tanda in paralelo serie; do
    if [ "$tanda" = paralelo ]; then m="$marca and not perf"; e=("${extra[@]}")
    else m="$marca and perf"; e=(); fi
    informe="$venvs/informe-$modo-$v-$tanda"
    echo "== Python $v ($tanda): pytest -m \"$m\" ${e[*]:-}"
    if "$py" -m pytest -m "$m" -q -p no:cacheprovider -rfE "${e[@]}" \
         --junitxml="$informe.xml" 2>&1 | tee "$informe.log"; then
      echo "== Python $v ($tanda): OK"
    else
      # pytest sale con 5 si la marca no selecciona nada: eso no es un fallo
      st=${PIPESTATUS[0]}
      if [ "$st" = 5 ]; then echo "== Python $v ($tanda): sin pruebas"
      else echo "== Python $v ($tanda): FALLA (ver $informe.log)"; estado=1; fi
    fi
  done
done
exit $estado
