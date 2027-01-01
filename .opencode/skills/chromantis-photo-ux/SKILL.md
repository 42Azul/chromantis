---
name: Chromantis Photo UX
description: Design or review native Chromantis photo browsing, discovery, search and album actions in Spanish. Use when changing Compose screens, navigation or their family web equivalents.
---

# Diseñar para encontrar una foto

1. Lee `PLANNING.md` y `DESIGN.md` en la raíz del proyecto. Elige un recorrido concreto, por ejemplo «encontrar los barcos de un viaje, abrir la segunda foto y volver al mismo punto». Recorre la interfaz actual con datos sintéticos. Anota dónde se pierde el contexto o se pide una decisión innecesaria.
2. Deja una acción evidente en cada paso. En **Carpetas** se retoma un álbum o se elige una fecha. En **Buscar** se escribe o se exploran lugares, personas y etiquetas. **Clasificar** reúne el trabajo pendiente. Las acciones de una selección aparecen al seleccionar. Las opciones de administración requieren autorización independiente.
3. Usa el álbum y la foto como señales de orientación. Prioriza una buena portada, el título real, una fecha legible y el lugar cuando se conoce. Respeta las proporciones en el visor. Conserva la firma de Chromantis: años en serif, controles nativos, mantis discreta y color aportado por las fotos. Evita repetir encabezados, instrucciones, tarjetas anidadas y adornos.
4. Mantén editable lo que la persona escribió. Prueba «barcos en Málaga», «playa 2024» y un alias con la colección de prueba correspondiente. Distingue fotos confirmadas, sugerencias automáticas y contexto de álbum. Revisa un resultado vacío y una búsqueda nueva. Solo usa lugares registrados: separa un identificador de un nombre sin vincular y omite coordenadas desconocidas.
5. Usa claves estables y vistas previas limitadas para el contenido visible. Conserva consulta, filtros, página y desplazamiento al abrir y volver. Al cambiar de foto comprueba que título, imagen y acciones se refieren al mismo archivo. Ofrece controles de al menos 48 dp y alternativas a los gestos.
6. Ejecuta el recorrido afectado de `FamilyComposeTest` o la prueba de navegador correspondiente. Compara capturas reales en claro y oscuro, en anchura reducida y con texto grande. Revisa el primer contenido visible, el regreso y la recuperación ante una miniatura rota. Publica únicamente ejemplos sintéticos. Indica qué se verificó en emulador y qué queda pendiente en el teléfono.

## Referencias de interacción

- [Google Fotos: búsqueda clásica](https://support.google.com/photos/answer/15235862?hl=es): una entrada para personas, cosas y lugares. Comprueba qué palabras admite el índice local antes de proponer ejemplos.
- [Ente: mapa y etiquetas de lugar](https://ente.com/help/photos/features/search-and-discovery/map-and-location): una etiqueta puede ser útil aunque falte la ubicación GPS.
- [Immich: búsqueda](https://docs.immich.app/features/searching): combinar criterios de un recuerdo. Mantén explícito el origen de cada coincidencia.
- [Android: búsqueda](https://developer.android.com/develop/ui/compose/components/search-bar), [listas](https://developer.android.com/develop/ui/compose/lists), [paginación por gestos](https://developer.android.com/develop/ui/compose/layouts/pager) y [accesibilidad](https://developer.android.com/develop/ui/compose/accessibility/api-defaults): consulta la API compatible con la versión instalada.
