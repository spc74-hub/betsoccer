# Changelog

## 2026-12-12 (2)
- **feat(forecast):** pronosticador **solo para el administrador**. En "Partidos", cada tarjeta muestra el marcador final y el del descanso que maximizan los **puntos esperados** con nuestras reglas, dos alternativas de cada uno, probabilidades 1X2 y goles esperados; el boton "Usar" rellena los marcadores sin guardar. El resto de jugadores no ve el panel y `GET /api/forecast` les devuelve 403. Nuevos: `backend/app/services/forecast_model.py`, `backend/app/services/forecast.py`, `backend/app/routers/forecast.py`, `backend/tests/`, `backend/scripts/backtest_forecast.py`. Modificados: `backend/app/main.py`, `src/components/MatchCard.tsx`, `src/app/(protected)/matches/page.tsx`, `src/types/index.ts`.
- **Como funciona:** las cuotas medias del mercado (1X2 y mas/menos de 2,5 goles) se convierten en goles esperados de cada equipo; con ellos se monta la matriz de marcadores con la correccion de Dixon-Coles y otra para el descanso, ambas ajustadas a 5 temporadas reales de LaLiga (1.672 partidos: el 45 % de los goles del local y el 42 % de los del visitante caen antes del descanso). Sin cuotas, los goles esperados salen de fuerzas de ataque/defensa por equipo con decaimiento temporal (error medio frente al mercado: 0,13 goles).
- **Fuente:** football-data.co.uk, CSV publicos sin clave ni cuota, verificados descargando los ficheros reales. Cache en `api_cache` (temporadas cerradas congeladas). Descartado ClubElo: solo sirve por HTTP plano.
- **Backtest fuera de muestra** (partidos de RM y Barça en Liga, reglas actuales, puntos por partido): 2023/24 modelo 2,74 · 2024/25 2,36 · 2025/26 2,82 · 2026/27 (31 partidos) 2,35. Media de los 253 partidos: **modelo 2,60**, frente a 2,52 de poner siempre 2-1 (1-0 al descanso) a favor del favorito y 2,49 de poner siempre 1-0 (0-0). Gana siempre al "marcador mas probable" pero **no a todas las estrategias fijas todas las temporadas** (en 2023/24 el 1-0 fijo saco 2,96): la ventaja es pequeña y solo se nota a lo largo de muchos partidos.
- **Limitaciones:** en Champions no hay cuotas ni historico, asi que la sugerencia es una estimacion generica marcada como de confianza baja. Copa del Rey no entra en la app.

## 2026-12-12
- **fix(jornada):** el desglose por categorias de la pagina Jornada llevaba escritos a mano los valores antiguos (**HT «+2»** y **DIF «+3»**), asi que en los partidos posteriores al 25/08/2026 enseñaba el reparto viejo aunque la puntuacion guardada y el total de la tarjeta eran correctos. Ahora pinta el valor real guardado en `points_halftime` y `points_difference`, que ya sale bien para partidos de antes y de despues del cambio.
- **chore:** eliminada `calculatePoints` de `src/lib/utils.ts` (codigo muerto del sistema original de 1 punto por exacto, nadie la llamaba), corregidos los comentarios de `src/types/index.ts` y reescrito el `README.md`, que seguia describiendo Supabase, Railway y «+1 por acierto exacto».

## 2026-08-29
- **fix(pwa):** el icono no aparecia al añadir la app a la pantalla de inicio. El unico `apple-touch-icon` declarado era `/icon.svg`, y **iOS no acepta SVG** para el icono de inicio: solo PNG, y en 180x180 (iPhone), 167x167 (iPad Pro) o 152x152 (iPad retina). Rasterizados los tres tamaños desde el SVG + fallback `/apple-touch-icon.png` en la raiz.

## 2026-08-24
- **feat(points):** intercambiados los puntos de **acertar el descanso (+2 -> +3)** y **acertar la diferencia de goles (+3 -> +2)**. El maximo por partido sigue siendo 10. Aplica **desde el partido del 26/08/2026** (Real Madrid - Real Sociedad); todo lo jugado antes conserva su puntuacion.
- **feat(points):** el reparto deja de ser una constante global y pasa a elegirse por la **fecha del partido** (`SCORING_V2_FROM` en `services/points.py`). Es lo que hace posible cambiar las reglas sin reescribir la historia: `POST /api/admin/recalculate-points` recalcula todas las predicciones de todos los partidos terminados desde cero, asi que con constantes globales la primera pulsacion habria cambiado puntos ya obtenidos y clasificaciones de temporadas cerradas. **Verificado con un simulacro contra la BD de produccion: 273 predicciones, 0 cambios.**
- **feat(ui):** el panel de reglas de Clasificacion muestra el nuevo reparto y un aviso del cambio; el desglose por barras de `MatchCard` usa el maximo que corresponda a la fecha de cada partido (un +2 al descanso en un partido viejo no debe pintarse como si le faltara un punto).

## 2026-08-23 (3)
- **feat(castellon):** la clasificacion muestra el escudo de cada uno de los 22 equipos, no solo el nombre. Salen del calendario de Marca que ya se descarga, asi que **no cuestan ninguna llamada adicional**. La API no publica escudos en su endpoint de clasificacion.
- **feat(castellon):** emparejador de nombres de club entre las dos fuentes (`marca_calendar.match_crest`). Escriben distinto — "Sporting Gijon"/"Sporting", "Celta Fortuna"/"Celta de Vigo B", "AD Ceuta FC"/"Ceuta" — y se comparan por tokens en tres pasadas de menos a mas permisiva, ignorando acentos y sufijos de club. Verificado: casa **22 de 22**.
- **fix(castellon):** las caches escritas antes de este cambio (calendario sin escudos, tabla sin la columna) se detectan y se rehacen solas, en vez de esperar a que caduquen dentro de una semana.

## 2026-08-23 (2)
- **feat(castellon):** el calendario pasa a leerse de la pagina publica de Marca (`services/marca_calendar.py`) en vez de preguntarle a la API fecha por fecha. Una sola peticion, que **no gasta cuota de RapidAPI**, trae la **temporada completa** (42 partidos) con escudos de los 22 equipos. La API queda para lo que hace bien: resultados y clasificacion. Consumo estimado: de **~35 a ~10 llamadas/mes**, y el calendario pasa de 17 dias vista a la temporada entera.
- **feat(castellon):** conociendo el calendario, la API solo se llama para partidos ya jugados sin marcador — una llamada por jornada en lugar de escanear 28 fechas a ciegas. La clasificacion solo se refresca **si se ha jugado algo** desde la ultima vez (antes, cada 84 h pasara lo que pasara); el TTL sube a 7 dias como red de seguridad.
- **feat(castellon):** la vista muestra escudos, la temporada completa plegable y avisa con **"hora por confirmar"** en los partidos cuyo horario LaLiga aun no ha fijado (38 de 42 al arrancar la temporada figuran con un relleno de domingo a las 18:00). Enseñar ese 18:00 como firme seria mentir.
- **fix(castellon):** **Marca escribe la hora de Madrid con sufijo `Z`**, que significa UTC. El partido del 23/08 figura como `19:00Z` cuando su hora UTC real es 17:00, contrastado con la API. Se interpreta como `Europe/Madrid` y se convierte; sin eso, **todos** los horarios saldrian dos horas tarde.
- **fix(castellon):** si Marca no responde o cambia el HTML, el parseo devuelve None y se sigue con el metodo antiguo de escanear fechas contra la API. Verificado con Marca caida, con y sin calendario cacheado: la pagina nunca se queda en blanco.

## 2026-08-23
- **feat(castellon):** nueva seccion `/castellon` con proximos partidos, ultimos resultados y clasificacion completa de LaLiga Hypermotion, **visible solo para el usuario administrador** y **totalmente separada de las apuestas**: no toca `matches`, `predictions` ni `points`, y no persiste partidos en la tabla de la competicion (su `external_id` es de football-data.org y mezclar fuentes provocaria colisiones en el calculo de puntos). Nuevos ficheros: `backend/app/services/castellon.py`, `backend/app/routers/castellon.py`, `src/app/(protected)/castellon/page.tsx`. Modificados: `backend/app/main.py`, `backend/app/config.py`, `backend/app/models/models.py` (tabla `api_cache`), `backend/app/schemas.py` y `backend/app/routers/auth.py` (`is_admin`), `src/components/Navbar.tsx`, `src/types/index.ts`.
- **feat(auth):** `UserOut` incorpora `is_admin`, calculado comparando el email con `ADMIN_EMAIL` igual que `require_admin` (la app sigue sin tabla de roles). Lo devuelven `/api/auth/login`, `/api/auth/cf-access` y `/api/auth/me`; el Navbar lo consulta para decidir si pinta el enlace de Castellon.
- **feat(cache):** nueva tabla `api_cache` (clave, payload JSONB, fecha) usada como cache de APIs externas y como contador mensual de consumo. Esta en BD a proposito: en memoria se perderia en cada reinicio y en disco en cada deploy, y con una cuota de 100 peticiones **al mes** perder la cache es perder cuota real.
- **fix(config/prod):** `ADMIN_EMAIL` **no estaba definida** en el `.env` del VPS, asi que `require_admin` comparaba contra el valor por defecto de `config.py` (`admin@example.com`) y **no coincidia con ningun usuario**. Efecto: la seccion del Castellon devolvia 403 al propio administrador y, sobre todo, **`POST /api/admin/recalculate-points` llevaba inservible en produccion desde que existe** — fallo preexistente que esta seccion saco a la luz. Anadida `ADMIN_EMAIL` al `.env` y recreado el contenedor (`up -d --force-recreate`: un `restart` no relee el `env_file`).
- **fix(castellon):** el contador de cuota se sincroniza con la cabecera `X-RateLimit-Requests-Remaining` de cada respuesta en vez de contar por su cuenta. La ventana de RapidAPI **no es el mes natural** (se renueva a los 31 dias de la suscripcion), asi que un contador propio que se reinicia el dia 1 habria creido tener cuota disponible y se habria comido 429 reales. Contar a mano queda solo como respaldo si la cabecera falta.
- **fix(laliga):** retirado el parametro `division=segunda` de `GET /api/laliga` y la constante `SEGUNDA: "SD"`. Era codigo muerto que el frontend nunca llamaba y que **habria devuelto 403 al primer clic**: Segunda Division no esta incluida en el plan gratuito de football-data.org (verificado el 2026-08-23 contra la key real de produccion).

## 2026-08-15 (3)
- **feat(stats):** nueva pagina `/stats` con estadisticas de la liga de apuestas alimentada 100% desde BD propia (sin API externa). Cuatro bloques: (1) Tu rendimiento — puntos totales, media, precision, plenos, pronosticos en blanco, rachas y desglose por categoria con grafica de puntos acumulados; (2) Cara a cara — duelos ganados vs otros jugadores en partidos compartidos, empates y grafica de diferencia acumulada; (3) Tus manias — marcador favorito, error medio en goles, porcentajes de acierto (1X2 y descanso), optimismo vs conservadurismo, y en que equipos puntuas mas; (4) Palmares y records — temporadas ganadas, mejor pronostico historico, mejor dia, partidos mas traicioneros y mas cantados, listado de temporadas. Endpoint `GET /api/stats?season_id=<uuid opcional>` con selector de temporada en la vista. Nuevos ficheros: `backend/app/services/stats.py`, `backend/app/routers/stats.py`, `src/app/(protected)/stats/page.tsx`. Modificados: `backend/app/main.py` (registra router), `src/components/Navbar.tsx` (entra en menu), `src/types/index.ts` (tipos StatsPayload). Graficas SVG inline, sin libreria nueva.
- **fix(predictions):** el selector de jugador de la pagina "Partidos" ya no permite editar los
  pronosticos de otro. Antes la UI decia "Estas editando los pronosticos de X" y enviaba
  `user_id` en el POST, pero el backend ignora ese campo y siempre guarda para el usuario
  autenticado — asi que al "editar los de X" en realidad **sobrescribias los tuyos** sin
  ningun aviso. Ahora al seleccionar a otro jugador la tarjeta pasa a solo lectura
  (`readOnly` en `MatchCard`), el guardado esta bloqueado en cliente, y se distingue
  "Sin pronostico" de un 0-0 real. Ver los del rival sigue funcionando, que era la intencion.
- **chore(cron):** creado el cron de sincronizacion de LaLiga/Champions en el VPS
  (`/usr/local/bin/betsoccer-sync.sh`, cada 30 min entre 10:00-23:00 UTC + catch-up a las 08:00),
  que sustituye al del Mundial retirado hoy. Sin el, la app se quedaba sin ninguna
  sincronizacion automatica justo cuando arranca LaLiga 2026/27.

## 2026-08-15
- **chore(seasons):** cierre de temporada "Mundial 2026" (activa 2026-06-13, cerrada 2026-08-15 tras el torneo). Ganador: sergio.porcar con 212 puntos.
- **chore(seasons):** creacion y activacion de nueva temporada "Temporada 2026/27" con clasificacion a cero, start date 2026-08-15. LaLiga 2026/27 comienza el 2026-08-16 (proximos partidos del Real Madrid y Barcelona se sincronizaran en la nueva temporada).
- **chore(cron):** cron de sincronizacion del Mundial eliminado del crontab de root en el VPS (lineas `*/30 0-5,16-23 * * *` y `0 14 * * *`). El Mundial termino el 2026-07-19, asi que la sincronizacion automatica ya no es necesaria. Archivos retirados: script movido a `/root/betsoccer-sync-worldcup.sh.retired`, log comprimido `/var/log/betsoccer-wc-sync.log.gz`. El endpoint `POST /api/sync/worldcup` sigue disponible en el backend para lanzamiento manual si es necesario.

## 2026-08-12
- **fix(auth):** el JWKS de Cloudflare ya no se cachea para siempre. Se descargaba una vez al arrancar el proceso y no se refrescaba nunca, así que en cuanto Cloudflare rotaba sus claves de firma el auto-login dejaba de funcionar: pasabas el OTP y la app te pedía usuario y contraseña. Ahora la caché caduca a la hora y, ante un fallo de verificación, se reintenta una vez con las claves recién descargadas — de modo que una rotación se absorbe al instante. Arreglado desde el chat de infra por ser un defecto transversal a 9 apps; contexto en `spcapps-infra/docs/PATTERNS.md`.

## 2026-06-23 — Cloudflare Access + auto-login (sin contraseña)
- **feat(auth):** betsoccer pasa a **Cloudflare Access + código por email**, también para usuarios externos. Nuevo endpoint `POST /api/auth/cf-access` que canjea la identidad ya validada por Cloudflare por una sesión de betsoccer (busca al usuario por email, sin contraseña). Valida el JWT firmado `Cf-Access-Jwt-Assertion` contra las claves del equipo + `CF_ACCESS_AUD`. La recuperación pasa a ser automática (el buzón de email del usuario), eliminando el reset manual por consola.
- **feat(frontend):** la página de login intenta el auto-login de Cloudflare al cargar (fetch crudo para no entrar en bucle con el redirect de 401); si pasa Access, entra directo a `/matches`. Si no, muestra el login normal.
- **chore:** nueva config `CF_ACCESS_TEAM_DOMAIN` / `CF_ACCESS_AUD`. El hardening previo se mantiene como defensa en profundidad. Nota Cloudflare: bypass para `/api/sync` (sincronización con `SYNC_API_SECRET`) y la Access App con sólo "One-time PIN" (sin Google).

## 2026-06-23 — Hardening de seguridad de auth
- **fix(seguridad):** `change-password` ahora **exige la contraseña actual** (antes solo pedía la nueva → una sesión robada podía cambiarla). Formulario `reset-password` actualizado con el campo "contraseña actual".
- **fix(seguridad):** `POST /api/predictions` ya **no acepta `user_id` en el body** — la predicción se guarda siempre para el usuario autenticado (antes se podía apostar en nombre de otro). Quitado `user_id` de `PredictionCreate`.
- **fix(seguridad):** endpoints de **admin protegidos por `require_admin`** (admin = el email de `ADMIN_EMAIL`); antes cualquier usuario logueado podía llamarlos (p.ej. recalcular puntos).
- **fix(seguridad):** **fail-closed de secretos** — la app no arranca si `JWT_SECRET`/`ADMIN_PASSWORD` siguen con el valor débil por defecto (`change-me`/`changeme`). Producción debe definir valores fuertes en el `.env`.
- **feat:** reset de contraseña por consola (break-glass / reset admin de cualquier usuario, sin email): `docker exec betsoccer-backend python -m app.set_password <email> <nueva_pass>`.

## 2026-06-14
- **fix:** El boton de sincronizar manual en Jornada ahora sincroniza tambien el Mundial (/api/sync/worldcup), antes solo sincronizaba liga y los partidos del Mundial acabados seguian apareciendo como LIVE
- **fix:** Reintentos (3x con backoff) en las llamadas a football-data.org para tolerar cortes de conexion intermitentes que hacian perder actualizaciones de estado/resultado
- **fix:** Sync de liga reescrito para usar endpoints de competicion en vez de /teams/{id}/matches (restringido en tier gratuito, daba 403). Ahora cubre LaLiga + Champions League filtrando por equipo
- **note:** La Copa del Rey no esta disponible en el tier gratuito de football-data.org, sus partidos no se sincronizan

## 2026-06-13
- **feat:** Endpoint POST /api/sync/worldcup para sincronizar partidos del Mundial (FIFA World Cup) desde football-data.org, reusando upsert + calculo de puntos del sync de liga
- **feat:** Soporte del Mundial como Season independiente (clasificacion separada por season_id)
- **feat:** Auth de sync por SYNC_API_SECRET ademas de JWT (require_sync_auth) para permitir crons desatendidos en /api/sync y /api/sync/worldcup
- **fix:** Cablear SYNC_API_SECRET que estaba definido pero sin usar (_verify_secret era codigo muerto)

## 2026-05-17
- **fix:** Incluir `kickoff_utc` en la comparacion del sync para que actualice horarios TBD cuando football-data.org los confirma (los partidos sin hora se sincronizaban a 00:00 UTC y quedaban bloqueados antes de jugarse)
- **fix:** Parsear `kickoff_utc` de string ISO a `datetime` antes de guardar (asyncpg requiere objetos datetime, el sync fallaba silenciosamente)

## 2026-04-12
- **refactor:** Migracion completa de Supabase a PostgreSQL self-hosted con FastAPI + SQLAlchemy
- **refactor:** Nuevo backend Python con endpoints REST que reemplazan las API routes de Next.js + Supabase
- **refactor:** Eliminacion de scripts legacy que referenciaban Supabase
- **fix:** Coalesce de campos undefined a null para campos de puntos en TypeScript
- **feat:** Docker Compose con containers frontend + backend en red spcapps-network
- **feat:** Deploy en VPS Hostinger (betsoccer.spcapps.com) via Cloudflare Tunnel

## 2026-02-17
- **fix:** Asignar season_id activo explicitamente al guardar predicciones

## 2026-01-26
- **feat:** Desglose de puntos en clasificacion (expandible por jugador con barras de progreso)
- **feat:** Lista de partidos individuales en desglose de puntos
- **fix:** Filtrar partidos por temporada activa en desglose

## 2026-01-25
- **feat:** Historial de temporadas expandible con clasificaciones finales
- **feat:** Mostrar predicciones detalladas de todos los jugadores en historial
- **feat:** Mejoras en manejo de errores de sincronizacion
- **feat:** Scripts de analisis de datos

## 2026-01-22
- **fix:** Sincronizar marcadores de primer tiempo y mostrar desglose detallado de puntos

## 2026-01-05
- **feat:** Nuevo sistema de puntuacion acumulativo (max 10 pts: +1 ganador, +2 HT, +3 diferencia, +4 exacto)
- **feat:** Sistema de temporadas con historial y ganadores
- **feat:** Explicacion del sistema de puntuacion en la UI
- **feat:** Mostrar marcadores de primer tiempo en tarjetas de partido

## 2025-12-21
- **feat:** Mostrar nombres de ganadores en pagina Historial
- **feat:** Boton de sincronizacion manual + mostrar resultados de predicciones

## 2025-12-19
- **feat:** Pagina LaLiga con partidos y clasificacion completa
- **feat:** Separar partidos proximos y jugados en vista LaLiga
- **feat:** Jornada como vista por defecto
- **fix:** Eliminar Segunda Division (no disponible en tier gratuito de la API)

## 2025-12-18
- **feat:** Vista Jornada con comparativa side-by-side de predicciones de todos los jugadores
- **feat:** Login con email/password (ademas de magic link)
- **feat:** Soporte PWA con icono de balon naranja
- **feat:** Recuperacion de contrasena
- **fix:** Sincronizar estado de MatchCard al cambiar de usuario
- **fix:** Redirect de auth callback a URL de produccion
- **fix:** Usar img tags en vez de Next.js Image para logos SVG
- **fix:** Usar Node.js 20 para deploy en Railway
- **feat:** Commit inicial de la aplicacion BetSoccer
