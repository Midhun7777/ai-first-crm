import React, { useState, useEffect, useRef } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { addMessage, setLoading, setError } from '../redux/chatSlice';
import {
  setFormData,
  setSuggestedFollowups,
  setComplianceReport,
  setId as setInteractionId
} from '../redux/interactionSlice';
import axiosClient from '../api/axiosClient';

const AIAssistantChat = () => {
  const dispatch = useDispatch();
  const messages = useSelector((state) => state.chat.messages);
  const loading = useSelector((state) => state.chat.loading);
  const form = useSelector((state) => state.interaction.form);
  const activeId = useSelector((state) => state.interaction.id);
  const [input, setInput] = useState('');
  
  const messagesEndRef = useRef(null);

  // Auto scroll to bottom
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const handleSend = async (e, textToSend = null) => {
    if (e) e.preventDefault();
    const finalMsg = textToSend || input;
    if (!finalMsg.trim() || loading) return;

    // 1. Add User message
    dispatch(addMessage({ role: 'user', content: finalMsg }));
    setInput('');
    dispatch(setLoading(true));

    // 2. Format chat history for agent
    // Exclude welcome message to avoid LLM format confusion
    const historyPayload = messages
      .filter((m) => m.id !== 'welcome')
      .map((m) => ({
        role: m.role,
        content: m.content,
      }));

    try {
      // 3. Post to agent endpoint
      const response = await axiosClient.post('/agent/chat', {
        message: finalMsg,
        history: historyPayload,
        current_form: form,
        interaction_id: activeId,
      });

      const { reply, form_updates, suggested_followups, compliance_report, interaction_id } = response.data;

      // 4. Sync form fields to Redux
      if (form_updates && Object.keys(form_updates).length > 0) {
        dispatch(setFormData(form_updates));
      }

      // 5. Update agent suggestion chips
      if (suggested_followups) {
        dispatch(setSuggestedFollowups(suggested_followups));
      }

      // 6. Update compliance alert banners
      if (compliance_report) {
        dispatch(setComplianceReport(compliance_report));
      }

      // 7. Update Interaction ID if created/logged
      if (interaction_id) {
        dispatch(setInteractionId(interaction_id));
      }

      // 8. Add AI assistant reply to message window
      dispatch(addMessage({ role: 'assistant', content: reply }));

    } catch (err) {
      console.error("Agent chat failed", err);
      dispatch(addMessage({ 
        role: 'assistant', 
        content: "Sorry, I ran into an error communicating with the agent workflow. Please check that the backend server is running and your GROQ_API_KEY is configured." 
      }));
    } finally {
      dispatch(setLoading(false));
    }
  };

  // Quick prompt buttons
  const handleQuickPromptClick = (text) => {
    handleSend(null, text);
  };

  return (
    <div className="chat-container">
      {/* Header */}
      <div className="chat-header">
        <div>
          <h2 style={{ fontSize: '16px', fontWeight: '700' }}>AI CRM Assistant</h2>
          <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>Powered by Llama 3.3 70B & LangGraph</span>
        </div>
        <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
          <span style={{ 
            display: 'inline-block', 
            width: '8px', 
            height: '8px', 
            borderRadius: '50%', 
            backgroundColor: 'var(--accent-success)',
            boxShadow: '0 0 8px var(--accent-success)'
          }}></span>
          <span style={{ fontSize: '11px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Agent Ready</span>
        </div>
      </div>

      {/* Messages Window */}
      <div className="chat-messages">
        {messages.map((msg) => (
          <div key={msg.id} className={`message-bubble ${msg.role}`}>
            <span className="message-sender">{msg.role === 'user' ? 'Sales Representative' : 'Agent'}</span>
            <div className="message-content">{msg.content}</div>
          </div>
        ))}
        {loading && (
          <div className="typing-indicator">
            <div className="typing-dot"></div>
            <div className="typing-dot"></div>
            <div className="typing-dot"></div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Helper Quick Prompts */}
      <div className="quick-prompts-container">
        <button 
          type="button" 
          className="quick-prompt-btn"
          onClick={() => handleQuickPromptClick("Tell me about my history with Dr. Jane Smith")}
        >
          🔍 Dr. Smith History
        </button>
        <button 
          type="button" 
          className="quick-prompt-btn"
          onClick={() => handleQuickPromptClick("I met Dr. Chen in-person today. We discussed dosing. He was neutral. Log this.")}
        >
          📝 Quick Log Dr. Chen
        </button>
        <button 
          type="button" 
          className="quick-prompt-btn"
          onClick={() => handleQuickPromptClick("Update the sentiment to positive and clear attendees")}
        >
          ✏️ Edit Sentiment
        </button>
      </div>

      {/* Inputs */}
      <div className="chat-input-container">
        <form onSubmit={handleSend} className="chat-input-form">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Describe interaction in natural language (e.g. 'I met Dr. Jane Smith today...')"
            disabled={loading}
          />
          <button 
            type="submit" 
            className="btn btn-primary"
            style={{ 
              position: 'absolute', 
              right: '6px', 
              top: '6px', 
              padding: '6px 12px',
              height: '36px',
              fontSize: '13px'
            }}
            disabled={loading}
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
};

export default AIAssistantChat;
