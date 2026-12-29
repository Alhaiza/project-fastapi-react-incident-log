import apiClient from './api-client';

export const apiRequests = {
  get: <T>(url: string, params?: object): Promise<T> =>
    apiClient.get<T, T>(url, { params }),

  post: <T, P = unknown>(url: string, data: P): Promise<T> =>
    apiClient.post<T, T, P>(url, data),

  put: <T, P = unknown>(url: string, data: P): Promise<T> =>
    apiClient.put<T, T, P>(url, data),

  patch: <T, P = unknown>(url: string, data: Partial<P>): Promise<T> =>
    apiClient.patch<T, T, Partial<P>>(url, data),

  delete: <T>(url: string, params?: object): Promise<T> =>
    apiClient.delete<T, T>(url, { params }),

  upload: <T>(
    url: string,
    formData: FormData,
    onProgress?: (percent: number) => void
  ): Promise<T> =>
    apiClient.post<T, T, FormData>(url, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (onProgress && e.total) {
          onProgress(Math.round((e.loaded * 100) / e.total));
        }
      },
    }),
};
