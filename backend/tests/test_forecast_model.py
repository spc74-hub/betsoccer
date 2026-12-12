"""Pruebas del pronosticador. Ejecutar desde backend/:  pytest tests/"""

from datetime import date

from app.services import forecast_model as fm
from app.services.forecast import _source_name, parse_csv

RULES = {"winner": 1, "halftime": 3, "difference": 2, "exact": 4}


def test_matrix_is_a_distribution():
    m = fm.score_matrix(2.1, 0.9, rho=-0.05)
    assert abs(sum(map(sum, m)) - 1) < 1e-9
    assert abs(sum(fm.outcome_probs(m)) - 1) < 1e-9


def test_odds_round_trip():
    """Las cuotas que salen de unos goles esperados devuelven esos goles."""
    for lh, la in [(3.1, 0.7), (1.4, 1.3), (0.8, 2.6)]:
        m = fm.score_matrix(lh, la, rho=-0.03)
        h, d, a = fm.outcome_probs(m)
        over = 1 - sum(m[x][y] for x in range(3) for y in range(3 - x))
        got = fm.lambdas_from_odds((1 / h, 1 / d, 1 / a), (1 / over, 1 / (1 - over)), -0.03)
        assert abs(got[0] - lh) < 0.01 and abs(got[1] - la) < 0.01


def test_margin_is_removed():
    fair = fm.lambdas_from_odds((2.0, 3.6, 4.0), (1.9, 1.9), 0.0)
    juiced = fm.lambdas_from_odds((2.0 * 0.95, 3.6 * 0.95, 4.0 * 0.95), (1.9 * 0.95, 1.9 * 0.95), 0.0)
    assert abs(fair[0] - juiced[0]) < 1e-3 and abs(fair[1] - juiced[1]) < 1e-3


def test_bad_odds_are_rejected():
    assert fm.lambdas_from_odds((1.0, 3.0, 4.0), None, 0.0) is None
    assert fm.lambdas_from_odds((None, 3.0, 4.0), None, 0.0) is None


def test_pick_maximises_expected_points_not_probability():
    """El pick tiene que ganar a cualquier otro marcador en puntos esperados,
    calculados aqui a fuerza bruta con las reglas de services/points.py."""
    from app.services.points import calculate_points_for_prediction

    m = fm.score_matrix(1.9, 1.1, rho=-0.02)
    best = fm.best_fulltime(m, 1, 2, 4, top=1)[0]

    def brute(ph, pa):
        total = 0.0
        for h in range(len(m)):
            for a in range(len(m)):
                # descanso imposible (-1) para aislar los puntos del final
                pts = calculate_points_for_prediction(ph, pa, -1, -1, h, a, 0, 0)
                total += m[h][a] * pts["points"]
        return total

    scores = {(h, a): brute(h, a) for h in range(5) for a in range(5)}
    top = max(scores, key=scores.get)
    assert (best["home"], best["away"]) == top
    assert abs(best["expected_points"] - scores[top]) < 1e-3


def test_forecast_shape_and_old_rules():
    f = fm.forecast(2.4, 0.9, fm.Params(), RULES)
    assert len(f["fulltime"]) == 3 and len(f["halftime"]) == 3
    assert f["fulltime"][0]["home"] > f["fulltime"][0]["away"]
    old = fm.forecast(2.4, 0.9, fm.Params(), {**RULES, "halftime": 2, "difference": 3})
    assert old["halftime"][0]["expected_points"] < f["halftime"][0]["expected_points"]


def test_ratings_recover_strength_order():
    rows = []
    teams = {"Fuerte": 2.4, "Medio": 1.3, "Flojo": 0.7}
    for i in range(30):
        for h in teams:
            for a in teams:
                if h != a:
                    rows.append(
                        {
                            "date": date(2026, 1, 1),
                            "home": h,
                            "away": a,
                            "fthg": round(teams[h] * 1.1),
                            "ftag": round(teams[a] * 0.9),
                            "odds_1x2": None,
                        }
                    )
    r = fm.fit_ratings(rows, date(2026, 6, 1))
    assert r["attack"]["Fuerte"] > r["attack"]["Medio"] > r["attack"]["Flojo"]
    lam = fm.lambdas_from_ratings(r, "Fuerte", "Flojo")
    assert lam[0] > lam[1]
    assert fm.lambdas_from_ratings(r, "Fuerte", "Desconocido") is None


def test_parse_csv_real_layout():
    text = (
        "﻿Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,AvgH,AvgD,AvgA,Avg>2.5,Avg<2.5\n"
        "SP1,07/12/2026,20:00,Sevilla,Malaga,6,1,H,2,1,1.42,4.5,7.5,1.7,2.1\n"
        "E0,07/12/2026,20:00,Arsenal,Spurs,1,0,H,0,0,1.5,4,6,1.8,2.0\n"
        "SP1,13/12/2026,20:00,Real Madrid,Osasuna,,,,,,1.12,9.04,16.13,1.27,3.54\n"
    )
    rows = parse_csv(text, league="SP1")
    assert [r["home"] for r in rows] == ["Sevilla", "Real Madrid"]
    assert rows[0]["date"] == "2026-12-07" and rows[0]["hthg"] == 2
    assert rows[1]["fthg"] is None and rows[1]["odds_1x2"] == [1.12, 9.04, 16.13]


def test_team_names_between_sources():
    known = {"Real Madrid", "Barcelona", "Espanol", "Ath Madrid", "Ath Bilbao", "Sociedad",
             "Vallecano", "Betis", "Osasuna", "La Coruna", "Santander", "Malaga"}
    cases = {
        "Real Madrid CF": "Real Madrid",
        "FC Barcelona": "Barcelona",
        "RCD Espanyol de Barcelona": "Espanol",  # contiene "barcelona"
        "Club Atlético de Madrid": "Ath Madrid",
        "Athletic Club": "Ath Bilbao",
        "Real Sociedad de Fútbol": "Sociedad",
        "Rayo Vallecano de Madrid": "Vallecano",
        "Real Betis Balompié": "Betis",
        "CA Osasuna": "Osasuna",
        "RC Deportivo de La Coruña": "La Coruna",
        "Real Racing Club de Santander": "Santander",
        "Málaga CF": "Malaga",
        "FC Bayern München": None,
    }
    for name, expected in cases.items():
        assert _source_name(name, known) == expected, name
