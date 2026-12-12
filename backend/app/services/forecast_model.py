"""Modelo de pronostico: matematica pura, sin BD ni red.

De donde sale cada cosa:

  1. Las CUOTAS del mercado (1X2 + mas/menos de 2,5 goles) se convierten en goles
     esperados de cada equipo. Es el mejor predictor publico que existe: resume
     lesiones, rotaciones y estado de forma que ningun modelo propio ve.
  2. Sobre esos goles esperados se monta una matriz de marcadores con la
     correccion de Dixon-Coles (los 0-0, 1-0, 0-1 y 1-1 no salen bien con Poisson
     puro). El parametro `rho` se ajusta contra el historico real.
  3. El descanso es otra matriz igual, con la fraccion de goles que cae en la
     primera parte (`phi`) y su propio `rho`, tambien ajustados al historico.
  4. Cuando no hay cuotas (partido lejano), los goles esperados salen de unas
     fuerzas de ataque/defensa por equipo ajustadas con decaimiento temporal.
  5. Con las matrices se elige el marcador que MAXIMIZA LOS PUNTOS ESPERADOS con
     las reglas de la casa, que no es lo mismo que el marcador mas probable: un
     marcador algo menos probable gana si su diferencia de goles es frecuente.

Final y descanso puntuan por separado (ver services/points.py), asi que se
optimizan por separado y sus puntos esperados se suman.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import exp, log
from typing import Iterable, Optional

MAX_GOALS = 9  # la matriz llega a 9-9; lo que queda fuera es despreciable
MAX_PICK = 6  # no se propone un marcador con mas de 6 goles de un equipo

_FACT = [1.0]
for _i in range(1, MAX_GOALS + 2):
    _FACT.append(_FACT[-1] * _i)


@dataclass
class Params:
    """Parametros globales ajustados al historico."""

    rho_ft: float = -0.05  # Dixon-Coles al final
    rho_ht: float = -0.05  # Dixon-Coles al descanso
    phi_home: float = 0.44  # fraccion de goles del local antes del descanso
    phi_away: float = 0.44
    avg_home: float = 1.45  # goles esperados medios del local / visitante
    avg_away: float = 1.15


def _pois(lam: float, n: int = MAX_GOALS) -> list[float]:
    base = exp(-lam)
    return [base * lam**k / _FACT[k] for k in range(n + 1)]


def _tau(h: int, a: int, lh: float, la: float, rho: float) -> float:
    """Factor de Dixon-Coles: solo toca los cuatro marcadores bajos."""
    if h == 0 and a == 0:
        return 1.0 - lh * la * rho
    if h == 0 and a == 1:
        return 1.0 + lh * rho
    if h == 1 and a == 0:
        return 1.0 + la * rho
    if h == 1 and a == 1:
        return 1.0 - rho
    return 1.0


def score_matrix(lh: float, la: float, rho: float = 0.0) -> list[list[float]]:
    """P(local=h, visitante=a), normalizada."""
    ph, pa = _pois(lh), _pois(la)
    m = [[ph[h] * pa[a] for a in range(MAX_GOALS + 1)] for h in range(MAX_GOALS + 1)]
    if rho:
        for h in (0, 1):
            for a in (0, 1):
                m[h][a] *= max(_tau(h, a, lh, la, rho), 1e-9)
    total = sum(map(sum, m))
    return [[x / total for x in row] for row in m]


def outcome_probs(m: list[list[float]]) -> tuple[float, float, float]:
    """(P local, P empate, P visitante)."""
    home = draw = away = 0.0
    for h, row in enumerate(m):
        for a, p in enumerate(row):
            if h > a:
                home += p
            elif h == a:
                draw += p
            else:
                away += p
    return home, draw, away


def _over25(m: list[list[float]]) -> float:
    return 1.0 - sum(m[h][a] for h in range(3) for a in range(3 - h))


# ---------- cuotas -> goles esperados ----------


def implied_probs(odds: Iterable[float]) -> Optional[list[float]]:
    """Quita el margen de la casa repartiendolo en proporcion."""
    try:
        inv = [1.0 / float(o) for o in odds]
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    if any(i <= 0 or i >= 1 for i in inv):
        return None
    total = sum(inv)
    return [i / total for i in inv]


def lambdas_from_odds(
    odds_1x2: tuple[float, float, float],
    odds_ou: Optional[tuple[float, float]],
    rho: float,
    avg_total: float = 2.6,
) -> Optional[tuple[float, float]]:
    """Goles esperados (local, visitante) que reproducen las cuotas.

    Dos incognitas y dos ecuaciones: la diferencia P(local) - P(visitante), que
    fija el reparto, y P(mas de 2,5), que fija el total. Sin cuota de goles se
    asume el total medio de la liga.
    """
    p = implied_probs(odds_1x2)
    if not p:
        return None
    target_sup = p[0] - p[2]
    p_ou = implied_probs(odds_ou) if odds_ou else None
    target_over = p_ou[0] if p_ou else None

    def measure(lh: float, la: float) -> tuple[float, float]:
        m = score_matrix(lh, la, rho)
        h, _d, a = outcome_probs(m)
        return h - a, _over25(m)

    # Punto de partida razonable y Newton en dos variables con derivadas
    # numericas. Converge en 4-6 pasos; las bisecciones anidadas que habia antes
    # daban lo mismo pero tardaban 60 veces mas (98 s para ajustar el historico).
    total = avg_total
    lh = total * min(max(0.5 + 0.55 * target_sup, 0.08), 0.92)
    la = total - lh
    for _ in range(25):
        sup, over = measure(lh, la)
        e1 = sup - target_sup
        e2 = (over - target_over) if target_over is not None else (lh + la - avg_total)
        if abs(e1) < 1e-6 and abs(e2) < 1e-6:
            break
        d = 1e-4
        sup_h, over_h = measure(lh + d, la)
        sup_a, over_a = measure(lh, la + d)
        a11, a12 = (sup_h - sup) / d, (sup_a - sup) / d
        if target_over is not None:
            a21, a22 = (over_h - over) / d, (over_a - over) / d
        else:
            a21, a22 = 1.0, 1.0
        det = a11 * a22 - a12 * a21
        if abs(det) < 1e-12:
            break
        step_h = (e1 * a22 - e2 * a12) / det
        step_a = (a11 * e2 - a21 * e1) / det
        # Paso amortiguado: nunca mas de medio gol de golpe.
        scale = min(1.0, 0.5 / max(abs(step_h), abs(step_a), 1e-12))
        lh = min(max(lh - scale * step_h, 0.03), 7.0)
        la = min(max(la - scale * step_a, 0.03), 7.0)
    return lh, la


# ---------- eleccion del marcador ----------


def _sign(h: int, a: int) -> int:
    return (h > a) - (h < a)


def best_fulltime(
    m: list[list[float]], pts_winner: int, pts_diff: int, pts_exact: int, top: int = 3
) -> list[dict]:
    """Marcadores finales ordenados por puntos esperados."""
    p_sign = {1: 0.0, 0: 0.0, -1: 0.0}
    p_diff: dict[int, float] = {}
    for h, row in enumerate(m):
        for a, p in enumerate(row):
            p_sign[_sign(h, a)] += p
            p_diff[h - a] = p_diff.get(h - a, 0.0) + p

    picks = []
    for h in range(MAX_PICK + 1):
        for a in range(MAX_PICK + 1):
            expected = (
                pts_winner * p_sign[_sign(h, a)]
                + pts_diff * p_diff.get(h - a, 0.0)
                + pts_exact * m[h][a]
            )
            picks.append(
                {
                    "home": h,
                    "away": a,
                    "expected_points": round(expected, 3),
                    "p_exact": round(m[h][a], 4),
                    "p_difference": round(p_diff.get(h - a, 0.0), 4),
                    "p_winner": round(p_sign[_sign(h, a)], 4),
                }
            )
    picks.sort(key=lambda x: -x["expected_points"])
    return picks[:top]


def best_halftime(m: list[list[float]], pts_halftime: int, top: int = 3) -> list[dict]:
    """Marcadores al descanso ordenados por probabilidad (solo puntua el exacto)."""
    picks = [
        {
            "home": h,
            "away": a,
            "expected_points": round(pts_halftime * m[h][a], 3),
            "p_exact": round(m[h][a], 4),
        }
        for h in range(MAX_PICK + 1)
        for a in range(MAX_PICK + 1)
    ]
    picks.sort(key=lambda x: -x["p_exact"])
    return picks[:top]


def forecast(lh: float, la: float, params: Params, rules: dict) -> dict:
    """Pronostico completo para unos goles esperados dados.

    `rules` = {"winner", "halftime", "difference", "exact"} en puntos.
    """
    ft = score_matrix(lh, la, params.rho_ft)
    ht = score_matrix(lh * params.phi_home, la * params.phi_away, params.rho_ht)
    home, draw, away = outcome_probs(ft)
    fulltime = best_fulltime(ft, rules["winner"], rules["difference"], rules["exact"])
    halftime = best_halftime(ht, rules["halftime"])
    return {
        "expected_goals": {"home": round(lh, 2), "away": round(la, 2)},
        "probabilities": {"home": round(home, 4), "draw": round(draw, 4), "away": round(away, 4)},
        "fulltime": fulltime,
        "halftime": halftime,
        "expected_points": round(
            fulltime[0]["expected_points"] + halftime[0]["expected_points"], 2
        ),
    }


# ---------- ajuste contra el historico ----------


def _fit_rho(samples: list[tuple[float, float, int, int]]) -> float:
    """rho que maximiza la verosimilitud de los marcadores bajos.

    Solo los cuatro marcadores que toca Dixon-Coles dependen de rho, asi que
    basta sumar log(tau) sobre ellos. No hace falta renormalizar: con Poisson
    de base, lo que tau añade al 0-1 y al 1-0 es exactamente lo que quita al
    0-0 y al 1-1, asi que la masa total no cambia.
    """
    low = [s for s in samples if s[2] <= 1 and s[3] <= 1]
    best_rho, best_ll = 0.0, float("-inf")
    for step in range(-30, 21):
        rho = step / 100
        ll = 0.0
        ok = True
        for lh, la, h, a in low:
            t = _tau(h, a, lh, la, rho)
            if t <= 0:
                ok = False
                break
            ll += log(t)
        if not ok:
            continue
        if ll > best_ll:
            best_rho, best_ll = rho, ll
    return best_rho


def fit_params(rows: list[dict]) -> Params:
    """Ajusta phi y rho al historico.

    `rows`: partidos jugados con fthg, ftag, hthg, htag y, si las hay, cuotas
    (odds_1x2, odds_ou). Dos pasadas para rho_ft: los goles esperados dependen
    de rho y rho de los goles esperados.
    """
    played = [r for r in rows if r.get("fthg") is not None and r.get("hthg") is not None]
    if len(played) < 100:
        return Params()

    g_home = sum(r["fthg"] for r in played)
    g_away = sum(r["ftag"] for r in played)
    params = Params(
        phi_home=sum(r["hthg"] for r in played) / max(g_home, 1),
        phi_away=sum(r["htag"] for r in played) / max(g_away, 1),
        avg_home=g_home / len(played),
        avg_away=g_away / len(played),
    )

    with_odds = [r for r in played if r.get("odds_1x2")]
    if len(with_odds) < 100:
        return params

    rho = 0.0
    lams: list[Optional[tuple[float, float]]] = []
    for _ in range(2):
        lams = [lambdas_from_odds(r["odds_1x2"], r.get("odds_ou"), rho) for r in with_odds]
        rho = _fit_rho(
            [(l[0], l[1], r["fthg"], r["ftag"]) for l, r in zip(lams, with_odds) if l]
        )
    params.rho_ft = rho
    params.rho_ht = _fit_rho(
        [
            (l[0] * params.phi_home, l[1] * params.phi_away, r["hthg"], r["htag"])
            for l, r in zip(lams, with_odds)
            if l
        ]
    )
    return params


def fit_ratings(
    rows: list[dict], today: date, half_life_days: float = 240.0, rho: float = 0.0
) -> dict:
    """Fuerzas de ataque y defensa por equipo, para partidos sin cuotas.

    El objetivo de cada partido no son los goles que hubo sino los goles
    ESPERADOS que marcaban sus cuotas (mucho menos ruidosos); si un partido no
    tiene cuotas se usan los goles reales. Los partidos recientes pesan mas:
    el peso se reduce a la mitad cada `half_life_days`.

    Modelo: goles_local = ataque[local] * defensa[visitante] * factor_casa.
    """
    obs = []
    for r in rows:
        if r.get("fthg") is None:
            continue
        lam = lambdas_from_odds(r["odds_1x2"], r.get("odds_ou"), rho) if r.get("odds_1x2") else None
        gh, ga = lam if lam else (float(r["fthg"]), float(r["ftag"]))
        age = max((today - r["date"]).days, 0)
        obs.append((r["home"], r["away"], gh, ga, 0.5 ** (age / half_life_days)))
    if not obs:
        return {"attack": {}, "defence": {}, "home_adv": 1.0, "mean": 1.3}

    teams = {o[0] for o in obs} | {o[1] for o in obs}
    attack = {t: 1.0 for t in teams}
    defence = {t: 1.0 for t in teams}
    wsum = sum(o[4] for o in obs)
    mean = sum((o[2] + o[3]) * o[4] for o in obs) / (2 * wsum)
    home_adv = 1.0

    for _ in range(60):
        num = {t: 0.0 for t in teams}
        den = {t: 0.0 for t in teams}
        for h, a, gh, ga, w in obs:
            num[h] += w * gh
            den[h] += w * mean * home_adv * defence[a]
            num[a] += w * ga
            den[a] += w * mean / home_adv * defence[h]
        attack = {t: num[t] / den[t] if den[t] else 1.0 for t in teams}

        num = {t: 0.0 for t in teams}
        den = {t: 0.0 for t in teams}
        for h, a, gh, ga, w in obs:
            num[a] += w * gh
            den[a] += w * mean * home_adv * attack[h]
            num[h] += w * ga
            den[h] += w * mean / home_adv * attack[a]
        defence = {t: num[t] / den[t] if den[t] else 1.0 for t in teams}

        # Sin esto el modelo no esta identificado: se fija la media en 1.
        s = sum(defence.values()) / len(defence)
        defence = {t: v / s for t, v in defence.items()}

        nh = sum(w * gh for _h, _a, gh, _ga, w in obs)
        dh = sum(w * mean * attack[h] * defence[a] for h, a, _gh, _ga, w in obs)
        na = sum(w * ga for _h, _a, _gh, ga, w in obs)
        da = sum(w * mean * attack[a] * defence[h] for h, a, _gh, _ga, w in obs)
        if dh and da and na:
            home_adv = ((nh / dh) / (na / da)) ** 0.5

    return {"attack": attack, "defence": defence, "home_adv": home_adv, "mean": mean}


def lambdas_from_ratings(
    ratings: dict, home: Optional[str], away: Optional[str]
) -> Optional[tuple[float, float]]:
    """Goles esperados desde las fuerzas. Un equipo desconocido (None) cuenta
    como un rival medio de la liga."""
    att, dfn = ratings["attack"], ratings["defence"]
    if not att:
        return None
    if (home is not None and home not in att) or (away is not None and away not in att):
        return None
    ah, dh = (att[home], dfn[home]) if home else (1.0, 1.0)
    aa, da = (att[away], dfn[away]) if away else (1.0, 1.0)
    mean, adv = ratings["mean"], ratings["home_adv"]
    return mean * adv * ah * da, mean / adv * aa * dh
