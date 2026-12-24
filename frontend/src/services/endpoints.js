import api from './api';

export function createExamEventId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  const bytes = globalThis.crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export const authApi = {
  login: (payload) => api.post('/auth/login', payload),
  loginWithFirebase: (payload) => api.post('/auth/firebase', payload),
  register: (payload) => api.post('/auth/register', payload),
  registerWithGoogle: (payload) => api.post('/auth/google-register', payload),
  registrationColleges: () => api.get('/auth/colleges'),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
};

export const collegesApi = {
  publicList: () => api.get('/colleges/public'),
  list: (params) => api.get('/colleges', { params }),
  create: (data) => api.post('/colleges', data),
  update: (id, data) => api.put(`/colleges/${id}`, data),
  remove: (id) => api.delete(`/colleges/${id}`),
};

export const studentsApi = {
  list: (params) => api.get('/students', { params }),
  get: (id) => api.get(`/students/${id}`),
  create: (data) => api.post('/students', data),
  update: (id, data) => api.put(`/students/${id}`, data),
  profileChangeRequests: () => api.get('/students/profile-change-requests/pending'),
  reviewProfileChangeRequest: (id, payload) =>
    api.put(`/students/profile-change-requests/${id}`, payload),
};

export const drivesApi = {
  list: (params) => api.get('/drives', { params }),
  create: (data) => api.post('/drives', data),
  update: (id, data) => api.put(`/drives/${id}`, data),
  assignStudents: (id, studentIds) => api.post(`/drives/${id}/assign-students`, { student_ids: studentIds }),
};

export const questionsApi = {
  categories: () => api.get('/questions/categories'),
  list: (params) => api.get('/questions', { params }),
  create: (data) => api.post('/questions', data),
  update: (id, data) => api.put(`/questions/${id}`, data),
  remove: (id) => api.delete(`/questions/${id}`),
  importExcel: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/questions/import-excel', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};

export const examsApi = {
  list: (params) => api.get('/exams', { params }),
  create: (data) => api.post('/exams', data),
  uploadPaper: (id, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/exams/${id}/paper`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  removePaper: (id) => api.delete(`/exams/${id}/paper`),
  uploadPaperAnswerKey: (id, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post(`/exams/${id}/paper-answer-key`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  downloadPaper: (id) => api.get(`/exams/${id}/paper`, { responseType: 'blob' }),
  update: (id, data) => api.put(`/exams/${id}`, data),
  publish: (id) => api.post(`/exams/${id}/publish`),
  archive: (id) => api.post(`/exams/${id}/archive`),
  restore: (id) => api.post(`/exams/${id}/restore`),
  assignStudents: (id, studentIds) => api.post(`/exams/${id}/assign-students`, { student_ids: studentIds }),
};

export const studentExamApi = {
  myDrive: () => api.get('/student/drive'),
  myExams: () => api.get('/student/exams'),
  myInterviews: () => api.get('/student/interviews'),
  myProfile: () => api.get('/student/profile'),
  confirmProfile: (payload) => api.post('/student/profile/confirm', payload),
  requestProfileChange: (payload) => api.post('/student/profile/change-requests', payload),
  startExam: (examId, payload = {}) => api.post(`/student/exams/${examId}/start`, payload),
  getAttemptQuestions: (attemptId) => api.get(`/student/attempts/${attemptId}/questions`),
  downloadAttemptPaper: (attemptId) =>
    api.get(`/student/attempts/${attemptId}/paper`, { responseType: 'blob' }),
  savePaperAnswer: (attemptId, payload) =>
    api.post(`/student/attempts/${attemptId}/paper-answers`, payload),
  paperResult: (attemptId) =>
    api.get(`/student/attempts/${attemptId}/paper-result`),
  heartbeat: (attemptId) => api.post(`/student/attempts/${attemptId}/heartbeat`),
  saveAnswer: (attemptId, payload) => api.post(`/student/attempts/${attemptId}/answers`, payload),
  submitAttempt: (attemptId, payload = { submission_type: 'MANUAL' }) =>
    api.post(`/student/attempts/${attemptId}/submit`, payload),
  logActivity: (attemptId, payload) => api.post(`/student/attempts/${attemptId}/activity`, payload),
  uploadProctoringCheck: (attemptId, payload) =>
    api.post(`/student/attempts/${attemptId}/proctoring`, payload),
  checkFace: (attemptId, imageData) =>
    api.post(`/student/attempts/${attemptId}/face-check`, { image_data: imageData }),
};

export const adminResultsApi = {
  list: (params) => api.get('/admin/results', { params }),
  detail: (attemptId) => api.get(`/admin/results/${attemptId}`),
  answers: (attemptId) => api.get(`/admin/results/${attemptId}/answers`),
  manualReview: (attemptId, payload) =>
    api.put(`/admin/results/${attemptId}/manual-review`, payload),
  exportExcel: (params) =>
    api.get('/admin/results/export-excel', {
      params,
      responseType: 'blob',
    }),
  exportHistory: () => api.get('/admin/results/exports/history'),
};

export const interviewsApi = {
  listRounds: (params) => api.get('/interviews', { params }),
  createRound: (data) => api.post('/interviews', data),
  assignStudents: (roundId, data) => api.post(`/interviews/${roundId}/assign-students`, data),
  assignInterviewer: (scheduleId, data) =>
    api.post(`/interviews/${scheduleId}/assign-interviewer`, data),
  submitEvaluation: (scheduleId, data) =>
    api.post(`/interviews/${scheduleId}/evaluation`, data),
  adminResults: (params) => api.get('/admin/interviews/results', { params }),
  myAssigned: () => api.get('/interviews/assigned/me'),
  mySubmitted: () => api.get('/interviews/submitted/me'),
  listInterviewers: () => api.get('/interviews/interviewers'),
};

export const securityApi = {
  events: (params) => api.get('/admin/security/events', { params }),
  attemptEvents: (attemptId) => api.get(`/admin/security/attempts/${attemptId}`),
  liveAttempts: () => api.get('/admin/security/live-attempts'),
  restrictions: () => api.get('/admin/security/restrictions'),
  exportEvents: () =>
    api.get('/admin/security/events/export', { responseType: 'blob' }),
  forceSubmit: (attemptId) => api.post(`/admin/security/attempts/${attemptId}/force-submit`),
  reviewAttempt: (attemptId, payload) =>
    api.put(`/admin/security/attempts/${attemptId}/review`, payload),
  getSettings: (examId) => api.get(`/admin/security/settings/${examId}`),
  updateSettings: (examId, data) => api.put(`/admin/security/settings/${examId}`, data),
};

export const adminSystemApi = {
  analytics: (params) => api.get('/admin/analytics/dashboard', { params }),
  employees: () => api.get('/admin/employees'),
  createEmployee: (data) => api.post('/admin/employees', data),
  toggleEmployee: (id, isActive) => api.put(`/admin/employees/${id}`, { is_active: isActive }),
  auditLogs: (params) => api.get('/admin/audit-logs', { params }),
};
