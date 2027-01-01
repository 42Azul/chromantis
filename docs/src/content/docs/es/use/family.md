---
title: Biblioteca familiar en el navegador
description: Busca, etiqueta, guarda y comparte fotos desde la web de Chromantis.
---

[Abre la biblioteca e inicia sesión](../start/private-access.md). Funciona en móvil y ordenador. **Aspecto** permite elegir **Sistema**, **Claro** u **Oscuro**.

## Encuentra un álbum

- **Explorar por año** muestra los álbumes del índice. Dentro de un año, filtra por **Nombre del álbum** o cambia el orden y pulsa **Aplicar**. **Volver a resultados** recupera la misma página y sus filtros.
- En **Buscar**, elige **Fotos** y escribe `barcos en Málaga`. Cada foto indica si coincide por el álbum, una etiqueta manual, una sugerencia automática u otros datos.
- Elige **Álbumes** y prueba `playa 2024` o `fotos de la playa con Ana y Luis antes de 2020`. Puedes usar alias y quitar cada filtro con **×**. Si un nombre no se reconoce, se conserva la búsqueda anterior.
- En **Etiquetas**, elige **De álbumes** o **Manuales de fotos** y pulsa una entrada para ver coincidencias exactas. Usa **Cronología de álbumes → Tal día como hoy** para ver otros álbumes del mismo día y mes.

Si el servidor tiene activada la búsqueda de etiquetas automáticas (`ENRICHMENT_SEARCH=true`), en **Etiquetas → Automáticas de fotos** puedes explorar sugerencias de objetos y escenas. Pueden contener errores y se muestran por separado de las etiquetas manuales.

![Búsqueda de álbumes sintéticos por el nombre Ana.](../../../../assets/screenshots/web-search.webp)

Si el archivo de fotos se desconecta, aún puedes navegar por el índice. Cuando vuelva a estar disponible, abre de nuevo la foto.

## Busca fotos por persona

En **Buscar**, elige **Fotos por persona** y escribe un nombre o alias. Solo aparecen las fotos donde se ha confirmado esa persona; **Álbumes** usa los vínculos al álbum entero. Acota con **Etiqueta manual opcional** o **Año del álbum**. **Etiqueta manual** busca una palabra completa, sin distinguir tildes o mayúsculas.

**Guardar búsqueda** conserva hasta tres accesos en la pestaña actual hasta que cierres sesión. Puedes reabrirlos o quitarlos desde **Etiquetas**.

## Etiqueta tu primer álbum

1. Abre **Etiquetar álbumes** y elige un pendiente. Si hay varios con el mismo título, verifica la ruta que aparece bajo la fecha.
2. Añade personas por nombre o alias. Pulsa **Ver fotos del álbum** si necesitas comprobarlas. Acepta, corrige o rechaza las etiquetas sugeridas por el nombre de la carpeta.
3. Pulsa **Guardar y siguiente**. Para corregir un álbum ya revisado, búscalo, pulsa **Etiquetar álbum** y usa **Guardar y volver a resultados**. Si el guardado acabó y falló la recarga, usa **Reintentar la búsqueda** o **Reintentar la carga**; no hace falta guardar otra vez.

## Etiqueta fotos individuales

En el visor, pulsa **Etiquetar foto**. Para editar varias a la vez, usa **Seleccionar fotos** y **Etiquetar fotos** desde la página actual de la galería o los resultados, incluso si pertenecen a distintos álbumes. Elige a quién añadir o quitar y escribe las etiquetas manuales de una palabra separadas por comas. Cambiar de página borra la selección.

![Editor para etiquetar dos fotos de ejemplo a la vez.](../../../../assets/screenshots/web-photo-batch.png)

## Revisa foto a foto

Con miniaturas activadas, pulsa **Revisar foto a foto**, elige una persona y pulsa **Empezar**. Usa **Sí, aparece**, **Saltar** o **Deshacer**, y confirma con **Guardar revisión**. Si sales antes de guardar se descarta la revisión.

## Revisa sugerencias por lotes

En **Por lotes**, cada grupo explica qué palabra de la carpeta originó la sugerencia. Decide con **Aceptar**, **Corregir** o **Rechazar**; deja sin decidir lo dudoso. **Aceptar los pendientes** y **Rechazar los pendientes** solo marcan las filas sin decisión. Comprueba el grupo y pulsa **Guardar decisiones**. Si falla la recarga, usa **Reintentar la carga**; si la cola cambió, vuelve a revisar las filas señaladas.

Las decisiones se conservan al reindexar la misma ruta. Renombrar o mover la carpeta genera otro álbum. El nombre original sigue siendo buscable incluso si rechazas una sugerencia.

## Edita los detalles del álbum

En **Detalles del álbum** puedes corregir título, fecha o lugar, añadir una nota y hasta ocho alias. Borra una corrección para recuperar el valor indexado. Si el guardado falla, conserva el editor abierto para reintentar. Si otra persona ya guardó cambios en el mismo álbum, usa **Descartar mis cambios y recargar** y vuelve a aplicar los tuyos.

## Guarda una colección privada

Con sesión de propietario, puedes añadir una foto desde el visor o un álbum desde su ficha y volver a abrirlos desde la vista de colecciones. Son privadas para cada propietario (hasta 100 colecciones y 250 entradas por colección). Para enviar un álbum a otra persona, crea un [enlace revocable](../start/private-access.md#comparte-un-solo-álbum).

## Descarga y comparte fotos

- Para una foto, pulsa **Descargar original** o **Compartir**. Para varias, pulsa **Preparar para compartir → Compartir selección**. Si el navegador no admite compartir archivos, **Descargar selección** guarda un ZIP de hasta 16 MiB.
- Para un collage, selecciona de dos a cuatro fotos de la página y pulsa **Crear collage → Descargar collage** o **Compartir collage**. Se usan las miniaturas.
- **Descargar álbum** incluye todas las páginas. Si supera 20 fotos o 16 MiB, **Confirmar descarga grande** permite hasta 100 fotos, 64 MiB en total y 16 MiB por foto. Para archivos mayores, descarga por selección o foto. **Cancelar transferencia** detiene la descarga.
