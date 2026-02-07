/**
 * API Service
 *
 * Centralized HTTP client using Axios.
 *
 * Concepts:
 * - Axios Interceptors: Automatically attach JWT token to every request
 *   and handle 401 responses globally (redirect to login).
 * - Base URL: All API calls go through the Vite proxy in development,
 *   avoiding CORS issues entirely.
 */

import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_URL || "";

const api = axios.create({
  baseURL: `${API_BASE_URL}/api`,
  headers: { "Content-Type": "application/json" },
});

// ─── Request Interceptor: Attach JWT Token ──────────────────
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ─── Response Interceptor: Handle Auth Errors ───────────────
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

// ─── Auth Endpoints ─────────────────────────────────────────
export const authAPI = {
  register: (data) => api.post("/auth/register", data),
  login: (data) => api.post("/auth/login", data),
};

// ─── Chat Endpoints ─────────────────────────────────────────
export const chatAPI = {
  getRooms: () => api.get("/chat/rooms"),
  createRoom: (data) => api.post("/chat/rooms", data),
  getRoom: (id) => api.get(`/chat/rooms/${id}`),
  getMessages: (roomId, before) =>
    api.get(`/chat/rooms/${roomId}/messages`, { params: { before } }),
  searchMessages: (roomId, q) =>
    api.get(`/chat/rooms/${roomId}/messages/search`, { params: { q } }),
  getUsers: () => api.get("/chat/users"),
  addMember: (roomId, memberId) =>
    api.post(`/chat/rooms/${roomId}/members?member_id=${memberId}`),
};

export default api;
