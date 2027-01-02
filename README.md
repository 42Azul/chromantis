# Chromantis

Convierte un archivo de fotos local o FTP en una biblioteca familiar. Chromantis indexa los álbumes en SQLite y mantiene los originales en solo lectura. Puedes consultar la biblioteca desde Android, la web o Telegram.

<a name="what-you-can-do"></a>

## Abrir las fotos

- **Me han enviado un álbum:** toca el enlace. Si es para **Navegador sin VPN**, se abre sin instalar nada ni iniciar sesión.
- **Me han invitado a la biblioteca:** [descarga el APK firmado](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk) en Android 8 o posterior, conecta Tailscale, copia el mensaje completo y pulsa **Pegar y continuar**. Confirma la dirección con quien te invitó y sigue los pasos de la app.

[Primeros pasos](EMPEZAR.md) · [Guía del móvil y del servidor](GUIA.md) · [Documentación](https://42azul.github.io/chromantis/es/)

<a name="start-here"></a>

## Preparar el servidor

En el NAS, ejecuta `bash scripts/setup_nas.sh --guided`. Elige **Preparar el archivo de fotos**, revisa la vista previa y, cuando termine la primera indexación, elige **Iniciar la API y el panel privado**. Para una instalación web, por FTP o con datos de ejemplo, sigue la [guía de instalación](docs/src/content/docs/es/start/install.md).

| Tarea | Comando desde el repositorio |
| --- | --- |
| Revisar la instalación sin aplicar cambios | `bash scripts/setup_nas.sh --preview` |
| Instalar con Telegram | `bash scripts/setup_nas.sh` |
| Reanudar la indexación | `bash scripts/setup_nas.sh --resume-index` |
| Arrancar la API sin el bot | `bash scripts/setup_nas.sh --start-api-only` |
| Abrir el panel web privado | `.venv/bin/python scripts/run_owner_dashboard.py` |
| Comprobar la instalación | `.venv/bin/python scripts/check_setup.py` |
| Diagnosticar un álbum en el índice | `.venv/bin/python scripts/diagnose_album.py '2021/Album de ejemplo'` |
| Iniciar y comprobar el servicio familiar separado para una prueba con proxy | `bash scripts/setup_nas.sh --start-family-api` y `.venv/bin/python scripts/check_setup.py --family-port 8789` (usa el puerto configurado) |
| Comprobar y arrancar el visor de invitados | `.venv/bin/python scripts/run_guest.py --check` y `.venv/bin/python scripts/run_guest.py` |

Mantén la biblioteca y la administración en HTTPS privado. Para compartir sin VPN, publica solo el visor de invitados. Guarda los ajustes privados del propietario en `.env.local` con permisos `0600`. Consulta la [configuración de acceso](docs/src/content/docs/es/reference/api.md) y el [mantenimiento del índice](docs/src/content/docs/es/operate/maintenance.md).

<a name="development"></a>

## Desarrollar y comprobar

Consulta la [hoja de ruta](PLANNING.md), las [normas del repositorio](AGENTS.md) y, para cambios de interfaz, el [diseño](DESIGN.md). Usa datos sintéticos.

**Servicio y web.** Con Python 3.11 o posterior y Node.js:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[telegram,thumbnails,mcp]'
python -m unittest discover -s tests -f -v
node tests/test_album_review_ui.cjs
node tests/test_confirmed_photo_ui.cjs
node tests/test_photo_review_ui.cjs
```

Arranca el servicio de desarrollo con `python scripts/run_api.py` tras [preparar el índice de ejemplo](docs/src/content/docs/es/start/install.md#prueba-con-las-carpetas-de-ejemplo). Para probar la revisión web con Playwright y Chromium, ejecuta `node tests/browser_offline_album_review.cjs` con `FIXTURE_URL` y `FIXTURE_CODE` del [ejemplo HTTPS](tests/android_fixture.py), iniciado con `--index-only --split-year`.

Para comprobar la búsqueda de fotos y el catálogo de etiquetas con datos sintéticos, ejecuta `node tests/browser_visual_tags.cjs` con Playwright instalado. Si ya tienes Chrome o Chromium, indica la ruta del ejecutable en `CHROMIUM_EXECUTABLE`. La prueba no necesita el NAS.

**Android.** Usa JDK 17 o 21, Gradle 8.13 y Android SDK Platform 36 con Build Tools 36.0.0. Define `ANDROID_HOME`. El primer comando solo necesita Python. El último requiere un emulador o dispositivo de pruebas conectado.

```bash
python3 android/tools/check_resources.py
gradle -p android spotlessCheck testDebugUnitTest --fail-fast assembleDebug assembleDebugAndroidTest lintDebug
gradle -p android connectedDebugAndroidTest
```

La [verificación en GitHub](.github/workflows/android.yml) comprueba el APK de distribución firmado en `main`. El [flujo de publicación](.github/workflows/android-release.yml) comprueba el certificado, el paquete y el número de compilación y solo publica si el commit verificado sigue siendo el último de `main`. La versión del título y el SHA-256 de las notas proceden del APK descargado. Para ejecutar la verificación manualmente usa `gh workflow run android.yml --ref main`; para reintentar la publicación, `gh workflow run android-release.yml --ref main`.

El mapa se incluye en el APK. Para regenerarlo desde los datos públicos de Natural Earth, instala `numpy` y `shapely==2.1.2` en un entorno local y ejecuta `python android/tools/build_map.py data/natural-earth`. El script comprueba cada descarga y no necesita acceso a la biblioteca.

<a name="android-ci-signing"></a>

Conserva la clave de firma para las actualizaciones. Si configuras la firma de GitHub por primera vez, usa un almacén PKCS#12 con alias `chromantis-test` y la misma contraseña para el almacén y la clave. En GitHub Actions, define los secretos `ANDROID_TEST_KEYSTORE_BASE64` y `ANDROID_TEST_KEYSTORE_PASSWORD`, y la variable `ANDROID_TEST_CERT_SHA256` con la huella del certificado en minúsculas y sin dos puntos.

**Documentación.** Usa Node.js 24.22.0 o posterior. Las guías se editan en [`docs/src/content/docs/es/`](docs/src/content/docs/es/). Consulta los [requisitos y pasos de publicación](docs/src/content/docs/es/reference/contributing.md).

```bash
npm --prefix docs ci
npm --prefix docs run dev
npm --prefix docs run check
```

**Catalogación opcional.** Ejecuta `python scripts/folder_curation_mcp.py --help` y consulta la [guía de MCP](docs/src/content/docs/es/reference/mcp.md) para simular la clasificación de álbumes o etiquetar fotos con un modelo local. Para contrastar fotos ambiguas con dos modelos, usa `python scripts/catalogue_images.py --server-argv-json PRIVADO/visual.json --review-ambiguous` con el mismo modo en el servidor. Conserva las correcciones manuales.

Las guías locales [`chromantis-photo-ux`](.opencode/skills/chromantis-photo-ux/SKILL.md) y [`chromantis-guest-journey`](.opencode/skills/chromantis-guest-journey/SKILL.md) cubren la búsqueda y el recorrido de un invitado.
