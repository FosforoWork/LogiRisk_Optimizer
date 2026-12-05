# Rutas reales con Valhalla offline (corredor Santa Cruz – Cochabamba)

`config/rutas/scz_cbba.json` se generó **fuera de la ejecución de la app**: Valhalla corre una sola vez
sobre un extracto de OpenStreetMap y el resultado queda como catálogo. La app no necesita red ni Valhalla.

## Qué es y qué NO es
- Geometría derivada de **ruteo sobre OpenStreetMap** (perfil `truck`), no digitalizada ni verificada a mano.
  Todo sale con `verificada=false` hasta que alguien la revise sobre un mapa.
- Los extremos (Santa Cruz −63,18/−17,78; Cochabamba −66,157/−17,39) son **coordenadas aproximadas de las
  ciudades, tomadas a mano**; no son puntos oficiales.
- La alternativa incluida es la más distinta que devolvió Valhalla (`alternates=2`). **No** evita ningún
  bloqueo concreto: solo comparte los extremos con la ruta principal y diverge a ~0,2 km del origen.
  Sirve antes de salir; para un camión ya en ruta, "la alerta ya no permite desviar".
- La disponibilidad real de esa alternativa (estado del camino, cierres) **no está verificada**.

## Reproducir (requiere red, Docker ≥ 20, ~1 GB de imagen y ~176 MB de extracto)
```bash
mkdir -p work/valhalla/custom_files && cd work/valhalla
curl -L -o custom_files/bolivia-latest.osm.pbf http://download.geofabrik.de/south-america/bolivia-latest.osm.pbf
curl -sL http://download.geofabrik.de/south-america/bolivia-latest.osm.pbf.md5   # comparar con md5sum del archivo
docker run -d --name valhalla-bo -p 127.0.0.1:8002:8002 \
  -v "$PWD/custom_files:/custom_files" -e server_threads=6 -e use_tiles_ignore_pbf=False \
  ghcr.io/gis-ops/docker-valhalla/valhalla:latest      # construye tiles (~1–2 min con 8 núcleos)
curl -s -H 'Content-Type: application/json' -d @req.json http://127.0.0.1:8002/route -o resp.json
python scripts/generar_catalogo_valhalla.py resp.json ../../config/rutas/scz_cbba.json \
  --id scz-cbba --nombre "Santa Cruz – Cochabamba" --proveniencia "Valhalla <versión>, extracto <md5, fecha>"
docker rm -f valhalla-bo
```
`req.json` usado:
```json
{"locations":[{"lon":-63.18,"lat":-17.78,"type":"break"},{"lon":-66.157,"lat":-17.39,"type":"break"}],
 "costing":"truck","costing_options":{"truck":{"height":4.0,"width":2.5,"length":12.0,"weight":20.0}},
 "alternates":2,"units":"kilometers","directions_type":"none"}
```
Versión probada: Valhalla 3.5.1; extracto con MD5 `b883d0d08de558a938579d6fce414346` (2026-12-05).
El puerto se expone solo en `127.0.0.1`. Imagen `ghcr.io/gis-ops/docker-valhalla/valhalla` sin fijar por digest:
fijarlo antes de depender de ella.

## Resultado sobre datos reales (snapshot con cobertura hasta 2026-12-05)
Ruta principal 473,7 km / 6,07 h (camión supuesto 4,0 × 2,5 × 12 m, 20 t); 10 tramos de ~50 km.
Con buffer 1 km y episodios de conflicto desde 2021-01-01: 254 episodios asignados (23 ambiguos entre
tramos: 46 filas de asignación), 420 días bloqueados. Es **exposición posible** (la coordenada del episodio es el inicio de sección
de la ABC, no el punto exacto del bloqueo), no bloqueo confirmado sobre la carretera.

## Pendiente
- Revisión en mapa de la ruta y de la alternativa (cambiar `verificada` solo tras revisarla).
- Alternativas por exclusión de zona (`exclude_polygons` alrededor de un episodio activo), que son las que
  responden a "¿por dónde desvío ESTE bloqueo?"; hoy no se generan.

### Regenerar metadatos de viaje

Conservar la respuesta original de `/route` en kilómetros (`units: kilometers`) y ejecutar sin red:

```bash
.venv/bin/python scripts/generar_catalogo_valhalla.py respuesta.json config/rutas/scz_cbba.json --id scz-cbba --nombre "Santa Cruz – Cochabamba" --proveniencia "versión y extracto usados" --costing truck
```

El generador guarda `tiempo_base_h = trip.summary.time / 3600`, `longitud_km = trip.summary.length` y `costing` de la petición original (declarado con `--costing`). Son campos opcionales retrocompatibles; el cargador acepta los campos adicionales. La app los lee directamente del JSON. Sin tiempo en catálogo usa 6,07 h, rotulado como defecto sin fuente; `LOGIRISK_TIEMPO_BASE_H` o el control de tiempo lo reemplazan con rótulo de usuario. Valores de entorno inválidos muestran aviso y conservan catálogo o defecto. La velocidad del tracking (60 km/h por defecto) es un supuesto independiente.
