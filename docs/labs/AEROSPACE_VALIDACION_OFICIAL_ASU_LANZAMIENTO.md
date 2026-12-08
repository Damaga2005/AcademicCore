# AerospaceLab — validación oficial: acimut de lanzamiento y tiempo sidéreo para una inclinación (ASU MAE 462, L9)

> **Estado 2026-12-08.** Ítem nuevo **AS-04b**: el problema inverso de AS-04. Queda **OFICIAL** con 3/4 cifras
> coincidentes y 1 `xfail` estricto, diagnosticado como redondeo de la fuente; 2 apartados excluidos.
> AS-04, el problema directo (i, ω, Ω desde el apagado), **sigue PUBLICADA**: este ejemplo no lo ejercita
> con datos propios.
>
> Ejecutado en local; **sin CI de GitHub**.

## Fuente

- **Documento:** Arizona State University, MAE 462 *Spacecraft Dynamics and Control* (M. Peet), «Lecture 9: Bi-elliptics and Out-of-Plane Maneuvers».
- **Apartado:** diapositiva 19, «Example: Launching into the Ecliptic Plane», con la solución impresa.
- **PDF:** <https://control.asu.edu/Classes/MAE462/462Lecture09.pdf> (SHA-256 `0fbabc4651f06f7bdf952bc26df1105335ba8c0e74194d0da233609ae6e6c07d`). Es el mismo PDF que `AEROSPACE_VALIDACION_OFICIAL_ASU_PLANO.md`.

## Enunciado

- **Órbita pedida:** Ω = 0 e i = 23.5°.
- **Sitio:** Kourou, φgc = 5.2°.
- **Se pide:** β y θLST.

## Casos (`tests/test_aero_validacion_oficial_asu_lanzamiento.py`)

| Caso | Oficial | Motor | Resultado |
|---|---:|---:|---|
| β₁ | 67.05° | 67.0507° | coincide |
| β₂ | 113° | 112.949° | coincide |
| θLST₁ | 12.074° | 12.0815° | **xfail**: la fuente usa β redondeado a 67.05°, que da 12.0742° |
| θLST₂ | 167.92° | 167.9185° | coincide |

## Excluido

- **Corrección posígrada β′ = β + 180°:** depende del convenio de acimut de las tablas del curso, que la propia
  lección deja abierto.
- **Viabilidad frente al rango [160°, 280°]:** el motor no modela restricciones de rango.

## Motor

`problems.acimut_lanzamiento(inclination, latitude, raan=None)`, implementado en `orbit_state.launch_azimuth`:
- β₁ = asin(cos i / cos φ) y β₂ = 180° − β₁.
- Δλ = atan2(sin φ sin β, cos β) y θ = Ω + Δλ.
- Rechazos:
  - i < |φ| da INVALID;
  - órbitas retrógradas o ecuatoriales dan UNSUPPORTED.
- **Segundos caminos:**
  - el problema directo, `launch_orientation`, devuelve la i pedida y el mismo Δλ;
  - cos Δλ = cos β / sin i.

## Evidencia independiente y mutaciones

`test_acimut_lanzamiento_dominio` comprueba:
- la ida y vuelta con `orientacion_lanzamiento` en tres sitios, uno en el hemisferio sur;
- el caso límite i = |φ|, con β = 90°;
- el módulo 360° de θ;
- los rechazos.

**Mutaciones:**
- **Mueren 4 de 5:** β₂, cos frente a sin, la guarda de existencia y el signo de Ω + Δλ.
- **Equivalente:** quitar la guarda de i ≥ 90°. Con ella fuera, el acimut sale negativo y `launch_orientation` lo rechaza con el mismo estado.

## Qué no prueba

- El efecto de la rotación terrestre sobre el acimut, es decir, el acimut relativo a tierra.
- Las órbitas retrógradas.
- El problema directo AS-04 con una fuente oficial.
