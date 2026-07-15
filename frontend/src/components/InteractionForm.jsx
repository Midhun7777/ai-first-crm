import React, { useState, useEffect, useRef } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import {
  updateField,
  addAttendee,
  removeAttendee,
  addMaterial,
  removeMaterial,
  addSample,
  removeSample,
  setFormData,
  setSuggestedFollowups,
  setValidationErrors,
  setComplianceReport,
  setSaving,
  setSaveSuccess,
  resetForm
} from '../redux/interactionSlice';
import { addMessage, setLoading as setChatLoading } from '../redux/chatSlice';
import axiosClient from '../api/axiosClient';

const InteractionForm = () => {
  const dispatch = useDispatch();
  const form = useSelector((state) => state.interaction.form);
  const suggestedFollowups = useSelector((state) => state.interaction.suggestedFollowups);
  const validationErrors = useSelector((state) => state.interaction.validationErrors);
  const complianceReport = useSelector((state) => state.interaction.complianceReport);
  const saving = useSelector((state) => state.interaction.saving);
  const saveSuccess = useSelector((state) => state.interaction.saveSuccess);
  const activeId = useSelector((state) => state.interaction.id);

  // Local state for searchable drop-downs
  const [hcpsList, setHcpsList] = useState([]);
  const [hcpSearch, setHcpSearch] = useState('');
  const [showHcpDropdown, setShowHcpDropdown] = useState(false);

  const [materialsList, setMaterialsList] = useState([]);
  const [selectedMaterial, setSelectedMaterial] = useState('');

  const [samplesList, setSamplesList] = useState([]);
  const [selectedSample, setSelectedSample] = useState('');
  const [sampleQuantity, setSampleQuantity] = useState(1);

  const [newAttendee, setNewAttendee] = useState('');
  
  // Voice note simulation state
  const [isRecording, setIsRecording] = useState(false);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  const hcpDropdownRef = useRef(null);

  // Fetch database lookup metadata on mount
  useEffect(() => {
    const fetchMetadata = async () => {
      try {
        const hcpsRes = await axiosClient.get('/hcps');
        setHcpsList(hcpsRes.data);
      } catch (err) {
        console.error("Failed to fetch HCPs", err);
      }

      try {
        const matsRes = await axiosClient.get('/materials');
        setMaterialsList(matsRes.data);
      } catch (err) {
        console.error("Failed to fetch materials", err);
      }

      try {
        const samplesRes = await axiosClient.get('/samples');
        setSamplesList(samplesRes.data);
      } catch (err) {
        console.error("Failed to fetch samples", err);
      }
    };

    fetchMetadata();
  }, []);

  // Update searchable query when Redux form state syncs from agent
  useEffect(() => {
    if (form.hcpName) {
      setHcpSearch(form.hcpName);
    } else {
      setHcpSearch('');
    }
  }, [form.hcpName]);

  // Click outside listener for HCP searchable dropdown
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (hcpDropdownRef.current && !hcpDropdownRef.current.contains(event.target)) {
        setShowHcpDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleFieldChange = (e) => {
    const { name, value } = e.target;
    dispatch(updateField({ field: name, value }));
  };

  const handleHcpSearchChange = (e) => {
    const val = e.target.value;
    setHcpSearch(val);
    dispatch(updateField({ field: 'hcpName', value: val }));
    setShowHcpDropdown(true);
  };

  const selectHcp = (hcp) => {
    dispatch(updateField({ field: 'hcpName', value: hcp.name }));
    dispatch(updateField({ field: 'hcpId', value: hcp.id }));
    setHcpSearch(hcp.name);
    setShowHcpDropdown(false);
  };

  const handleAddAttendee = (e) => {
    e.preventDefault();
    if (newAttendee.trim()) {
      dispatch(addAttendee(newAttendee));
      setNewAttendee('');
    }
  };

  const handleAddMaterial = (e) => {
    e.preventDefault();
    if (selectedMaterial) {
      dispatch(addMaterial(selectedMaterial));
      setSelectedMaterial('');
    }
  };

  const handleAddSample = (e) => {
    e.preventDefault();
    if (selectedSample && sampleQuantity > 0) {
      dispatch(addSample({ name: selectedSample, quantity: sampleQuantity }));
      setSelectedSample('');
      setSampleQuantity(1);
    }
  };

  // Click handler for follow-up chips
  const handleFollowupChipClick = (suggestion) => {
    const currentActions = form.followUpActions || '';
    const newActions = currentActions 
      ? `${currentActions}\n- ${suggestion}` 
      : `- ${suggestion}`;
    dispatch(updateField({ field: 'followUpActions', value: newActions }));
  };

  // Real voice note recorder transcription
  const handleVoiceNoteClick = async (e) => {
    e.preventDefault();
    if (isRecording) {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
        mediaRecorderRef.current.stop();
      }
      setIsRecording(false);
    } else {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const mediaRecorder = new MediaRecorder(stream);
        mediaRecorderRef.current = mediaRecorder;
        audioChunksRef.current = [];

        mediaRecorder.ondataavailable = (event) => {
          if (event.data.size > 0) {
            audioChunksRef.current.push(event.data);
          }
        };

        mediaRecorder.onstop = async () => {
          const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
          const formData = new FormData();
          formData.append('file', audioBlob, 'recording.webm');
          
          dispatch(setChatLoading(true));
          dispatch(addMessage({ role: 'user', content: "Summarize and auto-fill the form from my voice note." }));
          
          try {
            const res = await axiosClient.post('/agent/transcribe', formData, {
              headers: { 'Content-Type': 'multipart/form-data' }
            });
            const transcript = res.data.transcript;
            
            dispatch(updateField({ field: 'topicsDiscussed', value: transcript }));
            
            const chatRes = await axiosClient.post('/agent/chat', {
              message: `Summarize and auto-fill the form from this voice note: "${transcript}"`,
              history: [],
              current_form: { ...form, topicsDiscussed: transcript },
              interaction_id: activeId
            });

            // Sync updates
            dispatch(setFormData(chatRes.data.form_updates));
            if (chatRes.data.suggested_followups) {
              dispatch(setSuggestedFollowups(chatRes.data.suggested_followups));
            }
            if (chatRes.data.compliance_report) {
              dispatch(setComplianceReport(chatRes.data.compliance_report));
            }
            dispatch(addMessage({ role: 'assistant', content: chatRes.data.reply }));
          } catch (error) {
            console.error("Transcription or parsing failed", error);
            dispatch(addMessage({ role: 'assistant', content: "Failed to process the voice recording. " + (error.response?.data?.detail || error.message) }));
          } finally {
            dispatch(setChatLoading(false));
            stream.getTracks().forEach(track => track.stop());
          }
        };

        mediaRecorder.start();
        setIsRecording(true);
      } catch (err) {
        console.error("Microphone access denied", err);
        alert("Please allow microphone access to record voice notes.");
      }
    }
  };

  // Save changes to database
  const handleSubmit = async (e) => {
    e.preventDefault();
    
    // Front-end required fields validation
    const errors = {};
    if (!form.hcpName) errors.hcpName = "HCP Name is required.";
    if (!form.interactionType) errors.interactionType = "Interaction Type is required.";
    if (!form.date) errors.date = "Date is required.";
    if (!form.topicsDiscussed) errors.topicsDiscussed = "Topics Discussed is required.";
    if (!form.sentiment) errors.sentiment = "Observed sentiment is required.";

    if (Object.keys(errors).length > 0) {
      dispatch(setValidationErrors(errors));
      return;
    }

    dispatch(setSaving(true));
    try {
      const payload = {
        hcp_name: form.hcpName,
        interaction_type: form.interactionType,
        date: form.date,
        time: form.time || null,
        attendees: form.attendees,
        topics_discussed: form.topicsDiscussed,
        sentiment: form.sentiment,
        outcomes: form.outcomes || null,
        follow_up_actions: form.followUpActions || null,
        materials_shared: form.materialsShared,
        samples_distributed: form.samplesDistributed
      };

      let response;
      if (activeId) {
        // Edit Mode
        response = await axiosClient.patch(`/interactions/${activeId}`, payload);
      } else {
        // Create Mode
        response = await axiosClient.post('/interactions', payload);
      }

      dispatch(setSaveSuccess(true));
      dispatch(setFormData(response.data));
      
      // Update suggested follow-ups
      if (response.data.follow_up_actions) {
        // Triggers suggestions tool call manually if not already
        const suggestionsRes = await axiosClient.post('/agent/chat', {
          message: `Suggest follow-up actions for topics: ${payload.topics_discussed}`,
          history: [],
          current_form: response.data,
          interaction_id: response.data.id
        });
        if (suggestionsRes.data.suggested_followups) {
          dispatch(setSuggestedFollowups(suggestionsRes.data.suggested_followups));
        }
      }

      // Automatically alert the chat window
      dispatch(addMessage({ 
        role: 'assistant', 
        content: `Successfully logged the interaction (ID: ${response.data.id}) to the database! I've also generated a summary: "${response.data.summary}"`
      }));

      // Hide success notification after 5s
      setTimeout(() => {
        dispatch(setSaveSuccess(false));
      }, 5000);

    } catch (err) {
      console.error("Failed to save interaction", err);
      dispatch(setValidationErrors({ submit: "Failed to connect to server and log interaction." }));
    } finally {
      dispatch(setSaving(false));
    }
  };

  const handleReset = (e) => {
    e.preventDefault();
    dispatch(resetForm());
    setHcpSearch('');
  };

  // Filter HCP lists based on search string
  const filteredHcps = hcpsList.filter(h => 
    h.name.toLowerCase().includes(hcpSearch.toLowerCase())
  );

  return (
    <form onSubmit={handleSubmit}>
      <div className="panel-header">
        <div>
          <h1 className="panel-title">Log HCP Interaction</h1>
          <p className="panel-subtitle">Record clinical discussions, shared materials, and follow-ups</p>
        </div>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button type="button" className="btn btn-secondary" onClick={handleReset}>Clear</button>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Saving...' : activeId ? 'Update Interaction' : 'Log Interaction'}
          </button>
        </div>
      </div>

      {saveSuccess && (
        <div className="status-success-banner">
          ✓ Interaction logged successfully to database! {activeId && `(ID: ${activeId})`}
        </div>
      )}

      {/* Compliance Warnings Banner */}
      {complianceReport.status === 'Flagged' && (
        <div className="compliance-banner">
          <div className="compliance-title">
            ⚠️ Compliance Warning: Off-Label or Sensitive Remarks Flagged
          </div>
          <ul className="compliance-flags">
            {complianceReport.flags.map((flag, idx) => (
              <li key={idx}>{flag}</li>
            ))}
          </ul>
        </div>
      )}

      {validationErrors.submit && (
        <div className="compliance-banner" style={{ backgroundColor: 'rgba(239, 68, 68, 0.12)', color: '#f87171' }}>
          <div className="compliance-title">❌ Error: {validationErrors.submit}</div>
        </div>
      )}

      {/* HCP Searchable Select & Type */}
      <div className="form-row">
        <div className="form-group searchable-select-container" ref={hcpDropdownRef}>
          <label>HCP Name *</label>
          <input
            type="text"
            placeholder="Search or enter HCP name..."
            value={hcpSearch}
            onChange={handleHcpSearchChange}
            onFocus={() => setShowHcpDropdown(true)}
          />
          {showHcpDropdown && hcpSearch.trim() !== '' && filteredHcps.length > 0 && (
            <div className="searchable-select-dropdown">
              {filteredHcps.map((hcp) => (
                <div 
                  key={hcp.id} 
                  className="searchable-select-option"
                  onClick={() => selectHcp(hcp)}
                >
                  {hcp.name} ({hcp.specialty})
                </div>
              ))}
            </div>
          )}
          {validationErrors.hcpName && <div className="error-msg">{validationErrors.hcpName}</div>}
        </div>

        <div className="form-group">
          <label>Interaction Type *</label>
          <select 
            name="interactionType" 
            value={form.interactionType} 
            onChange={handleFieldChange}
          >
            <option value="">Select a channel...</option>
            <option value="In-Person">In-Person</option>
            <option value="Video Call">Video Call</option>
            <option value="Phone Call">Phone Call</option>
            <option value="Email">Email</option>
          </select>
          {validationErrors.interactionType && <div className="error-msg">{validationErrors.interactionType}</div>}
        </div>
      </div>

      {/* Date & Time */}
      <div className="form-row">
        <div className="form-group">
          <label>Date *</label>
          <input 
            type="date" 
            name="date" 
            value={form.date} 
            onChange={handleFieldChange}
          />
          {validationErrors.date && <div className="error-msg">{validationErrors.date}</div>}
        </div>

        <div className="form-group">
          <label>Time</label>
          <input 
            type="time" 
            name="time" 
            value={form.time} 
            onChange={handleFieldChange}
          />
        </div>
      </div>

      {/* Attendees (multi-entry) */}
      <div className="form-group">
        <label>Attendees</label>
        <div className="add-item-row">
          <input 
            type="text" 
            placeholder="Add attendee name..." 
            value={newAttendee}
            onChange={(e) => setNewAttendee(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), handleAddAttendee(e))}
          />
          <button type="button" className="btn btn-secondary" onClick={handleAddAttendee}>Add</button>
        </div>
        <div className="chip-container">
          {form.attendees.map((attendee, index) => (
            <span key={index} className="chip">
              {attendee}
              <span className="chip-remove" onClick={() => dispatch(removeAttendee(attendee))}>×</span>
            </span>
          ))}
        </div>
      </div>

      {/* Topics Discussed (textarea + Summarize from Voice Note button) */}
      <div className="form-group">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <label>Topics Discussed *</label>
          <button 
            type="button" 
            className={`btn ${isRecording ? 'btn-danger' : 'btn-secondary btn-accent'}`}
            style={{ padding: '6px 12px', fontSize: '12px', transition: 'all 0.2s' }}
            onClick={handleVoiceNoteClick}
          >
            {isRecording ? '⏹️ Stop & Transcribe' : '🎙️ Summarize from Voice Note'}
          </button>
        </div>

        {isRecording ? (
          <div className="voice-simulation-container">
            <span className="recording-text">🔴 Recording... Click "Stop &amp; Transcribe" to finish</span>
            <div className="wave-bar-container">
              <div className="wave-bar"></div>
              <div className="wave-bar"></div>
              <div className="wave-bar"></div>
              <div className="wave-bar"></div>
              <div className="wave-bar"></div>
            </div>
          </div>
        ) : (
          <textarea
            name="topicsDiscussed"
            value={form.topicsDiscussed}
            onChange={handleFieldChange}
            placeholder="Describe clinical points, product queries, or objections raised..."
            rows={4}
          />
        )}
        {validationErrors.topicsDiscussed && <div className="error-msg">{validationErrors.topicsDiscussed}</div>}
      </div>

      {/* Materials Shared & Samples Distributed */}
      <div className="form-row">
        {/* Materials */}
        <div className="form-group">
          <label>Materials Shared</label>
          <div className="add-item-row">
            <select 
              value={selectedMaterial} 
              onChange={(e) => setSelectedMaterial(e.target.value)}
            >
              <option value="">Choose material...</option>
              {materialsList.map(m => (
                <option key={m.id} value={m.name}>{m.name}</option>
              ))}
              {selectedMaterial && !materialsList.find(m => m.name === selectedMaterial) && (
                <option value={selectedMaterial}>{selectedMaterial}</option>
              )}
            </select>
            <button type="button" className="btn btn-secondary" onClick={handleAddMaterial}>Add</button>
          </div>
          <div className="chip-container">
            {form.materialsShared.map((material, idx) => (
              <span key={idx} className="chip">
                {material}
                <span className="chip-remove" onClick={() => dispatch(removeMaterial(material))}>×</span>
              </span>
            ))}
          </div>
        </div>

        {/* Samples */}
        <div className="form-group">
          <label>Samples Distributed</label>
          <div className="add-item-row">
            <select 
              value={selectedSample} 
              onChange={(e) => setSelectedSample(e.target.value)}
              style={{ flex: 2 }}
            >
              <option value="">Choose sample...</option>
              {samplesList.map(s => (
                <option key={s.id} value={s.name}>{s.name}</option>
              ))}
            </select>
            <input 
              type="number" 
              placeholder="Qty" 
              value={sampleQuantity}
              onChange={(e) => setSampleQuantity(e.target.value)}
              style={{ flex: 1, minWidth: '60px' }}
              min="1"
            />
            <button type="button" className="btn btn-secondary" onClick={handleAddSample}>Add</button>
          </div>
          <div className="chip-container">
            {form.samplesDistributed.map((s, idx) => (
              <span key={idx} className="chip" style={{ backgroundColor: 'rgba(16, 185, 129, 0.12)', borderColor: 'rgba(16, 185, 129, 0.25)', color: '#6ee7b7' }}>
                {s.name} (x{s.quantity})
                <span className="chip-remove" onClick={() => dispatch(removeSample(s.name))}>×</span>
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Observed Sentiment */}
      <div className="form-group">
        <label>Observed / Inferred HCP Sentiment *</label>
        <div className="sentiment-row">
          {['Positive', 'Neutral', 'Negative'].map((s) => (
            <label 
              key={s} 
              className={`sentiment-option ${form.sentiment === s ? `selected-${s.toLowerCase()}` : ''}`}
            >
              <input
                type="radio"
                name="sentiment"
                value={s}
                checked={form.sentiment === s}
                onChange={handleFieldChange}
              />
              {s === 'Positive' ? '😊 Positive' : s === 'Neutral' ? '😐 Neutral' : '🙁 Negative'}
            </label>
          ))}
        </div>
        {validationErrors.sentiment && <div className="error-msg">{validationErrors.sentiment}</div>}
      </div>

      {/* Outcomes & Follow-up Actions */}
      <div className="form-row">
        <div className="form-group">
          <label>Outcomes</label>
          <textarea
            name="outcomes"
            value={form.outcomes}
            onChange={handleFieldChange}
            placeholder="Clinical alignment reached, requests for future literature..."
            rows={3}
          />
        </div>

        <div className="form-group">
          <label>Follow-up Actions</label>
          <textarea
            name="followUpActions"
            value={form.followUpActions}
            onChange={handleFieldChange}
            placeholder="To-do list for sales representative..."
            rows={3}
          />
        </div>
      </div>

      {/* Clickable AI follow-up suggestions */}
      {suggestedFollowups.length > 0 && (
        <div className="form-group" style={{ marginTop: '-4px' }}>
          <label style={{ fontSize: '11px', color: '#f59e0b' }}>✨ AI Suggested Next Steps (Click to add):</label>
          <div className="chip-container" style={{ marginTop: '4px' }}>
            {suggestedFollowups.map((suggestion, idx) => (
              <span 
                key={idx} 
                className="suggestion-chip"
                onClick={() => handleFollowupChipClick(suggestion)}
              >
                ➕ {suggestion}
              </span>
            ))}
          </div>
        </div>
      )}
    </form>
  );
};

export default InteractionForm;
