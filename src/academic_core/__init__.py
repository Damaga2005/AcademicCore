# Academic Core — Fase 0 (Audit & Architecture Foundation)
# Python / Qt / SQLite / Windows-native modular monolith

__version__ = "1.0.0"
__phase__ = "Phase 0 — Audit & Architecture"

import os as _os

# numpy abre un hilo por núcleo para resolver un sistema, y con el equipo ocupado se esperan unos a otros: uno de 100
# ecuaciones pasaba de 0,2 ms a 466 ms. Los de aquí son pequeños y van mejor con uno solo. Tiene que estar puesto antes de
# importar numpy, y quien quiera otra cosa puede fijar la variable.
_os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
