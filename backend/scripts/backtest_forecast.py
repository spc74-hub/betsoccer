"""Backtest del pronosticador contra el historico real de LaLiga.

Uso, desde backend/:   python -m scripts.backtest_forecast [temporada_inicial]

Baja los CSV de football-data.co.uk, ajusta phi y rho SOLO con las temporadas
anteriores a la ultima y mide en la ultima (fuera de muestra) cuantos puntos por
partido habria sacado cada estrategia en los partidos de Real Madrid y Barcelona
con las reglas actuales. No toca la BD.
"""

import asyncio
import sys
from datetime import date

from app.services import forecast as fc
from app.services import forecast_model as fm

RULES = {"winner": 1, "halftime": 3, "difference": 2, "exact": 4}
TRACKED = ("Real Madrid", "Barcelona")


def _sign(h, a):
    return (h > a) - (h < a)


def _points(ft, ht, r):
    p = RULES["winner"] * (_sign(*ft) == _sign(r["fthg"], r["ftag"]))
    p += RULES["difference"] * (ft[0] - ft[1] == r["fthg"] - r["ftag"])
    p += RULES["exact"] * (ft == (r["fthg"], r["ftag"]))
    p += RULES["halftime"] * (ht == (r["hthg"], r["htag"]))
    return p


async def main(first: int):
    seasons = []
    last = fc._current_season_start(date.today())
    for year in range(first, last + 1):
        text = await fc._download(f"/mmz4281/{fc._season_code(year)}/{fc.LEAGUE}.csv")
        rows = [r for r in fc._with_dates(fc.parse_csv(text)) if r["fthg"] is not None and r["odds_1x2"]]
        seasons.append(rows)
        print(f"{year}/{year + 1}: {len(rows)} partidos")

    for i in range(1, len(seasons)):
        train = [r for s in seasons[:i] for r in s]
        test = [r for r in seasons[i] if r["home"] in TRACKED or r["away"] in TRACKED]
        params = fm.fit_params(train)
        totals = {"modelo": 0, "mas probable": 0, "fijo 2-1/1-0": 0, "fijo 1-0/0-0": 0}
        for r in test:
            lam = fm.lambdas_from_odds(tuple(r["odds_1x2"]), tuple(r["odds_ou"]) if r["odds_ou"] else None, params.rho_ft)
            f = fm.forecast(lam[0], lam[1], params, RULES)
            ft = (f["fulltime"][0]["home"], f["fulltime"][0]["away"])
            ht = (f["halftime"][0]["home"], f["halftime"][0]["away"])
            totals["modelo"] += _points(ft, ht, r)
            m = fm.score_matrix(lam[0], lam[1], params.rho_ft)
            likely = max(((m[h][a], h, a) for h in range(7) for a in range(7)))[1:]
            totals["mas probable"] += _points(likely, ht, r)
            fav_home = lam[0] >= lam[1]
            for key, full, half in (("fijo 2-1/1-0", (2, 1), (1, 0)), ("fijo 1-0/0-0", (1, 0), (0, 0))):
                totals[key] += _points(full if fav_home else full[::-1], half if fav_home else half[::-1], r)
        n = len(test)
        year = first + i
        print(f"\nTemporada {year}/{year + 1} — {n} partidos de RM y Barça, puntos por partido:")
        for key, value in totals.items():
            print(f"  {key:<14} {value / n:.2f}")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 2022))
