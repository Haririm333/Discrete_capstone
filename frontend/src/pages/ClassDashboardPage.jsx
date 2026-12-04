import React, { useEffect, useState } from 'react';
import { api } from '../api';

export default function ClassDashboardPage({ onOpenScript, onGoToInput }) {
  const [minutesPerScript, setMinutesPerScript] = useState(4.0);
  const [dashboard, setDashboard] = useState(null);
  const [scripts, setScripts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadAll = async (mins = minutesPerScript) => {
    setLoading(true);
    setError('');
    try {
      const [dData, sData] = await Promise.all([
        api.getDashboard(mins),
        api.listScripts(),
      ]);
      setDashboard(dData);
      setScripts(sData.scripts || []);
    } catch (e) {
      setError(e.message || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll(minutesPerScript);
  }, []);

  const handleMinutesChange = (val) => {
    const num = Math.max(0.5, Number(val) || 4.0);
    setMinutesPerScript(num);
    loadAll(num);
  };

  if (loading && !dashboard) {
    return <div className="max-w-7xl mx-auto p-8 text-sm font-mono">Loading class dashboard...</div>;
  }

  const maxBucket = Math.max(1, ...(dashboard?.score_distribution || []).map((b) => b.count));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header Bar */}
      <div className="border-2 border-black bg-white p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-xs font-mono uppercase tracking-wider text-navy font-semibold">
            Evaluator Overview | Discrete Mathematics Unit I
          </div>
          <h1 className="text-2xl font-bold text-black mt-0.5">Class Grading Dashboard</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onGoToInput}
            className="px-4 py-2 bg-navy text-white text-sm font-semibold border border-navy hover:bg-navy-dark"
          >
            + Grade New Script / Batch
          </button>
          <a
            href={api.exportCsvUrl()}
            download="StepCheck_Marks_Sheet.csv"
            className="px-4 py-2 bg-white text-navy text-sm font-semibold border-2 border-navy hover:bg-navy-light inline-flex items-center"
          >
            Export Marks Sheet (CSV)
          </a>
        </div>
      </div>

      {error && (
        <div className="border border-black bg-navy-light p-3 text-sm">{error}</div>
      )}

      {dashboard && (
        <>
          {/* KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="border-2 border-navy bg-navy text-white p-4">
              <div className="text-xs uppercase tracking-wide text-white/80">Graded Scripts</div>
              <div className="text-3xl font-mono font-bold mt-1">{dashboard.total_scripts}</div>
              <div className="text-xs font-mono mt-1">
                Confirmed: {dashboard.confirmed_count}
              </div>
            </div>

            <div className="border border-black bg-white p-4">
              <div className="text-xs uppercase tracking-wide text-navy font-semibold">
                Needs Human Review
              </div>
              <div className="text-3xl font-mono font-bold text-black mt-1">
                {dashboard.needs_human_review_count}
              </div>
              <div className="text-xs text-black/70 mt-1">
                Unparseable / skipped / mismatch
              </div>
            </div>

            <div className="border border-black bg-white p-4">
              <div className="text-xs uppercase tracking-wide text-navy font-semibold">
                ECF Protected Scripts
              </div>
              <div className="text-3xl font-mono font-bold text-black mt-1">
                {dashboard.ecf_applied_count}
              </div>
              <div className="text-xs text-black/70 mt-1">
                Error-Carried-Forward applied
              </div>
            </div>

            <div className="border border-black bg-white p-4">
              <div className="text-xs uppercase tracking-wide text-navy font-semibold">
                Top Failing Step
              </div>
              <div className="text-sm font-mono font-bold text-black mt-2">
                {dashboard.most_common_failing_step
                  ? `${dashboard.most_common_failing_step.step} (${dashboard.most_common_failing_step.count})`
                  : 'None recorded'}
              </div>
              <div className="text-xs text-black/70 mt-1">
                Most frequent error location
              </div>
            </div>

            <div className="border border-black bg-white p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs uppercase tracking-wide text-navy font-semibold">
                  Est. Time Saved
                </span>
                <label className="text-[11px] font-mono flex items-center gap-1">
                  min/script:
                  <input
                    type="number"
                    min="0.5"
                    step="0.5"
                    value={minutesPerScript}
                    onChange={(e) => handleMinutesChange(e.target.value)}
                    className="w-12 border border-black px-1 py-0.5 text-right font-mono"
                  />
                </label>
              </div>
              <div className="text-2xl font-mono font-bold text-navy mt-1">
                {dashboard.time_saved.estimated_saved_minutes} min
              </div>
              <div className="text-xs text-black/70 mt-1">
                Manual {dashboard.time_saved.manual_total_minutes}m vs {dashboard.time_saved.stepcheck_assisted_minutes}m
              </div>
            </div>
          </div>

          {/* Most Common Mistake + Score Distribution */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <section className="lg:col-span-6 border border-black bg-white p-5">
              <h2 className="text-sm font-bold text-navy uppercase tracking-wide border-b border-black pb-2 mb-4">
                Score Distribution
              </h2>
              <div className="space-y-3">
                {dashboard.score_distribution.map((b) => {
                  const widthPct = Math.round((b.count / maxBucket) * 100);
                  return (
                    <div key={b.range} className="space-y-1">
                      <div className="flex justify-between text-xs font-mono">
                        <span className="font-bold">{b.range}</span>
                        <span>{b.count} script(s)</span>
                      </div>
                      <div className="w-full h-4 border border-black bg-white">
                        <div className="h-full bg-navy" style={{ width: `${widthPct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="lg:col-span-6 border border-black bg-white p-5 space-y-4">
              <h2 className="text-sm font-bold text-navy uppercase tracking-wide border-b border-black pb-2">
                Mistake Analysis
              </h2>
              <div className="border border-black bg-navy-light/50 p-3 text-sm">
                <span className="font-bold text-navy">Most Common Mistake Type: </span>
                <span className="font-mono">
                  {dashboard.most_common_mistake_type
                    ? `${dashboard.most_common_mistake_type.mistake} (${dashboard.most_common_mistake_type.count})`
                    : 'No mistakes recorded'}
                </span>
              </div>
              {dashboard.mistake_breakdown.length > 0 && (
                <table className="w-full text-xs border-collapse border border-black">
                  <thead>
                    <tr className="bg-navy text-white text-left">
                      <th className="border border-black px-2 py-1.5">Mistake Classification</th>
                      <th className="border border-black px-2 py-1.5 text-right">Occurrences</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboard.mistake_breakdown.map((m) => (
                      <tr key={m.mistake}>
                        <td className="border border-black px-2 py-1.5">{m.mistake}</td>
                        <td className="border border-black px-2 py-1.5 text-right font-mono font-bold">{m.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          </div>

          {/* Per-Question Average */}
          <section className="border border-black bg-white p-5">
            <h2 className="text-sm font-bold text-navy uppercase tracking-wide border-b border-black pb-2 mb-3">
              Per-Question Average
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse border border-black">
                <thead>
                  <tr className="bg-navy text-white text-left">
                    <th className="border border-black px-3 py-2">Question ID</th>
                    <th className="border border-black px-3 py-2">Title</th>
                    <th className="border border-black px-3 py-2">Type</th>
                    <th className="border border-black px-3 py-2 text-right">Scripts</th>
                    <th className="border border-black px-3 py-2 text-right">Average Score</th>
                  </tr>
                </thead>
                <tbody>
                  {dashboard.per_question_average.map((pq) => (
                    <tr key={pq.question_id} className="hover:bg-navy-light/30">
                      <td className="border border-black px-3 py-2 font-mono font-bold text-navy">{pq.question_id}</td>
                      <td className="border border-black px-3 py-2 font-mono text-xs">{pq.title}</td>
                      <td className="border border-black px-3 py-2 font-mono text-xs">{pq.type}</td>
                      <td className="border border-black px-3 py-2 text-right font-mono">{pq.scripts_count}</td>
                      <td className="border border-black px-3 py-2 text-right font-mono font-bold">
                        {pq.avg_score} / {pq.avg_max} ({pq.avg_pct}%)
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {/* Scripts Roster */}
      <section className="border-2 border-black bg-white p-5">
        <h2 className="text-sm font-bold text-navy uppercase tracking-wide border-b border-black pb-2 mb-3">
          Student Scripts Queue ({scripts.length})
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse border border-black">
            <thead>
              <tr className="bg-navy text-white text-left">
                <th className="border border-black px-3 py-2">Script ID</th>
                <th className="border border-black px-3 py-2">Student</th>
                <th className="border border-black px-3 py-2">Question</th>
                <th className="border border-black px-3 py-2 text-right">Marks</th>
                <th className="border border-black px-3 py-2">Flags</th>
                <th className="border border-black px-3 py-2">Actions</th>
              </tr>
            </thead>
            <tbody>
              {scripts.map((sc) => {
                const g = sc.grading;
                return (
                  <tr key={sc.id} className="hover:bg-navy-light/40">
                    <td className="border border-black px-3 py-2 font-mono text-xs font-bold text-navy">{sc.id}</td>
                    <td className="border border-black px-3 py-2">
                      <span className="font-semibold">{sc.student_name}</span>{' '}
                      <span className="text-xs font-mono text-black/70">({sc.student_id})</span>
                    </td>
                    <td className="border border-black px-3 py-2 font-mono text-xs">{sc.question_id}</td>
                    <td className="border border-black px-3 py-2 text-right font-mono font-bold">
                      {g.total_awarded} / {g.total_max}
                    </td>
                    <td className="border border-black px-3 py-2 text-xs font-mono">
                      <div className="flex flex-wrap gap-1">
                        {g.needs_human_review && (
                          <span className="px-1.5 py-0.5 bg-black text-white">NEEDS REVIEW</span>
                        )}
                        {g.ecf_used && (
                          <span className="px-1.5 py-0.5 bg-navy-light text-navy border border-navy">ECF</span>
                        )}
                        {sc.evaluator_confirmed ? (
                          <span className="px-1.5 py-0.5 bg-navy text-white">CONFIRMED</span>
                        ) : (
                          <span className="px-1.5 py-0.5 border border-black">PROPOSED</span>
                        )}
                      </div>
                    </td>
                    <td className="border border-black px-3 py-2">
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => onOpenScript(sc.id)}
                          className="px-3 py-1 text-xs font-semibold bg-navy text-white border border-navy hover:bg-navy-dark"
                        >
                          Review Timeline
                        </button>
                        <a
                          href={api.exportPdfUrl(sc.id)}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="px-2.5 py-1 text-xs font-semibold border border-black bg-white hover:bg-navy-light"
                        >
                          PDF
                        </a>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
