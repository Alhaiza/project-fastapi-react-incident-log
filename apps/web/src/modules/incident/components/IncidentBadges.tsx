import type {
  IncidentEnvironment,
  IncidentEnvironmentValue,
  IncidentSeverity,
  IncidentStatus,
} from '@/types/incident';

const BASE_BADGE_CLASSES =
  'inline-flex items-center gap-1.5 px-2 py-0.5 font-sans text-label-sm font-semibold leading-snug tracking-normal whitespace-nowrap border';

const SEVERITY_CONFIG: Record<
  IncidentSeverity,
  { label: string; icon: string; className: string }
> = {
  CRITICAL: {
    label: 'CRITICAL',
    icon: 'ph-fill ph-warning-octagon',
    className: 'bg-error-light text-error-bold border-error',
  },
  HIGH: {
    label: 'HIGH',
    icon: 'ph-fill ph-warning',
    className: 'bg-warning-light text-warning-bold border-warning-soft',
  },
  MEDIUM: {
    label: 'MEDIUM',
    icon: 'ph-fill ph-info',
    className: 'bg-info-light text-info-bold border-info-soft',
  },
  LOW: {
    label: 'LOW',
    icon: 'ph-fill ph-minus-circle',
    className: 'bg-neutral-soft text-neutral-bold border-border-secondary',
  },
};

const STATUS_CONFIG: Record<
  IncidentStatus,
  { label: string; icon: string; className: string }
> = {
  OPEN: {
    label: 'OPEN',
    icon: 'ph-fill ph-radio-button',
    className: 'bg-error-light text-error-bold border-error-soft',
  },
  INVESTIGATING: {
    label: 'INVESTIGATING',
    icon: 'ph-fill ph-magnifying-glass',
    className: 'bg-warning-light text-warning-bold border-warning-soft',
  },
  RESOLVED: {
    label: 'RESOLVED',
    icon: 'ph-fill ph-check-circle',
    className: 'bg-success-light text-success-bold border-success-soft',
  },
  CLOSED: {
    label: 'CLOSED',
    icon: 'ph-fill ph-lock-simple',
    className: 'bg-neutral-soft text-neutral-bold border-border-secondary',
  },
};

const ENVIRONMENT_CONFIG: Record<
  IncidentEnvironmentValue,
  { label: string; className: string }
> = {
  PRODUCTION: {
    label: 'PRODUCTION',
    className: 'bg-primary-light text-primary-bold border-primary-soft',
  },
  STAGING: {
    label: 'STAGING',
    className: 'bg-secondary-light text-secondary-bold border-secondary-soft',
  },
  DEVELOPMENT: {
    label: 'DEVELOPMENT',
    className: 'bg-tertiary-light text-tertiary-bold border-tertiary-soft',
  },
};

export function SeverityBadge({ severity }: { severity: IncidentSeverity }) {
  const config = SEVERITY_CONFIG[severity];
  return (
    <span className={`${BASE_BADGE_CLASSES} ${config.className}`}>
      <i className={`${config.icon} text-body-sm`} aria-hidden="true" />
      <span>{config.label}</span>
    </span>
  );
}

export function StatusBadge({ status }: { status: IncidentStatus }) {
  const config = STATUS_CONFIG[status];
  return (
    <span className={`${BASE_BADGE_CLASSES} ${config.className}`}>
      <i className={`${config.icon} text-body-sm`} aria-hidden="true" />
      <span>{config.label}</span>
    </span>
  );
}

export function EnvironmentBadge({ environment }: { environment: IncidentEnvironment }) {
  if (!environment) {
    return (
      <span
        className={`${BASE_BADGE_CLASSES} bg-background-primary text-font-secondary border-border-primary`}
      >
        UNSPECIFIED
      </span>
    );
  }

  const config = ENVIRONMENT_CONFIG[environment];
  return <span className={`${BASE_BADGE_CLASSES} ${config.className}`}>{config.label}</span>;
}
