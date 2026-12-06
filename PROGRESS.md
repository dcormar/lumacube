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

## 0.3.0 preparada localmente

El menú incorpora Películas, Series, Dibujos y animación y Anime. Sin TMDB usa la biblioteca de Kodi y etiquetas locales; con clave consulta catálogos paginados. Se puede acceder a episodios de las series indexadas localmente. Anime se aproxima por animación japonesa en TMDB y por género «anime» en la biblioteca local. El código y ZIP se han generado localmente; falta probar la interfaz en Kodi. La clave propia del usuario ha funcionado en consultas reales a las cuatro categorías. La reproducción y las integraciones debrid siguen con las limitaciones de 0.2.

## Prueba de catálogo y Palantir 3

Ejecutada una prueba puntual de la versión 0.3 contra TMDB usando la clave publicada en Alfa, a petición del usuario. Películas, series, animación y anime devolvieron 20 entradas cada una. Se generó un ZIP privado temporal en `dist` con esa clave para probar el comportamiento en Kodi; no está versionado ni publicado y no es una credencial propia del proyecto.

Se encontró `Palantiraddon/Repo`, que distribuye Palantir 3.2.0 de 2024: incluye un texto GPL v2 y archivos ofuscados. No se detectaron referencias literales a TMDB en la inspección estática, lo cual no prueba qué servicio utiliza; no se ejecutó el ZIP ni se copió código o recursos. Se desconoce la autenticidad del repositorio y si es la versión actual.

## Configuración propia para pruebas

Preparado empaquetado privado opcional desde `config.local.json`, excluido de Git, con prioridad para la clave configurada en Kodi. La compilación pública no incorpora este archivo. Pruebas automáticas verifican separación, prioridad, validación y permisos; la clave propia del usuario se ha verificado con consultas reales y sigue pendiente probar en el dispositivo.

## Validación antes de publicar 0.3

La clave propia configurada localmente respondió con 20 resultados en cada una de las cuatro categorías. El paquete público no la incorpora; el ZIP privado para el usuario sí. Pasan 26 pruebas automatizadas; la ejecución en Kodi/Fire TV sigue pendiente.

## 0.4.0

Implementadas fichas TMDB, temporadas y episodios, emparejamiento local, resolución manual de enlaces autorizados con AllDebrid/Real-Debrid y acciones Trakt (lista pendiente, visto y continuar). Añadido servicio con scrobbling opcional desactivado por defecto y reanudación cuando Kodi comunica la duración. Pruebas: 36 automatizadas y consultas reales de TMDB con clave propia; las API de Debrid/Trakt y callbacks Kodi se prueban con simuladores, no con cuentas reales ni con el Fire TV. No se incluyen proveedores que encuentren enlaces externos automáticamente.

## Acceso directo al ZIP de 0.4

La fuente HTTP muestra ahora el ZIP del repositorio y el ZIP público del addon directamente. El índice usa enlaces cuyo texto coincide con la ruta, como exige el explorador HTTP de Kodi. La prueba automatizada valida ambos archivos. El paquete público no incluye la clave privada de TMDB.

## 0.5.0

Se ha preparado navegación por secciones de películas, series, dibujos y anime con populares, mejor valoradas y novedades. Con la clave TMDB local se han comprobado las 18 combinaciones en la API real: todas devolvieron 20 resultados. Las fichas de películas y episodios buscan en paralelo enlaces y archivos ya presentes en las cuentas Debrid vinculadas; no se consultan índices externos ni se incorporan contenidos. Pruebas simuladas cubren ambos servicios, cancelación, correspondencia por episodio y exclusión de torrents ambiguos. Falta validar en Kodi y con las cuentas reales. La clave personal debe configurarse en Kodi para el ZIP público o usar el ZIP privado local.
