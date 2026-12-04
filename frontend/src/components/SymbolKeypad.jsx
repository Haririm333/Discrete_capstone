import React from 'react';

const PROP_KEYS = [
  { label: '~', insert: '~', title: 'Negation (~)' },
  { label: '&', insert: ' & ', title: 'AND (&)' },
  { label: '|', insert: ' | ', title: 'OR (|)' },
  { label: '->', insert: ' -> ', title: 'Implication (->)' },
  { label: '<->', insert: ' <-> ', title: 'Biconditional (<->)' },
  { label: '(', insert: '(', title: 'Left parenthesis' },
  { label: ')', insert: ')', title: 'Right parenthesis' },
  { label: 'True', insert: 'True', title: 'Boolean True' },
  { label: 'False', insert: 'False', title: 'Boolean False' },
];

const SET_KEYS = [
  { label: 'U (union)', insert: ' U ', title: 'Set Union' },
  { label: '∩ (inter)', insert: ' ∩ ', title: 'Set Intersection' },
  { label: "' (comp)", insert: "'", title: 'Set Complement' },
  { label: '- (diff)', insert: ' - ', title: 'Set Difference' },
];

const BOOL_KEYS = [
  { label: '+ (OR)', insert: ' + ', title: 'Boolean OR (+)' },
  { label: '* (AND)', insert: ' * ', title: 'Boolean AND (*)' },
  { label: "' (NOT)", insert: "'", title: 'Boolean Complement' },
  { label: '1', insert: '1', title: 'Boolean 1' },
  { label: '0', insert: '0', title: 'Boolean 0' },
];

export default function SymbolKeypad({ onInsert, questionType = 'equivalence_proof' }) {
  const extraKeys =
    questionType === 'set_identity'
      ? SET_KEYS
      : questionType === 'boolean_algebra'
      ? BOOL_KEYS
      : [];

  return (
    <div className="border border-black bg-navy-light/60 p-2.5" aria-label="Operator Keypad">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] font-bold uppercase tracking-wide text-navy mr-2">
          Operator Keypad:
        </span>
        {PROP_KEYS.map((k) => (
          <button
            key={k.label}
            type="button"
            title={k.title}
            onClick={() => onInsert(k.insert)}
            className="px-2.5 py-1 text-xs font-mono font-semibold bg-white text-black border border-black hover:bg-navy hover:text-white transition-colors"
          >
            {k.label}
          </button>
        ))}
        {extraKeys.map((k) => (
          <button
            key={k.label}
            type="button"
            title={k.title}
            onClick={() => onInsert(k.insert)}
            className="px-2.5 py-1 text-xs font-mono font-semibold bg-white text-navy border border-navy hover:bg-navy hover:text-white transition-colors"
          >
            {k.label}
          </button>
        ))}
      </div>
    </div>
  );
}
