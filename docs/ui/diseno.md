# Diseño del nuevo frontend (React + Tailwind + GSAP + Three.js)

Estado: **propuesta de diseño**, sin código. Todo lo marcado "a validar" se comprueba al construir.

## 1. Sujeto, público y trabajo principal
- **Sujeto:** control de riesgo logístico del corredor Santa Cruz – Cochabamba (473,7 km).
- **Público:** gerente de logística de una distribuidora y jurado del hackathon.
- **Trabajo principal:** decidir "¿salgo hoy por la ruta principal o me desvío?" y entender por qué.
- **Momento memorable (uno solo):** un camión 3D recorriendo el corredor mientras se mueve un
  control de tiempo; los bloqueos reales aparecen como barreras y el desvío se bifurca.
  El resto de la interfaz se mantiene quieta y sobria.

## 2. Plan de diseño

### Color (roles, no decoración)
La interfaz es **clara** (papel cartográfico). El oscuro queda reservado al escenario 3D.

| Nombre | Hex | Rol |
|---|---|---|
| Papel de salar | `#EEF1EC` | fondo general |
| Tinta de plano | `#1B2A33` | texto y líneas |
| Asfalto nocturno | `#14202A` | solo el escenario 3D |
| Cinta vial | `#F2B705` | exposición / alerta |
| Cierre | `#D64933` | tramo o bloqueo crítico |
| Ruta libre | `#2BB5A0` | ruta principal sin exposición y desvío |
| Sombra de cerro | `#9AA7A0` | tramos con `n` insuficiente (gris deliberado) |

El mapa de calor de riesgo va de ruta libre a cinta vial y a cierre. Los tramos con `n` insuficiente
se pintan en gris, nunca con color de riesgo.

### Tipografía
- Una sola superfamilia de rotulación vial (propuesta: **Barlow** y **Barlow Condensed**).
  Cifras grandes en condensada, texto en normal. A validar: licencia (la doy por libre de memoria)
  y empaquetado local de las fuentes para funcionar sin red.
- Escala: 14 / 16 / 20 / 28 / 44 / 72 px. Líneas de texto de menos de 80 caracteres.
- Evitar: una sola palabra resaltada en titulares, etiquetas en mayúsculas sobre cada sección,
  numeración que no sea una secuencia real, flechas "→" en botones y datos en monoespaciada
  como estilo por defecto.

### Diseño de la pantalla
```
┌─────────────────────────────────────────────────────────────────────┐
│ LogiRisk · Santa Cruz – Cochabamba     datos ABC hasta 2026-12-05   │
│ [aviso fijo: parámetros SUPUESTO · flota SIMULADA · ruta NO verificada] │
├───────────────┬─────────────────────────────────────────────────────┤
│ Corredor      │                                                     │
│ Escenarios    │      ESCENARIO 3D  (oscuro, ocupa la mayor parte)   │
│ Replay        │      camión · barreras · bifurcación · km           │
│ Trazas        │                                                     │
│ Tracking      │   ──●──────────────────────────────  control de tiempo│
│ Metodología   ├─────────────────────────────────────────────────────┤
│               │ lectura del momento: km, tramo, exposición, decisión │
└───────────────┴─────────────────────────────────────────────────────┘
```
- Alineación: texto a la izquierda, cifras alineadas a la derecha en tablas.
- Las demás pantallas (Corredor, Escenarios, Replay, Trazas, Metodología) son claras y densas,
  con tablas legibles y un solo gráfico principal cada una.

## 3. Revisión contra el brief (lo que cambié y por qué)
- **Descarté** el fondo casi negro con un acento amarillo brillante como interfaz completa: es el
  patrón genérico que la guía señala. Ahora la interfaz es clara y el oscuro es solo el escenario.
- **Descarté** repartir el contenido en tarjetas idénticas con sombra suave. Se usa jerarquía por
  tamaño y por líneas finas, y solo el escenario 3D tiene un panel destacado.
- **Descarté** animar cada sección con "aparecer deslizando": un solo movimiento orquestado
  (la entrada del escenario) y el resto responde a acciones del usuario.

## 4. Movimiento (GSAP, con `useGSAP` y `scope`)
- Una entrada orquestada al cargar: el corredor se dibuja y el camión aparece en el km 0.
- Un `timeline` controla el progreso del camión (reproducir, pausar y arrastrar).
- Contadores de cifras al cambiar de escenario.
- Transiciones de panel que muestran qué cambió.
- Todo detrás de `gsap.matchMedia()` con `prefers-reduced-motion`: sin animación, mismo contenido.

## 5. Escenario 3D (opción A aprobada)
- Polilínea real del catálogo proyectada localmente como una cinta con exageración vertical y
  polilínea simplificada (6 688 puntos de origen).
- Camión **procedural de bajo poliedro** (sin descargar modelos, sin licencias de assets).
- Barreras en los episodios activos al instante elegido; bifurcación para la alternativa elegida
  por la API. Cada elemento lleva su rótulo: SIMULADO, "ruta NO verificada", "exposición
  coincidente".
- Escala estilizada: no es un mapa a escala. Se declara en pantalla.

## 6. Textos (español)
- Verbos activos en los botones: "Actualizar datos", "Aplicar parámetros", "Ver cadena causal".
- Estados vacíos que dicen qué hacer ("Sin snapshot. Pulsa Actualizar datos").
- Errores que explican qué falló, sin rutas internas ni texto externo.
- Texto de la fuente (sección, nombres) siempre como texto plano.

## 7. Calidad mínima
- Responsive hasta móvil, foco visible con teclado, contraste suficiente, `lang="es"`.
- Verificación con capturas de Playwright (a confirmar que hay navegadores instalados).
- Tests que fallan si desaparece un rótulo de honestidad (SUPUESTO, SIMULADO, NO verificada).
