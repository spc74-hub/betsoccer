'use client';

import { useState, useEffect } from 'react';
import { Match, MatchForecast, Prediction } from '@/types';
import {
  formatMatchDate,
  formatMatchTime,
  isPredictionLocked,
  cn,
} from '@/lib/utils';
import { Clock, Lock, Check, X, Loader2, Trophy, Sparkles } from 'lucide-react';

interface WinnerInfo {
  name: string;
  points: number;
}

interface PredictionDetail {
  user_name: string;
  home_score: number;
  away_score: number;
  home_score_halftime: number | null;
  away_score_halftime: number | null;
  points: number;
  points_winner: number | null;
  points_halftime: number | null;
  points_difference: number | null;
  points_exact: number | null;
}

interface MatchCardProps {
  match: Match;
  prediction?: Prediction;
  onSavePrediction: (
    matchId: string,
    homeScore: number,
    awayScore: number,
    homeScoreHalftime: number,
    awayScoreHalftime: number
  ) => Promise<void>;
  showResult?: boolean;
  winners?: WinnerInfo[];
  allPredictions?: PredictionDetail[];
  /** Viewing someone else's prediction: show it, but never let it be edited. */
  readOnly?: boolean;
  /** Sugerencia del pronosticador. Solo llega en la sesion del administrador. */
  suggestion?: MatchForecast;
}

export function MatchCard({
  match,
  prediction,
  onSavePrediction,
  showResult = false,
  winners,
  allPredictions,
  readOnly = false,
  suggestion,
}: MatchCardProps) {
  const [homeScore, setHomeScore] = useState(prediction?.home_score ?? 0);
  const [awayScore, setAwayScore] = useState(prediction?.away_score ?? 0);
  const [homeScoreHT, setHomeScoreHT] = useState(prediction?.home_score_halftime ?? 0);
  const [awayScoreHT, setAwayScoreHT] = useState(prediction?.away_score_halftime ?? 0);
  const [saving, setSaving] = useState(false);
  const [hasChanges, setHasChanges] = useState(false);
  const [showAllPredictions, setShowAllPredictions] = useState(false);

  // Sync state when prediction prop changes
  useEffect(() => {
    setHomeScore(prediction?.home_score ?? 0);
    setAwayScore(prediction?.away_score ?? 0);
    setHomeScoreHT(prediction?.home_score_halftime ?? 0);
    setAwayScoreHT(prediction?.away_score_halftime ?? 0);
    setHasChanges(false);
  }, [prediction]);

  const isLocked = isPredictionLocked(match.kickoff_utc);
  const isFinished = match.status === 'FINISHED';
  const isLive = match.status === 'LIVE';
  // Editable only when the match is still open AND this is your own prediction.
  const editable = !isLocked && !readOnly;

  const checkChanges = (newHomeScore: number, newAwayScore: number, newHomeHT: number, newAwayHT: number) => {
    return (
      newHomeScore !== (prediction?.home_score ?? 0) ||
      newAwayScore !== (prediction?.away_score ?? 0) ||
      newHomeHT !== (prediction?.home_score_halftime ?? 0) ||
      newAwayHT !== (prediction?.away_score_halftime ?? 0)
    );
  };

  const handleScoreChange = (type: 'full' | 'half', team: 'home' | 'away', delta: number) => {
    if (!editable) return;

    if (type === 'full') {
      if (team === 'home') {
        const newScore = Math.max(0, homeScore + delta);
        setHomeScore(newScore);
        setHasChanges(checkChanges(newScore, awayScore, homeScoreHT, awayScoreHT));
      } else {
        const newScore = Math.max(0, awayScore + delta);
        setAwayScore(newScore);
        setHasChanges(checkChanges(homeScore, newScore, homeScoreHT, awayScoreHT));
      }
    } else {
      if (team === 'home') {
        const newScore = Math.max(0, homeScoreHT + delta);
        setHomeScoreHT(newScore);
        setHasChanges(checkChanges(homeScore, awayScore, newScore, awayScoreHT));
      } else {
        const newScore = Math.max(0, awayScoreHT + delta);
        setAwayScoreHT(newScore);
        setHasChanges(checkChanges(homeScore, awayScore, homeScoreHT, newScore));
      }
    }
  };

  // Vuelca una sugerencia en los marcadores. No guarda: el usuario decide.
  const applySuggestion = (
    full: { home: number; away: number } | null,
    half: { home: number; away: number } | null
  ) => {
    if (!editable) return;
    const h = full ? full.home : homeScore;
    const a = full ? full.away : awayScore;
    const hh = half ? half.home : homeScoreHT;
    const ha = half ? half.away : awayScoreHT;
    setHomeScore(h);
    setAwayScore(a);
    setHomeScoreHT(hh);
    setAwayScoreHT(ha);
    setHasChanges(checkChanges(h, a, hh, ha));
  };

  const handleSave = async () => {
    if (!editable || !hasChanges) return;
    setSaving(true);
    try {
      await onSavePrediction(match.id, homeScore, awayScore, homeScoreHT, awayScoreHT);
      setHasChanges(false);
    } finally {
      setSaving(false);
    }
  };

  // Calculate total points from prediction
  const totalPoints = prediction?.points ?? 0;
  const hasPoints = isFinished && totalPoints > 0;

  return (
    <div
      className={cn(
        'bg-gray-800 rounded-xl p-4 border transition-all',
        isLive
          ? 'border-green-500 shadow-lg shadow-green-500/20'
          : 'border-gray-700',
        hasPoints && 'border-yellow-500 shadow-lg shadow-yellow-500/20'
      )}
    >
      {/* Competition & Time */}
      <div className="flex items-center justify-between text-sm mb-3">
        <div className="flex items-center gap-2">
          {match.competition_logo && (
            <img
              src={match.competition_logo}
              alt={match.competition}
              className="w-5 h-5 rounded object-contain"
            />
          )}
          <span className="text-gray-400">{match.competition}</span>
        </div>
        <div className="flex items-center gap-1 text-gray-400">
          {isLive ? (
            <span className="flex items-center gap-1 text-green-400 font-medium">
              <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse" />
              EN VIVO
            </span>
          ) : isFinished ? (
            <span className="text-gray-500">Finalizado</span>
          ) : isLocked ? (
            <span className="flex items-center gap-1 text-orange-400">
              <Lock className="w-3 h-3" />
              Bloqueado
            </span>
          ) : (
            <>
              <Clock className="w-3 h-3" />
              {formatMatchTime(match.kickoff_utc)}
            </>
          )}
        </div>
      </div>

      {/* Date */}
      <p className="text-xs text-gray-500 mb-4 capitalize">
        {formatMatchDate(match.kickoff_utc)}
      </p>

      {/* Teams & Score */}
      <div className="flex items-center justify-between gap-2">
        {/* Home Team */}
        <div className="flex-1 text-center min-w-0">
          <div className="w-12 h-12 mx-auto mb-2 flex items-center justify-center">
            {match.home_team_logo && (
              <img
                src={match.home_team_logo}
                alt={match.home_team}
                className="w-12 h-12 object-contain"
              />
            )}
          </div>
          <p className="text-xs font-medium text-white truncate px-1">
            {match.home_team}
          </p>
        </div>

        {/* Score / Prediction */}
        <div className="flex flex-col items-center gap-3">
          {showResult && isFinished && (
            <div className="text-center">
              <div className="text-2xl font-bold text-white">
                {match.home_score} - {match.away_score}
              </div>
              {match.home_score_halftime != null && match.away_score_halftime != null && (
                <div className="text-xs text-gray-500">
                  (Descanso: {match.home_score_halftime} - {match.away_score_halftime})
                </div>
              )}
            </div>
          )}

          {/* Final score prediction */}
          <div>
            <p className="text-xs text-gray-400 text-center mb-1">Final</p>
            <div className="flex items-center gap-2">
              <ScoreInput
                value={homeScore}
                onChange={(delta) => handleScoreChange('full', 'home', delta)}
                locked={!editable}
                color="indigo"
              />
              <span className="text-gray-500 font-bold">-</span>
              <ScoreInput
                value={awayScore}
                onChange={(delta) => handleScoreChange('full', 'away', delta)}
                locked={!editable}
                color="indigo"
              />
            </div>
          </div>

          {/* Halftime score prediction */}
          <div>
            <p className="text-xs text-gray-400 text-center mb-1">Descanso</p>
            <div className="flex items-center gap-2">
              <ScoreInput
                value={homeScoreHT}
                onChange={(delta) => handleScoreChange('half', 'home', delta)}
                locked={!editable}
                color="purple"
                small
              />
              <span className="text-gray-500 font-bold text-sm">-</span>
              <ScoreInput
                value={awayScoreHT}
                onChange={(delta) => handleScoreChange('half', 'away', delta)}
                locked={!editable}
                color="purple"
                small
              />
            </div>
          </div>

          {/* Points breakdown */}
          {isFinished && prediction && (
            <PointsBreakdown prediction={prediction} kickoff={match.kickoff_utc} />
          )}
        </div>

        {/* Away Team */}
        <div className="flex-1 text-center min-w-0">
          <div className="w-12 h-12 mx-auto mb-2 flex items-center justify-center">
            {match.away_team_logo && (
              <img
                src={match.away_team_logo}
                alt={match.away_team}
                className="w-12 h-12 object-contain"
              />
            )}
          </div>
          <p className="text-xs font-medium text-white truncate px-1">
            {match.away_team}
          </p>
        </div>
      </div>

      {editable && suggestion && (
        <SuggestionPanel
          suggestion={suggestion}
          current={{ home: homeScore, away: awayScore, homeHT: homeScoreHT, awayHT: awayScoreHT }}
          onApply={applySuggestion}
        />
      )}

      {/* Save button */}
      {editable && hasChanges && (
        <button
          onClick={handleSave}
          disabled={saving}
          className="w-full mt-4 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-800 text-white font-medium py-2 px-4 rounded-lg transition-colors flex items-center justify-center gap-2"
        >
          {saving ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Guardando...
            </>
          ) : (
            'Guardar pronóstico'
          )}
        </button>
      )}

      {/* Prediction saved indicator */}
      {editable && prediction && !hasChanges && (
        <p className="text-center text-xs text-green-400 mt-3 flex items-center justify-center gap-1">
          <Check className="w-3 h-3" />
          Pronóstico guardado
        </p>
      )}

      {/* Without this, an empty prediction renders as 0-0 and looks like a real forecast */}
      {readOnly && !prediction && (
        <p className="text-center text-xs text-gray-500 mt-3">
          Sin pronóstico
        </p>
      )}

      {/* Winners section */}
      {isFinished && (winners && winners.length > 0 || allPredictions && allPredictions.length > 0) && (
        <div className="mt-4 pt-3 border-t border-gray-700">
          <div
            className="flex items-center justify-between cursor-pointer hover:bg-gray-700/30 rounded px-2 py-1 -mx-2"
            onClick={() => setShowAllPredictions(!showAllPredictions)}
          >
            <div className="flex items-center gap-1 text-xs text-green-400">
              <Trophy className="w-3 h-3" />
              <span className="font-medium">Puntuaciones{allPredictions ? ` (${allPredictions.length})` : ''}</span>
            </div>
            {allPredictions && allPredictions.length > 0 && (
              <span className="text-xs text-gray-500">
                {showAllPredictions ? '▼' : '▶'} Ver detalles
              </span>
            )}
          </div>

          {!showAllPredictions && winners && (
            <div className="space-y-1 mt-2">
              {winners.map((winner, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between text-xs bg-green-500/10 rounded px-2 py-1"
                >
                  <span className="text-green-400 font-medium">{winner.name}</span>
                  <span className="text-green-300">+{winner.points} pts</span>
                </div>
              ))}
            </div>
          )}

          {showAllPredictions && allPredictions && (
            <div className="space-y-3 mt-3">
              {allPredictions.map((pred, idx) => (
                <div key={idx} className="bg-gray-900/50 rounded-lg p-3 border border-gray-700">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-white">{pred.user_name}</span>
                    <span className="text-sm font-bold text-green-400">+{pred.points} pts</span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div>
                      <span className="text-gray-500">Final:</span>
                      <span className="ml-1 text-white">{pred.home_score}-{pred.away_score}</span>
                    </div>
                    <div>
                      <span className="text-gray-500">Descanso:</span>
                      <span className="ml-1 text-white">
                        {pred.home_score_halftime !== null ? `${pred.home_score_halftime}-${pred.away_score_halftime}` : '0-0'}
                      </span>
                    </div>
                  </div>

                  {pred.points > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {pred.points_winner !== null && pred.points_winner > 0 && (
                        <span className="text-xs bg-blue-500/20 text-blue-400 px-2 py-0.5 rounded">
                          Ganador +{pred.points_winner}
                        </span>
                      )}
                      {pred.points_halftime !== null && pred.points_halftime > 0 && (
                        <span className="text-xs bg-purple-500/20 text-purple-400 px-2 py-0.5 rounded">
                          HT +{pred.points_halftime}
                        </span>
                      )}
                      {pred.points_difference !== null && pred.points_difference > 0 && (
                        <span className="text-xs bg-yellow-500/20 text-yellow-400 px-2 py-0.5 rounded">
                          Diferencia +{pred.points_difference}
                        </span>
                      )}
                      {pred.points_exact !== null && pred.points_exact > 0 && (
                        <span className="text-xs bg-green-500/20 text-green-400 px-2 py-0.5 rounded">
                          Exacto +{pred.points_exact}
                        </span>
                      )}
                    </div>
                  )}

                  {pred.points === 0 && (
                    <div className="text-xs text-red-400 mt-2">Sin puntos</div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// Score input component
function ScoreInput({
  value,
  onChange,
  locked,
  color,
  small = false,
}: {
  value: number;
  onChange: (delta: number) => void;
  locked: boolean;
  color: 'indigo' | 'purple';
  small?: boolean;
}) {
  const bgColor = color === 'indigo' ? 'bg-indigo-600' : 'bg-purple-600';
  const lockedBg = 'bg-gray-700';

  return (
    <div className="flex flex-col items-center">
      {!locked && (
        <button
          onClick={() => onChange(1)}
          className={cn(
            'text-gray-400 hover:text-white leading-none',
            small ? 'text-sm' : 'text-lg'
          )}
        >
          +
        </button>
      )}
      <span
        className={cn(
          'flex items-center justify-center rounded-lg font-bold',
          locked ? `${lockedBg} text-gray-400` : `${bgColor} text-white`,
          small ? 'w-8 h-8 text-base' : 'w-10 h-10 text-xl'
        )}
      >
        {value}
      </span>
      {!locked && (
        <button
          onClick={() => onChange(-1)}
          className={cn(
            'text-gray-400 hover:text-white leading-none',
            small ? 'text-sm' : 'text-lg'
          )}
        >
          -
        </button>
      )}
    </div>
  );
}

const SOURCE_LABEL: Record<MatchForecast['source'], string> = {
  cuotas: 'Segun las cuotas del partido',
  modelo: 'Segun la fuerza de los equipos (aun sin cuotas)',
  estimacion: 'Estimacion generica: rival sin datos, confianza baja',
};

// Panel del pronosticador: marcador que maximiza los puntos esperados.
function SuggestionPanel({
  suggestion,
  current,
  onApply,
}: {
  suggestion: MatchForecast;
  current: { home: number; away: number; homeHT: number; awayHT: number };
  onApply: (
    full: { home: number; away: number } | null,
    half: { home: number; away: number } | null
  ) => void;
}) {
  const bestFT = suggestion.fulltime[0];
  const bestHT = suggestion.halftime[0];
  if (!bestFT || !bestHT) return null;

  const pct = (p: number) => `${Math.round(p * 100)}%`;
  const pts = (n: number) => n.toFixed(1).replace('.', ',');
  const applied =
    current.home === bestFT.home &&
    current.away === bestFT.away &&
    current.homeHT === bestHT.home &&
    current.awayHT === bestHT.away;
  const { home, draw, away } = suggestion.probabilities;

  return (
    <div className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs">
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="flex items-center gap-1 font-medium text-amber-300">
          <Sparkles className="w-3 h-3" />
          Sugerencia
        </span>
        <span className="text-gray-500">solo la ves tu</span>
      </div>

      <div className="flex items-center justify-between gap-2">
        <div className="text-gray-300">
          Final{' '}
          <span className="font-bold text-white">
            {bestFT.home}-{bestFT.away}
          </span>
          {' · '}Descanso{' '}
          <span className="font-bold text-white">
            {bestHT.home}-{bestHT.away}
          </span>
          <span className="block text-gray-500 mt-0.5">
            {pts(suggestion.expected_points)} puntos esperados
          </span>
        </div>
        <button
          onClick={() => onApply(bestFT, bestHT)}
          disabled={applied}
          className="shrink-0 rounded-md bg-amber-600 px-3 py-1.5 font-medium text-white transition-colors hover:bg-amber-500 disabled:bg-gray-700 disabled:text-gray-400"
        >
          {applied ? 'Puesto' : 'Usar'}
        </button>
      </div>

      <div className="mt-3 space-y-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="w-16 text-gray-500">Final</span>
          {suggestion.fulltime.map((p) => (
            <button
              key={`ft-${p.home}-${p.away}`}
              onClick={() => onApply(p, null)}
              title={`Exacto ${pct(p.p_exact)}`}
              className="rounded bg-indigo-600/30 px-2 py-0.5 text-indigo-200 hover:bg-indigo-600/50"
            >
              {p.home}-{p.away} <span className="text-indigo-300/70">{pts(p.expected_points)} pts</span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="w-16 text-gray-500">Descanso</span>
          {suggestion.halftime.map((p) => (
            <button
              key={`ht-${p.home}-${p.away}`}
              onClick={() => onApply(null, p)}
              className="rounded bg-purple-600/30 px-2 py-0.5 text-purple-200 hover:bg-purple-600/50"
            >
              {p.home}-{p.away} <span className="text-purple-300/70">{pct(p.p_exact)}</span>
            </button>
          ))}
        </div>
      </div>

      <p className="mt-3 text-gray-500">
        1 {pct(home)} · X {pct(draw)} · 2 {pct(away)} · goles esperados{' '}
        {suggestion.expected_goals.home.toFixed(1).replace('.', ',')}-
        {suggestion.expected_goals.away.toFixed(1).replace('.', ',')}
      </p>
      <p className="mt-0.5 text-gray-600">{SOURCE_LABEL[suggestion.source]}</p>
    </div>
  );
}

// Points breakdown component
function PointsBreakdown({
  prediction,
  kickoff,
}: {
  prediction: Prediction;
  kickoff?: string;
}) {
  // El reparto cambio el 25/08/2026: el descanso paso a valer 3 y la diferencia
  // 2. Los partidos anteriores conservan su puntuacion, asi que el maximo de cada
  // barra depende de cuando se jugo. Debe cuadrar con SCORING_V2_FROM del backend.
  const nuevas = !kickoff || new Date(kickoff) >= new Date('2026-08-25T00:00:00Z');
  const points = [
    { label: 'Ganador', value: prediction.points_winner, max: 1 },
    { label: 'Descanso', value: prediction.points_halftime, max: nuevas ? 3 : 2 },
    { label: 'Diferencia', value: prediction.points_difference, max: nuevas ? 2 : 3 },
    { label: 'Exacto', value: prediction.points_exact, max: 4 },
  ];

  const total = prediction.points ?? 0;

  if (total === 0) {
    return (
      <div className="flex items-center gap-1 text-xs font-medium px-2 py-1 rounded-full bg-red-500/20 text-red-400">
        <X className="w-3 h-3" />
        0 puntos
      </div>
    );
  }

  return (
    <div className="bg-green-500/10 rounded-lg p-2 w-full">
      <div className="grid grid-cols-2 gap-1 text-xs">
        {points.map(
          (p) =>
            p.value != null &&
            p.value > 0 && (
              <div key={p.label} className="flex items-center justify-between">
                <span className="text-gray-400">{p.label}</span>
                <span className="text-green-400 font-medium">+{p.value}</span>
              </div>
            )
        )}
      </div>
      <div className="flex items-center justify-center gap-1 mt-2 pt-2 border-t border-green-500/20">
        <Check className="w-3 h-3 text-green-400" />
        <span className="text-green-400 font-bold">{total} puntos</span>
      </div>
    </div>
  );
}
