# Pitch de cinco minutos

Guion para jurado. Cifras recalculadas offline con `scripts/validar_cifras.py`
sobre el oro SHA-256 `30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3`.
Referencias: [plan §2–3](../plan.md), [contratos de simulación](simulacion.md)
y [tracking](tracking.md). La procedencia ABC y la cadencia son las documentadas
en el proyecto; esta validación no consultó la fuente remota.

## 0:00–0:40 · Problema

Una interrupción vial puede retener una reposición. La pregunta de una empresa
es cuánto inventario necesita para soportarla y cuándo conviene evaluar una
alternativa. LogiRisk permite explorar esa decisión con historia publicada y
supuestos empresariales explícitos. El producto se centra exclusivamente en Santa Cruz–Cochabamba.

> Los eventos de bloqueo son reales y están fechados desde 2020. La demanda y los costos de la empresa son supuestos configurables que se reemplazan con datos reales del cliente. El modelo no cambia.

Frase de [Problematica §9](../Problematica.md). “Bloqueo” aquí es nuestra
definición operativa por estado de la fuente; no equivale exclusivamente a conflicto social.

## 0:40–1:35 · Datos reales

Usamos el archivo histórico de transitabilidad-bolivia, que recopila reportes
de la ABC. El snapshot cubre del 15 de agosto de 2020 al 5 de diciembre de 2026.
Una fila repetida no es otro bloqueo: fusionamos intervalos en la misma
coordenada con pausas de hasta 24 horas, excluyendo (0,0).

Con estado `e -%` contamos 2.617 episodios: 86 en 2020, 377 en 2021, 436 en
2022, 457 en 2023, 469 en 2024, 262 en 2025 y 530 en 2026. Los extremos de
la cobertura son años parciales. La mediana es 1,0 días; P90, 6,6; máximo,
46,2. El 1 de agosto de 2024 a mediodía había 97 activos a escala nacional.
Eso no significa 97 sobre una ruta.

Por sección modal hay 483 secciones, pero solo 9 tienen al menos 30 episodios
y 77 al menos 10. Por eso mostramos el tamaño de muestra. La segunda amenaza,
estado `d -%`, tiene 836 episodios, mediana 0,5 días y P90 3,0.

## 1:35–2:30 · Qué medimos y qué estimamos

[Abrir Riesgo histórico y después Escenarios.] Medimos exposición histórica,
duraciones e índice con fórmula visible. La coordenada indica inicio de sección;
la ruta deriva de OpenStreetMap vía ruteo, NO verificada en mapa; extremos aproximados. No hay geometrías viales verificadas.

Estimamos costos, faltantes y stock bajo demanda, inventario y costos SUPUESTOS.
Comparamos tres escenarios: base sin interrupciones, historia sin mitigación
y la misma historia con seguridad adicional y desvío hipotético si se habilita.
El bootstrap circular conjunto conserva simultaneidad y persistencia dentro
de bloques; las uniones pueden cortar episodios. No prometemos un ahorro:
la mitigación también cuesta y los resultados dependen de ventana y parámetros.

## 2:30–3:20 · Replay y trazabilidad causal

[Abrir Replay y Trazas.] Elegimos la ventana con más días bloqueados de la
selección, con empate a favor de la más reciente. Es una trayectoria determinista
sobre exposición histórica; inventario y costos siguen siendo supuestos.
Reiniciamos inventario al comienzo, sin pedidos previos: mostramos ese sesgo.

Podemos seguir el quiebre supuesto hasta el episodio y sus filas originales.
Esto hace auditable la cadena evento → tramo → déficit → costo del modelo.
Exposición coincidente no demuestra causalidad real. Si hay varios episodios,
no separamos sus contribuciones; las filas repetidas deben deduplicarse por
quiebre para sumar. Sin evento activo atribuible, lo decimos.

## 3:20–4:15 · Tracking SIMULADO y apoyo a decisión

[Abrir Tracking (simulado).] Son posiciones SIMULADAS sobre la polilínea
del corredor Santa Cruz–Cochabamba, con velocidad y ruido configurables. No son camiones reales.
El corte muestra GPS en segundos; los reportes de bloqueos llegan con retrasos
de horas. Una alerta indica exposición coincidente en el trayecto restante.

De los 2.617 episodios, 1.645 declaran no tener alternativa, 614 circulación
normal, 302 desvíos alternos, 50 una vía y 6 un desvío habilitado. La proporción
que declara desvío es 308/2617, aproximadamente 11,8 %. No prueba que exista
una alternativa utilizable; el prior empresarial 0,12 es editable.

Sin alternativa en catálogo no sugerimos desvío. Si la hay, el apoyo a decisión
comprueba el punto de divergencia y compara beneficio esperado y costo bajo
stock, duración residual y probabilidades supuestos. Expone términos y sensibilidad;
no ordena circular. Es una capa aparte de la política diaria del Monte Carlo.

## 4:15–5:00 · Límites y próximos pasos

Solo observamos lo publicado por ABC; desconocemos subregistro. `fecha_fin`
es una cota superior y los abiertos tienen fin provisional. El residual usa
cerrados, puede sesgarse hacia duraciones cortas y no es Kaplan–Meier.
No hemos calibrado parámetros con una empresa ni validado predicciones futuras.

El siguiente paso es revisar el corredor en mapa, incorporar datos de una empresa
y validación temporal. El catálogo ya fue generado con Valhalla; falta
verificar alternativas e integrar Traccar como proveedor de posiciones reales.
Hoy esas integraciones son próximos pasos, no capacidades implementadas.

## Preguntas difíciles del jurado y respuesta honesta

1. **¿Por qué no tiempo real continuo?** La fuente se recopila cada dos horas según el plan; GPS rápido no vuelve instantáneo el reporte vial. Hoy mostramos un corte, no streaming.
2. **¿Por qué esas cifras de empresa?** Son valores didácticos editables, sin calibración empresarial. Sirven para explorar sensibilidad, no para declarar pérdidas observadas.
3. **¿Qué tan fiable es fecha_fin?** Marca la primera consulta donde desaparece el reporte. Es cota superior; no hora exacta de apertura. Los abiertos están censurados.
4. **¿Por qué el buffer?** La coordenada corresponde al inicio de sección. El buffer expresa un supuesto de exposición; mostramos candidatos ambiguos y no lo tratamos como localización exacta.
5. **¿Qué pasa si ABC cambia?** La ingesta verifica hash, tamaño y esquema antes de reemplazar el snapshot. Un fallo conserva el respaldo; cambios semánticos requieren revisión humana. El validador solo acepta el oro fijado.
6. **¿Son todos conflictos sociales?** No. La clase e es una definición por estado y puede incluir otras causas. d se fusiona por separado como segunda amenaza.
7. **¿El 11,8 % garantiza un desvío?** No. Es la moda declarada por episodio en el texto ABC; no hay verificación de terreno, capacidad ni transitabilidad.
8. **¿Cuánto ahorra una empresa real?** No está medido. La diferencia de costos es condicional a los supuestos y puede ser negativa.
9. **¿La traza demuestra la causa del quiebre?** Es trazabilidad del modelo y de sus fuentes. No identifica causalidad real ni reparte contribuciones de episodios simultáneos.
10. **¿Por qué confiar en secciones con pocos casos?** No ocultamos n; menos de 30 se marca insuficiente y en catálogo se ofrece agregación a ruta. El nombre de sección no es ID estable.
11. **¿El replay predice el próximo bloqueo?** No. Selecciona una ventana histórica extrema con inventario reiniciado; no es un pronóstico ni una esperanza estadística.
12. **¿Ya tienen GPS y rutas reales?** La flota es simulada sobre una polilínea derivada de OpenStreetMap vía Valhalla. Traccar y la verificación en mapa están pendientes.
