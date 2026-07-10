import { createSlice } from '@reduxjs/toolkit';

const initialState = {
  messages: [
    {
      id: 'welcome',
      role: 'assistant',
      content: "Hello! I'm your AI CRM Assistant. You can describe your HCP interaction in natural language, and I will extract the details to auto-fill the form on the left. I can also compliancecheck the topics discussed, retrieve prior HCP history, and suggest follow-up actions. How can I help you today?",
      timestamp: new Date().toISOString(),
    },
  ],
  loading: false,
  error: null,
};

const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    addMessage: (state, action) => {
      const { role, content } = action.payload;
      state.messages.push({
        id: `msg-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
        role,
        content,
        timestamp: new Date().toISOString(),
      });
    },
    setLoading: (state, action) => {
      state.loading = action.payload;
    },
    clearChat: (state) => {
      state.messages = [initialState.messages[0]];
      state.loading = false;
      state.error = null;
    },
    setError: (state, action) => {
      state.error = action.payload;
    },
  },
});

export const { addMessage, setLoading, clearChat, setError } = chatSlice.actions;
export default chatSlice.reducer;
