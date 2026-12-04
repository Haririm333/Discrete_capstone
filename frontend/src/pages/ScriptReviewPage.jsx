import React, { useEffect, useState } from 'react';
import { api } from '../api';

function verdictStyle(verdict) {
  switch (verdict) {
    case 'VALID_JUSTIFIED':
      return {
        card: 'border-2 border-navy bg-white',
        badge: 'bg-navy text-white border-navy',
        dot: 'bg-navy text-white border-navy',
      };
    case 'VALID_UNJUSTIFIED':
      return {
        card: 'border-2 border-dashed border-navy bg-navy-light/30',
        badge: 'bg-navy-light text-navy border-navy',
        dot: 'bg-white text-navy border-2 border-navy',
      };
    case 'INVALID':
      return {
        card: 'border-2 border-black bg-white',
        badge: 'bg-black text-white border-black',
        dot: 'bg-black text-white border-black',
      };
    default: // UNPARSEABLE
      return {
        card: 'border-4 border-black bg-navy-light/20',
        badge: 'bg-black text-white border-black',
        dot: 'bg-black text-white border-black',
      };
  }
}

export default function ScriptReviewPage({ selectedScriptId, onSelectScriptId }) {
  const [scripts, setScripts] = useState([]);
  const [filterMode, setFilterMode] = useState('all'); // 'all' | 'review' | 'confirmed'
  const [activeScript, setActiveScript] = useState(null);
  const [expandedSteps, setExpandedSteps] = useState({});

  // Override state
  const [stepOverrides, setStepOverrides] = useState({});
  const [methodOverride, setMethodOverride] = useState('');
  const [finalOverride, setFinalOverride] = useState('');
  const [presOverride, setPresOverride] = useState('');
  const [evaluatorNote, setEvaluatorNote] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');

  const loadScriptList = async () => {
    const data = await api.listScripts();
    const list = data.scripts || [];
    setScripts(list);
    if (!selectedScriptId && list.length > 0) {
      onSelectScriptId(list[0].id);
    }
  };

  const loadScriptDetail = async (id) => {
    if (!id) return;
    const sc = await api.getScript(id);
    setActiveScript(sc);
    setSaveMsg('');

    const g = sc.grading || {};
    const bd = g.breakdown || {};
    setMethodOverride(String(bd.method_marks ?? 0));
    setFinalOverride(String(bd.final_answer_marks ?? 0));
    setPresOverride(String(bd.presentation_marks ?? 0));
    setEvaluatorNote(g.evaluator_note || '');

    const ovInit = {};
    const expInit = {};
    for (const st of g.steps || []) {
      ovInit[st.line_num] = {
        marks_awarded: String(st.marks_awarded ?? 0),
        comment: st.evaluator_comment || '',
      };
      // Automatically expand INVALID and UNPARSEABLE steps
      if (st.verdict === 'INVALID' || st.verdict === 'UNPARSEABLE') {
        expInit[st.line_num] = true;
      }
    }
    setStepOverrides(ovInit);
    setExpandedSteps(expInit);
  };

  useEffect(() => {
    loadScriptList();
  }, []);

  useEffect(() => {
    if (selectedScriptId) {
      loadScriptDetail(selectedScriptId);
    }
  }, [selectedScriptId]);

  const handleSaveOverrides = async () => {
    if (!activeScript) return;
    setSaving(true);
    setSaveMsg('');
    try {
      const ovList = Object.entries(stepOverrides).map(([ln, obj]) => ({
        line_num: Number(ln),
        marks_awarded: Number(obj.marks_awarded) || 0,
        comment: obj.comment || '',
      }));
      const updated = await api.overrideScript(activeScript.id, {
        step_overrides: ovList,
        method_override: Number(methodOverride),
        final_override: Number(finalOverride),
        presentation_override: Number(presOverride),
        evaluator_note: evaluatorNote,
      });
      setActiveScript(updated);
      setSaveMsg('Marks confirmed and saved to database.');
      loadScriptList();
    } catch (e) {
      setSaveMsg(`Error: ${e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const filteredScripts = scripts.filter((s) => {
    if (filterMode === 'review') return Boolean(s.grading?.needs_human_review);
    if (filterMode === 'confirmed') return Boolean(s.evaluator_confirmed);
    return true;
  });

  const g = activeScript?.grading;
  const q = activeScript?.question;
  const bd = g?.breakdown || {};
  const rubric = g?.rubric || {};

  // Live preview of overridden total
  const previewStepSum = Object.values(stepOverrides).reduce(
    (acc, o) => acc + (Number(o.marks_awarded) || 0),
    0
  );
  const previewCappedSteps = Math.min(Number(rubric.step_marks ?? 4), previewStepSum);
  const previewTotal = (
    previewCappedSteps +
    (Number(methodOverride) || 0) +
    (Number(finalOverride) || 0) +
    (Number(presOverride) || 0)
  ).toFixed(2);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Sidebar: Scripts Queue */}
        <aside className="lg:col-span-4 border-2 border-black bg-white p-4 space-y-3 h-fit">
          <div className="flex items-center justify-between border-b border-black pb-2">
            <h2 className="text-sm font-bold uppercase text-navy">Scripts ({filteredScripts.length})</h2>
            <select
              value={filterMode}
              onChange={(e) => setFilterMode(e.target.value)}
              className="border border-black px-2 py-1 text-xs bg-white"
              aria-label="Filter scripts"
            >
              <option value="all">All Scripts</option>
              <option value="review">Needs Human Review</option>
              <option value="confirmed">Confirmed</option>
            </select>
          </div>

          <div className="max-h-[650px] overflow-y-auto divide-y divide-black/20 border border-black">
            {filteredScripts.map((sc) => {
              const selected = sc.id === activeScript?.id;
              return (
                <button
                  key={sc.id}
                  type="button"
                  onClick={() => onSelectScriptId(sc.id)}
                  className={`w-full text-left p-3 transition-colors ${
                    selected ? 'bg-navy text-white' : 'bg-white text-black hover:bg-navy-light/50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold">{sc.id}</span>
                    <span className="font-mono text-xs font-bold">
                      {sc.grading?.total_awarded} / {sc.grading?.total_max}
                    </span>
                  </div>
                  <div className="text-sm font-semibold mt-0.5">{sc.student_name}</div>
                  <div className={`text-xs font-mono mt-1 flex flex-wrap gap-1 ${selected ? 'text-white/85' : 'text-black/70'}`}>
                    <span>{sc.question_id}</span>
                    {sc.grading?.needs_human_review && <span>| REVIEW</span>}
                    {sc.grading?.ecf_used && <span>| ECF</span>}
                    {sc.evaluator_confirmed && <span>| CONFIRMED</span>}
                  </div>
                </button>
              );
            })}
          </div>
        </aside>

        {/* Main Panel: Vertical Timeline + Evaluator Overrides */}
        <main className="lg:col-span-8 space-y-5">
          {!activeScript ? (
            <div className="border-2 border-black bg-white p-8 text-sm">Select a script from the left panel to review.</div>
          ) : (
            <>
              {/* Header & Problem Info */}
              <section className="border-2 border-black bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-black pb-3">
                  <div>
                    <div className="text-xs font-mono uppercase text-navy font-semibold">
                      Script {activeScript.id} | {activeScript.student_name} ({activeScript.student_id})
                    </div>
                    <h1 className="text-xl font-bold text-black mt-0.5">{q?.title || activeScript.question_id}</h1>
                    <p className="text-sm text-black/80 mt-1">{q?.prompt}</p>
                  </div>

                  <div className="text-right space-y-2">
                    <div className="px-4 py-2 bg-navy text-white font-mono text-lg font-bold border border-navy">
                      {g.total_awarded} / {g.total_max}
                    </div>
                    <a
                      href={api.exportPdfUrl(activeScript.id)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-block px-3 py-1 text-xs font-semibold border border-black bg-white hover:bg-navy-light"
                    >
                      Export Feedback PDF
                    </a>
                  </div>
                </div>

                {/* Reference Context */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono">
                  {q?.start_expr && (
                    <div className="border border-black p-2.5 bg-navy-light/40">
                      <span className="font-bold text-navy">Start: </span>{q.start_expr}
                    </div>
                  )}
                  {q?.answer_key && (
                    <div className="border border-black p-2.5 bg-navy-light/40">
                      <span className="font-bold text-navy">Answer Key: </span>{q.answer_key}
                    </div>
                  )}
                  {q?.premises && (
                    <div className="sm:col-span-2 border border-black p-2.5 bg-navy-light/40">
                      <span className="font-bold text-navy">Premises: </span>
                      {q.premises.join(' , ')} <span className="font-bold">| Conclusion:</span> {q.conclusion}
                    </div>
                  )}
                </div>

                {/* Set / Boolean Translation Notice */}
                {g.start_translation && (
                  <div className="border border-navy bg-navy-light/30 p-3 text-xs space-y-1">
                    <div className="font-bold uppercase text-navy">
                      Set-to-Propositional Translation (Element Membership: x in A -&gt; a)
                    </div>
                    <div className="font-mono">
                      Start expression translated: <span className="font-bold">{g.start_translation}</span>
                    </div>
                    {Array.isArray(g.start_translation_steps) && g.start_translation_steps.length > 0 && (
                      <div className="font-mono text-black/80">
                        Mapping: {g.start_translation_steps.map((t) => `${t.set_symbol} -> ${t.prop_var} (${t.membership})`).join('; ')}
                      </div>
                    )}
                  </div>
                )}

                {g.ecf_used && (
                  <div className="border border-black bg-navy-light px-3 py-2 text-xs font-medium">
                    <strong>Error-Carried-Forward (ECF) Active:</strong> After line {g.first_error_line}, subsequent steps were verified against the student&apos;s own line so the single slip is penalized once.
                  </div>
                )}
              </section>

              {/* Vertical Step Timeline */}
              <section className="border-2 border-black bg-white p-5 space-y-4">
                <h2 className="text-sm font-bold uppercase text-navy border-b border-black pb-2">
                  Student Working — Vertical Verification Timeline
                </h2>

                <div className="relative pl-6 border-l-2 border-navy space-y-4">
                  {(g.steps || []).map((st) => {
                    const sty = verdictStyle(st.verdict);
                    const isExpanded = Boolean(expandedSteps[st.line_num]);
                    const ov = stepOverrides[st.line_num] || { marks_awarded: String(st.marks_awarded ?? 0), comment: '' };
                    const hasFailDetail = st.verdict === 'INVALID' || st.verdict === 'UNPARSEABLE';

                    return (
                      <div key={st.line_num} className={`relative p-4 ${sty.card}`}>
                        {/* Timeline Marker */}
                        <span
                          className={`absolute -left-[35px] top-4 w-6 h-6 rounded-full flex items-center justify-center font-mono text-xs font-bold border ${sty.dot}`}
                        >
                          {st.line_num}
                        </span>

                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="space-y-1 flex-1 min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className={`px-2 py-0.5 text-[11px] font-mono font-bold border ${sty.badge}`}>
                                {st.verdict}
                              </span>
                              {st.ecf_applied && (
                                <span className="px-2 py-0.5 text-[11px] font-mono font-bold bg-navy-light text-navy border border-navy">
                                  ECF
                                </span>
                              )}
                              {st.law_mismatch && (
                                <span className="px-2 py-0.5 text-[11px] font-mono font-bold bg-black text-white">
                                  LAW MISMATCH
                                </span>
                              )}
                              {st.overridden && (
                                <span className="px-2 py-0.5 text-[11px] font-mono font-bold border border-navy text-navy">
                                  OVERRIDDEN
                                </span>
                              )}
                            </div>

                            <div className="font-mono text-base font-bold text-black break-all pt-1">
                              {st.formula}
                            </div>

                            {st.translation && (
                              <div className="font-mono text-xs text-navy">
                                Propositional translation: {st.translation}
                              </div>
                            )}

                            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-black/80 pt-1">
                              <span>
                                <strong>Cited Law:</strong>{' '}
                                <span className="font-mono">{st.cited_law || '(none)'}</span>
                              </span>
                              <span>
                                <strong>Detected Law:</strong>{' '}
                                <span className="font-mono">
                                  {(st.detected_laws || []).length > 0 ? st.detected_laws.join(', ') : 'None'}
                                </span>
                              </span>
                            </div>

                            <div className="text-xs text-black pt-1">
                              <strong>Reason:</strong> {st.reason}
                            </div>
                          </div>

                          {/* Step Marks + Inline Override */}
                          <div className="border border-black bg-navy-light/30 p-2.5 w-full sm:w-52 space-y-1.5 text-xs">
                            <div className="flex items-center justify-between font-mono font-bold">
                              <span>Marks:</span>
                              <span>{st.marks_awarded} / {st.marks_max}</span>
                            </div>
                            <label className="flex items-center justify-between gap-2">
                              <span>Override:</span>
                              <input
                                type="number"
                                step="0.25"
                                min="0"
                                max={st.marks_max || 10}
                                value={ov.marks_awarded}
                                onChange={(e) =>
                                  setStepOverrides((prev) => ({
                                    ...prev,
                                    [st.line_num]: { ...ov, marks_awarded: e.target.value },
                                  }))
                                }
                                className="w-20 border border-black px-1.5 py-0.5 font-mono text-right bg-white"
                              />
                            </label>
                            <input
                              type="text"
                              placeholder="Evaluator comment..."
                              value={ov.comment}
                              onChange={(e) =>
                                setStepOverrides((prev) => ({
                                  ...prev,
                                  [st.line_num]: { ...ov, comment: e.target.value },
                                }))
                              }
                              className="w-full border border-black px-1.5 py-1 text-xs bg-white"
                            />
                          </div>
                        </div>

                        {/* Expandable Diagnostics for INVALID / UNPARSEABLE */}
                        {hasFailDetail && (
                          <div className="mt-3 pt-2 border-t border-black/30">
                            <button
                              type="button"
                              onClick={() =>
                                setExpandedSteps((prev) => ({ ...prev, [st.line_num]: !isExpanded }))
                              }
                              className="text-xs font-bold uppercase text-navy underline"
                            >
                              {isExpanded ? 'Hide Error Diagnosis & Evidence' : 'Show Error Diagnosis & Evidence'}
                            </button>

                            {isExpanded && (
                              <div className="mt-3 space-y-3 text-xs">
                                {st.verdict === 'UNPARSEABLE' && (
                                  <div className="border border-black bg-white p-3 font-mono">
                                    <div>
                                      <strong>ParseError (1-based column {st.parse_error_col}):</strong> {st.mismatch_note}
                                    </div>
                                    <div className="mt-1 text-navy">
                                      {st.formula}
                                      <br />
                                      {' '.repeat(Math.max(0, (st.parse_error_col || 1) - 1))}^
                                    </div>
                                  </div>
                                )}

                                {st.error_classification && (
                                  <div className="border border-black bg-navy-light/40 p-3 space-y-1">
                                    <div>
                                      <strong className="text-navy">Classified Mistake: </strong>
                                      {st.error_classification.mistake_label}
                                    </div>
                                    <div className="font-mono">
                                      <strong className="text-navy">Suggested Correct Line: </strong>
                                      {st.error_classification.suggested_correction}
                                    </div>
                                  </div>
                                )}

                                {st.counterexample && (
                                  <div className="border border-black bg-white p-3 font-mono space-y-1">
                                    <div>
                                      <strong className="text-navy">DPLL Counterexample (NOT(a &lt;-&gt; b) SAT): </strong>
                                      {Object.entries(st.counterexample)
                                        .map(([k, v]) => `${k}=${v ? 'T' : 'F'}`)
                                        .join(', ')}
                                    </div>
                                    {st.eval_before !== undefined && (
                                      <div>
                                        Before ({st.compared_against}) = <strong>{st.eval_before ? 'T' : 'F'}</strong> | After ({st.parsed_formula}) = <strong>{st.eval_after ? 'T' : 'F'}</strong>
                                      </div>
                                    )}
                                  </div>
                                )}

                                {st.truth_table_evidence && (
                                  <div className="overflow-x-auto border border-black">
                                    <table className="w-full font-mono text-xs border-collapse">
                                      <thead>
                                        <tr className="bg-navy text-white">
                                          {st.truth_table_evidence.variables.map((v) => (
                                            <th key={v} className="border border-black px-2 py-1">{v}</th>
                                          ))}
                                          <th className="border border-black px-2 py-1">
                                            Before: {st.truth_table_evidence.before_label}
                                          </th>
                                          <th className="border border-black px-2 py-1">
                                            After: {st.truth_table_evidence.after_label}
                                          </th>
                                          <th className="border border-black px-2 py-1">Status</th>
                                        </tr>
                                      </thead>
                                      <tbody>
                                        {st.truth_table_evidence.rows.map((r, rIdx) => (
                                          <tr
                                            key={rIdx}
                                            className={r.matches ? 'bg-white' : 'bg-black text-white font-bold'}
                                          >
                                            {st.truth_table_evidence.variables.map((v) => (
                                              <td key={v} className="border border-black px-2 py-1 text-center">
                                                {r.assignment[v] ? 'T' : 'F'}
                                              </td>
                                            ))}
                                            <td className="border border-black px-2 py-1 text-center">{r.eval_before}</td>
                                            <td className="border border-black px-2 py-1 text-center">{r.eval_after}</td>
                                            <td className="border border-black px-2 py-1 text-center">
                                              {r.matches ? 'Match' : 'COUNTEREXAMPLE'}
                                            </td>
                                          </tr>
                                        ))}
                                      </tbody>
                                    </table>
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Component Marks & Evaluator Confirmation */}
              <section className="border-2 border-black bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black pb-2">
                  <h2 className="text-sm font-bold uppercase text-navy">
                    Rubric Breakdown & Evaluator Confirmation
                  </h2>
                  <div className="font-mono text-sm font-bold text-navy">
                    Live Total Preview: {previewTotal} / {g.total_max}
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
                  <div className="border border-black p-3 bg-navy-light/30">
                    <div className="font-bold text-navy uppercase">Step Marks</div>
                    <div className="font-mono text-base font-bold mt-1">
                      {previewCappedSteps.toFixed(2)} / {rubric.step_marks}
                    </div>
                  </div>
                  <div className="border border-black p-3">
                    <label className="font-bold text-navy uppercase block">
                      Method ({rubric.method_marks})
                    </label>
                    <input
                      type="number"
                      step="0.25"
                      min="0"
                      max={rubric.method_marks}
                      value={methodOverride}
                      onChange={(e) => setMethodOverride(e.target.value)}
                      className="mt-1 w-full border border-black px-2 py-1 font-mono"
                    />
                    <div className="text-[11px] text-black/75 mt-1">{bd.method_reason}</div>
                  </div>
                  <div className="border border-black p-3">
                    <label className="font-bold text-navy uppercase block">
                      Final Answer ({rubric.final_answer_marks})
                    </label>
                    <input
                      type="number"
                      step="0.25"
                      min="0"
                      max={rubric.final_answer_marks}
                      value={finalOverride}
                      onChange={(e) => setFinalOverride(e.target.value)}
                      className="mt-1 w-full border border-black px-2 py-1 font-mono"
                    />
                    <div className="text-[11px] text-black/75 mt-1">{bd.final_reason}</div>
                  </div>
                  <div className="border border-black p-3">
                    <label className="font-bold text-navy uppercase block">
                      Presentation ({rubric.presentation_marks})
                    </label>
                    <input
                      type="number"
                      step="0.25"
                      min="0"
                      max={rubric.presentation_marks}
                      value={presOverride}
                      onChange={(e) => setPresOverride(e.target.value)}
                      className="mt-1 w-full border border-black px-2 py-1 font-mono"
                    />
                    <div className="text-[11px] text-black/75 mt-1">{bd.presentation_reason}</div>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="eval-note">
                    Overall Evaluator Note
                  </label>
                  <input
                    id="eval-note"
                    type="text"
                    value={evaluatorNote}
                    onChange={(e) => setEvaluatorNote(e.target.value)}
                    placeholder="Optional final evaluation remark..."
                    className="w-full border border-black px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3">
                  {saveMsg ? (
                    <span className="text-xs font-mono font-bold text-navy">{saveMsg}</span>
                  ) : (
                    <span className="text-xs text-black/70">
                      Adjust any step/component mark above and confirm to persist.
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={handleSaveOverrides}
                    disabled={saving}
                    className="px-5 py-2.5 bg-navy text-white text-sm font-semibold border border-navy hover:bg-navy-dark disabled:opacity-50"
                  >
                    {saving ? 'Saving...' : 'Confirm & Save Evaluation'}
                  </button>
                </div>
              </section>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
