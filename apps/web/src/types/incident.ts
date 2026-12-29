export const INCIDENT_SEVERITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'] as const;
export const INCIDENT_STATUSES = ['OPEN', 'INVESTIGATING', 'RESOLVED', 'CLOSED'] as const;
export const INCIDENT_ENVIRONMENTS = ['PRODUCTION', 'STAGING', 'DEVELOPMENT'] as const;
export const INCIDENT_ORDER_FIELDS = [
  'id',
  'code',
  'title',
  'severity',
  'status',
  'assigneeName',
  'affectedService',
  'environment',
  'dueAt',
  'createdAt',
  'updatedAt',
] as const;

export const DEFAULT_INCIDENT_SEARCH_FIELDS: IncidentOrderField[] = [
  'code',
  'title',
  'assigneeName',
  'affectedService',
];

export const INCIDENT_CODE_REGEX = /^[A-Z0-9-]+$/;

export type IncidentSeverity = (typeof INCIDENT_SEVERITIES)[number];
export type IncidentStatus = (typeof INCIDENT_STATUSES)[number];
export type IncidentEnvironmentValue = (typeof INCIDENT_ENVIRONMENTS)[number];
export type IncidentEnvironment = IncidentEnvironmentValue | null;
export type IncidentOrderField = (typeof INCIDENT_ORDER_FIELDS)[number];
export type IncidentOrderDirection = 'asc' | 'desc';
export type IncidentSearchOperator = 'and' | 'or';

export interface Incident {
  id: number;
  code: string;
  title: string;
  description: string | null;
  severity: IncidentSeverity;
  status: IncidentStatus;
  assigneeName: string | null;
  dueAt: string | null;
  sourceSystem: string | null;
  affectedService: string | null;
  environment: IncidentEnvironment;
  externalReference: string | null;
  resolutionNotes: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface IncidentCreatePayload {
  code: string;
  title: string;
  description?: string | null;
  severity?: IncidentSeverity;
  status?: IncidentStatus;
  assigneeName?: string | null;
  dueAt?: string | null;
  sourceSystem?: string | null;
  affectedService?: string | null;
  environment?: IncidentEnvironment;
  externalReference?: string | null;
  resolutionNotes?: string | null;
}

export interface IncidentUpdatePayload {
  id: number;
  code?: string;
  title?: string;
  description?: string | null;
  severity?: IncidentSeverity;
  status?: IncidentStatus;
  assigneeName?: string | null;
  dueAt?: string | null;
  sourceSystem?: string | null;
  affectedService?: string | null;
  environment?: IncidentEnvironment;
  externalReference?: string | null;
  resolutionNotes?: string | null;
}

export interface IncidentFindPayload {
  search?: string | null;
  search_by?: IncidentOrderField[];
  operator?: IncidentSearchOperator | null;
  orderBy?: IncidentOrderField;
  order?: IncidentOrderDirection;
  page?: number;
  size?: number;
  searchIgnoreSpecial?: boolean;
  filters?: Array<Record<string, unknown>>;
  severity?: IncidentSeverity | null;
  status?: IncidentStatus | null;
  environment?: IncidentEnvironmentValue | null;
  affectedService?: string | null;
}

export interface IncidentDeleteResult {
  id: number;
  deleted: boolean;
}

export interface IncidentValidationErrorItem {
  loc?: Array<string | number>;
  msg?: string;
  type?: string;
}

export interface IncidentErrorResponseBody {
  detail?:
    | string
    | IncidentValidationErrorItem[]
    | {
        metaData?: {
          message?: string;
          responseCode?: number;
          status?: boolean;
        };
      };
  message?: string;
}
