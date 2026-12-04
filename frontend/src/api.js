const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let errMsg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.detail) errMsg = data.detail;
    } catch {
      // ignore
    }
    throw new Error(errMsg);
  }
  return res.json();
}

export const api = {
  health: () => request('/health'),
  listLaws: () => request('/laws'),
  listQuestions: () => request('/questions'),
  createQuestion: (payload) =>
    request('/questions', { method: 'POST', body: JSON.stringify(payload) }),
  autoKey: (payload) =>
    request('/questions/autokey', { method: 'POST', body: JSON.stringify(payload) }),
  listScripts: (questionId = '') =>
    request(`/scripts${questionId ? `?question_id=${encodeURIComponent(questionId)}` : ''}`),
  getScript: (scriptId) => request(`/scripts/${encodeURIComponent(scriptId)}`),
  gradeScript: (payload) =>
    request('/scripts/grade', { method: 'POST', body: JSON.stringify(payload) }),
  batchGradeScripts: (payload) =>
    request('/scripts/batch', { method: 'POST', body: JSON.stringify(payload) }),
  overrideScript: (scriptId, payload) =>
    request(`/scripts/${encodeURIComponent(scriptId)}/override`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getDashboard: (minutesPerScript = 4.0) =>
    request(`/dashboard?minutes_per_script=${encodeURIComponent(minutesPerScript)}`),
  exportCsvUrl: () => `${API_BASE}/export/csv`,
  exportPdfUrl: (scriptId) => `${API_BASE}/scripts/${encodeURIComponent(scriptId)}/pdf`,
};
