import { useAuthStore } from '@/stores/useAuthStore';
import axios, { AxiosError, AxiosInstance, AxiosResponse, InternalAxiosRequestConfig } from 'axios';
import { API_ENDPOINTS } from './api-endpoints';

/**
 * API Client instance with Axios
 * Handles base configuration, request/response interceptors, and error handling for HTTP Only Cookies.
 */

// Flag and queue for handling multiple 401 errors
let isRefreshing = false;
let failedQueue: any[] = [];

const processQueue = (error: any) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve();
    }
  });
  failedQueue = [];
};

export const AUTH_TOKEN_STORAGE_KEY = 'access_token';

const apiClient: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1/apps',
  timeout: 30000,
  withCredentials: true, // Crucial for HTTP Only Cookies
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

// Request Interceptor
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    if (typeof window !== 'undefined' && !config.headers.Authorization) {
      const storedToken =
        window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY) ||
        window.sessionStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
      if (storedToken) {
        config.headers.Authorization = `Bearer ${storedToken}`;
      }
    }
    return config;
  },
  (error: AxiosError) => {
    return Promise.reject(error);
  }
);

// Response Interceptor
apiClient.interceptors.response.use(
  (response: AxiosResponse) => {
    return response.data;
  },
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };
    const { response } = error;

    // Handle Unauthorized errors (401) and ensure we don't loop
    if (response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        // If already refreshing, add original request to queue
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then(() => {
            // Browser will automatically use the new cookies from the refresh response
            return apiClient(originalRequest);
          })
          .catch((err) => {
            return Promise.reject(err);
          });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refreshPath = API_ENDPOINTS.AUTH.REFRESH.replace(/^apps\//, '/');
        await axios.get(`${apiClient.defaults.baseURL}${refreshPath}`, {
          withCredentials: true,
        });

        processQueue(null);
        return apiClient(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError);
        useAuthStore.getState().clearAuth();

        const unauthorizedDetail = (response?.data as any)?.detail;
        const unauthorizedMessage =
          (typeof unauthorizedDetail === 'string' ? unauthorizedDetail : undefined) ||
          (response?.data as any)?.message ||
          error.message ||
          'Authentication required.';

        return Promise.reject({
          ...error,
          message: unauthorizedMessage,
          status: response?.status ?? 401,
        });
      } finally {
        isRefreshing = false;
      }
    }

    // Standardize error structure
    const errorMessage = (response?.data as any)?.message || error.message || 'Something went wrong';

    return Promise.reject({
      ...error,
      message: errorMessage,
      status: response?.status,
    });
  }
);

export default apiClient;

