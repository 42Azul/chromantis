---
title: Android
description: Instala Chromantis en el móvil, busca fotos y prueba una compilación con un archivo sintético.
---

[Descarga Chromantis.apk](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk) para Android 8 o posterior. Para conservar tu sesión, actualiza sin desinstalar. La [guía del móvil y del servidor](https://github.com/42Azul/chromantis/blob/main/GUIA.md) explica cómo verificar la firma, compartir enlaces y administrar el acceso.

- **Solo te enviaron un álbum:** abre el enlace **Navegador sin VPN** y usa **Descargar foto** en el navegador. Si ya tienes la app, puedes usar **Pegar y continuar → Ver álbum**.
- **Te invitaron a la biblioteca:** conecta la VPN familiar, copia el mensaje y pulsa **Pegar y continuar**. Confirma la dirección y pulsa **Registrar dispositivo** tras nombrar el móvil. Para un código de un solo uso, pulsa **Entrar**.

## Qué puedes hacer

La biblioteca tiene dos pestañas: **Carpetas** y **Buscar**.

- **Carpetas**: toca la portada de un año y filtra sus álbumes por nombre o cambia el orden. **Continuar en…** vuelve a la última página visitada. Toca la fecha junto a la mantis para ver **Tal día como hoy**. Usa **Cambiar fecha** para elegir otro día.
- **Buscar**: explora lugares, personas y etiquetas, o escribe palabras, nombres o fechas y alterna entre **Fotos** y **Álbumes**. La lupa de **Tu biblioteca** abre esta misma pantalla con el teclado listo para escribir.
- **Buscar → Mapa**: separa dos dedos para acercarte, toca dos veces para ampliar o arrastra para desplazarte. Puedes soltar un dedo del pellizco y seguir arrastrando; un toque interrumpido no amplía el mapa. Toca un número para separar marcadores cercanos o usa **Elegir marcador** para buscar por nombre. **Ver todos** encuadra los lugares de la biblioteca y **Mundo** vuelve a la vista general. **Lista** incluye también lugares sin coordenadas. El mapa viene con la app; la biblioteca y sus marcadores se consultan en el servidor familiar.
- **Visor**: acerca con dos dedos o dos toques y arrastra para recorrer la imagen. A tamaño normal, desliza a los lados para cambiar de foto.
- **Compartir** envía el original desde el visor. **Compartir selección** admite hasta 10 fotos y 32 MiB en total. En Android 10 o posterior, **Guardar original** y **Guardar selección** copian a `Pictures/Chromantis` con los mismos límites. Si se interrumpe el guardado, mantén la selección para reintentar los archivos que falten.
- **Crear collage** combina de 2 a 4 fotos de la página actual. Requiere Android 10 o posterior y miniaturas activadas. Usa **Subir** o **Quitar** y luego **Guardar collage** o **Compartir**.

## Un recorrido breve

1. En **Carpetas**, abre un año por su portada para ver sus álbumes. En **Más opciones del álbum → Etiquetar este álbum** puedes editar el álbum abierto. Si hay títulos repetidos, comprueba la ruta. Para revisar los pendientes, entra en **Ajustes → Clasificar álbumes**.
2. En **Buscar**, escribe `playa 2024` o combina el lugar con una etiqueta de foto, como `barcos en malaga`. Usa **Afinar** para añadir, por ejemplo, `solo 2024`; pulsa **×** para quitar el filtro.
3. En **Buscar → Etiquetas automáticas**, toca una sugerencia para abrir las fotos o pulsa **Ver todas** para filtrar por nombre. Estas sugerencias de objetos y escenas pueden contener errores y solo aparecen si el servidor las habilita y hay resultados.
4. En **Buscar → Etiquetas**, **Álbumes** reúne las etiquetas de álbum y **Manuales** las que la familia ha añadido a las fotos. Una búsqueda de fotos por etiqueta manual o persona permite **Guardar búsqueda** y reabrirla desde **Etiquetas** (hasta tres accesos por dispositivo, que se borran al cerrar sesión).

Estas capturas usan una biblioteca de ejemplo con imágenes sintéticas.

<div class="guide-grid">

![Carpetas: fecha junto a la mantis, lupa y portadas por año.](../../../../assets/screenshots/android-folders-light.png)

![Buscar: acceso al mapa, lugares, personas, etiquetas y sugerencias automáticas.](../../../../assets/screenshots/android-discover-light.png)

![Mapa en modo oscuro con marcadores de ejemplo y dos lugares agrupados al sur.](../../../../assets/screenshots/android-map-dark.png)

![Fotos encontradas con la frase «barcos en malaga».](../../../../assets/screenshots/android-words-light.png)

</div>

## Etiqueta fotos individuales

1. Abre un álbum y pulsa **Seleccionar fotos** o mantén pulsada una foto. Marca las fotos de la página actual.
2. Pulsa **Etiquetar fotos** y elige **Añadir** o **Quitar**. Selecciona una persona existente por su nombre o alias, escribe una etiqueta de una sola palabra y confirma los cambios que quieras aplicar. Necesitas permiso de etiquetado; si el archivo ha cambiado, actualiza la galería.
3. En **Buscar → Personas → Fotos por persona**, busca un nombre o alias. Solo aparecen las fotos confirmadas; **Álbumes vinculados** reúne vínculos al álbum entero. Puedes acotar las fotos con **Etiqueta manual opcional** y **Año del álbum**.

Con miniaturas activadas, **Revisar foto a foto** permite marcar o saltar cada imagen mediante botones o gestos. Usa **Deshacer última decisión** si te equivocas y **Guardar** para aplicar los vínculos. Si sales con decisiones pendientes, puedes continuar o descartar el borrador.

## Protección de la sesión

La app cifra la sesión con [Android Keystore](https://developer.android.com/privacy-and-security/keystore), comprueba el origen al recuperarla y excluye las preferencias de sesión de las copias y transferencias. El servidor actualizado renueva la sesión a 90 días con el uso por HTTPS, como máximo una vez cada 24 horas. Si la clave o la sesión guardada ya no se pueden leer, pide otro acceso. Si falla el guardado de una sesión nueva, solo se conserva durante esa ejecución.

## Comprobar el índice

En **Ajustes → Estado del índice**, pulsa **Actualizar estado** para ver el último resultado y la fecha del último escaneo correcto. **Buscar carpetas nuevas** pide la credencial del propietario y una confirmación aparte. Si el listado del archivo estaba vacío, el índice anterior sigue disponible: revisa el montaje o la configuración antes de volver a escanear. Si hay un escaneo activo, pulsa **Ver estado**.

### Panel del propietario

Con la VPN activa, abre **Ajustes → Administrar biblioteca** o **Otras opciones → Administrar biblioteca** desde la bienvenida. Introduce la dirección privada y la clave, y pulsa **Verificar acceso**. La clave se descarta al salir o pasar a otra aplicación. Puedes usar **Buscar carpetas nuevas**, gestionar registros en **Dispositivos y códigos pendientes** y **Revocar** enlaces desde **Compartir un álbum**. Consulta los [pasos de administración y revocación](https://github.com/42Azul/chromantis/blob/main/GUIA.md#soy-quien-administra-la-biblioteca).

## Recuperar una conexión temporalmente interrumpida

- **Sesión abierta:** comprueba la red privada y pulsa **Reintentar**. Si falta el montaje de las fotos, puedes seguir viendo el índice; reintenta en el visor cuando vuelva. No necesitas vincular el móvil de nuevo por un fallo temporal. Una sesión caducada o revocada sí requiere otro acceso. Reintentar no omite la verificación del certificado.
- **Antes de entrar:** en **Otras opciones → Tengo una dirección y un código**, pulsa **Comprobar dirección**. Si el servidor responde pero no supera la comprobación, revisa que el proxy reenvíe el POST y la cabecera `Origin` original.
- **Fallo al canjear:** si el servidor está ocupado, espera y pulsa **Entrar** con el mismo código; conserva su caducidad original. Si se cortó la conexión durante el canje y el reintento rechaza la invitación, es posible que ya se haya usado: pide otra.

## Compila e instala

### Descarga el APK de distribución verificado

En [GitHub Releases](https://github.com/42Azul/chromantis/releases/latest), descarga `Chromantis.apk` y `SHA256SUMS.txt` de la misma publicación. También están en el artefacto `chromantis-release-<commit>` de una ejecución firmada en `main` (requiere iniciar sesión; caduca a los siete días). Verifica antes de instalar:

```bash
sha256sum --check SHA256SUMS.txt
apksigner verify --verbose --print-certs Chromantis.apk
adb install -r Chromantis.apk
```

Compara la huella SHA-256 del certificado con la de confianza. La actualización conserva la sesión si la firma es la misma; pasar de una compilación con otra clave a la de distribución requiere reinstalar y vincular el dispositivo.

### Compílalo localmente

Usa JDK 17 o 21, Gradle 8.13, Android SDK Platform 36 y Build Tools 36.0.0. Apunta `ANDROID_HOME` al SDK y ejecuta desde la raíz:

```bash
python3 android/tools/check_resources.py
gradle -p android spotlessCheck testDebugUnitTest --fail-fast assembleDebug lintDebug
adb install -r android/build/outputs/apk/debug/Chromantis-debug.apk
```

Para formatear Kotlin, ejecuta `gradle -p android spotlessApply`. Usa [HTTPS privado](../start/private-access.md). La compilación de depuración admite certificados de usuario para pruebas; la de distribución solo confía en los del sistema.

## Prueba Android Keystore

En un emulador desechable o un equipo de pruebas conectado por `adb`, ejecuta `gradle -p android connectedDebugAndroidTest`. Las pruebas de Keystore cubren persistencia, migración, rechazo de otro origen y recuperación tras borrar la clave, sin datos ni claves de la biblioteca real.

### Cliente nativo por HTTPS

Genera el certificado del [archivo sintético](#prueba-con-un-archivo-sintético) y ejecuta:

```bash
PYTHONPATH=src python tests/android_instrumentation_fixture.py \
  --cert "$fixture_dir/cert.pem" --key "$fixture_dir/key.pem" \
  --config android/src/androidTest/assets/fixture.json
```

En otra terminal, ejecuta `gradle -p android connectedDebugAndroidTest`. Reinicia el servidor de prueba entre ejecuciones para renovar el código. Ctrl+C elimina el recurso temporal. Sin ese recurso solo se ejecutan las pruebas de Keystore.

Para exportar capturas sintéticas localmente en un emulador API 29+, añade `-Pandroid.testInstrumentationRunnerArguments.captureScreenshots=true` a Gradle. Se guardan en `Download/chromantis-compose/`. La [verificación de Android](https://github.com/42Azul/chromantis/actions/workflows/android.yml) guarda las pantallas principales en cada cambio y el recorrido completo en ejecuciones manuales. Descarga el artefacto `chromantis-compose-screenshots` en un plazo de tres días. Usa únicamente capturas sintéticas; no publiques capturas privadas.

## Firma un APK para distribuirlo en privado

Crea la clave una sola vez, fuera del repositorio. Copia `android/keystore.properties.example` a `android/keystore.properties` e indica la ruta absoluta y los valores de la clave:

```bash
keytool -genkeypair -v -keystore /ruta/privada/chromantis-release.jks \
  -alias chromantis -keyalg RSA -keysize 3072 -validity 10000
gradle -p android spotlessCheck testDebugUnitTest assembleRelease lintRelease
apksigner verify --verbose android/build/outputs/apk/release/Chromantis-release.apk
```

Guarda una copia privada de la clave y reutilízala para actualizar. En CI puedes usar `CHROMANTIS_KEYSTORE_PATH`, `CHROMANTIS_KEYSTORE_PASSWORD`, `CHROMANTIS_KEY_ALIAS` y `CHROMANTIS_KEY_PASSWORD`. Sin la configuración completa, Gradle no ofrece `assembleRelease`.

## Prueba con un archivo sintético

Instala el extra `.[thumbnails]`. Desde la raíz, crea un certificado temporal para el emulador y arranca el ejemplo:

```bash
fixture_dir=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=Chromantis-Fixture \
  -addext 'subjectAltName=IP:10.0.2.2' \
  -keyout "$fixture_dir/key.pem" -out "$fixture_dir/cert.pem"
PYTHONPATH=src python tests/android_fixture.py \
  --cert "$fixture_dir/cert.pem" --key "$fixture_dir/key.pem"
```

Instala el certificado como CA de usuario solo en un emulador desechable. En la app de depuración usa `https://10.0.2.2:8443` y el código que imprime el servidor. Abre la segunda página de la galería de 2024, gira el emulador con una foto abierta y vuelve a la misma página. Reabre la app y prueba **Continuar en…**.

Usa `--index-only` para comprobar la clasificación por nombre con el archivo desconectado, o `--split-year` para probar las dos ramas de un año. Para ensayar la revocación usa `scripts/family_access.py revoke ID` con el `SQLITE_PATH` y el ID que imprime el ejemplo, nunca con el índice real. Ctrl+C limpia el archivo temporal. La prueba del servicio sin la app es `PYTHONPATH=src python -m unittest discover -s tests -p test_android_fixture.py -v`.

## Comprobaciones en un teléfono físico

Usa la misma compilación firmada, una red privada y fotos e invitaciones de prueba. Anota compilación o commit, modelo, versión de Android, fecha y resultado de cada fila. Deja pendiente lo que no puedas comprobar y omite fotos, direcciones y códigos del informe.

| Prueba | Resultado esperado |
| --- | --- |
| Canjear una invitación dos veces; revocar la sesión y abrir otro año. | Se rechazan el segundo canje y la sesión revocada; otra invitación restablece el acceso. |
| Girar el móvil en el visor; terminar el proceso y volver a abrir la app; actualizar con la misma firma. | Se conserva la sesión y **Continuar en…** abre la página guardada. |
| Cortar la red, o denegar y restaurar el permiso de red local si existe. | **Reintentar** recupera una miniatura sin caché con la misma sesión. |
| Abrir las dos ramas de un año con `--split-year`. | Los álbumes homónimos abren galerías distintas incluso en páginas posteriores. |
| Guardar un original y una selección, compartir y crear un collage. | Las copias se abren en la galería o app receptora y el collage se genera sin agotar la memoria. |
