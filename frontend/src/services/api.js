import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('diaspark_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  const isExamSessionRequest =
    config.url?.includes('/student/attempts/') ||
    (config.url?.includes('/student/exams/') && config.url.endsWith('/start'));
  const examSessionToken = sessionStorage.getItem('diaspark_exam_session_token');
  if (isExamSessionRequest && examSessionToken) {
    config.headers['X-Exam-Session-Token'] = examSessionToken;
  }
  return config;
});

let isRefreshing = false;
let pendingQueue = [];

const flushQueue = (error, token = null) => {
  pendingQueue.forEach(({ resolve, reject }) => {
    if (error) reject(error);
    else resolve(token);
  });
  pendingQueue = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/auth/login') &&
      !originalRequest.url?.includes('/auth/refresh')
    ) {
      const refreshToken = localStorage.getItem('diaspark_refresh_token');
      if (!refreshToken) {
        localStorage.removeItem('diaspark_access_token');
        localStorage.removeItem('diaspark_user');
        window.location.href = '/login';
        return Promise.reject(error);
      }

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          pendingQueue.push({ resolve, reject });
        }).then((newToken) => {
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
          return api(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const res = await axios.post(`${API_BASE_URL}/auth/refresh`, {
          refresh_token: refreshToken,
        });
        const { access_token, refresh_token } = res.data;
        localStorage.setItem('diaspark_access_token', access_token);
        if (refresh_token) {
          localStorage.setItem('diaspark_refresh_token', refresh_token);
        }
        flushQueue(null, access_token);
        originalRequest.headers.Authorization = `Bearer ${access_token}`;
        return api(originalRequest);
      } catch (refreshError) {
        flushQueue(refreshError, null);
        localStorage.removeItem('diaspark_access_token');
        localStorage.removeItem('diaspark_refresh_token');
        localStorage.removeItem('diaspark_user');
        window.location.href = '/login';
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }
    return Promise.reject(error);
  }
);

export default api;
