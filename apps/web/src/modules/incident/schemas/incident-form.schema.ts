import { z } from 'zod';
import {
  INCIDENT_CODE_REGEX,
  INCIDENT_ENVIRONMENTS,
  INCIDENT_SEVERITIES,
  INCIDENT_STATUSES,
  type Incident,
  type IncidentCreatePayload,
  type IncidentEnvironment,
  type IncidentUpdatePayload,
} from '@/types/incident';

export const incidentFormSchema = z.object({
  code: z
    .string()
    .transform((value) => value.trim().toUpperCase())
    .pipe(
      z
        .string()
        .min(3, 'Code must be at least 3 characters')
        .max(32, 'Code must be at most 32 characters')
        .regex(
          INCIDENT_CODE_REGEX,
          'Use uppercase letters, numbers, and hyphens only (e.g. INC-2026-001)'
        )
    ),
  title: z
    .string()
    .transform((value) => value.trim())
    .pipe(
      z
        .string()
        .min(3, 'Title must be at least 3 characters')
        .max(200, 'Title must be at most 200 characters')
    ),
  severity: z.enum(INCIDENT_SEVERITIES),
  status: z.enum(INCIDENT_STATUSES),
  environment: z.union([z.enum(INCIDENT_ENVIRONMENTS), z.literal('')]),
  assigneeName: z
    .string()
    .transform((value) => value.trim())
    .pipe(z.string().max(100, 'Assignee name must be at most 100 characters')),
  dueAt: z
    .string()
    .refine(
      (value) => value === '' || !Number.isNaN(new Date(value).getTime()),
      'Enter a valid date and time'
    ),
  sourceSystem: z
    .string()
    .transform((value) => value.trim())
    .pipe(z.string().max(100, 'Source system must be at most 100 characters')),
  affectedService: z
    .string()
    .transform((value) => value.trim())
    .pipe(z.string().max(100, 'Affected service must be at most 100 characters')),
  externalReference: z
    .string()
    .transform((value) => value.trim())
    .pipe(z.string().max(128, 'External reference must be at most 128 characters')),
  description: z.string(),
  resolutionNotes: z.string(),
});

export type IncidentFormValues = z.input<typeof incidentFormSchema>;
export type IncidentParsedValues = z.output<typeof incidentFormSchema>;

export function isoToDatetimeLocal(isoValue: string | null): string {
  if (!isoValue) {
    return '';
  }
  const parsed = new Date(isoValue);
  if (Number.isNaN(parsed.getTime())) {
    return '';
  }
  const pad = (segment: number) => String(segment).padStart(2, '0');
  const year = parsed.getFullYear();
  const month = pad(parsed.getMonth() + 1);
  const day = pad(parsed.getDate());
  const hours = pad(parsed.getHours());
  const minutes = pad(parsed.getMinutes());
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

export function datetimeLocalToIsoUtc(localValue: string): string | null {
  const trimmed = localValue.trim();
  if (!trimmed) {
    return null;
  }
  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed.toISOString();
}

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

export function buildIncidentDefaultValues(incident: Incident | null): IncidentFormValues {
  if (!incident) {
    return {
      code: '',
      title: '',
      severity: 'MEDIUM',
      status: 'OPEN',
      environment: '',
      assigneeName: '',
      dueAt: '',
      sourceSystem: '',
      affectedService: '',
      externalReference: '',
      description: '',
      resolutionNotes: '',
    };
  }

  return {
    code: incident.code,
    title: incident.title,
    severity: incident.severity,
    status: incident.status,
    environment: incident.environment ?? '',
    assigneeName: incident.assigneeName ?? '',
    dueAt: isoToDatetimeLocal(incident.dueAt),
    sourceSystem: incident.sourceSystem ?? '',
    affectedService: incident.affectedService ?? '',
    externalReference: incident.externalReference ?? '',
    description: incident.description ?? '',
    resolutionNotes: incident.resolutionNotes ?? '',
  };
}

export function toIncidentCreatePayload(values: IncidentParsedValues): IncidentCreatePayload {
  const environmentValue: IncidentEnvironment =
    values.environment === '' ? null : values.environment;
  return {
    code: values.code,
    title: values.title,
    severity: values.severity,
    status: values.status,
    environment: environmentValue,
    assigneeName: emptyToNull(values.assigneeName),
    dueAt: datetimeLocalToIsoUtc(values.dueAt),
    sourceSystem: emptyToNull(values.sourceSystem),
    affectedService: emptyToNull(values.affectedService),
    externalReference: emptyToNull(values.externalReference),
    description: emptyToNull(values.description),
    resolutionNotes: emptyToNull(values.resolutionNotes),
  };
}

export function toIncidentUpdatePayload(
  incidentId: number,
  values: IncidentParsedValues
): IncidentUpdatePayload {
  return {
    id: incidentId,
    ...toIncidentCreatePayload(values),
  };
}
