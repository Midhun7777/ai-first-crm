import { createSlice } from '@reduxjs/toolkit';

const initialFormState = {
  hcpId: '',
  hcpName: '',
  interactionType: '',
  date: '',
  time: '',
  attendees: [],
  topicsDiscussed: '',
  materialsShared: [], // array of material names or objects
  samplesDistributed: [], // array of { name, quantity }
  sentiment: '', // 'Positive' | 'Neutral' | 'Negative'
  outcomes: '',
  followUpActions: '',
};

const initialState = {
  form: { ...initialFormState },
  suggestedFollowups: [], // array of strings
  id: null, // interaction ID if logged
  validationErrors: {},
  complianceReport: {
    status: 'Compliant',
    flags: [],
  },
  loading: false,
  saving: false,
  saveSuccess: false,
  error: null,
};

const interactionSlice = createSlice({
  name: 'interaction',
  initialState,
  reducers: {
    updateField: (state, action) => {
      const { field, value } = action.payload;
      state.form[field] = value;
      // Clear validation error when field is updated
      if (state.validationErrors[field]) {
        delete state.validationErrors[field];
      }
    },
    setFormData: (state, action) => {
      // Deep sync form data from AI agent
      const updates = action.payload;
      Object.keys(initialFormState).forEach((key) => {
        if (updates[key] !== undefined) {
          state.form[key] = updates[key];
        }
      });
      // If the updates contain the ID of the interaction, set it
      if (updates.id !== undefined) {
        state.id = updates.id;
      }
    },
    addAttendee: (state, action) => {
      const attendee = action.payload.trim();
      if (attendee && !state.form.attendees.includes(attendee)) {
        state.form.attendees.push(attendee);
      }
    },
    removeAttendee: (state, action) => {
      state.form.attendees = state.form.attendees.filter(
        (a) => a !== action.payload
      );
    },
    addMaterial: (state, action) => {
      const material = action.payload;
      if (material && !state.form.materialsShared.includes(material)) {
        state.form.materialsShared.push(material);
      }
    },
    removeMaterial: (state, action) => {
      state.form.materialsShared = state.form.materialsShared.filter(
        (m) => m !== action.payload
      );
    },
    addSample: (state, action) => {
      const { name, quantity } = action.payload;
      if (name && quantity > 0) {
        const existing = state.form.samplesDistributed.find((s) => s.name === name);
        if (existing) {
          existing.quantity += Number(quantity);
        } else {
          state.form.samplesDistributed.push({ name, quantity: Number(quantity) });
        }
      }
    },
    removeSample: (state, action) => {
      state.form.samplesDistributed = state.form.samplesDistributed.filter(
        (s) => s.name !== action.payload
      );
    },
    setSuggestedFollowups: (state, action) => {
      state.suggestedFollowups = action.payload || [];
    },
    setValidationErrors: (state, action) => {
      state.validationErrors = action.payload || {};
    },
    setComplianceReport: (state, action) => {
      state.complianceReport = action.payload || { status: 'Compliant', flags: [] };
    },
    setSaving: (state, action) => {
      state.saving = action.payload;
    },
    setLoading: (state, action) => {
      state.loading = action.payload;
    },
    setSaveSuccess: (state, action) => {
      state.saveSuccess = action.payload;
    },
    setId: (state, action) => {
      state.id = action.payload;
    },
    resetForm: (state) => {
      state.form = { ...initialFormState };
      state.suggestedFollowups = [];
      state.id = null;
      state.validationErrors = {};
      state.complianceReport = { status: 'Compliant', flags: [] };
      state.saveSuccess = false;
      state.error = null;
    },
  },
});

export const {
  updateField,
  setFormData,
  addAttendee,
  removeAttendee,
  addMaterial,
  removeMaterial,
  addSample,
  removeSample,
  setSuggestedFollowups,
  setValidationErrors,
  setComplianceReport,
  setSaving,
  setLoading,
  setSaveSuccess,
  setId,
  resetForm,
} = interactionSlice.actions;

export default interactionSlice.reducer;
