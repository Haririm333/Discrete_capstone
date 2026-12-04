import React, { useState } from 'react';
import Navbar from './components/Navbar';
import ClassDashboardPage from './pages/ClassDashboardPage';
import ScriptReviewPage from './pages/ScriptReviewPage';
import ScriptInputPage from './pages/ScriptInputPage';
import QuestionBuilderPage from './pages/QuestionBuilderPage';

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedScriptId, setSelectedScriptId] = useState('S02_Wrong_DeMorgan');

  return (
    <div className="min-h-screen bg-white text-black flex flex-col">
      <Navbar activeTab={activeTab} onSelectTab={setActiveTab} />

      <div className="flex-1">
        {activeTab === 'dashboard' && (
          <ClassDashboardPage
            onOpenScript={(sid) => {
              setSelectedScriptId(sid);
              setActiveTab('review');
            }}
            onGoToInput={() => setActiveTab('input')}
          />
        )}

        {activeTab === 'review' && (
          <ScriptReviewPage
            selectedScriptId={selectedScriptId}
            onSelectScriptId={(sid) => setSelectedScriptId(sid)}
          />
        )}

        {activeTab === 'input' && (
          <ScriptInputPage
            onScriptGraded={(sid) => {
              setSelectedScriptId(sid);
              setActiveTab('review');
            }}
            onBatchDone={() => setActiveTab('dashboard')}
          />
        )}

        {activeTab === 'builder' && (
          <QuestionBuilderPage />
        )}
      </div>
    </div>
  );
}
