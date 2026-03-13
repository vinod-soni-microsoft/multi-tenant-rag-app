import axios from "axios";

const TOKEN_KEY = "rag_token";

/**
 * Shared Axios instance.  The Vite dev-server proxies /api → backend:8000,
 * so in development we use a relative base URL.  In production you can set
 * VITE_API_BASE_URL to the Container App origin.
 */
const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "",
  headers: { "Content-Type": "application/json" },
});

// Attach the Bearer token from localStorage on every request.
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// On 401 clear the token so the UI redirects to login.
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY);
      window.location.href = "/";
    }
    return Promise.reject(error);
  },
);

export default apiClient;
