# BetSoccer — Apuestas de futbol entre amigos

## Overview

BetSoccer es una aplicacion web (PWA) privada para un grupo de amigos que permite pronosticar los resultados de los partidos del Real Madrid y FC Barcelona. Los usuarios introducen marcadores de primer tiempo y resultado final antes del inicio de cada partido, y el sistema asigna puntos segun un sistema acumulativo de hasta 10 puntos por partido. Incluye clasificacion por temporadas, historial de predicciones y consulta de resultados de LaLiga.

**No es una app de apuestas con dinero** — es puramente para competicion amistosa.

## Architecture

| Capa | Tecnologia |
|------|-----------|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| Backend | FastAPI + SQLAlchemy (async) + Pydantic Settings |
| Base de datos | PostgreSQL 16 (container compartido `spcapps-postgres`) |
| Auth | JWT (Bearer tokens), bcrypt para passwords |
| API externa | football-data.org v4 (principal) |
| Deploy | Docker Compose en VPS Hostinger |
| Dominio | betsoccer.spcapps.com (via Cloudflare Tunnel) |

**Repositorio:** `spc74-hub/betsoccer`

### Estructura del repositorio

```
betsoccer-migration/
├── backend/                 # FastAPI backend (Python 3.12)
│   ├── app/
│   │   ├── main.py          # App entry point, CORS, routers
│   │   ├── config.py        # Pydantic Settings (.env)
│   │   ├── database.py      # AsyncSession, engine, init_db
│   │   ├── auth.py          # JWT creation/validation, bcrypt
│   │   ├── schemas.py       # Pydantic request/response schemas
│   │   ├── models/models.py # SQLAlchemy models (User, Match, Prediction, Season)
│   │   ├── routers/         # Endpoints: auth, users, matches, predictions, standings, stats, sync, laliga, admin, castellon, forecast
│   │   └── services/        # football_api, points, seasons, stats
│   └── seed.py              # Seed admin user + primera temporada
├── src/                     # Next.js frontend
│   ├── app/
│   │   ├── (auth)/          # Login, reset-password (sin navbar)
│   │   └── (protected)/     # Matches, jornada, laliga, standings, stats, history (con navbar)
│   ├── components/          # MatchCard, Navbar, TeamFilter
│   ├── lib/                 # api.ts (cliente HTTP), utils, football APIs
│   ├── middleware.ts         # Redirect / → /login
│   └── types/index.ts       # TypeScript types
├── docker-compose.yml       # Frontend + backend containers
├── Dockerfile               # Frontend multi-stage build (Node 20)
└── public/                  # PWA manifest, iconos
```

## Features

### Autenticacion
- Login con email/password (JWT)
- Cambio de contrasena
- Sesion persistida en localStorage (7 dias)
- Sin registro publico — usuarios creados por admin via seed/servicio

### Predicciones (pagina "Partidos")
- Ver proximos partidos del Real Madrid y Barcelona
- Introducir pronostico de marcador: primer tiempo (HT) y resultado final (FT)
- Editar pronostico hasta que comience el partido (lockout automatico)
- Filtro por equipo (Todos / Real Madrid / Barcelona)
- Selector de usuario para **ver** los pronosticos de otros jugadores (solo lectura: cada
  jugador solo puede editar los suyos)

### Jornada
- Vista comparativa side-by-side de todos los jugadores
- Secciones: proximos partidos y ultimos resultados (7 dias)
- Desglose de puntos por categoria para partidos finalizados
- Boton de sincronizacion manual

### LaLiga
- Consulta de partidos de toda LaLiga (no solo RM/FCB)
- Clasificacion completa de la liga con estadisticas
- Filtro por nombre de equipo
- Sistema de favoritos (persistido en localStorage)
- Agrupacion por jornada/fecha

### Clasificacion
- Ranking de jugadores por puntos en la temporada activa
- Medallas (oro, plata, bronce) para top 3
- Detalle expandible por jugador: predicciones puntuadas + barras de progreso por categoria
- Estadisticas resumen: participantes, lider, precision media
- Historial de temporadas anteriores con clasificaciones finales
- Gestion de temporadas: cerrar temporada actual + crear nueva

### Historial
- Partidos finalizados con resultado real
- Pronosticos del usuario actual + puntos obtenidos
- Vista de predicciones de todos los jugadores por partido
- Filtro por equipo
- Estadisticas: partidos pronosticados, aciertos, precision

### Sincronizacion
- Endpoint POST /api/sync que obtiene partidos de football-data.org
- Actualiza/crea partidos de Real Madrid y Barcelona
- Endpoint POST /api/sync/worldcup para sincronizar partidos del Mundial (FIFA World Cup)
- Calcula puntos automaticamente cuando un partido pasa a FINISHED
- Autenticacion via JWT o SYNC_API_SECRET (para cron)

### Estadisticas
- Vista `/stats` con analisis profundo de rendimiento (BD propia, sin API externa)
- **Tu rendimiento:** puntos totales, media, precision, plenos, pronosticos en blanco, racha actual y mejor racha, desglose de puntos por categoria (ganador/descanso/diferencia/exacto) con numero de aciertos, mejor pronostico, mejor dia, grafica de puntos acumulados
- **Cara a cara:** duelos ganados por cada jugador en partidos compartidos, empates, veces que ambos clavaron el exacto, veces que ninguno puntuo, grafica de diferencia acumulada
- **Tus manias:** marcador favorito, error medio en goles, % de acierto del 1X2, % de acierto del descanso, comparativa goles pronosticados vs reales (indica si eres optimista o conservador), en que equipos puntuas mas
- **Palmares y records:** temporadas ganadas por jugador, mejor pronostico historico, mejor dia, partido mas traicionero y mas cantado, listado de temporadas
- Selector de temporada; records son historicos (todas las temporadas)
- Graficas SVG inline

### CD Castellon (solo administrador)
- Vista `/castellon` con proximos partidos, ultimos resultados y clasificacion completa de LaLiga Hypermotion
- **Solo la ve el usuario administrador** (`require_admin`); el resto del grupo ni ve el enlace ni puede llamar a los endpoints
- **Sin relacion con las apuestas:** no hay pronosticos ni puntos, y no escribe en `matches`
- Boton de refresco manual y contador de cuota de la API visible en la propia pagina

### Pronosticador (solo administrador)
- En "Partidos", cada tarjeta muestra un panel **Sugerencia** con el marcador final y el del descanso que **maximizan los puntos esperados** con nuestras reglas (no el marcador mas probable), dos alternativas de cada uno, las probabilidades 1X2 y los goles esperados. El boton **Usar** rellena los marcadores; **no guarda** nada, eso sigue haciendolo el usuario
- **Solo lo ve el administrador** (`require_admin`), igual que el Castellon. Ocultar el panel es cosmetico: quien protege es el backend
- Tres origenes, que la tarjeta indica: `cuotas` (hay cuotas del partido, lo normal en la jornada inmediata de Liga), `modelo` (Liga sin cuotas todavia: fuerzas de ataque/defensa de cada equipo) y `estimacion` (Champions o rival sin historico: confianza baja)
- **Sin relacion con la puntuacion:** solo lee `matches` y escribe en `api_cache`. No toca `predictions` ni `points`
- Backtest reproducible: `python -m scripts.backtest_forecast` desde `backend/`

### Sistema de puntuacion (acumulativo, max 10 pts/partido)

⚠️ **El reparto entre descanso y diferencia cambio el 2026-08-25** (descanso +3, diferencia +2; antes era al reves). Los partidos anteriores conservan la puntuacion que obtuvieron: `services/points.py` elige las reglas segun `kickoff_utc` del partido, **no** con constantes globales. Ver la convencion mas abajo antes de tocarlo.
| Condicion | Puntos |
|-----------|--------|
| Acertar ganador (1X2) | +1 |
| Acertar marcador del primer tiempo | +3 |
| Acertar diferencia de goles | +2 |
| Acertar resultado exacto | +4 |

## Database schema

### users
| Campo | Tipo | Notas |
|-------|------|-------|
| id | UUID | PK |
| email | String | UNIQUE, NOT NULL |
| display_name | String | NOT NULL |
| avatar_url | Text | nullable |
| hashed_password | String | NOT NULL (bcrypt) |
| initial_points | Integer | default 0 |
| created_at / updated_at | DateTime(tz) | |

### matches
| Campo | Tipo | Notas |
|-------|------|-------|
| id | UUID | PK |
| external_id | Integer | UNIQUE (ID de football-data.org) |
| competition | String | NOT NULL |
| season | String | e.g. "2024/2025" |
| home_team / away_team | String | NOT NULL |
| home_team_logo / away_team_logo | Text | nullable |
| kickoff_utc | DateTime(tz) | NOT NULL |
| status | String | SCHEDULED, LIVE, FINISHED, POSTPONED, CANCELLED |
| home_score / away_score | Integer | nullable (null hasta FINISHED) |
| home_score_halftime / away_score_halftime | Integer | nullable |

### predictions
| Campo | Tipo | Notas |
|-------|------|-------|
| id | UUID | PK |
| user_id | UUID | FK → users (CASCADE) |
| match_id | UUID | FK → matches (CASCADE) |
| season_id | UUID | FK → seasons, nullable |
| home_score / away_score | Integer | NOT NULL, >= 0 |
| home_score_halftime / away_score_halftime | Integer | default 0 |
| points | Integer | nullable (total, calculado al finalizar) |
| points_winner / points_halftime / points_difference / points_exact | Integer | desglose |
| UNIQUE(user_id, match_id) | | |

### seasons
| Campo | Tipo | Notas |
|-------|------|-------|
| id | UUID | PK |
| name | String | e.g. "Temporada 2024/25" |
| start_date / end_date | DateTime(tz) | |
| is_active | Boolean | default True |
| winner_user_id | UUID | FK → users, nullable |
| winner_name | String | nullable |
| winner_points | Integer | nullable |

### api_cache
| Campo | Tipo | Notas |
|-------|------|-------|
| key | String | PK. Ej: `castellon:day:20260906`, `castellon:standings`, `rapidapi:quota`, `forecast:season:2526`, `forecast:fixtures`, `forecast:model` |
| payload | JSONB | Respuesta ya reducida a lo que pinta la vista |
| fetched_at | DateTime(tz) | Base del calculo de caducidad |

Cache de APIs externas **y** contador mensual de consumo. Vive en BD a proposito:
en memoria se perderia en cada reinicio y en disco en cada deploy (el contenedor
se recrea al hacer pull de GHCR), y la cuota de RapidAPI es de 100 peticiones
**al mes**, asi que perder la cache es perder cuota real.

## API endpoints

### Auth (`/api/auth`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| POST | `/api/auth/login` | No | Login con email/password, devuelve JWT + user |
| GET | `/api/auth/me` | JWT | Perfil del usuario actual |
| POST | `/api/auth/change-password` | JWT | Cambiar contrasena (min 6 chars) |

### Users (`/api/users`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/users` | JWT | Lista todos los usuarios |

### Matches (`/api/matches`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/matches` | No | Partidos. Params: `status` (upcoming/finished), `team` (real-madrid/barcelona) |

### Predictions (`/api/predictions`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/predictions` | JWT | Filtrar por match_id, user_id, match_ids, season_id, has_points |
| POST | `/api/predictions` | JWT | Crear/actualizar pronostico (upsert). Bloquea si kickoff ha pasado |
| DELETE | `/api/predictions` | JWT | Eliminar pronostico por id |

### Standings (`/api/standings`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/standings` | JWT | Clasificacion de la temporada activa |
| GET | `/api/standings/by-season` | JWT | Clasificacion por season_id |
| GET | `/api/standings/seasons` | JWT | Historial de temporadas |
| POST | `/api/standings/close-season` | JWT | Cierra temporada + crea nueva |

### Sync (`/api/sync`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| POST | `/api/sync` | JWT | Sincroniza partidos desde football-data.org y calcula puntos |
| POST | `/api/sync/worldcup` | JWT | Sincroniza partidos del Mundial (FIFA World Cup) desde football-data.org y calcula puntos |
| GET | `/api/sync` | No | Metadata del endpoint |

### LaLiga (`/api/laliga`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/laliga` | No | Proxy a football-data.org, **solo Primera**. Params: `type` (matches/standings) |

### Castellon (`/api/castellon`) — solo admin
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/castellon/matches` | Admin | Proximos partidos y ultimos resultados del CD Castellon |
| GET | `/api/castellon/standings` | Admin | Clasificacion completa de LaLiga Hypermotion (22 equipos) |
| POST | `/api/castellon/refresh` | Admin | Fuerza refresco saltando el intervalo (respeta el presupuesto mensual) |

### Forecast (`/api/forecast`) — solo admin
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/forecast` | Admin | Marcador sugerido (final y descanso) para los partidos de los proximos 45 dias |
| POST | `/api/forecast/refresh` | Admin | Igual, volviendo a bajar cuotas y resultados sin usar la cache |

### Stats (`/api/stats`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| GET | `/api/stats` | JWT | Estadisticas de la liga de apuestas (BD propia). Params: `season_id` (uuid opcional, usa activa si se omite). Devuelve 4 bloques: tu rendimiento, cara a cara, tus manias, palmares y records |

### Admin (`/api/admin`)
| Metodo | Ruta | Auth | Descripcion |
|--------|------|------|-------------|
| POST | `/api/admin/recalculate-points` | JWT | Recalcula puntos de todos los partidos finalizados |

## Auth

- **Mecanismo:** JWT Bearer tokens (HS256)
- **Almacenamiento:** `localStorage` (keys: `token`, `user`)
- **Expiracion:** 7 dias (10080 minutos)
- **Passwords:** bcrypt via passlib
- **Flujo:** Login → JWT → cada request lleva `Authorization: Bearer <token>` → 401 auto-redirect a /login
- **Sin registro publico:** usuarios creados via `seed.py` o servicio `create_player`

## Deployment

| Componente | Container | Puerto |
|------------|-----------|--------|
| Frontend | `betsoccer-frontend` | 3000 (interno) |
| Backend | `betsoccer-backend` | 8000 (interno) |
| PostgreSQL | `spcapps-postgres` (compartido) | 5432 |

- **Dominio:** betsoccer.spcapps.com
- **Red Docker:** `spcapps-network` (externa, compartida con otros servicios)
- **Reverse proxy:** Nginx
- **Tunnel:** Cloudflare Tunnel (*.spcapps.com)
- **Deploy (CI) — ⚠️ NO se construye en el VPS:** `git push` a main → GitHub Actions
  (`.github/workflows/build-and-push.yml`) construye `ghcr.io/spc74-hub/betsoccer-{backend,frontend}`
  → GHCR → un webhook dispara `docker compose pull && up -d` en el VPS. NO hagas build ni
  `git pull` de código en el VPS (corre desde la imagen de GHCR). Los `.md`/docs no disparan el
  pipeline. Compose de prod en `spcapps-infra/projects/betsoccer/` (NO el de este repo).
  Canónico: `spcapps-infra/docs/DEPLOY-MODEL.md`.
- **Base de datos:** `betsoccer` en PostgreSQL 16 compartido (user: `spcadmin`)
- **Seed inicial:** `python seed.py` crea admin + primera temporada
- **Variables de entorno:** el compose usa `env_file: .env`, asi que basta anadirlas en
  `/opt/spcapps-infra/projects/betsoccer/.env` del VPS (no hay que tocar el repo de infra).
  Ademas de las existentes: **`RAPIDAPI_KEY`** para la seccion del Castellon — sin ella la
  vista carga vacia pero no rompe nada. Opcionales para ajustar el gasto de cuota:
  `RAPIDAPI_MONTHLY_BUDGET` (85), `CASTELLON_SCAN_INTERVAL_HOURS` (84),
  `CASTELLON_MAX_CALLS_PER_SCAN` (6), `CASTELLON_STANDINGS_TTL_HOURS` (84)
- **Tabla nueva:** `api_cache` se crea sola al arrancar (`init_db` hace `create_all`), sin migracion

### Cron de sincronizacion (LaLiga / Champions) — ACTIVO

Sincronizacion automatica de partidos, resultados y puntos mediante cron en el VPS (no en el repo):

- **Script:** `/usr/local/bin/betsoccer-sync.sh` — lee `SYNC_API_SECRET` del `.env` y llama a
  `POST /api/sync`. Fuera de `/opt/betsoccer` para sobrevivir al `git clean` del auto-deploy
- **Crontab (root, UTC):**
  - `*/30 10-23 * * *` — cada 30 min en la ventana de partidos (10:00-23:00 UTC ≈ 12:00-01:00 Madrid)
  - `0 8 * * *` — catch-up diario para cambios de horario y aplazamientos
- **Logs:** `/var/log/betsoccer-sync.log`
- **Auth:** los endpoints de sync aceptan JWT o `SYNC_API_SECRET` (este ultimo para crons
  desatendidos, via dependencia `require_sync_auth`, en la cabecera `Authorization: Bearer <secret>`)
- **Lanzamiento manual:** `ssh root@72.62.26.203 /usr/local/bin/betsoccer-sync.sh`

### Cron de sincronizacion (Mundial 2026) — RETIRADO

Sincronizacion automatica del Mundial: **RETIRADO desde 2026-08-15** (torneo finalizado 2026-07-19).

- **Estado:** cron eliminado del crontab de root en el VPS
- **Archivos retirados:**
  - Script movido a `/root/betsoccer-sync-worldcup.sh.retired` (backup para referencia futura)
  - Log archivado como `/var/log/betsoccer-wc-sync.log.gz`
- **Endpoint disponible:** `POST /api/sync/worldcup` sigue en el backend. Para lanzarlo a mano, desde el VPS:
  ```bash
  ssh root@72.62.26.203 'bash /root/betsoccer-sync-worldcup.sh.retired'
  ```
  El script lee `SYNC_API_SECRET` de `/opt/betsoccer/backend/.env` y lo envia como
  `Authorization: Bearer <secret>` (no hay cabecera propia: `require_sync_auth` acepta
  en esa misma cabecera o bien el secret o bien un JWT de usuario)
- **Nota historica:** durante el torneo (2026-06-13 a 2026-07-19), el cron ejecutaba:
  - `*/30 0-5,16-23 * * *` — cada 30 min en ventana de partidos (16:00-06:00 UTC)
  - `0 14 * * *` — catch-up diario para brackets/eliminatorias
  - Auth via `SYNC_API_SECRET` para ejecucion desatendida

### Variables de entorno (backend/.env)
```
DATABASE_URL, JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRATION_MINUTES
API_FOOTBALL_KEY, FOOTBALL_DATA_KEY, SYNC_API_SECRET
ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_DISPLAY_NAME
```

### Variables de entorno (frontend)
```
NEXT_PUBLIC_API_URL=https://betsoccer.spcapps.com
```

## Key files

| Fichero | Descripcion |
|---------|-------------|
| `backend/app/main.py` | Entry point FastAPI, CORS, routers |
| `backend/app/models/models.py` | Modelos SQLAlchemy (User, Match, Prediction, Season) |
| `backend/app/services/points.py` | Sistema de puntuacion acumulativo |
| `backend/app/services/football_api.py` | Cliente football-data.org v4 |
| `backend/app/services/seasons.py` | Logica de temporadas y clasificaciones |
| `backend/app/routers/sync.py` | Sincronizacion de partidos y calculo de puntos |
| `backend/app/routers/predictions.py` | CRUD de pronosticos |
| `backend/app/services/stats.py` | Logica de estadisticas de la liga (BD propia) |
| `backend/app/services/castellon.py` | Cliente RapidAPI + cache + presupuesto de cuota del CD Castellon |
| `backend/app/services/marca_calendar.py` | Calendario de la temporada leido de Marca (JSON-LD), sin gastar cuota |
| `backend/app/routers/castellon.py` | Endpoints /api/castellon (solo admin) |
| `src/app/(protected)/castellon/page.tsx` | Vista del CD Castellon |
| `backend/app/routers/stats.py` | Endpoint GET /api/stats |
| `backend/app/services/forecast_model.py` | Matematica del pronosticador: cuotas -> goles esperados, Dixon-Coles, eleccion del marcador. Sin BD ni red |
| `backend/app/services/forecast.py` | Descarga y cache de football-data.co.uk, emparejado de nombres y montaje de las sugerencias |
| `backend/app/routers/forecast.py` | Endpoints /api/forecast (solo admin) |
| `backend/tests/test_forecast_model.py` | Pruebas del pronosticador (`pytest tests/` desde `backend/`; pytest no esta en requirements) |
| `backend/scripts/backtest_forecast.py` | Backtest fuera de muestra contra el historico real |
| `src/components/MatchCard.tsx` | Componente principal de pronostico |
| `src/app/(protected)/jornada/page.tsx` | Vista comparativa de todos los jugadores |
| `src/app/(protected)/standings/page.tsx` | Clasificacion + gestion de temporadas |
| `src/app/(protected)/stats/page.tsx` | Vista de estadisticas (4 bloques + selector temporada) |
| `src/lib/api.ts` | Cliente HTTP + gestion de auth (localStorage) |
| `src/types/index.ts` | Tipos TypeScript del dominio |
| `docker-compose.yml` | Definicion de containers frontend + backend |
| `Dockerfile` | Build multi-stage del frontend (Node 20) |

## Backlog

Resumen: mejorar seguridad (roles admin), notificaciones, y UX de predicciones. Ver [docs/BACKLOG.md](docs/BACKLOG.md) para detalle completo.

## Conventions

- 🔴 **Las reglas de puntuacion dependen de la FECHA del partido, no son constantes globales** (`services/points.py`, `SCORING_V2_FROM`). El 2026-08-25 se intercambiaron los puntos de descanso (+2 -> +3) y diferencia (+3 -> +2). Como `POST /api/admin/recalculate-points` recalcula **todo** el historico desde cero, unas constantes globales harian que la primera pulsacion reescribiera puntos ya obtenidos y clasificaciones de temporadas cerradas. Al depender del `kickoff_utc`, recalcular es idempotente. Si algun dia se cambia otra vez el reparto, **añadir otra frontera, no editar las existentes**
- **Idioma:** commits en ingles, UI y documentacion en espanol
- **When making changes, update this CLAUDE.md**
- Al completar items del backlog, marcarlos en `docs/BACKLOG.md` y documentar en `docs/CHANGELOG.md`
- Auth es client-side (localStorage JWT), no hay SSR auth
- Todos los tiempos se muestran en zona horaria `Europe/Madrid`
- La API externa principal es football-data.org v4 (no api-football.com)
- El tier gratuito de football-data.org NO permite /teams/{id}/matches (403); el sync de equipos usa endpoints de competicion (LaLiga PD + Champions CL) filtrando por id de equipo. Copa del Rey no disponible en gratuito
- **Segunda Division NO esta en el plan gratuito de football-data.org** (403 restricted, verificado el 2026-08-23). El CD Castellon usa otra fuente, `services/castellon.py`. No reintroducir un `division=segunda` en `/api/laliga`: ya existio y era codigo muerto que habria fallado al primer clic
- **La seccion del Castellon no toca las tablas de apuestas.** `matches.external_id` es el id de football-data.org; meter ahi ids de otra fuente colisionaria y contaminaria el calculo de puntos. Todo lo del Castellon es lectura sobre `api_cache`
- **El calendario del Castellon NO sale de la API**, sale de Marca (`services/marca_calendar.py`), porque la API no tiene endpoint por equipo y preguntar fecha a fecha costaba ~30 llamadas/mes. Tres trampas verificadas que no hay que revertir: la pagina va en **iso-8859-15**; **Marca pone hora de Madrid con sufijo `Z`** (hay que convertir o todo sale 2 h tarde); y los horarios sin confirmar vienen como domingo 18:00, por eso se marcan provisionales y el calendario se refresca semanalmente en vez de una sola vez
- **La cuota de RapidAPI es de 100 peticiones AL MES.** Antes de tocar `services/castellon.py`, entender su politica de cache: las fechas ya jugadas se congelan para siempre y las futuras solo se revalidan cuando el partido ya deberia haber terminado. Al agotarse el presupuesto se sirve dato viejo, nunca un error
- **El pronosticador saca los datos de football-data.co.uk** (CSV publicos, sin clave ni cuota), no de football-data.org. Verificado el 2026-12-12 contra los ficheros reales; trampas en la cabecera de `services/forecast.py`: `www` redirige al dominio sin `www`, los nombres de equipo son distintos a los de football-data.org (`_ALIASES`; ojo, "RCD Espanyol de Barcelona" contiene "barcelona") y **solo cubre ligas**: en Champions no hay cuotas ni historico. Las temporadas cerradas se congelan en `api_cache`; la actual se refresca cada 12 h y las cuotas cada 3 h. Si la fuente cae se sirve la cache y, sin cache, la pagina de partidos funciona igual sin panel
- **El pronosticador elige por puntos esperados, no por probabilidad**, usando `reglas_para(kickoff)` de `services/points.py`. Si se cambia el reparto de puntos, las sugerencias se adaptan solas; no hay constantes duplicadas
- **ClubElo descartado** como fuente (2026-12-12): su API solo sirve por HTTP plano
- CORS completamente abierto (`allow_origins=["*"]`)
- Sin registro publico de usuarios
- PWA habilitada con manifest.json

## Documentacion

Ver `docs/` para documentacion detallada:
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — Guia funcional del usuario
- [docs/PROCESSES.md](docs/PROCESSES.md) — Flujos de negocio con diagramas mermaid
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — Historial de cambios
- [docs/BACKLOG.md](docs/BACKLOG.md) — Tareas pendientes y mejoras futuras
