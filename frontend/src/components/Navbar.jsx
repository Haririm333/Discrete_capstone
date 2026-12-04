import React from 'react';

export default function Navbar({ activeTab, onSelectTab }) {
  const tabs = [
    { id: 'dashboard', label: 'Class Dashboard' },
    { id: 'review', label: 'Script Review' },
    { id: 'input', label: 'Script Input & Grade' },
    { id: 'builder', label: 'Question Builder' },
  ];

  return (
    <header className="bg-navy text-white border-b-2 border-black">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onSelectTab('dashboard')}
          className="text-left focus:outline-none"
        >
          <div className="flex items-baseline gap-3">
            <span className="text-xl font-bold tracking-tight text-white">StepCheck</span>
            <span className="hidden md:inline text-xs font-mono uppercase tracking-wider text-white/80 border-l border-white/40 pl-3">
              Automated Exam Script Step Verifier
            </span>
          </div>
        </button>

        <nav aria-label="Primary Navigation" className="flex flex-wrap items-center gap-2">
          {tabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelectTab(tab.id)}
                className={`px-3 py-1.5 text-sm font-medium border transition-colors ${
                  active
                    ? 'bg-white text-navy border-white font-semibold'
                    : 'bg-transparent text-white border-white/40 hover:bg-navy-mid hover:border-white'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
