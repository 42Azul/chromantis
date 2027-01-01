# Diseño de Chromantis

Chromantis ayuda a una familia a encontrar y clasificar fotos de su archivo. Android usa Kotlin, Compose y Material 3; la web usa sus propios controles. Comparten vocabulario, marca, datos y permisos. La interfaz familiar está en español y el código, en inglés. Los catálogos español e inglés de Telegram se mantienen por separado de la app nativa.

## Identidad y navegación

- Las fotos aportan el color. Usa la paleta semántica actual: crema `#F8F7F3`, tinta `#19211D` y verde bosque `#315C4C`; en modo oscuro, carbón `#151A18`, blanco suave `#E6ECE7` y menta `#A5D4BF`. Mantén la jerarquía, el contraste de la barra del sistema y los estados de foco, selección y error en ambos temas. Acompaña el color con texto o forma. La ventana inicial toma el tema del sistema; la actividad aplica la preferencia de **Ajustes** al abrirse y al cambiarla.
- La mantis vectorial original tiene antenas anguladas, patas delanteras plegadas y cuerpo estrecho. Los acentos arcilla y verde azulado de los ojos se limitan a la marca, que debe leerse también en monocromo y a tamaño de icono. Reutiliza el dibujo en el lanzador, en el acceso y junto al nombre de Chromantis.
- La barra de Android tiene dos pestañas etiquetadas, **Carpetas** y **Buscar**, con indicador de selección. **Más opciones del álbum** reúne la edición del álbum abierto; **Ajustes → Clasificar álbumes**, la revisión de pendientes. Conserva los antecesores de la carpeta, el botón de regreso de 48 dp y la posición al volver. Agrupa por espacio; adapta columnas y controles a ventanas estrechas o texto grande.
- **Tu biblioteca** y los años usan la serif nativa de Android; la marca escrita y los controles, la sans de Material. Cada año muestra su portada y recuento reales; si falla la miniatura, muestra la carpeta. **Tal día como hoy** permite elegir día y mes, incluido el 29 de febrero. **Continuar en…** aparece si se guardó una ubicación.

## Buscar, ver y clasificar

- **Buscar** abre el descubrimiento con el teclado cerrado; el acceso directo desde la biblioteca abre la consulta lista para escribir. Mantén accesibles **Lugares**, **Personas** y **Etiquetas**. **Fotos** y **Álbumes** conservan sus posiciones por separado; **Afinar** queda junto a la consulta editable y permite quitar cada filtro.
- **Etiquetas** separa **Álbumes**, **Manuales** y **Automáticas**. Estas últimas aparecen solo si el servidor las habilita. Muestra el origen de cada coincidencia: un vínculo al álbum puede explicar el resultado de una foto sin confirmar que la persona salga en ella.
- **Lugares** muestra portadas, recuentos y años. Distingue las etiquetas de texto de los lugares registrados, aunque compartan nombre. **Lista** incluye lugares sin coordenadas; **Mapa** dibuja contornos locales y marcadores confirmados, con **Elegir marcador** y controles visibles como alternativa a gestos. Al quitar un vínculo, conserva la etiqueta de texto. Sin geocodificación, coordenadas inferidas ni teselas externas.
- En las listas, coloca filtros y orden justo encima de los álbumes. Usa portadas reales y una carpeta como alternativa; conserva la ruta completa y la identidad del archivo. En la galería deja las etiquetas en una fila desplazable y los nombres bajo las miniaturas 4:3. La selección muestra el recuento, las fotos marcadas y las acciones de edición y exportación. Sitúa los collages en los resultados o la selección.
- En el visor, ajusta la foto entera sobre fondo neutro y deja **Guardar original** y **Compartir** al alcance. Pinza o doble toque para ampliar, arrastre de un dedo para mover la foto ampliada y deslizamiento a 1× para cambiar de foto, incluso entre páginas. Soltar un dedo tras la pinza no debe avanzar. Ofrece controles de zoom, encuadre y navegación; mantén las acciones ligadas a la foto visible y devuelve a la misma posición de la cuadrícula.
- En la revisión, muestra una carpeta cada vez, explica la evidencia y ofrece botones para aceptar, dejar pendiente o abrir el editor. Selecciona personas existentes por nombre o alias, con iniciales; el etiquetado manual no identifica rostros. Mantén **Guardar** visible sin desplazar el formulario y muestra los conflictos.

## Acceso familiar y de invitados

- **Pegar y continuar** solo lee un texto del portapapeles al pulsarlo y muestra el destino antes de conectar. **Ver álbum** abre la galería de invitados; **Registrar dispositivo** vincula un acceso nominal; **Entrar** canjea un código. La entrada manual, la comprobación de dirección y la administración están en **Otras opciones**. El acceso directo para crear enlaces en la galería exige una sesión de propietario en ese dispositivo.
- Al compartir, presenta **Navegador sin VPN** y **Solo red privada** cuando estén disponibles, junto con caducidad y aviso de reenvío. La etiqueta del destinatario es privada. En el navegador, muestra portada, título, caducidad, fotos y **Descargar foto**. Ofrece teclado, tacto y controles visibles, restaura el foco al cerrar y amplía con pinza, doble toque o rueda alrededor del puntero. Retira el fragmento del enlace de la barra de direcciones; para volver a abrirlo se usa el mensaje original. Los invitados no ven acciones de propietario.
- Distingue **Compartir un álbum**, **Biblioteca completa** y **Dispositivos y códigos pendientes**. Muestra por separado plazo de alta, límite de dispositivos y vigencia de sesión. Antes de revocar, indica qué dispositivo o acceso se cierra y si se impiden nuevas altas. Deja el código opcional de 15 minutos después del acceso nominal. En el historial, muestra resultado, hora y etiquetas pertinentes sin incluir peticiones, credenciales, rutas de archivo ni coordenadas.

## Próximos ajustes

- [ ] Dar más protagonismo y espacio a las fotos; mantener **Tu biblioteca** y los años en la serif nativa.
- [ ] Colocar una variante original de la mantis a modo de marcapáginas junto a la fecha de la biblioteca.
- [ ] Afinar el dibujo del mapa, el gesto de pinza y el zoom, y facilitar el acceso a **Etiquetas → Automáticas** conservando la distinción de origen.

## Revisión de interfaz

Usa el [recorrido de integración de Android](docs/src/content/docs/es/use/android.md#cliente-nativo-por-https) y revisa las capturas sintéticas de Compose y navegador en claro y oscuro. Revisa años, portadas, filtros, galería, selección, visor, clasificación, invitaciones y marca del lanzador. Comprueba que Ana se pueda seleccionar, guardar y encontrar por alias, que **Guardar** esté a la vista y que el regreso conserve la segunda página y su desplazamiento. Prueba ventanas estrechas, texto grande, TalkBack, vistas previas fallidas y resultados vacíos. Mantén separados el archivo sintético del cliente HTTP y el de las capturas.

Las capturas de componentes no sustituyen el arranque en frío de la actividad real, la comprobación de la barra del sistema con temas de sistema y de app opuestos, ni la [prueba en un dispositivo físico](PLANNING.md#comprobaciones-y-próximos-trabajos). Publica solo capturas sintéticas.

## Referencias

- **Diseño Android:** [patrones de navegación y diseño](https://developer.android.com/design/ui/mobile/guides/layout-and-content/layout-and-nav-patterns), [kit de interfaz y Theme Builder](https://developer.android.com/design/ui/mobile), [barra de navegación en Compose](https://developer.android.com/develop/ui/compose/components/navigation-bar) y [contenido de borde a borde](https://developer.android.com/develop/ui/compose/system/setup-e2e).
- **Accesibilidad y adaptación:** [accesibilidad en Compose](https://developer.android.com/develop/ui/compose/accessibility/api-defaults), [contenido escalable](https://developer.android.com/develop/ui/compose/accessibility/scalable-content), [diseño adaptable en Compose](https://github.com/android/skills/blob/main/jetpack-compose/adaptive/SKILL.md) e [iconos adaptables](https://developer.android.com/develop/ui/compose/system/icon_design_adaptive).
- **Bibliotecas y búsqueda:** [Ente Photos](https://ente.io/), [Immich](https://immich.app/), [búsqueda de Google Fotos](https://support.google.com/photos/answer/15235862?hl=es), [lugares de Ente](https://ente.com/help/photos/features/search-and-discovery/map-and-location) y [búsqueda de Immich](https://docs.immich.app/features/searching). Sirven de referencia para la navegación y la búsqueda local explicable.
- **Herramientas de consulta:** [lista de revisión de Compose de UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/data/stacks/jetpack-compose.csv), [MCP en Android Studio](https://developer.android.com/studio/gemini/add-mcp-server), [guía de MCP en Figma](https://github.com/figma/mcp-server-guide), [Impeccable](https://impeccable.style/designing/) y [Mobbin](https://mobbin.com/). La fuente de diseño del proyecto es la interfaz nativa y sus capturas sintéticas, sin dependencia de estas herramientas.

El [registro histórico de diseño](https://github.com/42Azul/chromantis/blob/48c10f3352a4945259c020e9250dadec3cb86187/DESIGN.md) conserva el detalle de las decisiones y referencias revisadas.
