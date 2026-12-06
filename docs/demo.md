# Demo en vivo y respaldo sin red

Ejecutar desde la raíz del proyecto. Guion oral: [pitch.md](pitch.md).
Contratos de controles: [interfaz.md](interfaz.md), [tracking.md](tracking.md).

## Preparación

En una máquina con acceso a los paquetes bloqueados, antes del evento:

```bash
uv sync --frozen --extra dev
```

Ese comando puede requerir red o caché completa; no lo usar como reparación
improvisada durante una demo offline. Con el `.venv` ya preparado:

```bash
.venv/bin/python scripts/validar_cifras.py
.venv/bin/python -m pytest -q
mkdir -p data/snapshots
cp data/golden/data.csv data/snapshots/data.csv
export LOGIRISK_DATA_DIR="$PWD/data/snapshots"
export LOGIRISK_ROUTES_DIR="$PWD/config/rutas"
npm --prefix web run build   # solo si falta web/dist; requiere node_modules
uv run --offline --frozen uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

Abrir <http://127.0.0.1:8000> (la API sirve `web/dist`). Respaldo sin intervención de uv:

```bash
.venv/bin/uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

`LOGIRISK_DATA_DIR` apunta al directorio que contiene `data.csv`, no al archivo.
El oro permanece separado y en solo lectura. La demo usa una copia de trabajo
actualizable en `data/snapshots`; al repetir el ensayo, copiar de nuevo el oro.
La UI deshabilita Actualizar cuando el snapshot está bajo un directorio `golden`.

El validador sigue usando el oro por defecto; `--csv ruta/data.csv` acepta
únicamente bytes con el mismo SHA-256 fijado. Un snapshot distinto puede servir
a la aplicación, pero no respalda las cifras nacionales del pitch.

## Recorrido de cinco minutos

1. **Terminal, 20 s.** Mostrar la tabla del validador: 24 filas OK y salida 0.
   Deben verse 2.617 e, años 86/377/436/457/469/262/530, mediana/P90/máximo
   redondeados 1,0/6,6/46,2 días y 97 activos al 2024-08-01 12:00.
   Secciones 483, ≥30: 9, ≥10: 77; alternativas 1645/614/302/50/6;
   fracción 308/2617 = 11,7692 %; d: 836, mediana 0,5 y P90 3,0 días.
   Son cifras nacionales, no las métricas del corredor de la UI.
2. **Barra lateral, 30 s.** El corredor Santa Cruz–Cochabamba abre directamente.
   Mantener buffer 1000 m, desde 2021-01-01, fin limitado a cobertura, d y mapa base
   desmarcados. Mostrar SHA y cobertura ABC. Supuestos iniciales, semilla 0,
   1000 réplicas, bloque 14 días, replay 90 días; aplicar parámetros.
   El prior mostrado debe ser 11,77 % con el oro; no cambia automáticamente 0,12.
3. **Riesgo histórico (medición), 40 s.** Mostrar mapa por tramo, perfil longitudinal
   con km y tramo crítico, estacionalidad con n pequeño y exposición por salida.
   Tiempo base 6,07 h: Valhalla, camión supuesto. Leer n, P90 e índice del corredor.
   Ruta derivada de OpenStreetMap vía ruteo, NO verificada en mapa; extremos aproximados.
4. **Escenarios (estimación condicional), 45 s.** Mostrar las tres filas,
   unidades USD/t y rótulo SUPUESTO. Base sin cortes; histórico; mitigado con
   seguridad adicional. El desvío está deshabilitado inicialmente. Comparar
   interrupción=2−1, ahorro=2−3 y residual monetario=3−1. No fijar montos en
   este guion: dependen de selección y parámetros. Mostrar stock recomendado
   como cuantil muestral, no garantía de servicio.
5. **Replay, 40 s.** Leer desde/hasta y días bloqueados de la ventana elegida.
   Señalar trayectoria única determinista y reinicio de inventario. El pico nacional de 97 no representa la exposición del corredor.
6. **Trazas, 40 s.** Elegir **Quiebre del replay** y mostrar evento, fechas y
   filas de origen. Si no hay quiebres bajo los supuestos, explicar el estado
   vacío; para un ensayo alternativo poner stock inicial y seguridad original
   a 0 en el formulario y aplicar, declarando el cambio SUPUESTO. No sumar
   costos repetidos por atribución múltiple ni afirmar causalidad observada.
7. **Metodología y limitaciones, 20 s.** Señalar fecha_fin, incertidumbre
   geográfica, bootstrap, subregistro y empresa sintética.
8. **Tracking (simulado), 65 s.** Mostrar banner, 3 camiones, 60 km/h, ruido
   10 m, GPS 30 s y semilla 0. La hora inicial es fin de cobertura. Mostrar
   posiciones y edades; si no hay activos/exposición, conservar el mensaje.
   Para ensayar un corte con actividad, tomar de Trazas el inicio de un episodio
   asignado y poner esa fecha/hora en los controles de tracking. Mostrar el
   aviso retrospectivo: no reconstruye reportes disponibles entonces. No
   prometer alertas para todas las posiciones sintéticas. La alternativa incluida requiere revisión y puede divergir antes de la posición del camión. Explicar la regla de
   apoyo con [tracking.md](tracking.md); solo mostrar términos/sensibilidad si
   existe alternativa declarada y alerta. No añadir una carretera ficticia
   para aparentar una recomendación operativa.

## Plan B

- **Falla internet:** dejar mapa base desactivado y no actualizar. Arranque y
  cálculos son locales. Si deck.gl no dibuja, continuar con tablas, replay y
  fuentes; la apariencia gráfica requiere ensayo de navegador por separado.
- **Falta snapshot de UI:** copiar `data/golden/data.csv` a `data/snapshots/data.csv`
  si existe y el validador lo acepta; apuntar la UI a `data/snapshots`. Sin oro, usar un snapshot
  local previamente preparado y declarar sus fechas/hash distintos; no citar
  como recién verificadas las cifras del oro.
- **Falta también el oro:** el validador aborta y pytest omite la prueba de oro
  con motivo. Sin ningún CSV local no hay demo de datos offline: usar la
  grabación previamente realizada, identificándola como respaldo, o explicar
  los contratos y la limitación. No hay descarga posible sin red.
- **CSV corrupto/hash distinto:** no sustituir el hash esperado ni editar el
  archivo para hacerlo pasar. Recuperar una copia local íntegra preparada
  antes; sin ella declarar la validación pendiente.
- **Catálogo ausente o inválido:** restaurar `scz_cbba.json` o generarlo previamente
  con `scripts/generar_catalogo_valhalla.py`; sin ese archivo no hay demo del corredor.
- **Falla tracking:** continuar Escenarios, Replay y Trazas. Informar el fallo
  y usar el respaldo ensayado para esa parte, sin presentarlo como vivo.

## Checklist previo

- [ ] Dependencias ya disponibles; comandos de arranque probados sin red.
- [ ] Oro íntegro, salida del validador guardada fuera del repo o en el registro del ensayo.
- [ ] pytest completo verde; no interpretar skip como validación del oro.
- [ ] Variables de directorio comprobadas; no actualizar el oro desde la UI.
- [ ] Ensayar las seis pestañas en navegador y comprobar legibilidad/proyección.
- [ ] Anotar corredor, hash, ventana, parámetros y corte de tracking usados.
- [ ] Verificar estados vacíos y que ninguna geometría se anuncie como carretera real.
- [ ] Tener copia local del CSV y grabación accesible sin internet.

## Checklist de grabación de respaldo

- [ ] Grabar pantalla y voz desde el arranque offline hasta Trazas y Tracking.
- [ ] Incluir hash/cobertura, tabla real del validador y parámetros visibles.
- [ ] Mostrar avisos SIMULADO, SUPUESTO, n y límites de atribución.
- [ ] Registrar el corte de tracking y cualquier cambio de stock del ensayo.
- [ ] Reproducir el archivo completo sin red, comprobando audio y texto.
- [ ] Anotar fecha, duración y ubicación del archivo para el presentador.

Esta guía no incluye capturas ni acredita una grabación o revisión visual ya
realizadas. Esos pasos quedan para el ensayo del presentador.
