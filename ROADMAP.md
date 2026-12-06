# Hoja de ruta

## 0.2: cuentas y repositorio experimental

- [x] Autorización de dispositivo AllDebrid, Real-Debrid y Trakt; estado de cuenta y lectura de lista pendiente Trakt.
- [x] Configuración de Client ID propio de Trakt; sin secretos de aplicaciones ajenas.
- [x] Logo oficial de TMDB y aviso en créditos; falta comprobarlos visualmente en Kodi.
- [x] Índice de repositorio Kodi, checksum, ZIP de instalación y generador.
- [ ] Probar autenticación, renovación y cancelación con cuentas reales; Trakt necesita aplicación registrada y Client ID.
- [ ] Probar instalación/actualización en Kodi y Fire TV Cube, apariencia del logo, mando y reproducción de biblioteca.
- [x] Resolver enlaces autorizados introducidos manualmente con Debrid y preparar sincronización de Trakt con activación opcional.
- [ ] Validar Debrid, scrobbling y reanudación con cuentas reales y Fire TV.
- [ ] Añadir búsqueda automática mediante proveedores autorizados concretos y sondeo de enlaces retrasados.

## Siguiente etapa

- [ ] Temporadas y episodios, asociación por ID, historial real de reproducción y progreso.
- [ ] Comparación de rendimiento con Alfa en el mismo hardware y fuentes; RSS Android y pruebas de carga sostenida.
- [ ] Aislar proveedores no cooperativos entre invocaciones; consolidar caché y recuperación de errores.
- [ ] Mejorar la visualización progresiva, accesibilidad y experiencia de mando.

## 0.3: navegación por categorías

- [x] Películas, series, dibujos/animación y anime, con paginación TMDB y biblioteca local sin clave.
- [x] Acceso a episodios de series indexadas localmente.
- [ ] Validar en Kodi y Fire TV con biblioteca real. Prueba local de API completada con una clave temporal; sustituirla por una credencial propia antes de publicar.
- [ ] Valorar una credencial TMDB propia del proyecto para evitar configuración individual, de acuerdo con sus términos.
- [ ] Clasificación más fiable y subcategorías de largometrajes de animación y anime.

- [x] Permitir un ZIP privado opcional con clave propia mediante configuración local excluida de Git.
- [x] Validar la clave propia con consultas reales a TMDB.
- [ ] Probar el ZIP privado en Kodi y Fire TV.

## 0.4: experiencia de reproducción

- [x] Fichas TMDB, temporadas, episodios y búsqueda local por título/número.
- [x] Resolver manualmente enlaces autorizados con AllDebrid o Real-Debrid.
- [x] Lista pendiente, marcación de visto, progreso y scrobbling opcional de Trakt.
- [ ] Probar con usuarios, cuentas reales y dispositivo Fire TV; mejorar el emparejamiento local por identificador.

## 0.5: búsqueda en cuentas y navegación

- [x] Menús de populares, mejor valoradas y novedades, con películas/series de animación y anime.
- [x] Búsqueda concurrente al abrir películas y episodios en enlaces de cuentas Debrid ya vinculadas, con filtros y límites.
- [ ] Validar en Fire TV con cuentas Debrid reales, especialmente formatos y archivos múltiples.
- [ ] Explorar proveedores de enlaces autorizados adicionales; Debrid por sí solo no indexa todo Internet.
- [ ] Revisar permisos y duración del almacenamiento temporal de enlaces en propiedades de Kodi.
