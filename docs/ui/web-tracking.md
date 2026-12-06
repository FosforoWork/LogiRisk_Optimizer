# Tracking React

El componente por defecto `web/src/tracking/Tracking.tsx` admite props opcionales
`seleccion?: Seleccion` y `params?: Partial<Params>`, importadas de `api/types.ts`.
App debe cablearlas desde Corredor y Escenarios; ese cableado queda fuera de T1.

Selección aporta desde, hasta, ruta, inclusión de clase d, buffer y umbral. Empresa
aporta los supuestos de Escenarios. Si faltan, rigen los defaults del servidor.
La sección de valores efectivos muestra lo enviado y distingue la procedencia.

El formulario conserva un borrador local. Solo el botón Aplicar parámetros envía
cambios; Enter no aplica. Camiones 1–50, velocidad 1–150 km/h, ruido 0–1000 m,
intervalo 1–3600 s, semilla 0–4294967295, mínimo residual 1–100000,
stock opcional no negativo, respaldo no negativo y persistencia 0–1.
Defaults copiados de Flota/Corte: 3, 60, 10, 30, 0, 10, stock null, 1, 1.
La fecha local se interpreta en Bolivia (UTC−04:00); inicialmente fin de cobertura.
No representa un reloj en vivo. Validación por campo antes de enviar.

Los POST de corte y posiciones reciben selección, params y flota. Los controles
exclusivos del corte no se mandan a posiciones: su esquema cerrado los rechaza.
Corredor recibe solo Seleccion; geometría recibe ruta y simplificación 3D.
Activos recibe exclusivamente t, incluir_d, sha256, limit y offset. No admite
ventana, buffer, ruta ni params: se filtran las barreras en cliente sobre el corredor.
Todas las páginas tienen limit 1000. Los errores 413/422 explican el presupuesto
de 500000 muestras y cómo reducirlo. Se conserva el reloj y la interpolación local.

Las posiciones y trayectorias son SIMULADO. Alertas son exposición coincidente,
no bloqueo confirmado. Las decisiones, términos media/P90 y sensibilidad son
estimación condicional, SUPUESTO. El corte es independiente del frame animado.
Las tablas muestran todos los camiones y resaltan el seleccionado; este controla
la cámara y alternativa 3D. CSV exporta solo datos cargados, con nota visible.
Las columnas usan el esquema del sobre cuando existe. Texto externo se muestra
como texto plano; nunca se interpreta HTML. Metodología conserva textos de API.

No verificado: apariencia a 360 px, foco/teclado en navegador, WebGL, fluidez con
500000 muestras ni rendimiento en hardware real. No se arrancaron servidores.
Los buffers individuales del catálogo no están expuestos en la respuesta de
Corredor: se explica su precedencia, sin inventar valores por tramo.
No se verifica carretera, GPS real, disponibilidad de alternativa ni transitabilidad.

Para limitar el trabajo por frame se remuestrean en cliente las series que exceden
12000 muestras: se conserva cada inicio y llegada por camión, interpolando entre
muestras conservadas. La cadencia GPS solicitada no cambia; esta reducción solo
es visual y no modifica alertas, decisiones ni últimas posiciones del corte.

Los defaults de empresa se leen de `/simulacion/parametros` y se combinan con
`params`. Los textos de honestidad compartidos se leen de `/metodologia`.
El encabezado de procedencia identifica Corredor y Escenarios; los valores de
flota y apoyo provienen del formulario aplicado o de los defaults de Corte.

## T2: legibilidad y densidad

La selección usa tinta #1B2A33 sobre #EFE7C2 (amarillo vial compuesto sobre papel),
borde izquierdo de 4 px y marcador «seleccionado». El test calcula luminancia
sRGB de los colores declarados para las celdas y exige contraste mínimo 4,5:1.

Posiciones omite las columnas repetidas de rótulo y simulación en pantalla;
el caption declara una vez que toda la flota es simulada y la ruta no verificada.
El CSV mantiene las filas originales, incluida la columna `rotulo`.
Hora Bolivia usa es-BO sin saltos, latitud y longitud tienen cuatro decimales.
Las celdas de posiciones no envuelven; la región con nombre y foco contiene
el desplazamiento horizontal en pantallas pequeñas.

El formulario queda después de escena, tiempo y leyenda, dentro de un details
cerrado con resumen de valores efectivos. Abrir/cerrar no desmonta el formulario
ni borra el borrador. Aplicar sigue provocando una consulta nueva.
Las notas extensas se agrupan en «Notas y límites del corte», cerrado al abrir.
Valores efectivos usa una rejilla adaptable; empresa tiene su propio details,
con etiquetas humanas y procedencia por valor. Los nombres de empresa reutilizan
presentation.ts. La humanización pura solo modifica tokens conocidos en textos
de presentación; las respuestas y exportaciones originales permanecen intactas.

Desviación: se conserva el aviso del panel y el del shell. El shell está en
App.tsx/components, propiedad exclusiva de C1; no se oculta con selectores globales.
Los tests existentes del shell se ejecutan sin modificación.

Sin navegador ni sockets: no se midieron los objetivos de altura menor a 4000 px,
primeras tablas antes de 2200 px, ni el resultado real a 1280/360 px.
La revisión visual queda a cargo del supervisor con capturas reales.

Aceptación T2 ejecutada sin red, con npx local (`--no-install`, modo offline):
TypeScript sin errores; Vitest 20 archivos y 172 tests aprobados.
Build Vite en `/tmp/logirisk-build-T2`: índice JS 238,24 kB (gzip 75,79 kB),
Tracking JS separado 956,06 kB (gzip 256,83 kB), CSS Tracking 3,71 kB (gzip 1,18 kB).
El índice ocupa 238246 bytes, igual al build C disponible; el build T anterior
ocupaba 237502 bytes. C1 trabaja en paralelo, por lo que esa diferencia entre
builds históricos no se atribuye a T2. Vite avisa del chunk mayor a 500 kB y de
la futura retirada de configLoader runner. No se añadieron dependencias.
Chequeos finales: cero líneas de más de 140 caracteres en el ámbito Tracking,
`git diff --check` limpio y package*.json sin diff. Sin URLs externas ni HTML
inyectado en los archivos del ámbito. No se hizo commit.
