# LumaCube 0.5.0 — MVP experimental

Complemento Python original para Kodi, diseñado para el mando y fuentes autorizadas. Busca en la biblioteca de vídeo indexada por Kodi y en el catálogo de TMDB. Permite reproducir archivos de la biblioteca, guardar favoritos, consultar el historial local de intentos y la lista pendiente de Trakt. Las cuentas AllDebrid y Real-Debrid pueden vincularse por PIN y resolver enlaces autorizados introducidos por el usuario.

## Instalar mediante repositorio en Kodi

1. En Kodi abre **Ajustes → Sistema → Complementos** y permite **Orígenes desconocidos** para instalar repositorios externos.
2. En **Ajustes → Gestor de archivos → Añadir fuente**, escribe `https://dcormar.github.io/lumacube/` y ponle el nombre `LumaCube`.
3. Vuelve a **Complementos → Instalar desde archivo ZIP**, entra en `LumaCube` y elige `repository.lumacube-0.2.0.zip`.
4. Ve a **Instalar desde repositorio → LumaCube Repository → Complementos de vídeo → LumaCube → Instalar**. El repositorio permite que Kodi encuentre actualizaciones cuando se publiquen versiones posteriores.
5. Abre LumaCube desde **Complementos de vídeo** y entra en **Cuentas y servicios** para vincular cada cuenta. Aparecerá una web y un código; autorízalo desde otro dispositivo. El proceso se cancela con Atrás.

La ubicación y nombres pueden variar ligeramente según la versión y el idioma de Kodi. Alternativa: en la misma fuente, instalar directamente `plugin.video.lumacube-0.5.0.zip` desde **Instalar desde archivo ZIP**. El ZIP del repositorio permite gestionar actualizaciones futuras. No se ha comprobado todavía con Kodi real o Fire TV Cube.

### Cuentas

- **AllDebrid:** PIN de corta duración. **Real-Debrid:** autorización de dispositivo con el ID oficial para aplicaciones abiertas, que genera credenciales particulares para cada usuario.
- **Trakt:** el propietario debe registrar su propia aplicación en <https://app.trakt.tv/oauth/applications> registrando `https://dcormar.github.io/lumacube/` como Redirect URI, e introducir su **Client ID** en LumaCube → Ajustes → Cuentas. Después se muestra el código de dispositivo. El ID de otra aplicación no se reutiliza. No se incluye ningún secreto de aplicación en el repositorio. La API y el flujo de dispositivo necesitan validación con una aplicación y cuenta reales; si el servicio impone requisitos adicionales, deberán adaptarse.
- Los tokens y credenciales se guardan en `accounts.json` dentro del perfil privado del addon, con permisos `0600` cuando los permite el sistema. No se cifran y no van en los logs ni en GitHub. **Desconectar de este dispositivo** elimina las credenciales locales, no revoca la autorización en la web del servicio.
- Trakt permite ver y modificar la lista pendiente, marcar películas o episodios como vistos y consultar el progreso. Para activar el envío automático de reproducción, habilita **Sincronizar reproducción con Trakt** en Ajustes; está desactivado por defecto y solo sigue reproducciones iniciadas desde fichas compatibles de LumaCube. Falta validar con cuenta real.

### Navegación por categorías

El menú principal ofrece **Películas**, **Series**, **Dibujos y animación** y **Anime**. Con una clave TMDB, cada sección ofrece populares, mejor valoradas y novedades con páginas. Dibujos y Anime separan películas de series. Anime combina animación y origen japonés. Es una aproximación de metadatos: no equivale a manga impreso y puede haber omisiones. Las categorías pueden solaparse y las animaciones no son necesariamente infantiles.

Sin clave TMDB se consulta la biblioteca ya indexada de Kodi. Las películas y series se pueden abrir desde ella; Dibujos usa las etiquetas de género de esa biblioteca, mientras Anime solo incluye títulos etiquetados con el género «anime». Las etiquetas y la cobertura dependen de la biblioteca. Las series locales abren su lista de hasta 500 episodios. El catálogo local muestra hasta 100 registros por página. También hay categorías de películas de animación y anime, basadas en etiquetas locales cuando no hay TMDB.

TMDB exige identificar las consultas mediante una clave o token de aplicación. Esta versión no incorpora credenciales propias y por eso pide una clave v3 personal para sus listados en línea. Una futura versión podría usar una clave del propio proyecto, respetando las condiciones de TMDB; la clave identifica la aplicación y no permite reproducir las películas. El ZIP público no usa credenciales de otros complementos. Existe además un ZIP privado temporal de prueba en `dist` con la clave publicada en Alfa, generado a petición del usuario; no debe compartirse ni publicarse.

### Catálogo y biblioteca

Para la biblioteca, indexa primero películas y series en Kodi. Las rutas de red son reproducibles si Kodi tiene acceso a ellas. Las fichas TMDB permiten abrir temporadas y episodios; para archivos locales se compara el título y, en episodios, temporada y número. La coincidencia de nombres no es perfecta. TMDB proporciona metadatos, no licencias de reproducción. Para activar el catálogo introduce tu propia clave API v3 en Ajustes; permanece en el perfil de Kodi sin cifrar. Revisa las condiciones de TMDB, especialmente si el uso es comercial.

El aviso y el logo oficial aprobado de TMDB se encuentran en **Acerca de y créditos**. El logo es marca de TMDB y no forma parte de la licencia MIT del código.

## Desarrollo

```sh
python3 scripts/build_repository.py
python3 -m unittest discover -s tests -v
```

`scripts/build_repository.py` genera el ZIP del addon, `addons.xml`, su checksum y el ZIP del repositorio. Al publicar una versión, incrementar la versión del addon y ejecutar el generador. `./scripts/adb-install.sh` copia el ZIP del addon a Download mediante ADB; `./scripts/adb-debug.sh` muestra el log de Kodi. No se incluyen credenciales. Consulte [arquitectura](ARCHITECTURE.md), [plan](ROADMAP.md) y [progreso](PROGRESS.md).

Objetivo de compatibilidad: Kodi 20/21 y Fire TV Cube, sin certificación ni pruebas físicas todavía. Una cancelación no puede terminar a la fuerza un hilo Python no cooperativo; Kodi y cada skin determinan cuándo se muestran resultados progresivos.

This product uses the TMDB API but is not endorsed or certified by TMDB. <https://www.themoviedb.org>

### Paquete privado con clave propia

El archivo local `config.local.json` (ignorado por Git) contiene un objeto `{"tmdb_api_key": "..."}` con una clave API v3. El ejemplo sin datos está en `config.example.json`. Ejecuta `python3 scripts/build.py --config config.local.json` para generar un ZIP `-PRIVADO` con la clave incorporada. La configuración manual de Kodi prevalece sobre la incluida. La clave queda legible dentro de ese ZIP y en el dispositivo: no lo subas a GitHub ni lo compartas. La compilación normal y `scripts/build_repository.py` no incluyen el archivo privado.

### Fichas y reproducción

Entra en una película o episodio para ver información, buscar coincidencias en la biblioteca de Kodi, gestionar la lista pendiente de Trakt o marcarlo como visto. Las series muestran sus temporadas y episodios. La ficha de una película o episodio también permite **Reproducir enlace autorizado con Debrid**: elige una cuenta vinculada, introduce un enlace HTTP/HTTPS al que tengas acceso y LumaCube solicita al servicio que lo resuelva. Al abrir una película o episodio, el complemento busca coincidencias en las cuentas vinculadas: descargas y torrents de un solo archivo en Real-Debrid, enlaces guardados y archivos de magnets listos en AllDebrid. Muestra los nombres para que elijas y luego resuelve el enlace. La coincidencia usa título y, para episodios, temporada y número; puede fallar con nombres distintos. Se consultan como máximo 100 descargas/torrents de Real-Debrid y 5 detalles coincidentes por proveedor. No consulta índices externos ni encuentra material que no esté ya en esas cuentas. Los enlaces retrasados de AllDebrid se indican como pendientes, sin sondeo automático.

**Continuar viendo (Trakt)** muestra el progreso facilitado por Trakt. Cuando se encuentra un archivo compatible y Kodi informa de la duración, intenta reanudarlo. La sincronización automática necesita que Trakt esté vinculado y el ajuste activado. No se han probado estos flujos con cuentas reales ni en un Fire TV; no se garantiza que todos los anfitriones o formatos funcionen.

### Si Kodi pide la clave TMDB

La clave de `config.local.json` está solo en el ordenador: la versión pública del repositorio no la incluye. En el Fire TV, entra en **LumaCube → Ajustes → Catálogo → Clave API de TMDB**, introduce tu clave v3 y guarda. Alternativamente instala el ZIP privado generado en el ordenador con `python3 scripts/build.py --config config.local.json`; este sí contiene la clave y no debe publicarse. Tras cambiar ajustes, vuelve a abrir el addon.

En los resultados Debrid, la versión 0.5.1 muestra etiquetas de resolución e idioma cuando aparecen expresamente en el nombre del archivo. Son indicios del nombre, no una comprobación de las pistas reales. La integración con los catálogos externos de Alfa y Palantir sigue pendiente.

La compatibilidad Debrid de un canal externo depende de cada enlace y de los servicios disponibles en la cuenta. LumaCube aún no consulta canales de Alfa ni filtra sus enlaces.

Hay un filtro experimental de hosts Debrid probado con respuestas simuladas; todavía no está conectado a la búsqueda ni habilita proveedores adicionales.

Se ha investigado un puente con Alfa, pero se ha retirado de la interfaz tras observar que las consultas paralelas podían dejar Kodi sin respuesta. La integración con Alfa y Palantir aún no está disponible.

## Mejora directa de Alfa

La nueva línea de trabajo se encuentra en `alfa-optimizado/README-PRUEBAS.md`. Es un derivado GPL-3.0 y su ZIP de prueba conserva el identificador de Alfa, por lo que sustituiría la instalación existente. LumaCube permanece como referencia.
