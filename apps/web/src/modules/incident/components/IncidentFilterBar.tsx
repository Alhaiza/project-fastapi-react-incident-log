import { useEffect, useState } from 'react';
import {
  INCIDENT_ENVIRONMENTS,
  INCIDENT_SEVERITIES,
  INCIDENT_STATUSES,
  type IncidentEnvironmentValue,
  type IncidentSeverity,
  type IncidentStatus,
} from '@/types/incident';

export interface IncidentFilterBarProps {
  search: string;
  severity: IncidentSeverity | '';
  status: IncidentStatus | '';
  environment: IncidentEnvironmentValue | '';
  hasActiveFilters: boolean;
  onSearchChange: (value: string) => void;
  onSeverityChange: (value: IncidentSeverity | '') => void;
  onStatusChange: (value: IncidentStatus | '') => void;
  onEnvironmentChange: (value: IncidentEnvironmentValue | '') => void;
  onResetFilters: () => void;
  onCreateClick: () => void;
}

const INPUT_BASE_CLASSES =
  'h-11 w-full bg-background-primary border border-border-primary px-3 font-sans text-body-md font-regular text-font-primary placeholder:text-font-placeholder focus:border-primary focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-primary transition-colors';

const SELECT_BASE_CLASSES =
  'h-11 w-full cursor-pointer bg-background-primary border border-border-primary px-3 font-sans text-body-md font-regular text-font-primary focus:border-primary focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-primary transition-colors';

export function IncidentFilterBar({
  search,
  severity,
  status,
  environment,
  hasActiveFilters,
  onSearchChange,
  onSeverityChange,
  onStatusChange,
  onEnvironmentChange,
  onResetFilters,
  onCreateClick,
}: IncidentFilterBarProps) {
  const [searchInput, setSearchInput] = useState(search);

  useEffect(() => {
    setSearchInput(search);
  }, [search]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (searchInput !== search) {
        onSearchChange(searchInput);
      }
    }, 300);

    return () => window.clearTimeout(timer);
  }, [searchInput, search, onSearchChange]);

  const handleReset = () => {
    setSearchInput('');
    onResetFilters();
  };

  return (
    <section
      aria-label="Incident filters and actions"
      className="bg-card border border-border-primary"
    >
      <div className="px-5 py-4 flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
        <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="incident-search"
              className="font-sans text-label-sm font-medium text-font-secondary"
            >
              Search Log
            </label>
            <div className="relative flex items-center">
              <i
                className="ph ph-magnifying-glass pointer-events-none absolute left-3 text-body-lg text-font-secondary"
                aria-hidden="true"
              />
              <input
                id="incident-search"
                type="text"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="Code, title, assignee, service..."
                className={`${INPUT_BASE_CLASSES} pl-9 pr-9`}
              />
              {searchInput.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchInput('');
                    onSearchChange('');
                  }}
                  aria-label="Clear search query"
                  className="absolute right-2 flex h-7 w-7 cursor-pointer items-center justify-center text-font-secondary hover:text-font-primary focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <i className="ph ph-x text-body-md" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="incident-status-filter"
              className="font-sans text-label-sm font-medium text-font-secondary"
            >
              Status
            </label>
            <select
              id="incident-status-filter"
              value={status}
              onChange={(event) => onStatusChange(event.target.value as IncidentStatus | '')}
              className={SELECT_BASE_CLASSES}
            >
              <option value="">All Statuses</option>
              {INCIDENT_STATUSES.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="incident-severity-filter"
              className="font-sans text-label-sm font-medium text-font-secondary"
            >
              Severity
            </label>
            <select
              id="incident-severity-filter"
              value={severity}
              onChange={(event) => onSeverityChange(event.target.value as IncidentSeverity | '')}
              className={SELECT_BASE_CLASSES}
            >
              <option value="">All Severities</option>
              {INCIDENT_SEVERITIES.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="incident-environment-filter"
              className="font-sans text-label-sm font-medium text-font-secondary"
            >
              Environment
            </label>
            <select
              id="incident-environment-filter"
              value={environment}
              onChange={(event) =>
                onEnvironmentChange(event.target.value as IncidentEnvironmentValue | '')
              }
              className={SELECT_BASE_CLASSES}
            >
              <option value="">All Environments</option>
              {INCIDENT_ENVIRONMENTS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={handleReset}
            disabled={!hasActiveFilters}
            className="inline-flex h-11 cursor-pointer items-center justify-center gap-2 border border-border-primary bg-background-primary px-4 font-sans text-body-sm font-semibold text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:text-font-disabled disabled:hover:bg-background-primary transition-colors"
          >
            <i className="ph ph-arrow-counter-clockwise text-body-md" aria-hidden="true" />
            <span>Reset Filter</span>
          </button>

          <button
            type="button"
            onClick={onCreateClick}
            className="inline-flex h-11 cursor-pointer items-center justify-center gap-2 bg-primary px-4 font-sans text-body-sm font-semibold text-background-primary hover:bg-primary-bold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary transition-colors"
          >
            <i className="ph-bold ph-plus text-body-md" aria-hidden="true" />
            <span>New Incident</span>
          </button>
        </div>
      </div>
    </section>
  );
}
