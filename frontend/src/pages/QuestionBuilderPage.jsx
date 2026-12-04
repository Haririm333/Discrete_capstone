import React, { useEffect, useState } from 'react';
import { api } from '../api';

const QUESTION_TYPES = [
  { id: 'equivalence_proof', label: 'Equivalence Proof by Laws' },
  { id: 'simplification', label: 'Algebraic Simplification' },
  { id: 'normal_form_steps', label: 'CNF / DNF Conversion with Steps' },
  { id: 'deduction_proof', label: 'Argument Validity & Formal Deduction' },
  { id: 'set_identity', label: 'Set Identity Proof' },
  { id: 'boolean_algebra', label: 'Boolean Algebra Simplification' },
  { id: 'truth_table', label: 'Truth-Table Completion' },
];

export default function QuestionBuilderPage({ onQuestionCreated }) {
  const [questions, setQuestions] = useState([]);
  const [title, setTitle] = useState('');
  const [qType, setQType] = useState('equivalence_proof');
  const [prompt, setPrompt] = useState('');
  const [startExpr, setStartExpr] = useState('~(p & q)');
  const [answerKey, setAnswerKey] = useState('');
  const [targetForm, setTargetForm] = useState('CNF');
  const [premisesText, setPremisesText] = useState('p -> q\np');
  const [conclusion, setConclusion] = useState('q');
  const [autoCompute, setAutoCompute] = useState(true);

  const [stepMarks, setStepMarks] = useState(4);
  const [methodMarks, setMethodMarks] = useState(2);
  const [finalMarks, setFinalMarks] = useState(2);
  const [presMarks, setPresMarks] = useState(1);
  const [unjustRatio, setUnjustRatio] = useState(0.5);

  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const loadQuestions = () => {
    api.listQuestions().then((d) => setQuestions(d.questions || [])).catch(() => {});
  };

  useEffect(() => {
    loadQuestions();
  }, []);

  const handleAutoKey = async () => {
    setErr('');
    setMsg('');
    try {
      const res = await api.autoKey({
        type: qType,
        start_expr: startExpr,
        target_form: targetForm,
        premises: premisesText.split('\n').map((s) => s.trim()).filter(Boolean),
        conclusion,
      });
      setAnswerKey(res.answer_key || '');
      setMsg(`Engine computed key: ${res.answer_key}`);
    } catch (e) {
      setErr(e.message);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      const payload = {
        title: title.trim() || `${qType}: ${startExpr || conclusion}`,
        type: qType,
        prompt: prompt.trim() || `Solve ${startExpr || conclusion}`,
        start_expr: qType === 'deduction_proof' ? null : startExpr,
        answer_key: answerKey,
        target_form: qType === 'normal_form_steps' ? targetForm : null,
        premises:
          qType === 'deduction_proof'
            ? premisesText.split('\n').map((s) => s.trim()).filter(Boolean)
            : null,
        conclusion: qType === 'deduction_proof' ? conclusion : null,
        auto_compute_key: autoCompute,
        rubric: {
          step_marks: Number(stepMarks),
          method_marks: Number(methodMarks),
          final_answer_marks: Number(finalMarks),
          presentation_marks: Number(presMarks),
          unjustified_partial_ratio: Number(unjustRatio),
        },
      };
      const created = await api.createQuestion(payload);
      setMsg(`Saved question ${created.id} (answer key: ${created.answer_key}).`);
      setTitle('');
      setPrompt('');
      loadQuestions();
      if (onQuestionCreated) onQuestionCreated();
    } catch (e2) {
      setErr(e2.message);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 grid grid-cols-1 lg:grid-cols-12 gap-6">
      <form onSubmit={handleCreate} className="lg:col-span-7 border-2 border-black bg-white p-6 space-y-4">
        <div className="border-b border-black pb-3">
          <div className="text-xs font-mono uppercase text-navy font-semibold">Evaluator Setup</div>
          <h1 className="text-xl font-bold text-black">Question &amp; Rubric Builder</h1>
        </div>

        {err && <div className="border border-black bg-navy-light p-2.5 text-xs">{err}</div>}
        {msg && <div className="border border-navy bg-navy-light p-2.5 text-xs font-mono text-navy">{msg}</div>}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="qb-type">
              Question Type
            </label>
            <select
              id="qb-type"
              value={qType}
              onChange={(e) => setQType(e.target.value)}
              className="w-full border border-black px-3 py-2 text-sm bg-white"
            >
              {QUESTION_TYPES.map((t) => (
                <option key={t.id} value={t.id}>{t.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="qb-title">
              Title
            </label>
            <input
              id="qb-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. De Morgan Proof"
              className="w-full border border-black px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold uppercase text-navy mb-1" htmlFor="qb-prompt">
            Problem Statement
          </label>
          <textarea
            id="qb-prompt"
            rows={2}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Prove or simplify step-by-step..."
            className="w-full border border-black px-3 py-2 text-sm"
          />
        </div>

        {qType === 'deduction_proof' ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1">
                Premises (one per line)
              </label>
              <textarea
                rows={3}
                value={premisesText}
                onChange={(e) => setPremisesText(e.target.value)}
                className="w-full border border-black p-2 font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1">
                Target Conclusion
              </label>
              <input
                type="text"
                value={conclusion}
                onChange={(e) => setConclusion(e.target.value)}
                className="w-full border border-black px-3 py-2 font-mono text-sm"
              />
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase text-navy mb-1">
                Starting Expression
              </label>
              <input
                type="text"
                value={startExpr}
                onChange={(e) => setStartExpr(e.target.value)}
                className="w-full border border-black px-3 py-2 font-mono text-sm"
              />
            </div>
            {qType === 'normal_form_steps' && (
              <div>
                <label className="block text-xs font-bold uppercase text-navy mb-1">Target Form</label>
                <select
                  value={targetForm}
                  onChange={(e) => setTargetForm(e.target.value)}
                  className="w-full border border-black px-3 py-2 text-sm bg-white"
                >
                  <option value="CNF">CNF</option>
                  <option value="DNF">DNF</option>
                </select>
              </div>
            )}
          </div>
        )}

        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[200px]">
            <label className="block text-xs font-bold uppercase text-navy mb-1">
              Answer Key (leave blank to auto-compute)
            </label>
            <input
              type="text"
              value={answerKey}
              onChange={(e) => setAnswerKey(e.target.value)}
              placeholder="Auto-computed or custom equivalent formula"
              className="w-full border border-black px-3 py-2 font-mono text-sm"
            />
          </div>
          <button
            type="button"
            onClick={handleAutoKey}
            className="px-3.5 py-2 text-xs font-semibold border border-navy text-navy hover:bg-navy-light"
          >
            Compute Key via Engine
          </button>
        </div>

        <label className="flex items-center gap-2 text-xs">
          <input
            type="checkbox"
            checked={autoCompute}
            onChange={(e) => setAutoCompute(e.target.checked)}
          />
          Auto-compute answer key on save if blank
        </label>

        {/* Rubric */}
        <div className="border border-black bg-navy-light/30 p-4 space-y-3">
          <div className="text-xs font-bold uppercase text-navy">Marking Rubric</div>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs font-mono">
            <label>
              Step
              <input type="number" step="0.5" value={stepMarks} onChange={(e) => setStepMarks(e.target.value)} className="w-full border border-black px-2 py-1 mt-0.5 bg-white" />
            </label>
            <label>
              Method
              <input type="number" step="0.5" value={methodMarks} onChange={(e) => setMethodMarks(e.target.value)} className="w-full border border-black px-2 py-1 mt-0.5 bg-white" />
            </label>
            <label>
              Final
              <input type="number" step="0.5" value={finalMarks} onChange={(e) => setFinalMarks(e.target.value)} className="w-full border border-black px-2 py-1 mt-0.5 bg-white" />
            </label>
            <label>
              Pres.
              <input type="number" step="0.5" value={presMarks} onChange={(e) => setPresMarks(e.target.value)} className="w-full border border-black px-2 py-1 mt-0.5 bg-white" />
            </label>
            <label>
              Jump Ratio
              <input type="number" step="0.1" min="0" max="1" value={unjustRatio} onChange={(e) => setUnjustRatio(e.target.value)} className="w-full border border-black px-2 py-1 mt-0.5 bg-white" />
            </label>
          </div>
        </div>

        <button
          type="submit"
          className="px-6 py-2.5 bg-navy text-white text-sm font-semibold border border-navy hover:bg-navy-dark"
        >
          Save Question
        </button>
      </form>

      <section className="lg:col-span-5 border-2 border-black bg-white p-5 space-y-3 h-fit">
        <h2 className="text-sm font-bold uppercase text-navy border-b border-black pb-2">
          Saved Questions ({questions.length})
        </h2>
        <div className="max-h-[560px] overflow-y-auto divide-y divide-black/20 border border-black">
          {questions.map((q) => (
            <div key={q.id} className="p-3 text-xs space-y-1">
              <div className="flex items-center justify-between font-mono">
                <span className="font-bold text-navy">{q.id}</span>
                <span className="border border-black px-1.5 py-0.5">{q.type}</span>
              </div>
              <div className="font-semibold text-black text-sm">{q.title}</div>
              <div className="font-mono text-black/80">
                Key: {q.answer_key || q.conclusion || '-'} | Total Max: {q.rubric?.total_max ?? 9}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
