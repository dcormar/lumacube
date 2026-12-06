# Progreso — 0.2.0

Creado flujo de vinculación por código para AllDebrid, Real-Debrid y Trakt. El usuario ve la URL y el código, autoriza desde otro dispositivo y puede cancelar; las credenciales se guardan en el perfil local, no en el código. Hay consulta del estado de las tres cuentas y lista pendiente de Trakt en modo lectura. Trakt necesita registrar una aplicación y configurar su Client ID. No se incluyen credenciales de aplicaciones ajenas.

Preparado un repositorio Kodi para GitHub, generador de índice/checksum y ZIP versionados. Incorporado logo TMDB descargado de su página oficial y aviso en créditos. Se mantiene la navegación y búsqueda original 0.1.

## Pruebas

Python local: 18 pruebas unitarias/de integración simulada, incluidas estado pendiente/cancelación, refresco, permisos de archivo, lista de Trakt y estructura del repositorio. Se ejecuta `scripts/build_repository.py` antes de las pruebas de paquete. No se han usado cuentas de usuario reales y no se ha probado GUI en Kodi. Python y servicios simulados no prueban comportamiento en Fire TV. El benchmark de la versión anterior permanece en `benchmarks/latest.json` y no compara con Alfa.

## Pendiente

No hay resolución ni reproducción de enlaces de AllDebrid/Real-Debrid; tampoco scrobbling ni sincronización de vistos de Trakt. El Client ID de Trakt debe obtenerse al registrar una aplicación; la compatibilidad completa con su API actual debe comprobarse con ella. Falta validar instalación y actualización del repositorio en Kodi/Fire TV, la pantalla de créditos y los tiempos reales. Los hilos no cooperativos pueden permanecer activos tras la cancelación. Investigación y límites adicionales en ARCHITECTURE.md.

Repositorio público creado en <https://github.com/dcormar/lumacube>, con GitHub Pages configurado en <https://dcormar.github.io/lumacube/>. Verificados por HTTP 200 la página de instalación, el ZIP del repositorio y el ZIP del complemento en el índice remoto. Esto no sustituye a una instalación real desde Kodi.

## Corrección de la fuente ZIP

Corregido el índice de GitHub Pages: Kodi exige que el texto de cada enlace del directorio HTTP coincida con su ruta; el enlace anterior tenía una subcarpeta en el href y no en el texto, por lo que Kodi lo descartaba. El generador coloca ahora el ZIP también en la raíz y enlaza su nombre exacto. Prueba automatizada añadida; falta confirmar desde el dispositivo.
