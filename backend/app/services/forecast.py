"""Pronosticador — sugerencias de marcador, solo para el administrador.

Fuente: football-data.co.uk (CSV publicos, sin clave ni cuota). Verificada el
2026-12-12 descargando los ficheros reales:

  - /mmz4281/<temporada>/SP1.csv  -> todos los partidos de LaLiga de una
    temporada con marcador final, marcador al descanso y cuotas medias del
    mercado (1X2 y mas/menos de 2,5 goles). Hay historico de sobra.
  - /fixtures.csv                 -> la proxima jornada de todas las ligas, con
    las mismas cuotas. Solo lista la jornada inmediata.

Trampas comprobadas, no asumir lo contrario:

  1. `www.football-data.co.uk` responde 302 hacia el dominio sin `www`: hay que
     seguir redirecciones.
  2. Los ficheros llevan BOM y las fechas van en dd/mm/aaaa.
  3. Los nombres de equipo NO son los de football-data.org ("Ath Madrid",
     "Sociedad", "Vallecano", "Espanol"...). Ver `_ALIASES`.
  4. Solo cubre ligas: para Champions no hay ni cuotas ni historico, y el
     pronostico es una estimacion generica marcada como de confianza baja.

Aislado de las apuestas igual que la seccion del Castellon: solo lee `matches`
y escribe en `api_cache`. No toca `predictions` ni `points`; quien guarda el
pronostico sigue siendo el usuario desde la pantalla de siempre.
"""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import unicodedata
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import ApiCache, Match
from app.services import forecast_model as fm
from app.services.points import reglas_para

logger = logging.getLogger(__name__)

BASE = "https://www.football-data.co.uk"
LEAGUE = "SP1"
SEASONS_BACK = 4  # temporadas anteriores a la actual que entran en el ajuste

CURRENT_TTL = timedelta(hours=12)  # la temporada en curso gana partidos cada jornada
FIXTURES_TTL = timedelta(hours=3)  # las cuotas se mueven hasta el dia del partido
HORIZON_DAYS = 45  # no se pronostica mas alla: sin cuotas y con plantillas por cambiar

_MODEL_KEY = "forecast:model"
_FIXTURES_KEY = "forecast:fixtures"

# Nombre en football-data.co.uk -> trozo que aparece en el nombre de
# football-data.org (sin acentos, en minusculas). Solo los que no casan por si
# solos; el resto se compara por su propio nombre.
_ALIASES = {
    "Ath Madrid": "atletico",
    "Ath Bilbao": "athletic",
    "Sociedad": "real sociedad",
    "Vallecano": "vallecano",
    "Espanol": "espanyol",
    "La Coruna": "coruna",
    "Santander": "racing",
    "Barcelona": "fc barcelona",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return plain.lower().strip()


def _season_code(start_year: int) -> str:
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def _current_season_start(today: date) -> int:
    return today.year if today.month >= 7 else today.year - 1


# ---------- lectura de los CSV ----------


def _num(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value) -> Optional[int]:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def parse_csv(text: str, league: Optional[str] = None) -> list[dict]:
    """Filas reducidas a lo que usa el modelo. Sirve para historico y fixtures."""
    rows = []
    for r in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        if league and r.get("Div") != league:
            continue
        if not r.get("HomeTeam") or not r.get("AwayTeam"):
            continue
        try:
            day = datetime.strptime(r["Date"], "%d/%m/%Y").date()
        except (KeyError, ValueError):
            try:
                day = datetime.strptime(r.get("Date", ""), "%d/%m/%y").date()
            except ValueError:
                continue
        odds = [_num(r.get(k)) for k in ("AvgH", "AvgD", "AvgA")]
        ou = [_num(r.get(k)) for k in ("Avg>2.5", "Avg<2.5")]
        rows.append(
            {
                "date": day.isoformat(),
                "home": r["HomeTeam"].strip(),
                "away": r["AwayTeam"].strip(),
                "fthg": _int(r.get("FTHG")),
                "ftag": _int(r.get("FTAG")),
                "hthg": _int(r.get("HTHG")),
                "htag": _int(r.get("HTAG")),
                "odds_1x2": odds if all(o and o > 1 for o in odds) else None,
                "odds_ou": ou if all(o and o > 1 for o in ou) else None,
            }
        )
    return rows


def _with_dates(rows: list[dict]) -> list[dict]:
    """Copia con `date` como objeto date (en cache va como texto)."""
    return [{**r, "date": date.fromisoformat(r["date"])} for r in rows]


async def _download(path: str) -> str:
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        resp = await client.get(f"{BASE}{path}")
        resp.raise_for_status()
        # Vienen en latin-1 / utf-8 con BOM segun el fichero; solo nos importan
        # campos ASCII, asi que un decode tolerante basta.
        return resp.content.decode("utf-8-sig", errors="replace")


# ---------- cache ----------


async def _cache_row(db: AsyncSession, key: str) -> Optional[ApiCache]:
    return await db.get(ApiCache, key)


async def _cache_put(db: AsyncSession, key: str, payload: dict) -> None:
    row = await db.get(ApiCache, key)
    if row:
        row.payload = payload
        row.fetched_at = _now()
    else:
        db.add(ApiCache(key=key, payload=payload, fetched_at=_now()))
    await db.commit()


def _fresh(row: Optional[ApiCache], ttl: timedelta) -> bool:
    if not row or not row.fetched_at:
        return False
    fetched = row.fetched_at
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    return _now() - fetched < ttl


async def _season_rows(db: AsyncSession, start_year: int, current: bool, force: bool) -> list[dict]:
    """Partidos de una temporada. Las cerradas se congelan para siempre."""
    key = f"forecast:season:{_season_code(start_year)}"
    row = await _cache_row(db, key)
    if row and not current:
        return row.payload["rows"]
    if row and not force and _fresh(row, CURRENT_TTL):
        return row.payload["rows"]
    try:
        text = await _download(f"/mmz4281/{_season_code(start_year)}/{LEAGUE}.csv")
        rows = [r for r in parse_csv(text) if r["fthg"] is not None and r["ftag"] is not None]
    except Exception as exc:  # red caida, 404 de una temporada que aun no existe...
        logger.warning("forecast: no se pudo bajar la temporada %s: %s", start_year, exc)
        return row.payload["rows"] if row else []
    if not rows and row:
        return row.payload["rows"]  # un fichero vacio no pisa datos buenos
    await _cache_put(db, key, {"rows": rows})
    return rows


async def _fixture_rows(db: AsyncSession, force: bool) -> list[dict]:
    row = await _cache_row(db, _FIXTURES_KEY)
    if row and not force and _fresh(row, FIXTURES_TTL):
        return row.payload["rows"]
    try:
        rows = parse_csv(await _download("/fixtures.csv"), league=LEAGUE)
    except Exception as exc:
        logger.warning("forecast: no se pudieron bajar las cuotas: %s", exc)
        return row.payload["rows"] if row else []
    await _cache_put(db, _FIXTURES_KEY, {"rows": rows})
    return rows


# ---------- modelo ajustado ----------


def _fit(history: list[dict], today: date) -> dict:
    """Ajuste completo. Es CPU pura (~1 s): se llama desde un hilo."""
    rows = _with_dates(history)
    params = fm.fit_params(rows)
    ratings = fm.fit_ratings(rows, today, rho=params.rho_ft)
    return {"params": asdict(params), "ratings": ratings}


async def _model(db: AsyncSession, history: list[dict], today: date) -> dict:
    """Modelo ajustado, recalculado solo cuando cambia el historico o el dia."""
    signature = f"{len(history)}:{max((r['date'] for r in history), default='')}:{today.isoformat()}"
    row = await _cache_row(db, _MODEL_KEY)
    if row and row.payload.get("signature") == signature:
        return row.payload["model"]
    model = await asyncio.to_thread(_fit, history, today)
    await _cache_put(db, _MODEL_KEY, {"signature": signature, "model": model})
    return model


# ---------- emparejar nombres ----------


def _source_name(team: str, known: set[str]) -> Optional[str]:
    """Nombre de football-data.co.uk para un equipo de football-data.org."""
    target = _norm(team)
    # Primero los alias: "RCD Espanyol de Barcelona" contiene "barcelona" y sin
    # este orden se confundiria con el Barça.
    for name, needle in _ALIASES.items():
        if name in known and needle in target:
            if name == "Barcelona" and "espanyol" in target:
                continue
            return name
    best = None
    for name in known:
        if name in _ALIASES:
            continue
        if _norm(name) in target and (best is None or len(name) > len(best)):
            best = name
    return best


def _is_league(match: Match) -> bool:
    comp = _norm(match.competition or "")
    return "primera" in comp or "la liga" in comp or "laliga" in comp


def _find_odds(fixtures: list[dict], home: Optional[str], away: Optional[str], day: date) -> Optional[dict]:
    for f in fixtures:
        if not f.get("odds_1x2"):
            continue
        if abs((date.fromisoformat(f["date"]) - day).days) > 1:
            continue
        if (home and f["home"] == home) or (away and f["away"] == away):
            return f
    return None


def _strong_rival(ratings: dict) -> tuple[float, float]:
    """Ataque y defensa de un rival tipo Champions: la media de los seis mejores
    de LaLiga. Es una aproximacion gruesa y asi se etiqueta."""
    att, dfn = ratings["attack"], ratings["defence"]
    top = sorted(att, key=lambda t: -att[t] / max(dfn[t], 1e-6))[:6]
    if not top:
        return 1.0, 1.0
    return sum(att[t] for t in top) / len(top), sum(dfn[t] for t in top) / len(top)


# ---------- API del servicio ----------


async def get_forecasts(db: AsyncSession, force: bool = False) -> dict:
    """Sugerencias para los proximos partidos. Nunca lanza: si la fuente falla
    y no hay cache, devuelve la lista vacia con un aviso."""
    today = _now().date()
    start = _current_season_start(today)

    history: list[dict] = []
    for year in range(start - SEASONS_BACK, start + 1):
        history += await _season_rows(db, year, current=(year == start), force=force)
    if len(history) < 200:
        return {
            "generated_at": _now().isoformat(),
            "matches": [],
            "warning": "No se pudo descargar el historico de LaLiga. Prueba mas tarde.",
        }

    fixtures = await _fixture_rows(db, force)
    model = await _model(db, history, today)
    params = fm.Params(**model["params"])
    ratings = model["ratings"]
    known = set(ratings["attack"])

    result = await db.execute(
        select(Match)
        .where(
            Match.status == "SCHEDULED",
            Match.kickoff_utc > _now(),
            Match.kickoff_utc < _now() + timedelta(days=HORIZON_DAYS),
        )
        .order_by(Match.kickoff_utc.asc())
    )

    out = []
    for match in result.scalars().all():
        home = _source_name(match.home_team, known)
        away = _source_name(match.away_team, known)
        day = match.kickoff_utc.date()
        lam = None
        source = odds = None

        if _is_league(match):
            row = _find_odds(fixtures, home, away, day)
            if row:
                lam = fm.lambdas_from_odds(
                    tuple(row["odds_1x2"]),
                    tuple(row["odds_ou"]) if row.get("odds_ou") else None,
                    params.rho_ft,
                    params.avg_home + params.avg_away,
                )
                if lam:
                    source = "cuotas"
                    odds = {
                        "home": row["odds_1x2"][0],
                        "draw": row["odds_1x2"][1],
                        "away": row["odds_1x2"][2],
                    }
            if lam is None and home and away:
                lam = fm.lambdas_from_ratings(ratings, home, away)
                source = "modelo" if lam else None

        if lam is None and (home or away):
            # Solo conocemos a uno de los dos. En Liga el desconocido es un
            # recien ascendido sin historico: se le trata como un rival medio.
            # Fuera de Liga (Champions) es un rival de nivel alto.
            att, dfn = (1.0, 1.0) if _is_league(match) else _strong_rival(ratings)
            mean, adv = ratings["mean"], ratings["home_adv"]
            if home:
                lam = (
                    mean * adv * ratings["attack"][home] * dfn,
                    mean / adv * att * ratings["defence"][home],
                )
            else:
                lam = (
                    mean * adv * att * ratings["defence"][away],
                    mean / adv * ratings["attack"][away] * dfn,
                )
            source = "estimacion"

        if lam is None:
            continue

        rules = {"winner": 1, "exact": 4, **reglas_para(match.kickoff_utc)}
        out.append(
            {
                "match_id": str(match.id),
                "home_team": match.home_team,
                "away_team": match.away_team,
                "kickoff_utc": match.kickoff_utc.isoformat(),
                "source": source,
                "odds": odds,
                **fm.forecast(lam[0], lam[1], params, rules),
            }
        )

    return {
        "generated_at": _now().isoformat(),
        "data_through": max(r["date"] for r in history),
        "history_matches": len(history),
        "matches": out,
    }
