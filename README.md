# BetSoccer

Aplicación privada de pronósticos (sin dinero) entre amigos sobre los partidos del
Real Madrid y el FC Barcelona.

- **Frontend:** Next.js 16 + React 19 + Tailwind 4
- **Backend:** FastAPI + SQLAlchemy (async) sobre PostgreSQL 16
- **Datos de fútbol:** football-data.org v4
- **Deploy:** push a `main` → GitHub Actions → GHCR → VPS (betsoccer.spcapps.com)

## Sistema de puntuación (acumulativo, máximo 10 por partido)

| Acierto | Puntos |
|---|---|
| Ganador (1/X/2) | +1 |
| Marcador al descanso | +3 |
| Diferencia de goles | +2 |
| Resultado exacto | +4 |

En los partidos anteriores al 25/08/2026 el descanso valía +2 y la diferencia +3;
esos partidos conservan la puntuación que obtuvieron.

## Documentación

- [CLAUDE.md](CLAUDE.md) — arquitectura, esquema, endpoints, despliegue y convenciones
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — guía funcional
- [docs/PROCESSES.md](docs/PROCESSES.md) — flujos de negocio
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — historial de cambios
- [docs/BACKLOG.md](docs/BACKLOG.md) — pendientes

## Desarrollo local

```bash
npm install && npm run dev                      # frontend en http://localhost:3000
cd backend && pip install -r requirements.txt   # backend
uvicorn app.main:app --reload                   # API en http://localhost:8000
```

Las variables de entorno están descritas en `backend/.env.example` y en `CLAUDE.md`.
