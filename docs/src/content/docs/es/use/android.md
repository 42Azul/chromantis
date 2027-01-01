---
title: Android · versión preliminar
description: Compila el APK nativo en Kotlin y Compose y pruébalo a través de HTTPS privado.
---

**¿Te enviaron un álbum?** Toca el enlace **Navegador sin VPN** del mensaje. Puedes ver el álbum y pulsar **Descargar foto** sin instalar nada. Si ya tienes la app, copia el enlace completo y pulsa **Pegar y continuar → Ver álbum** en la bienvenida. Toca una foto para ampliarla, desliza para pasar a la siguiente o pulsa **Guardar copia** (Android 10 o posterior).

**¿Te invitaron a toda la biblioteca?** Instala la app en Android 8.0 o posterior, conéctate a la red privada y copia la [invitación familiar](../start/private-access.md#invita-a-un-familiar-sin-telegram). Pulsa **Pegar y continuar**, comprueba la dirección y escribe un nombre para tu móvil. Pulsa **Registrar dispositivo**. Si recibiste un código de un solo uso, pulsa **Entrar**.

**[Descarga el APK de distribución firmado](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk).** Abre `Chromantis.apk` en Android para instalar o actualizar la app.

## Qué puedes hacer

- **Carpetas** muestra años y álbumes con portada. En ambos visores amplía con dos dedos o dos toques y arrastra para recorrer la imagen. A tamaño normal, desliza a la izquierda para avanzar o a la derecha para retroceder, incluso al cambiar de página. La flecha vuelve a la cuadrícula junto a la última foto que viste. **Continuar en…** recupera la última página del álbum visitado desde un año. El acceso se guarda en el dispositivo y se borra al salir de la sesión.
- **Buscar** admite frases como `barcos en Málaga`, `cumple de Ana` o `fotos de la playa con Ana antes de 2020`. Prueba también sin tildes o con un alias familiar. Para buscar por fecha, escribe `16 de marzo` o `16/03/2024`. Cambia entre **Fotos** y **Álbumes**. Puedes editar la frase, pulsar **Afinar** para añadir `solo 2024` o `con Ana`, y quitar un filtro con **×**.
- **Buscar → Lugares** reúne las ubicaciones guardadas en los álbumes. Filtra por parte del nombre y toca una portada para ver los álbumes por fecha. Funcionan también los nombres que no tienen coordenadas. Dos lugares con el mismo nombre pueden aparecer por separado si la familia no ha confirmado que sean el mismo sitio.
- **Mapa** muestra solo marcadores confirmados. Toca un punto o usa **Elegir marcador → Ver álbumes vinculados**. La app incluye los contornos de Natural Earth y no envía ubicaciones a servicios de mapas.
- **Clasificar** muestra una tarjeta por álbum. Desliza a la derecha para aceptar la etiqueta o a la izquierda para dejar el álbum pendiente. También puedes pulsar los botones. En **Personas, fotos y etiquetas** puedes buscar por nombre o alias y corregir decisiones. Desde la galería de un año, pulsa **Más opciones del álbum → Etiquetar este álbum**.
- En **Buscar → Etiquetas**, elige **Álbumes** o **Manuales** para buscar etiquetas guardadas por la familia. Escribe parte de un nombre, pulsa **Filtrar etiquetas** y toca una etiqueta para abrir sus resultados. El número indica cuántas coincidencias hay. En álbumes puedes afinar con `solo 2024` o `con Ana`. En etiquetas manuales de foto puedes filtrar por persona confirmada o **Año del álbum**. Pulsa **×** para quitar cada filtro por separado. También puedes tocar una etiqueta dentro de un álbum o una foto para buscar otras coincidencias.
- Si el servidor ofrece **Automáticas**, elige una escena u objeto como `barco`. Estas etiquetas son sugerencias del clasificador local. Pueden contener errores y se mantienen separadas de lo que ha confirmado la familia.

En **Ajustes** puedes elegir claro, oscuro o seguir el tema de Android. La elección se guarda en el dispositivo.

Los seguimientos de una búsqueda de álbumes también admiten `con Ana y Luis` o nombres separados por comas. El servicio local actualizado exige vínculos de ambas personas al álbum, resuelve sus alias y conserva la búsqueda anterior si algún nombre no existe. Cada persona mantiene un filtro independiente para quitarlo.

En un álbum o en la página actual de una búsqueda por etiqueta manual de foto, selecciona de dos a cuatro fotos y pulsa **Crear collage** para verlas en el orden de selección. Usa **Subir** para adelantar una foto y **Quitar** para retirarla si quedan al menos dos. Pulsa **Guardar collage** para guardar un JPEG nuevo en la galería del móvil. Pulsa **Compartir** para abrir el menú de Android con el JPEG editado. Si una miniatura no está disponible, pulsa **Reintentar** o quita la foto marcada si quedan al menos dos. Requiere Android 10 o posterior y miniaturas activadas en el servicio.

En una búsqueda por etiqueta manual de foto o en **Fotos por persona**, pulsa **Guardar búsqueda** para guardar hasta tres accesos distintos en este dispositivo. **Reabrir búsqueda**, en el catálogo de etiquetas, recupera la etiqueta y los filtros de año y persona. Las últimas búsquedas guardadas aparecen primero. Pulsa **Quitar acceso** en el catálogo para borrarlo, o cierra sesión para limpiarlo.

En **Carpetas → Tal día como hoy**, desliza entre las portadas de distintos años. Pulsa **Cambiar fecha** para elegir otro día y mes, incluso el 29 de febrero. Toca la portada para abrir el álbum y **Tal día como hoy** en la ruta de la galería para volver.

Dentro de un año en **Carpetas**, escribe parte del título y pulsa **Filtrar por nombre**. **Borrar filtro** vuelve a mostrar todos los álbumes del año. El filtro sigue activo al volver de una galería.

Abre el menú **Por carpeta**. Elige **Por nombre** para ordenar alfabéticamente o **Por fecha** para ver primero las fechas más recientes. También puedes combinar el orden con el filtro por nombre.

En **Clasificar**, pulsa **Elegir álbum** para editar un álbum existente. Filtra por título y usa la ruta de carpeta para distinguir álbumes con el mismo nombre. Al guardar vuelves al selector con el filtro aplicado.

En el álbum elegido, abre **Clasificar fotos** para etiquetar una foto o varias de la misma página. Para revertir una etiqueta del lote, selecciona de nuevo esas fotos y elige **Quitar** en el cuadro de etiquetado. Guarda o descarta los cambios pendientes del álbum antes de pasar a las fotos.

En **Revisar foto a foto**, **Deshacer última decisión** vuelve a la foto anterior. Si sales con decisiones pendientes, pulsa **Continuar revisión** para conservarlas o **Descartar** para cerrar sin guardarlas.

## Un recorrido breve

Estas capturas muestran las pantallas Compose rediseñadas en una actividad de pruebas desechable, con fotos sintéticas. Otro ejemplo independiente comprueba que se puede buscar y etiquetar con el archivo desconectado. No contienen datos familiares. Las barras del sistema y la posición del teclado pueden variar en tu móvil.

1. **Abre tus fotos.** Copia el enlace o la invitación y pulsa **Pegar y continuar**. La app muestra la dirección antes de conectar. Una invitación familiar permite guardar la sesión con Android Keystore. El propietario puede revocarla.

![Entrada de Android en modo claro con la acción Pegar y continuar.](../../../../assets/screenshots/android-sign-in-light.png)

Si recibiste un enlace para invitados, verás solo ese álbum. Pulsa **Ver más fotos** al final de la cuadrícula. Si falta una miniatura, puedes seguir viendo las demás.

![Álbum de invitados en Android con vistas previas de barcos y una foto sin miniatura.](../../../../assets/screenshots/android-guest-grid-light.png)

2. **Abre Carpetas.** Elige un año por su portada o pulsa **Tal día como hoy**. También puedes tocar **Buscar fotos y álbumes** para escribir directamente.

![Carpetas de Android en modo claro con los años sintéticos indexados.](../../../../assets/screenshots/android-folders-light.png)

3. **Clasifica una carpeta.** **Clasificar** presenta un álbum pendiente en una tarjeta centrada. La etiqueta propuesta explica qué texto del nombre de la carpeta la originó. El gesto es opcional: aceptar y dejar pendiente tienen botones grandes, y el editor completo de personas, fotos y etiquetas está a un toque.

![Clasificación rápida de un álbum con sugerencia por nombre y acciones explícitas.](../../../../assets/screenshots/android-classify-light.png)

Esta primera pasada usa solo el índice y el nombre de la carpeta. Las fotos se solicitan al abrir el editor detallado; la tarjeta rápida no abre imágenes ni consulta ningún modelo.

4. **Abre un álbum.** Las tarjetas muestran un título legible, la fecha y una portada cuando está disponible.

![Álbum con portada, nombre legible y fecha.](../../../../assets/screenshots/android-albums-light.png)

La app pide miniaturas para las portadas visibles. Si falta una, aparece una carpeta. Los originales se solicitan al abrir las fotos.

![Galería con miniaturas redondeadas y controles de selección.](../../../../assets/screenshots/android-gallery-light.png)

5. **Etiqueta un álbum.** En el menú de tres puntos, abre **Etiquetar este álbum**, selecciona a una persona por su nombre o alias y guarda. Busca `Anita` en **Buscar → Álbumes** para encontrarlo. El vínculo se refiere al álbum. Para confirmar en qué fotos aparece, usa **Seleccionar fotos**.

![Revisión de un álbum con la persona sintética Ana seleccionada.](../../../../assets/screenshots/android-review-light.png)

6. **Elige la apariencia.** **Ajustes → Oscuro** cambia las mismas pantallas. También puedes elegir claro o seguir el sistema.

![La misma lista de carpetas de Android en modo oscuro.](../../../../assets/screenshots/android-folders-dark.png)

7. **Encuentra una foto.** Si recuerdas dónde fue, elige **Buscar → Lugares**. También puedes escribir `barcos en malaga` para combinar una etiqueta de foto con el lugar del álbum.

![Buscar con ejemplos y acceso a lugares, personas y etiquetas.](../../../../assets/screenshots/android-discover-light.png)

![Lugares con portadas, recuentos y años en modo oscuro.](../../../../assets/screenshots/android-places-dark.png)

![Dos fotos de barcos encontradas por palabras y lugar.](../../../../assets/screenshots/android-words-light.png)

Toca una foto para ver de dónde viene la coincidencia y abrir su álbum. Una etiqueta automática es una sugerencia. Para ver solo las fotos donde la familia ha confirmado una persona, abre **Buscar → Personas → Fotos por persona**.

![Búsqueda de álbumes por el alias Anita en modo oscuro.](../../../../assets/screenshots/android-search-dark.png)

8. **Busca por lo que aparece en la foto.** En **Buscar → Etiquetas → Automáticas**, prueba `barco`. El número junto a la etiqueta indica cuántas fotos sugiere el clasificador. Tócala para verlas.

![Dos fotos de prueba bajo la etiqueta automática «barco» en modo oscuro.](../../../../assets/screenshots/android-visual-tags-dark.png)

El recorrido Compose pulsa los controles reales de entrada, navegación, carga de portadas, guardado sin desplazar la pantalla hasta el botón, búsqueda por alias y apariencia. Otra prueba abre la actividad exportada, entra usando sus preferencias cifradas reales, visita un álbum, recrea la actividad, la cierra y lanza una actividad nueva. Después usa **Continuar en…** para volver al álbum y cierra la sesión. Esto cubre la recreación y un lanzamiento nuevo en el emulador; no simula la muerte completa del proceso ni sustituye la prueba en un móvil físico.

## Protección de la sesión

La app cifra la sesión familiar guardada con AES-GCM y una clave del dispositivo en [Android Keystore](https://developer.android.com/privacy-and-security/keystore). El cifrado también autentica la dirección del NAS. Las sesiones existentes se migran al abrir la app y se elimina la preferencia anterior en texto plano tras cifrarla. Estas preferencias siguen excluidas de las copias de seguridad y de la transferencia entre dispositivos.

Si la clave no está disponible o el contenido guardado está dañado, pide otro código familiar. No se usa almacenamiento en texto plano como alternativa. Si falla el guardado de una sesión nueva, la app avisa y permite continuar durante esa ejecución. Cerrar sesión o recibir una revocación elimina la sesión guardada y el acceso al último álbum. La caducidad y revocación del servidor siguen aplicándose.

Con el servidor actualizado, navegar por HTTPS renueva tu sesión durante otros 90 días, como máximo una vez cada 24 horas. Si caduca o se revoca, necesitas una invitación nueva. La app solo solicita la renovación al navegar.

Esto protege el valor guardado, no un dispositivo o proceso comprometido. No añade peticiones biométricas, servicios externos ni carga al NAS. La creación y recuperación de claves en Keystore aún requieren comprobación en un dispositivo físico. Con el ejemplo sintético, entra, reinicia y comprueba que se recupera la sesión; cierra sesión y verifica que hace falta otro código. Solo con datos sintéticos y una compilación de depuración, inspecciona las preferencias de la app: debe existir `session_encrypted`, sin un valor `session` en texto plano. Repite tras actualizar, sin desinstalar y con la misma clave de firma, una versión que guardara el valor antiguo `session`. No copies credenciales reales a los informes.

## Comprobar el índice

Abre **Ajustes → Estado del índice**. Muestra si la última indexación está en curso, completada o fallida y la fecha de la última indexación correcta que comunica el servidor. **Actualizar estado** vuelve a consultar; la pantalla no consulta en segundo plano ni abre fotos. Si no hay historial, lo indica. Un fallo no sustituye la fecha de la última indexación correcta.

### Panel del propietario

Abre **Otras opciones → Administrar biblioteca** en la pantalla de entrada o **Ajustes → Administrar biblioteca** dentro de la biblioteca. Conéctate a la red privada o a la VPN, introduce la **Dirección HTTPS privada** de administración y la **Clave del propietario**. La app recuerda la dirección y descarta la clave al cerrar el panel o cambiar de aplicación.

Confirma la dirección y pulsa **Verificar acceso**. **Buscar carpetas nuevas** inicia una indexación tras confirmarla. Pulsa **Actualizar estado** para ver el progreso.

En **Biblioteca completa → Crear acceso para una persona**, indica el nombre y el máximo de dispositivos (1–10). Pulsa **Compartir código** y envíalo solo a esa persona. Tiene 24 horas para registrar sus dispositivos. Cada uno tiene su propia sesión renovable de 90 días. También puedes crear un código de un solo uso válido durante 15 minutos.

![Registro de dos dispositivos para una persona de ejemplo.](../../../../assets/screenshots/android-grant-light.png)

**Dispositivos y códigos pendientes → Revocar dispositivo** retira solo ese dispositivo y cierra las altas de ese acceso. **Revocar acceso completo** retira todos los dispositivos de la persona. En **Historial de accesos** puedes consultar la actividad reciente y las denegaciones.

Con una sesión familiar abierta en la misma dirección, usa **Administrar lugares** para registrar lugares, confirmar o quitar marcadores y vincular álbumes. Al quitar el marcador se conserva el lugar.

![Mapa privado con un único marcador de prueba en modo oscuro.](../../../../assets/screenshots/android-map-dark.png)

Para compartir un álbum, actualiza a 0.5.0 o posterior y pulsa **Crear enlace de álbum**. Elige el álbum y **Navegador sin VPN** si el servidor tiene [visor de invitados](../reference/api.md#panel-privado-y-enlaces-para-invitados). **Solo red privada** permite abrir originales con metadatos desde la red familiar. Escribe una etiqueta en **Para quién**, elige la duración y crea el enlace. Pulsa **Compartir enlace**. Puedes enviarlo a varias personas; también funcionará si lo reenvían. En **Compartir un álbum** puedes consultar el último uso aproximado y pulsar **Revocar**. Las copias ya descargadas se conservan.

![Creación de un enlace de álbum para una invitada de ejemplo, sin VPN y durante siete días.](../../../../assets/screenshots/android-owner-link-light.png)

## Etiqueta fotos individuales

1. Abre una galería y pulsa **Seleccionar fotos** o mantén pulsada una foto. Marca las fotos de la página actual.
2. Pulsa **Etiquetar fotos**. Elige **Añadir** o **Quitar** y selecciona una persona existente por su nombre o alias, escribe una etiqueta de una sola palabra o haz ambas cosas. Confirma para aplicar el cambio a la selección. Puedes salir con Atrás antes de guardar.
3. En **Buscar → Personas → Fotos por persona**, escribe un nombre o alias. Aparecerán las fotos en las que se haya confirmado esa persona. La búsqueda de álbumes sigue incluyendo los vínculos al álbum.

Si no recuerdas el nombre guardado, pulsa **Elegir persona** antes de buscar y consulta los nombres y alias del directorio.

Abre **Buscar → Personas** para recorrer el directorio por páginas. Busca por nombre o alias y pulsa una persona para ver sus alias guardados y sus fotos confirmadas. **Álbumes vinculados** abre los álbumes asociados a esa persona, incluidos los que aún no tienen confirmaciones por foto. Al volver se conservan la persona y el filtro del directorio. Pulsa **Borrar filtro** para volver a la primera página del directorio completo.

Un administrador puede pulsar **Añadir alias**, verificar su token de chat administrativo y guardar un alias. La credencial permanece en memoria mientras la ventana está abierta. Al cerrarla hay que verificarla de nuevo. Pulsa **Corregir** junto al alias para sustituirlo. Tras verificar el acceso administrativo, escribe el alias corregido y confirma el cambio mostrado. **Retirar alias** pide una confirmación específica. Si otra sesión cambia el alias durante la edición, pulsa **Recargar alias** para ver la lista actual antes de volver a intentarlo.

Para acotar las fotos confirmadas, escribe una etiqueta manual de una palabra en **Etiqueta manual opcional** y busca. Por ejemplo, usa `Anita` y `romería`. Borra la etiqueta y vuelve a buscar para ver todas las fotos confirmadas de esa persona. Al cambiar la persona o la etiqueta se empieza por la primera página de resultados. Este filtro requiere el servicio local actualizado que admite `person` junto con `tag`.

Después de buscar a la persona, usa **Año del álbum** para acotar los resultados. Pulsa el año activo para quitar ese filtro.

Para editar necesitas permiso de etiquetado. Si una foto indexada cambia durante la edición, actualiza la galería y vuelve a seleccionar las fotos.

Con las miniaturas activadas, **Revisar foto a foto** te deja elegir a una persona y recorrer la página actual de la galería. Desliza a la derecha para marcar la foto o a la izquierda para saltarla. Los botones hacen lo mismo. **Deshacer última decisión** vuelve a la foto anterior. **Guardar** aplica los vínculos nuevos en un solo lote. Salir de la revisión descarta el borrador. Si una miniatura falla, puedes saltar la foto.

Falta probar el recorrido completo en un teléfono físico actual. El cliente nativo de `android/` usa Kotlin y Jetpack Compose con Material 3. El servicio compartido gestiona el acceso al archivo, los permisos, la indexación y el etiquetado.

## Compila e instala

### Descarga el APK de distribución verificado

Descarga `Chromantis.apk` y `SHA256SUMS.txt` desde la [última versión publicada en GitHub](https://github.com/42Azul/chromantis/releases/latest). También puedes obtener ambos archivos en el artefacto `chromantis-release-<commit>` de una ejecución con firma en `main` del [flujo de verificación de Android](https://github.com/42Azul/chromantis/actions/workflows/android.yml). Los artefactos requieren iniciar sesión en GitHub y caducan a los siete días. Si la ejecución avisa de que falta configurar la firma, no genera un artefacto con el APK.

Comprueba la descarga antes de instalarla:

```bash
sha256sum --check SHA256SUMS.txt
adb install -r Chromantis.apk
```

Este APK de distribución está firmado con el certificado de CI que ya se usaba y no permite la depuración. Puedes actualizar sin desinstalar si el APK anterior usaba ese mismo certificado. Si el APK instalado usaba otra clave, como la de depuración local, desinstálalo antes de instalar la versión de distribución y vuelve a iniciar sesión.

### Compílalo localmente

En tu ordenador necesitas JDK 17 o 21, Gradle 8.13, Android SDK Platform 36 y Build Tools 36.0.0. Apunta `ANDROID_HOME` al SDK. Desde la raíz del repositorio:

```bash
gradle -p android spotlessCheck testDebugUnitTest assembleDebug lintDebug
adb install -r android/build/outputs/apk/debug/Chromantis-debug.apk
```

El APK de depuración se firma con la clave de depuración local. Ábrelo con una dirección HTTPS privada a la que llegue el móvil y un código familiar. Si usas un proxy inverso HTTPS, sigue la [configuración de acceso privado](../start/private-access.md). HTTP sin cifrar está desactivado. El APK de depuración admite certificados instalados por el usuario para las pruebas locales. El APK de distribución usa los certificados de confianza del sistema. Para formatear el código Kotlin con la versión fijada de ktfmt, ejecuta `gradle -p android spotlessApply`.

## Prueba Android Keystore

Con un emulador desechable o dispositivo de pruebas conectado mediante `adb`, ejecuta:

```bash
gradle -p android connectedDebugAndroidTest
```

Cuatro pruebas instrumentadas usan el proveedor real de Android Keystore: persistencia cifrada con una clave no exportable, migración de preferencias antiguas, rechazo de otro origen y recuperación tras borrar la clave. Cada prueba crea un alias y un archivo de preferencias aleatorios exclusivos y elimina solo esos recursos. No necesitan NAS, fotos, credenciales familiares ni claves de firma de distribución.

El [flujo de verificación de Android](https://github.com/42Azul/chromantis/actions/workflows/android.yml) ejecuta estas pruebas en un emulador API 36 junto con la comprobación de formato Kotlin, las pruebas JVM, la compilación de los APK y lint. Con la firma configurada, las ejecuciones correctas de `main` comprueban el certificado del APK de distribución, lo instalan y lo abren en el emulador, y suben el artefacto. El flujo se omite si el repositorio pasa a privado. Aún quedan las [comprobaciones en un teléfono físico](#comprobaciones-en-un-teléfono-físico).

### Cliente nativo por HTTPS

La CI también prueba el cliente HTTP Kotlin contra el servicio Python real con un archivo sintético desconectado. Comprueba el código de un solo uso, la recuperación de la sesión cifrada, la paginación, el vínculo con Ana, la búsqueda por alias y el rechazo tras cerrar sesión. Es una prueba de integración entre cliente y servicio; el recorrido visual sigue pendiente.

Para repetirla en un emulador desechable, crea el certificado temporal indicado más abajo y ejecuta este programa en lugar del ejemplo interactivo:

```bash
PYTHONPATH=src python tests/android_instrumentation_fixture.py \
  --cert "$fixture_dir/cert.pem" --key "$fixture_dir/key.pem" \
  --config android/src/androidTest/assets/fixture.json
```

En otra terminal, ejecuta `gradle -p android connectedDebugAndroidTest`. Reinicia el programa antes de cada ejecución para generar otro código de un solo uso. El programa solo escucha en loopback del anfitrión y prepara un recurso ignorado para el APK de pruebas. Solo el proceso de pruebas confía en ese certificado generado; se mantiene la verificación del nombre del servidor y no cambian las reglas de certificados de la app. Ctrl+C elimina el recurso y el ejemplo temporal. Sin ese recurso se omiten las pruebas del cliente y Compose; las cuatro de Keystore se siguen ejecutando. Usa únicamente emuladores desechables y credenciales sintéticas.


Para exportar las capturas sintéticas en un emulador desechable API 29+, añade `-Pandroid.testInstrumentationRunnerArguments.captureScreenshots=true` al comando Gradle. La prueba escribe únicamente sus PNG generados en `Download/chromantis-compose/`; sobreviven a la limpieza de la app de pruebas. Una ejecución normal no guarda capturas en almacenamiento compartido. La CI comprueba las cabeceras PNG antes de exportarlas, incluidas las del panel del propietario en claro y oscuro.

## Firma un APK para distribuirlo en privado

Crea una clave de firma una sola vez y guárdala fuera del repositorio. Copia `android/keystore.properties.example` a `android/keystore.properties`. Indica la ruta absoluta de la clave y sustituye los valores de ejemplo. Git ignora el archivo de configuración y los archivos `.jks` y `.keystore`. Compila y verifica el resultado:

```bash
keytool -genkeypair -v -keystore /private/path/to/chromantis-release.jks \
  -alias chromantis -keyalg RSA -keysize 3072 -validity 10000
gradle -p android spotlessCheck testDebugUnitTest assembleRelease lintRelease
apksigner verify --verbose android/build/outputs/apk/release/Chromantis-release.apk
```

Guarda una copia privada del almacén de claves y de las contraseñas. Para instalar una actualización en Android necesitas firmarla con la misma clave. En CI u otro equipo de confianza puedes prescindir de `keystore.properties` y definir `CHROMANTIS_KEYSTORE_PATH`, `CHROMANTIS_KEYSTORE_PASSWORD`, `CHROMANTIS_KEY_ALIAS` y `CHROMANTIS_KEY_PASSWORD`. Si Gradle no encuentra `assembleRelease`, comprueba que los cuatro valores estén configurados. Sin ellos se desactiva la variante de distribución y el comando general `assemble` solo genera el APK de depuración.

## Prueba con un archivo sintético

Para probar en un emulador, instala el extra de miniaturas, que incluye Pillow. Genera un certificado temporal para el alias del anfitrión y ejecuta el ejemplo sin el NAS:

```bash
fixture_dir=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=Chromantis-Fixture \
  -addext 'subjectAltName=IP:10.0.2.2' \
  -keyout "$fixture_dir/key.pem" -out "$fixture_dir/cert.pem"
PYTHONPATH=src python tests/android_fixture.py \
  --cert "$fixture_dir/cert.pem" --key "$fixture_dir/key.pem"
```

Instala el certificado temporal como CA de usuario de confianza en un emulador de pruebas. Usa la dirección `https://10.0.2.2:8443` y el código de un solo uso que imprime el ejemplo. Abre 2024, pasa a la segunda página de la galería, abre una foto y gira el dispositivo. Comprueba que sigue abierta la misma foto y que al volver atrás aparece la segunda página. Relanza la app para comprobar que conserva la sesión.

Para comprobar el mismo servidor de prueba por HTTPS sin abrir la app, ejecuta `PYTHONPATH=src python -m unittest discover -s tests -p test_android_fixture.py -v`.

En **Clasificar**, desliza la primera tarjeta a la izquierda y usa **Volver al principio** al final de la cola para recuperarla. En **Carpetas**, abre el álbum de playa de 2024 y pulsa **Etiquetar este álbum**. Busca `Anita`, selecciona a Ana y guarda. En **Buscar**, escribe `fotos de la playa con Anita antes de 2025` y comprueba que aparecen los dos filtros. Quita el año con **×** y comprueba que sigue aplicado el filtro de persona.

Repite con un ejemplo nuevo en modo `--index-only`. Desliza a la derecha sobre una etiqueta sugerida. La app muestra la siguiente sugerencia del mismo álbum o pasa al siguiente cuando terminas. Abre el álbum desde **Carpetas** y comprueba la decisión en **Etiquetar este álbum**. Prueba los botones y los gestos con el archivo sintético desconectado.

Para comprobar el etiquetado individual, selecciona las fotos 1 y 3 del álbum de 2024 y añade a Ana. Busca `Anita` en **Fotos por persona** y comprueba que salen exactamente esas dos.

Añade la etiqueta manual `romería` a las fotos 2 y 3. Busca `Anita` con `ROMERIA` en el campo de etiqueta opcional y comprueba que solo aparece la foto 3: la primera tiene a Ana sin esa etiqueta y la segunda tiene la etiqueta sin Ana. Cambia la etiqueta por `unknown` y comprueba que el resultado está vacío. Borra la etiqueta y busca de nuevo para recuperar las fotos 1 y 3. Quita a Ana de la primera y repite la búsqueda; solo debería aparecer la tercera. Pulsa Ctrl+C para eliminar el índice temporal y las fotos sintéticas.

Para probar los gestos, arranca un ejemplo nuevo con el archivo sintético conectado. En **Revisar foto a foto**, elige a Ana, marca la foto 1, salta la 2, marca la 3, deshaz la última decisión y salta la 3. Guarda y comprueba que la búsqueda confirmada devuelve solo la foto 1. Repite con el editor por lotes y compara el tiempo y los errores de selección.

Para comprobar la ruta de carpetas, abre la segunda página de la galería de 2024 y entra en una foto. Toca el álbum en la ruta para volver a la segunda página y luego **Carpetas** para llegar a la lista de años en un toque. Cierra y vuelve a abrir la app y usa **Continuar en…** para regresar a la segunda página. Si al reindexar se eliminó esa página, el acceso directo abre la primera disponible.

Para probar la revocación, ejecuta este comando en otra terminal con la ruta **SQLite** y el **Family access ID** que imprime el servidor de prueba. Después, abre otro año en la app y comprueba que pide un código nuevo.

```bash
SOURCE_TYPE=local SOURCE_ROOT=/tmp SQLITE_PATH=/tmp/chromantis-android-EXAMPLE/index.db \
  python scripts/family_access.py revoke 1
```

En Android 10 o posterior, abre una foto y pulsa **Guardar original** para guardar una copia en **Pictures/Chromantis**. La app descarga el original bajo demanda, con un límite de 32 MiB.

Si un original supera 32 MiB, el visor indica el límite. Vuelve a la lista y elige otra foto.

En el visor, pulsa **Compartir** para abrir el menú de Android con el original. Elige una aplicación y confirma allí el envío. El visor prepara una copia temporal privada y admite originales de hasta 32 MiB.

En la galería, pulsa **Seleccionar fotos** y marca hasta diez. **Compartir selección** prepara los originales (32 MiB en total) y abre el menú de Android. Puedes cancelar la preparación o cambiar la selección y reintentar si supera el límite.

En Android 10 o posterior, **Guardar selección** copia las fotos marcadas a **Pictures/Chromantis**. Cada intento admite hasta diez fotos y 32 MiB. Si cancelas o falla un archivo, mantén abierta la selección y reintenta para guardar los que falten.

## Recuperar una conexión temporalmente interrumpida

Si no se puede conectar con el servidor, comprueba la conexión y, si usas una red privada, que esté disponible. Después pulsa **Reintentar** en la pantalla actual. Una interrupción temporal no requiere volver a vincular la app. Los errores de certificado se muestran por separado; reintentar no omite las comprobaciones HTTPS. Una sesión caducada o revocada sigue requiriendo una nueva invitación.

Si el archivo local de fotos se desconecta temporalmente, puedes seguir navegando por las carpetas del índice. Cuando vuelva a estar disponible, pulsa **Reintentar** en el visor para abrir el original con la misma sesión.

Si Android indica que el servidor no está disponible por el momento, espera unos instantes y reintenta desde la misma pantalla. Durante el emparejamiento, vuelve a pulsar **Comprobar dirección** o **Entrar** con la misma dirección.

Si el proxy rechaza temporalmente una solicitud con la sesión iniciada, pulsa **Reintentar**. Android conserva la sesión y pide una nueva invitación cuando el servicio de Chromantis confirma que el acceso ha caducado o se ha revocado.

## Comprobaciones en un teléfono físico

Usa la misma APK para todas las filas y anota su compilación o commit, la versión de Android, el modelo del teléfono y la fecha. Usa una invitación familiar desechable y fotos sintéticas en una red privada. Omite direcciones, códigos y contenido de las fotos en los resultados. Anota **Correcto**, **Fallo** o **No aplica** en cada fila y explica cuándo no aplica. Deja abierta cada comprobación obligatoria hasta realizarla.

| Comprobación | Resultado esperado | Resultado |
| --- | --- | --- |
| Canjea una invitación y vuelve a probarla en otra sesión. | La primera entrada funciona y se rechaza el segundo canje. | |
| Abre la segunda página de la galería, gira el teléfono y vuelve desde una foto. | Se conservan el álbum y la página. | |
| Abre otra app, termina el proceso de Chromantis en segundo plano e inicia Chromantis desde su icono. Anota si el proceso llegó a terminar. | La sesión sigue activa y **Continuar en…** abre la página guardada. | |
| Revoca la sesión de prueba y abre otro año. | La siguiente petición protegida pide un código nuevo. Una nueva invitación recupera el acceso. | |
| Desconecta el Wi-Fi o detén el servidor de prueba al abrir una miniatura sin caché y después restablece la conexión. | Se muestra el fallo y el reintento carga la miniatura. | |
| Deniega el acceso a la red local si Android ofrece ese control y vuelve a concederlo. | La app se recupera y puede abrir una foto al restaurar el acceso. | |
| Explora un año con dos ramas con el servidor de prueba iniciado con `--split-year`. | Los dos álbumes con el mismo título se abren como galerías distintas, incluido el de una página posterior. | |
| Abre una portada, guarda un original y una selección, y comparte una foto sintética desde el menú de Android. | Se ve la portada, los archivos guardados se abren en la galería y la app receptora abre la foto compartida. | |

Para cada fallo, anota los pasos mínimos, lo que apareció en pantalla y quién hará el seguimiento. Deja pendiente cualquier fila que el archivo de prueba o el dispositivo no permitan comprobar.

En Ajustes → Índice, Buscar carpetas nuevas pide una credencial temporal del propietario y una confirmación aparte. Actualiza el estado para consultar el resultado. La credencial se descarta al cerrar el diálogo.

Si **Índice** indica que el archivo devolvió un listado vacío, puedes seguir consultando el índice anterior. El propietario puede revisar el montaje o la configuración del origen, escanear de nuevo y pulsar **Actualizar estado** para comprobar la recuperación.

Si ya hay un escaneo activo, pulsa **Ver estado** para consultarlo sin iniciar otro. Al cerrar el diálogo se descarta la credencial temporal.

El propietario puede crear una invitación de 15 minutos en el [panel privado](../../operate/maintenance/#abre-el-panel-privado-de-propietario). Copia la invitación completa y pulsa **Pegar y continuar**. La app lee el portapapeles al pulsar el botón. Comprueba la dirección antes de pulsar **Entrar**. Si prefieres pegar el mensaje en un campo, abre **Otras opciones → Pegar como texto**.

En **Otras opciones → Tengo una dirección y un código** puedes escribir la dirección y pulsar **Comprobar dirección** antes de tener un código. La comprobación verifica por HTTPS que el archivo está protegido y que una petición de inicio de sesión vacía llega a Chromantis. Si falla en una dirección que responde, pide al propietario que revise si el proxy reenvía las peticiones POST con su cabecera Origin original.

Si se rechaza la invitación, pide otra al propietario. Pulsa **Volver**, copia la nueva y selecciona **Pegar y continuar**. Revisa la dirección antes de pulsar **Entrar**.

Si el servidor no está disponible por el momento al entrar, espera unos instantes y pulsa **Entrar** con el mismo código. Si la base de datos está ocupada, la invitación sigue siendo válida hasta su caducidad original.

Si falla la conexión al entrar, restablécela y vuelve a intentarlo. El servidor podría haber canjeado el código antes de perderse la respuesta. Si al reintentar se rechaza el código, pide una invitación nueva. Una interrupción temporal de una sesión ya abierta no requiere volver a vincular la app.
