import type { ApiResponse } from '@/types/api';
import {
  DEFAULT_INCIDENT_SEARCH_FIELDS,
  INCIDENT_ORDER_FIELDS,
  type Incident,
  type IncidentCreatePayload,
  type IncidentDeleteResult,
  type IncidentErrorResponseBody,
  type IncidentFindPayload,
  type IncidentOrderField,
  type IncidentUpdatePayload,
} from '@/types/incident';
import { API_ENDPOINTS } from './api-endpoints';
import { createResourceService, type IGetAllParams } from './api-factory-crud.service';

const ALLOWED_ORDER_FIELD_SET = new Set<string>(INCIDENT_ORDER_FIELDS);

const baseIncidentResource = createResourceService<
  Incident,
  IncidentCreatePayload,
  IncidentUpdatePayload,
  number,
  IncidentDeleteResult
>(API_ENDPOINTS.INCIDENT.BASE);

function normalizeOptionalString(value: string | null | undefined): string | null | undefined {
  if (value === undefined) {
    return undefined;
  }
  if (value === null) {
    return null;
  }
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

export function sanitizeIncidentCreatePayload(
  input: IncidentCreatePayload
): IncidentCreatePayload {
  const payload: IncidentCreatePayload = {
    code: input.code.trim().toUpperCase(),
    title: input.title.trim(),
  };

  if (input.severity !== undefined) {
    payload.severity = input.severity;
  }
  if (input.status !== undefined) {
    payload.status = input.status;
  }
  if (input.description !== undefined) {
    payload.description = normalizeOptionalString(input.description);
  }
  if (input.assigneeName !== undefined) {
    payload.assigneeName = normalizeOptionalString(input.assigneeName);
  }
  if (input.dueAt !== undefined) {
    payload.dueAt = normalizeOptionalString(input.dueAt);
  }
  if (input.sourceSystem !== undefined) {
    payload.sourceSystem = normalizeOptionalString(input.sourceSystem);
  }
  if (input.affectedService !== undefined) {
    payload.affectedService = normalizeOptionalString(input.affectedService);
  }
  if (input.environment !== undefined) {
    payload.environment = input.environment;
  }
  if (input.externalReference !== undefined) {
    payload.externalReference = normalizeOptionalString(input.externalReference);
  }
  if (input.resolutionNotes !== undefined) {
    payload.resolutionNotes = normalizeOptionalString(input.resolutionNotes);
  }

  return payload;
}

export function sanitizeIncidentUpdatePayload(
  input: IncidentUpdatePayload
): IncidentUpdatePayload {
  const payload: IncidentUpdatePayload = {
    id: input.id,
  };

  if (input.code !== undefined) {
    payload.code = input.code.trim().toUpperCase();
  }
  if (input.title !== undefined) {
    payload.title = input.title.trim();
  }
  if (input.severity !== undefined) {
    payload.severity = input.severity;
  }
  if (input.status !== undefined) {
    payload.status = input.status;
  }
  if (input.description !== undefined) {
    payload.description = normalizeOptionalString(input.description);
  }
  if (input.assigneeName !== undefined) {
    payload.assigneeName = normalizeOptionalString(input.assigneeName);
  }
  if (input.dueAt !== undefined) {
    payload.dueAt = normalizeOptionalString(input.dueAt);
  }
  if (input.sourceSystem !== undefined) {
    payload.sourceSystem = normalizeOptionalString(input.sourceSystem);
  }
  if (input.affectedService !== undefined) {
    payload.affectedService = normalizeOptionalString(input.affectedService);
  }
  if (input.environment !== undefined) {
    payload.environment = input.environment;
  }
  if (input.externalReference !== undefined) {
    payload.externalReference = normalizeOptionalString(input.externalReference);
  }
  if (input.resolutionNotes !== undefined) {
    payload.resolutionNotes = normalizeOptionalString(input.resolutionNotes);
  }

  return payload;
}

export function sanitizeIncidentFindPayload(input?: IncidentFindPayload): IncidentFindPayload {
  const page = input?.page && input.page >= 1 ? Math.floor(input.page) : 1;
  const size = input?.size && input.size >= 1 ? Math.min(Math.floor(input.size), 100) : 10;
  const orderBy: IncidentOrderField =
    input?.orderBy && ALLOWED_ORDER_FIELD_SET.has(input.orderBy) ? input.orderBy : 'createdAt';
  const order = input?.order === 'asc' ? 'asc' : 'desc';

  const sanitizedSearchFields = (input?.search_by ?? DEFAULT_INCIDENT_SEARCH_FIELDS).filter(
    (field): field is IncidentOrderField => ALLOWED_ORDER_FIELD_SET.has(field)
  );

  const payload: IncidentFindPayload = {
    search: input?.search?.trim() ?? '',
    search_by:
      sanitizedSearchFields.length > 0 ? sanitizedSearchFields : DEFAULT_INCIDENT_SEARCH_FIELDS,
    orderBy,
    order,
    page,
    size,
    filters: input?.filters ?? [],
  };

  if (input?.operator) {
    payload.operator = input.operator;
  }
  if (input?.searchIgnoreSpecial !== undefined) {
    payload.searchIgnoreSpecial = input.searchIgnoreSpecial;
  }
  if (input?.severity) {
    payload.severity = input.severity;
  }
  if (input?.status) {
    payload.status = input.status;
  }
  if (input?.environment) {
    payload.environment = input.environment;
  }
  if (input?.affectedService && input.affectedService.trim().length > 0) {
    payload.affectedService = input.affectedService.trim();
  }

  return payload;
}

export function extractIncidentApiError(error: unknown): string {
  const fallbackMessage = 'Request failed. Please verify your input and try again.';
  if (!error || typeof error !== 'object') {
    return fallbackMessage;
  }

  const candidate = error as {
    message?: string;
    response?: {
      data?: IncidentErrorResponseBody;
    };
  };
  const responseData = candidate.response?.data;

  if (responseData?.detail) {
    if (typeof responseData.detail === 'string') {
      return responseData.detail;
    }
    if (Array.isArray(responseData.detail)) {
      const messages = responseData.detail
        .map((item) => {
          const fieldPath = Array.isArray(item.loc)
            ? item.loc.filter((segment) => segment !== 'body').join('.')
            : '';
          if (fieldPath && item.msg) {
            return `${fieldPath}: ${item.msg}`;
          }
          return item.msg ?? '';
        })
        .filter((message) => message.length > 0);
      if (messages.length > 0) {
        return messages.join(' | ');
      }
    } else if (responseData.detail.metaData?.message) {
      return responseData.detail.metaData.message;
    }
  }

  if (responseData?.message) {
    return responseData.message;
  }
  if (candidate.message) {
    return candidate.message;
  }
  return fallbackMessage;
}

export const incidentService = {
  add: (data: IncidentCreatePayload): Promise<ApiResponse<Incident>> =>
    baseIncidentResource.add(sanitizeIncidentCreatePayload(data)),

  getAll: (params?: IncidentFindPayload): Promise<ApiResponse<Incident[]>> =>
    baseIncidentResource.getAll(sanitizeIncidentFindPayload(params) as IGetAllParams),

  getOne: (params: { id: number }): Promise<ApiResponse<Incident>> =>
    baseIncidentResource.getOne({ id: params.id }),

  update: (data: IncidentUpdatePayload): Promise<ApiResponse<Incident>> =>
    baseIncidentResource.update(sanitizeIncidentUpdatePayload(data)),

  delete: (params: { id: number }): Promise<ApiResponse<IncidentDeleteResult>> =>
    baseIncidentResource.delete({ id: params.id }),
};
