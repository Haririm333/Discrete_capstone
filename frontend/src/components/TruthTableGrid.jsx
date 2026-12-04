import React from 'react';

export default function TruthTableGrid({ tableMeta, value, onChange }) {
  if (!tableMeta) return null;
  const { variables, fill_headers, assignments, num_rows, num_cols } = tableMeta;

  // Ensure grid is initialized as num_rows x num_cols
  const grid =
    Array.isArray(value) && value.length === num_rows
      ? value
      : Array.from({ length: num_rows }, () => Array(num_cols).fill(''));

  const setCell = (rIdx, cIdx, nextVal) => {
    const copy = grid.map((row) => [...row]);
    copy[rIdx][cIdx] = nextVal;
    onChange(copy);
  };

  const toggleCell = (rIdx, cIdx) => {
    const cur = grid[rIdx][cIdx];
    const next = cur === '' ? 'T' : cur === 'T' ? 'F' : '';
    setCell(rIdx, cIdx, next);
  };

  const handleKeyDown = (e, rIdx, cIdx) => {
    const key = e.key.toLowerCase();
    if (key === 't' || key === '1') {
      e.preventDefault();
      setCell(rIdx, cIdx, 'T');
    } else if (key === 'f' || key === '0') {
      e.preventDefault();
      setCell(rIdx, cIdx, 'F');
    } else if (e.key === 'Backspace' || e.key === 'Delete') {
      e.preventDefault();
      setCell(rIdx, cIdx, '');
    }
  };

  const fillColumn = (cIdx, val) => {
    const copy = grid.map((row) => {
      const nextRow = [...row];
      nextRow[cIdx] = val;
      return nextRow;
    });
    onChange(copy);
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-black/80">
        <span>Click any blank cell to cycle Blank / T / F, or focus a cell and press T, F, or Backspace.</span>
        <span className="font-mono">{num_rows} rows x {num_cols} column(s)</span>
      </div>

      <div className="overflow-x-auto border border-black">
        <table className="w-full border-collapse text-sm font-mono">
          <thead>
            <tr className="bg-navy text-white">
              {variables.map((v) => (
                <th
                  key={v}
                  className="border border-black px-3 py-2 text-center font-semibold bg-navy-dark"
                >
                  {v}
                </th>
              ))}
              {fill_headers.map((h, cIdx) => (
                <th key={`${h}-${cIdx}`} className="border border-black px-3 py-2 text-center font-semibold">
                  <div>{h}</div>
                  <div className="mt-1 flex justify-center gap-1">
                    <button
                      type="button"
                      onClick={() => fillColumn(cIdx, 'T')}
                      className="px-1.5 py-0.5 text-[10px] bg-white text-black border border-black hover:bg-navy-light"
                      title="Fill column T"
                    >
                      All T
                    </button>
                    <button
                      type="button"
                      onClick={() => fillColumn(cIdx, 'F')}
                      className="px-1.5 py-0.5 text-[10px] bg-white text-black border border-black hover:bg-navy-light"
                      title="Fill column F"
                    >
                      All F
                    </button>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {assignments.map((asgn, rIdx) => (
              <tr key={rIdx} className={rIdx % 2 === 0 ? 'bg-white' : 'bg-navy-light/40'}>
                {variables.map((v) => (
                  <td
                    key={v}
                    className="border border-black px-3 py-2 text-center font-bold text-navy bg-navy-light/50"
                  >
                    {asgn[v] ? 'T' : 'F'}
                  </td>
                ))}
                {fill_headers.map((h, cIdx) => {
                  const cellVal = grid[rIdx]?.[cIdx] || '';
                  return (
                    <td key={`${rIdx}-${cIdx}`} className="border border-black p-1 text-center">
                      <button
                        type="button"
                        aria-label={`Row ${rIdx + 1}, Column ${h}: ${cellVal || 'blank'}`}
                        onClick={() => toggleCell(rIdx, cIdx)}
                        onKeyDown={(e) => handleKeyDown(e, rIdx, cIdx)}
                        className={`w-full min-w-[3.5rem] py-1.5 font-mono font-bold border transition-colors ${
                          cellVal === 'T'
                            ? 'bg-navy text-white border-navy'
                            : cellVal === 'F'
                            ? 'bg-black text-white border-black'
                            : 'bg-white text-black/40 border-black/40 hover:border-black'
                        }`}
                      >
                        {cellVal || '--'}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
