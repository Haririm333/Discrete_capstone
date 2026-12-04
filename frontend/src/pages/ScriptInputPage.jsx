import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import SymbolKeypad from '../components/SymbolKeypad';

const SAMPLE_BATCH_CSV = `student_id,student_name,question_id,lines_text
STU-201,Priya Sharma,Q_EQ_DEMORGAN,"1. ~(~p | q) | Implication Elimination;;2. ~(~p) & ~q | De Morgan;;3. p & ~q | Double Negation"
STU-202,Karan Patel,Q_EQ_DEMORGAN,"1. ~(~p | q) | Implication Elimination;;2. ~(~p) | ~q | De Morgan;;3. p | ~q | Double Negation"`;

export default function ScriptInputPage({ onScriptGraded, onBatchDone }) {
  const [questions, setQuestions] = useState([]);
  const [laws, setLaws] = useState([]);
  const [deductionRules, setDeductionRules] = useState([]);
  const [questionId, setQuestionId] = useState('');
  const [mode, setMode] = useState('editor'); // 'editor' | 'paste' | 'batch'

  const [studentId, setStudentId] = useState('STU-301');
  const [studentName, setStudentName] = useState('Student');
  const [steps, setSteps] = useState([
    { line_num: 1, formula: '~(~p | q)', cited_law: 'Implication Elimination', cited_lines: '' },
    { line_num: 2, formula: '~(~p) & ~q', cited_law: 'De Morgan', cited_lines: '' },
    { line_num: 3, formula: 'p & ~q', cited_law: 'Double Negation', cited_lines: '' },
  ]);
  const [rawText, setRawText] = useState(
    '1. ~(~p | q) | Implication Elimination\n2. ~(~p) & ~q | De Morgan\n3. p & ~q | Double Negation'
  );
  const [ttGrid, setTtGrid] = useState([]);
  const [batchText, setBatchText] = useState(SAMPLE_BATCH_CSV);
  const [batchFormat, setBatchFormat] = useState('csv'); // 'csv' | 'json'

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [batchSummary, setBatchSummary] = useState(null);
  const activeInputRef = useRef({ type: 'step', idx: 0, el: null });

  useEffect(() => {
    api.listQuestions().then((d) => {
      const qs = d.questions || [];
      setQuestions(qs);
      if (qs.length > 0 && !questionId) {
        setQuestionId(qs[0].id);
      }
    });
    api.listLaws().then((d) => {
      setLaws(d.rewrite_laws || []);
      setDeductionRules(d.deduction_rules || []);
    });
  }, []);

  const selectedQ = questions.find((q) => q.id === questionId);

  useEffect(() => {
    if (selectedQ?.type === 'truth_table' && selectedQ.table_meta) {
      const rows = selectedQ.table_meta.assignments.length;
      const cols = selectedQ.table_meta.fill_headers.length;
      setTtGrid(Array.from({ length: rows }, () => Array(cols).fill('')));
    }
  }, [questionId]);

  const insertSymbol = (sym) => {
    const refObj = activeInputRef.current;
    const el = refObj.el;
    if (mode === 'paste' && el) {
      const start = el.selectionStart ?? el.value.length;
      const end = el.selectionEnd ?? el.value.length;
      const next = el.value.slice(0, start) + sym + el.value.slice(end);
      setRawText(next);
      requestAnimationFrame(() => {
        el.focus();
        el.setSelectionRange(start + sym.length, start + sym.length);
      });
      return;
    }
    const idx = refObj.idx ?? 0;
    setSteps((prev) =>
      prev.map((st, i) => {
        if (i !== idx) return st;
        if (el) {
          const start = el.selectionStart ?? st.formula.length;
          const end = el.selectionEnd ?? st.formula.length;
          return { ...st, formula: st.formula.slice(0, start) + sym + st.formula.slice(end) };
        }
        return { ...st, formula: st.formula + sym };
      })
    );
  };

  const handleSubmitSingle = async (e) => {
    e.preventDefault();
    if (!selectedQ) return;
    setSubmitting(true);
    setError('');
    try {
      const payload = {
        student_id: studentId,
        student_name: studentName,
        question_id: selectedQ.id,
      };
      if (selectedQ.type === 'truth_table') {
        payload.truth_table_grid = ttGrid;
      } else if (mode === 'paste') {
        payload.raw_text = rawText;
      } else {
        payload.lines = steps.map((s, idx) => ({
          line_num: idx + 1,
          formula: s.formula,
          cited_law: s.cited_law,
          cited_lines: s.cited_lines
            ? String(s.cited_lines)
                .split(',')
                .map((x) => parseInt(x.trim(), 10))
                .filter((n) => !Number.isNaN(n))
            : null,
        }));
      }
      const graded = await api.gradeScript(payload);
      onScriptGraded(graded.id);
    } catch (err) {
      setError(err.message || 'Failed to grade script.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleBatchSubmit = async () => {
    setSubmitting(true);
    setError('');
    setBatchSummary(null);
    try {
      let res;
      if (batchFormat === 'json') {
        const parsed = JSON.parse(batchText);
        res = await api.batchGradeScripts({ scripts: Array.isArray(parsed) ? parsed : [parsed] });
      } else {
        res = await api.batchGradeScripts({ question_id: questionId, csv_text: batchText });
      }
      setBatchSummary(res);
    } catch (err) {
      setError(err.message || 'Batch grading failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleBatchFile = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.name.endsWith('.json')) setBatchFormat('json');
    else setBatchFormat('csv');
    const reader = new FileReader();
    reader.onload = () => setBatchText(String(reader.result || ''));
    reader.readAsText(file);
  };

  const lawOptions = selectedQ?.type === 'deduction_proof' ? deductionRules : ['Given', ...laws];

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="border-2 border-black bg-white p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-xs font-mono uppercase text-navy font-semibold">Evaluator Input</div>
          <h1 className="text-2xl font-bold text-black">Script Input &amp; Automated Grading</h1>
        </div>

        <div className="flex flex-wrap gap-2">
          {[
            { id: 'editor', label: 'Step-by-Step Editor' },
            { id: 'paste', label: 'Paste Text' },
            { id: 'batch', label: 'Batch CSV / JSON' },
          ].map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`px-3.5 py-2 text-xs font-semibold border ${
                mode === m.id ? 'bg-navy text-white border-navy' : 'bg-white text-black border-black'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="border border-black bg-navy-light p-3 text-sm">{error}</div>
      )}

      {mode !== 'batch' ? (
        <form onSubmit={handleSubmitSingle} className="border-2 border-black bg-white p-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="si-qid">
                Question
              </label>
              <select
                id="si-qid"
                value={questionId}
                onChange={(e) => setQuestionId(e.target.value)}
                className="w-full border border-black px-3 py-2 text-sm bg-white"
              >
                {questions.map((q) => (
                  <option key={q.id} value={q.id}>
                    {q.id}: {q.title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="si-sid">
                Student ID
              </label>
              <input
                id="si-sid"
                type="text"
                value={studentId}
                onChange={(e) => setStudentId(e.target.value)}
                className="w-full border border-black px-3 py-2 font-mono text-sm"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="si-sname">
                Student Name
              </label>
              <input
                id="si-sname"
                type="text"
                value={studentName}
                onChange={(e) => setStudentName(e.target.value)}
                className="w-full border border-black px-3 py-2 text-sm"
                required
              />
            </div>
          </div>

          {selectedQ && (
            <div className="border border-black bg-navy-light/40 p-3 text-xs space-y-1">
              <div className="font-bold text-navy">{selectedQ.prompt}</div>
              {selectedQ.start_expr && (
                <div className="font-mono">
                  Start: <strong>{selectedQ.start_expr}</strong> | Answer Key: <strong>{selectedQ.answer_key}</strong>
                </div>
              )}
              {selectedQ.premises && (
                <div className="font-mono">
                  Premises: <strong>{selectedQ.premises.join(', ')}</strong> | Conclusion: <strong>{selectedQ.conclusion}</strong>
                </div>
              )}
            </div>
          )}

          {selectedQ?.type === 'truth_table' && selectedQ.table_meta ? (
            <div className="overflow-x-auto border border-black">
              <table className="w-full font-mono text-sm border-collapse">
                <thead>
                  <tr className="bg-navy text-white">
                    {selectedQ.table_meta.variables.map((v) => (
                      <th key={v} className="border border-black px-3 py-1.5">{v}</th>
                    ))}
                    {selectedQ.table_meta.fill_headers.map((h, i) => (
                      <th key={i} className="border border-black px-3 py-1.5">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {selectedQ.table_meta.assignments.map((asgn, rIdx) => (
                    <tr key={rIdx}>
                      {selectedQ.table_meta.variables.map((v) => (
                        <td key={v} className="border border-black px-3 py-1.5 text-center bg-navy-light/50 font-bold">
                          {asgn[v] ? 'T' : 'F'}
                        </td>
                      ))}
                      {selectedQ.table_meta.fill_headers.map((_, cIdx) => {
                        const val = ttGrid[rIdx]?.[cIdx] || '';
                        return (
                          <td key={cIdx} className="border border-black p-1 text-center">
                            <button
                              type="button"
                              onClick={() => {
                                const nextVal = val === '' ? 'T' : val === 'T' ? 'F' : '';
                                setTtGrid((prev) =>
                                  prev.map((row, ri) =>
                                    ri === rIdx ? row.map((cell, ci) => (ci === cIdx ? nextVal : cell)) : row
                                  )
                                );
                              }}
                              className={`w-16 py-1 border font-bold ${
                                val === 'T' ? 'bg-navy text-white border-navy' : val === 'F' ? 'bg-black text-white border-black' : 'bg-white border-black/40'
                              }`}
                            >
                              {val || '--'}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : mode === 'paste' ? (
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-black" htmlFor="si-raw">
                Paste numbered lines (format: <span className="font-mono">1. formula | law</span> or <span className="font-mono">1. formula | rule | 1, 2</span>):
              </label>
              <textarea
                id="si-raw"
                rows={7}
                value={rawText}
                onFocus={(e) => {
                  activeInputRef.current = { type: 'paste', el: e.target };
                }}
                onChange={(e) => setRawText(e.target.value)}
                className="w-full border border-black p-3 font-mono text-sm"
              />
              <SymbolKeypad onInsert={insertSymbol} questionType={selectedQ?.type} />
            </div>
          ) : (
            <div className="space-y-3">
              <div className="overflow-x-auto border border-black">
                <table className="w-full text-sm border-collapse">
                  <thead>
                    <tr className="bg-navy text-white text-left text-xs">
                      <th className="border border-black px-2 py-1.5 w-12">Line</th>
                      <th className="border border-black px-2 py-1.5">Formula</th>
                      <th className="border border-black px-2 py-1.5 w-52">Cited Law / Rule</th>
                      {selectedQ?.type === 'deduction_proof' && (
                        <th className="border border-black px-2 py-1.5 w-28">Cited Lines</th>
                      )}
                      <th className="border border-black px-2 py-1.5 w-16">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {steps.map((st, idx) => (
                      <tr key={idx}>
                        <td className="border border-black px-2 py-1.5 font-mono text-center font-bold">
                          {idx + 1}
                        </td>
                        <td className="border border-black p-1">
                          <input
                            type="text"
                            value={st.formula}
                            onFocus={(e) => {
                              activeInputRef.current = { type: 'step', idx, el: e.target };
                            }}
                            onChange={(e) =>
                              setSteps((prev) =>
                                prev.map((x, i) => (i === idx ? { ...x, formula: e.target.value } : x))
                              )
                            }
                            placeholder="Enter step formula..."
                            className="w-full border border-black/30 px-2 py-1 font-mono text-sm"
                          />
                        </td>
                        <td className="border border-black p-1">
                          <select
                            value={st.cited_law}
                            onChange={(e) =>
                              setSteps((prev) =>
                                prev.map((x, i) => (i === idx ? { ...x, cited_law: e.target.value } : x))
                              )
                            }
                            className="w-full border border-black/30 px-2 py-1 text-xs bg-white"
                          >
                            <option value="">(none cited)</option>
                            {lawOptions.map((lw) => (
                              <option key={lw} value={lw}>{lw}</option>
                            ))}
                          </select>
                        </td>
                        {selectedQ?.type === 'deduction_proof' && (
                          <td className="border border-black p-1">
                            <input
                              type="text"
                              value={st.cited_lines || ''}
                              onChange={(e) =>
                                setSteps((prev) =>
                                  prev.map((x, i) => (i === idx ? { ...x, cited_lines: e.target.value } : x))
                                )
                              }
                              placeholder="1, 2"
                              className="w-full border border-black/30 px-2 py-1 font-mono text-xs"
                            />
                          </td>
                        )}
                        <td className="border border-black p-1 text-center">
                          <button
                            type="button"
                            onClick={() => setSteps((prev) => prev.filter((_, i) => i !== idx))}
                            className="px-2 py-1 text-xs border border-black hover:bg-navy-light"
                          >
                            Del
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() =>
                    setSteps((prev) => [
                      ...prev,
                      { line_num: prev.length + 1, formula: '', cited_law: '', cited_lines: '' },
                    ])
                  }
                  className="px-3 py-1.5 text-xs font-semibold border border-navy text-navy hover:bg-navy-light"
                >
                  + Add Line
                </button>
              </div>
              <SymbolKeypad onInsert={insertSymbol} questionType={selectedQ?.type} />
            </div>
          )}

          <div className="pt-3 border-t border-black flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="px-6 py-2.5 bg-navy text-white text-sm font-semibold border border-navy hover:bg-navy-dark disabled:opacity-50"
            >
              {submitting ? 'Verifying Steps...' : 'Verify & Grade Script'}
            </button>
          </div>
        </form>
      ) : (
        <div className="border-2 border-black bg-white p-6 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1">Format</label>
              <select
                value={batchFormat}
                onChange={(e) => setBatchFormat(e.target.value)}
                className="w-full border border-black px-3 py-2 text-sm bg-white"
              >
                <option value="csv">CSV (;; separates lines)</option>
                <option value="json">JSON Array</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1">Default Question ID</label>
              <select
                value={questionId}
                onChange={(e) => setQuestionId(e.target.value)}
                className="w-full border border-black px-3 py-2 text-sm bg-white"
              >
                {questions.map((q) => (
                  <option key={q.id} value={q.id}>{q.id}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1">Upload CSV / JSON File</label>
              <input
                type="file"
                accept=".csv,.json,text/csv,application/json"
                onChange={handleBatchFile}
                className="w-full text-xs border border-black p-1.5"
              />
            </div>
          </div>

          <textarea
            rows={8}
            value={batchText}
            onChange={(e) => setBatchText(e.target.value)}
            className="w-full border border-black p-3 font-mono text-xs"
          />

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={handleBatchSubmit}
              disabled={submitting}
              className="px-5 py-2.5 bg-navy text-white text-sm font-semibold border border-navy hover:bg-navy-dark disabled:opacity-50"
            >
              {submitting ? 'Grading Batch...' : 'Grade Entire Class Batch'}
            </button>
            {batchSummary && (
              <button
                type="button"
                onClick={onBatchDone}
                className="px-5 py-2.5 bg-white text-navy text-sm font-semibold border-2 border-navy hover:bg-navy-light"
              >
                View Updated Class Dashboard ({batchSummary.count} graded)
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
