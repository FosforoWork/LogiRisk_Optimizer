# Catálogo y métricas de rutas

NO se incluye ninguna geometría real. Las geometrías deben provenir de una
fuente verificada y revisarse en mapa antes de marcar `verificada: true`.
La validación numérica solo comprueba la caja lon [-70, -57], lat [-23, -9];
no demuestra que una línea corresponda a una carretera ni su transitabilidad.

## Formato y ampliación

Añadir un archivo UTF-8 `*.json` a `config/rutas/`, sin modificar código.
Cada archivo contiene listas `tramos` y `rutas` (pueden estar vacías).
IDs y nombres son textos no vacíos; IDs únicos por tipo en todo el catálogo.
Las referencias se resuelven después de cargar todos los archivos, por lo que
pueden apuntar a tramos definidos en otro archivo. Reutilizar el ID de un tramo
para compartirlo entre rutas; no volver a declararlo.

Ejemplo con coordenadas **ficticias, exclusivamente ilustrativas**. No representa
ninguna carretera real y no debe marcarse como verificado:

```json
{
  "tramos": [{
    "id": "ejemplo-tramo", "nombre": "Tramo ficticio",
    "geometria": {
      "type": "LineString",
      "coordinates": [[-65.0, -17.0], [-65.0, -16.99]]
    },
    "buffer_m": 1000
  }],
  "rutas": [{
    "id": "ejemplo-ruta", "nombre": "Ruta ficticia",
    "tramos": ["ejemplo-tramo"], "verificada": false,
    "fuente_geometria": "Ejemplo ficticio; no utilizar para decisiones"
  }]
}
```

`buffer_m` es opcional, positivo y finito. Su valor prevalece sobre el buffer
general (1000 m por defecto). Geometrías LineString no vacías, de longitud no
nula, con pares [lon, lat] WGS84. `verificada` es booleano y
`fuente_geometria` texto no vacío. La carga admite rutas sin verificar para su
revisión: esa marca no es una certificación automática.

## API y convenciones

```python
from logirisk.geo.routes import cargar_catalogo
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas

catalogo = cargar_catalogo("config/rutas")
# Usar construir_episodios(filas, desde=None) para conservar episodios previos
# que siguen activos durante la ventana de métricas.
asignaciones = asignar_episodios(episodios, catalogo, buffer_m=1000)
tramos, rutas, pooling = calcular_metricas(
    episodios, asignaciones, catalogo,
    desde="2026-01-01", hasta="2027-01-01", min_n=30, d_ref=7.0,
    cobertura_hasta=filas.fecha_consulta.max(),
)
```

La asignación usa `estimate_utm_crs()` del conjunto de tramos y distancias
proyectadas en metros. Incluye el borde del buffer (tolerancia numérica de 1 µm).
Devuelve `id_episodio, id_tramo, distancia_m, n_candidatos, ambiguo`, ordenados
por episodio, distancia e ID del tramo. La primera fila por episodio es la
asignación principal; conserva los demás candidatos. Sin candidatos, no hay
filas para ese episodio. Un catálogo vacío produce asignaciones vacías.

La coordenada de la fuente es el INICIO de la sección, no el sitio del bloqueo.
El buffer es un supuesto y varios candidatos expresan incertidumbre. Las métricas
usan todos los candidatos como exposición posible; deduplican episodios en cada
tramo y ruta, incluso con tramos compartidos. Para analizar solo las asignaciones
principales se puede pasar `asignaciones.drop_duplicates("id_episodio")`.

Las métricas usan una ventana local de Bolivia `[desde, hasta)`, sin zona horaria,
e incluyen episodios con intersección de duración positiva. Recortan inicio y fin
a esa ventana. Frecuencia = n / (días transcurridos / 365.25); media y P90
(interpolación lineal de pandas) son de duraciones recortadas individuales.
Para días bloqueados se fusionan intervalos solapados y se cuentan días calendario
con actividad; un fin a medianoche no incluye el día siguiente. El denominador
cuenta los días calendario tocados por la ventana, también para límites con hora.

Los episodios abiertos usan el fin provisional del ETL y se cuentan en
`n_abiertos`; media y P90 incluyen esas duraciones censuradas, no predicen su fin.
`n_insuficiente` indica n < min_n (30 por defecto).
`pooling` ofrece las métricas de cada ruta del tramo insuficiente, con `n_tramo`
visible y `n_episodios` de ruta. Si pertenece a varias rutas se ofrecen todas;
si no pertenece a ninguna no hay alternativa de pooling.

`indice = fraccion_dias_bloqueados * min(1, p90_dias / d_ref)`;
`d_ref` es positivo (7 días por defecto) y el índice queda en [0, 1].
Sin episodios, conteos, duraciones, frecuencia e índice son cero: esto expresa
cero actividad observada en los datos suministrados, no una garantía de seguridad.
