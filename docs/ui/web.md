# Base web — fase 2

Base Vite + React + TypeScript estricto y Tailwind v4. Seis rutas hash,
páginas marcador y cliente manual; todavía sin pantallas finales ni escena 3D.
Tokens y tipografía de `diseno.md`; fuentes Barlow y Barlow Condensed importadas
localmente desde @fontsource (solo latin, pesos 400/600). El aviso de honestidad
permanece en la cabecera sticky en las seis secciones. No se interpreta HTML ni
Markdown de la fuente. No hay mapas base, CDN, modelos ni peticiones externas
desde el cliente: solo URLs relativas `/api/v1/...`.

## Instalar y desarrollar

Node detectado: **v26.13.1**. npm detectado: **12.2.3**.
Las restricciones de versiones son exactamente las del encargo en
`web/package.json`. No se bajó TypeScript a 5.9: su compatibilidad aún no se
pudo comprobar.

Desde la raíz, generar el lockfile **solo si todavía no existe** (una única
resolución inicial; no repetirlo durante instalaciones posteriores):

```bash
cd web
npm install --package-lock-only --ignore-scripts --allow-remote=all
npm ci --ignore-scripts
npm run dev
```

No guardar `allow-remote` en `.npmrc`. El lockfile debe versionarse; no está
ignorado. `web/.gitignore` excluye `node_modules/` y `dist/`; el `.gitignore`
raíz ya excluye directorios `dist/` y se dejó intacto.

En instalaciones posteriores, con el lockfile existente:

```bash
cd web
npm ci --ignore-scripts
npm run dev
```

En otra terminal, desde la raíz:

```bash
LOGIRISK_DATA_DIR=data/golden .venv/bin/uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

Abrir `http://127.0.0.1:5173/#/corredor`. Vite fija 5173 con `strictPort`
para respetar los orígenes permitidos del servidor. Proxy **solo `/api`** hacia
`http://127.0.0.1:8000`, sin reescritura. El código real registra `/api/v1` y
alias en raíz; el cliente usa exclusivamente las rutas canónicas. No hace
falta CORS ni un prefijo inventado. En producción los assets y la API comparten
origen: la API monta `web/dist` en `/` si existe al arrancar y no hay symlinks.

## Construir y verificar

```bash
cd web
npm ci --ignore-scripts && npx tsc --noEmit && npx vitest run && npm run build
npm audit
npm ls --depth=0
node --input-type=module -e 'import fs from "node:fs"; const p=JSON.parse(fs.readFileSync("package-lock.json","utf8")); const r=Object.values(p.packages).flatMap(x=>x.resolved?[x.resolved]:[]); if(!r.length || r.some(x=>!x.startsWith("https://registry.npmjs.org/"))) process.exit(1); console.log(`${r.length} resolved verificados`);'
grep -REn 'https?://|//[[:alpha:]]' dist/
python - <<'PY'
from pathlib import Path
import gzip
for f in sorted(Path('dist').rglob('*')):
    if f.is_file():
        b = f.read_bytes()
        print(f, 'bytes=', len(b), 'gzip=', len(gzip.compress(b, mtime=0)))
PY
cd ..
git diff --check
```

Inspeccionar todos los resultados del grep. Solo son admisibles namespaces XML
inertes, que deben listarse con archivo/URL; cualquier URL externa ejecutable
es un fallo. Tamaño gzip por archivo, sin excluir fuentes.

Para comprobar el build con el servidor real, desde la raíz y con el puerto
8000 libre (no detener un servicio ajeno):

```bash
fuser -n tcp 8000
LOGIRISK_DATA_DIR=data/golden .venv/bin/uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000 > /tmp/logirisk-web-uvicorn.log 2>&1 &
```

Una vez que el log confirme el arranque:

```bash
curl --fail http://127.0.0.1:8000/ -o /tmp/logirisk-web-index.html
cmp web/dist/index.html /tmp/logirisk-web-index.html
curl --fail http://127.0.0.1:8000/api/v1/estado
curl --fail http://127.0.0.1:8000/api/v1/corredor
fuser -k -TERM -n tcp 8000
```

La última orden detiene por puerto únicamente el servidor propio iniciado para
la comprobación. No usar `pkill -f`. Estas órdenes son una receta pendiente,
no evidencia de que el build o HTTP hayan pasado en esta sesión.

## Cliente y marcadores

`src/api/types.ts` define respuestas, unidades/esquema, páginas, Params,
geometría, episodios, escenarios/réplicas/replay/trazas y tracking. El CSV
admite columnas adicionales como valores JSON; los demás modelos tienen
campos explícitos. `client.ts` cubre todos los endpoints, pagina mediante
limit/offset, codifica IDs/query y admite AbortSignal. POST envía JSON y
`X-LogiRisk-Client: local`. ErrorLogiRisk conserva código, mensaje, HTTP y
sobre; fallos de conexión se presentan sin detalles internos. La comprobación
runtime valida el sobre básico; no es un validador exhaustivo del dominio.

Al navegar se cancela la petición anterior mediante AbortController. Corredor,
Tracking y Metodología consultan su endpoint; Escenarios carga metadatos antes
de calcular. Replay/Trazas sin resultado muestran una acción de cálculo
explícita; con resultado consultan su endpoint. No se simula por navegación.
El resultado vive solo en memoria y se invalida al cambiar SHA o actualizar.
La acción de cálculo utiliza defaults del servidor, sin formulario final.
Actualizar datos requiere un clic y se deshabilita con snapshot de solo lectura;
el navegador llama al servidor local, que puede consultar la fuente remota.

Las pruebas Vitest usan entorno Node y renderToString, sin navegador, jsdom ni
Testing Library. Verifican honestidad en las seis secciones, escape de texto,
ausencia de inserción HTML, sobre de error, cabecera POST, GET y cancelación.

## Diferencias concretas: manda el código

- `/api/v1` es canónico; alias en raíz adicionales para diagnóstico.
- `total` existe en todas las páginas aunque algunos ejemplos lo omiten.
- `ruta.tramos` contiene IDs del catálogo.
- `procedencia_longitud` pertenece a **viaje**, no al nivel raíz de corredor.
- Replay también devuelve `supuestos` y `tipo` al nivel raíz.
- Cadena causal: `quiebre`, `eventos` y `filas` son páginas independientes;
  el listado de trazas usa `quiebres`.
- Orígenes de trazas son un join con columnas de quiebre; la fila fuente puede
  ser completamente nula. No se tipan como una fila original obligatoria.
- Tracking agrega `alternativas`, `t` y `ventana_efectiva`.
  `alternativa_elegida.geometria` es null y `geometria_ref` apunta a
  `datos.alternativas[ref]`, con línea y simplificación a 10 m.
- En retornos tempranos `terminos` conserva `{}`; no se fuerza a null.
  Algunos campos de punto de decisión son opcionales. `residual` de decisión
  solo conserva estado/esperado_d/p90_d/n/n_cerrados desde el adaptador.
- Posiciones paginadas agregan `inicio` y `significado_inicio`.
- Los errores reales también incluyen códigos como ORIGEN_INVALIDO,
  HOST_INVALIDO, RESULTADO_NO_EXISTE y CATALOGO_CAMBIO; código es string abierto.

## Evidencia de esta sesión y pendientes

**La fase no está validada ni completa.**

- Se intentó una sola generación inicial del lockfile con la orden indicada;
  no completó por falta de acceso DNS/red a registry.npmjs.org. `curl -I
  --connect-timeout 5 https://registry.npmjs.org/react` devolvió
  `curl: (6) Could not resolve host: registry.npmjs.org`. Se interrumpió el
  proceso pendiente (salida 130), sin generar package-lock.json. No se inventó
  el lockfile ni se cambió el registro. Por ello no se verificaron `resolved`.
- El bucle exacto solicitado se intentó: `npm ci` falló con **EUSAGE**, por
  falta de lockfile. Los pasos encadenados no corrieron.
- Intentos individuales: `npm audit` → **ENOLOCK**; `npm run build` →
  `vite: command not found`. `npx tsc --noEmit` y `npx vitest run`, con
  `npm_config_offline=true` para evitar más intentos de descarga bloqueados,
  devolvieron **ENOTCACHED**. No hay resultado de typecheck ni de pruebas.
- `npm ls --depth=0` → **ELSPROBLEMS**, las 17 dependencias declaradas figuran
  como UNMET DEPENDENCY. No hay versiones instaladas que reportar.
- No existe `web/dist`: grep devuelve directorio inexistente; no hay lista
  de namespaces XML ni tamaños gzip verificables. La búsqueda en fuentes e
  index no encontró URLs externas; eso no certifica el bundle.
- Uvicorn cargó la aplicación y completó startup, pero falló al abrir
  `127.0.0.1:8000`: `could not bind on any address`. Completó shutdown;
  no quedó servidor escuchando ni hubo que detenerlo por puerto.
  `fuser -n tcp 8000` también indicó `Cannot open a network socket`.
  GET / y API desde el build quedan pendientes.
- Como comprobación adicional sin sockets, se ejecutaron directamente
  Servicio.snapshot/corredor/tracking/simular sobre data/golden; devolvieron
  las formas esperadas. Simulación reducida: 1 réplica, horizonte 30 días;
  no sustituye HTTP, compilación ni tests del cliente.
- `git diff --check` pasó. Sin commit; cambios previos ajenos preservados.
- No se vio renderizado en navegador; responsive, foco y contraste necesitan
  comprobación visual real cuando se puedan instalar las dependencias.
