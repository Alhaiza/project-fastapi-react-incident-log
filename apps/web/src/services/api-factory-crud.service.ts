import type { ApiResponse } from '@/types/api';
import { apiRequests } from './api-factory.service';

export type ResourceId = string | number;

export interface IGetAllParams {
  page?: number;
  size?: number;
  search?: string;
  search_by?: string[];
  [key: string]: unknown;
}

export interface IGetOneParams<TId extends ResourceId = string> {
  id: TId;
}

export interface IDeleteParams<TId extends ResourceId = string> {
  id: TId;
}

export interface IResourceService<
  T,
  TCreate = Partial<T>,
  TUpdate = Partial<T>,
  TId extends ResourceId = string,
  TDeleteResult = null,
> {
  add: (data: TCreate) => Promise<ApiResponse<T>>;
  getAll: (params?: IGetAllParams) => Promise<ApiResponse<T[]>>;
  getOne: (params: IGetOneParams<TId>) => Promise<ApiResponse<T>>;
  update: (data: TUpdate & { id: TId }) => Promise<ApiResponse<T>>;
  delete: (params: IDeleteParams<TId>) => Promise<ApiResponse<TDeleteResult>>;
}

export function createResourceService<
  T,
  TCreate = Partial<T>,
  TUpdate = Partial<T>,
  TId extends ResourceId = string,
  TDeleteResult = null,
>(basePath: string): IResourceService<T, TCreate, TUpdate, TId, TDeleteResult> {
  return {
    add: (data: TCreate) =>
      apiRequests.post<ApiResponse<T>, TCreate>(`${basePath}/add`, data),

    getAll: (params?: IGetAllParams) =>
      apiRequests.post<ApiResponse<T[]>, IGetAllParams>(`${basePath}/get-all`, params ?? {}),

    getOne: (params: IGetOneParams<TId>) =>
      apiRequests.get<ApiResponse<T>>(`${basePath}/get-one`, params),

    update: (data: TUpdate & { id: TId }) =>
      apiRequests.put<ApiResponse<T>, TUpdate & { id: TId }>(`${basePath}/update`, data),

    delete: (params: IDeleteParams<TId>) =>
      apiRequests.delete<ApiResponse<TDeleteResult>>(`${basePath}/delete`, params),
  };
}
