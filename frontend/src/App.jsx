import React from 'react';
import InteractionForm from './components/InteractionForm';
import AIAssistantChat from './components/AIAssistantChat';
import './App.css';

function App() {
  return (
    <div className="app-container">
      <div className="left-panel">
        <InteractionForm />
      </div>
      <div className="right-panel">
        <AIAssistantChat />
      </div>
    </div>
  );
}

export default App;
