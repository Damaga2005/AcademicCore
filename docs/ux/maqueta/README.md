# Maqueta HTML del rediseño

`proto.html` es la maqueta del rediseño de AcademicCore (foto del 2026-12-07). Se abre con doble clic en Chrome o Edge; no necesita servidor.

- Es una **maqueta**, no la app: marca las pantallas, funciones y flujos que tiene que tener la app. La app los implementa en Qt Quick / QML con PySide6, con la máxima fidelidad a la maqueta (ver la parte «Pantallas» del documento de pendientes).
- Los datos son de ejemplo y lo que en la maqueta es heurística (por ejemplo, leer el enunciado) hay que hacerlo de verdad en el dominio.
- Lo que falta para que la app tenga todo lo de la maqueta está en `docs/roadmap/PENDIENTES_MOTOR_REDISENO_UI.md`.
- Qué pantallas están ya hechas: `docs/ux/ESTADO_APP_QML.md`. Cómo se hacen: `docs/ux/COMO_SE_TRABAJA_QML.md`.
- Incluye pdf.js (Mozilla, Apache-2.0) incrustado para leer PDF en la propia maqueta.
