import { useEffect, useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { extractIncidentApiError, incidentService } from '@/services/incident.service';
import {
  INCIDENT_ENVIRONMENTS,
  INCIDENT_SEVERITIES,
  INCIDENT_STATUSES,
  type Incident,
} from '@/types/incident';
import {
  buildIncidentDefaultValues,
  incidentFormSchema,
  toIncidentCreatePayload,
  toIncidentUpdatePayload,
  type IncidentFormValues,
  type IncidentParsedValues,
} from '@/modules/incident/schemas/incident-form.schema';

export interface IncidentFormModalProps {
  open: boolean;
  mode: 'create' | 'edit';
  incident: Incident | null;
  onOpenChange: (open: boolean) => void;
  onSaved: (savedIncident: Incident) => void;
}

function fieldClass(hasError: boolean): string {
  return `w-full bg-background-primary border px-3 py-2.5 font-sans text-body-md font-regular text-font-primary placeholder:text-font-placeholder focus:border-primary focus-visible:outline-2 focus-visible:outline-primary transition-colors ${
    hasError ? 'border-error-soft' : 'border-border-primary'
  }`;
}

export function IncidentFormModal({
  open,
  mode,
  incident,
  onOpenChange,
  onSaved,
}: IncidentFormModalProps) {
  const [submitError, setSubmitError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<IncidentFormValues, unknown, IncidentParsedValues>({
    resolver: zodResolver(incidentFormSchema),
    defaultValues: buildIncidentDefaultValues(mode === 'edit' ? incident : null),
  });

  useEffect(() => {
    if (open) {
      setSubmitError(null);
      reset(buildIncidentDefaultValues(mode === 'edit' ? incident : null));
    }
  }, [open, mode, incident, reset]);

  const onSubmit = async (values: IncidentParsedValues) => {
    setSubmitError(null);

    try {
      if (mode === 'edit' && incident) {
        const response = await incidentService.update(
          toIncidentUpdatePayload(incident.id, values)
        );
        onSaved(response.data);
        onOpenChange(false);
        return;
      }

      const response = await incidentService.add(toIncidentCreatePayload(values));
      onSaved(response.data);
      onOpenChange(false);
    } catch (error) {
      setSubmitError(extractIncidentApiError(error));
    }
  };

  const codeField = register('code', {
    onChange: (event) => {
      event.target.value = String(event.target.value).toUpperCase();
    },
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="dark max-w-2xl max-h-[90vh] flex flex-col gap-0 overflow-hidden p-0 bg-card border border-border-primary text-font-primary font-sans">
        <DialogHeader className="border-b border-border-primary px-5 py-4 text-left space-y-1">
          <DialogTitle className="font-sans text-h5 font-semibold text-font-primary">
            {mode === 'edit' ? `Edit Incident ${incident?.code ?? ''}` : 'Create New Incident'}
          </DialogTitle>
          <DialogDescription className="font-sans text-body-md text-font-secondary">
            {mode === 'edit'
              ? 'Update incident telemetry, ownership, or operational resolution notes.'
              : 'Log a new tactical incident with severity, status, and service context.'}
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit(onSubmit)}
          noValidate
          className="flex min-h-0 flex-1 flex-col"
        >
          <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
            {submitError && (
              <div
                role="alert"
                className="flex items-start gap-2.5 border border-error-soft bg-error-light px-4 py-3 text-error-bold"
              >
                <i
                  className="ph-duotone ph-x-circle text-h6 shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <div className="font-sans text-body-md font-medium">{submitError}</div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-code"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Incident Code <span className="text-error-bold">*</span>
                </label>
                <input
                  id="incident-form-code"
                  type="text"
                  placeholder="INC-2026-001"
                  maxLength={32}
                  aria-invalid={Boolean(errors.code)}
                  aria-describedby={errors.code ? 'incident-form-code-error' : undefined}
                  className={`${fieldClass(Boolean(errors.code))} font-mono uppercase`}
                  {...codeField}
                />
                {errors.code && (
                  <p
                    id="incident-form-code-error"
                    className="font-sans text-label-sm font-medium text-error-bold"
                  >
                    {errors.code.message}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-1.5 sm:col-span-2">
                <label
                  htmlFor="incident-form-title"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Title <span className="text-error-bold">*</span>
                </label>
                <input
                  id="incident-form-title"
                  type="text"
                  placeholder="Primary PostgreSQL replication lag"
                  maxLength={200}
                  aria-invalid={Boolean(errors.title)}
                  aria-describedby={errors.title ? 'incident-form-title-error' : undefined}
                  className={fieldClass(Boolean(errors.title))}
                  {...register('title')}
                />
                {errors.title && (
                  <p
                    id="incident-form-title-error"
                    className="font-sans text-label-sm font-medium text-error-bold"
                  >
                    {errors.title.message}
                  </p>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-severity"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Severity
                </label>
                <select
                  id="incident-form-severity"
                  className={`${fieldClass(Boolean(errors.severity))} cursor-pointer`}
                  {...register('severity')}
                >
                  {INCIDENT_SEVERITIES.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-status"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Status
                </label>
                <select
                  id="incident-form-status"
                  className={`${fieldClass(Boolean(errors.status))} cursor-pointer`}
                  {...register('status')}
                >
                  {INCIDENT_STATUSES.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-environment"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Environment
                </label>
                <select
                  id="incident-form-environment"
                  className={`${fieldClass(Boolean(errors.environment))} cursor-pointer`}
                  {...register('environment')}
                >
                  <option value="">Unspecified</option>
                  {INCIDENT_ENVIRONMENTS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-assignee"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Assignee Name
                </label>
                <input
                  id="incident-form-assignee"
                  type="text"
                  placeholder="On-call engineer"
                  maxLength={100}
                  aria-invalid={Boolean(errors.assigneeName)}
                  className={fieldClass(Boolean(errors.assigneeName))}
                  {...register('assigneeName')}
                />
                {errors.assigneeName && (
                  <p className="font-sans text-label-sm font-medium text-error-bold">
                    {errors.assigneeName.message}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-due-at"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Due Date (Local Time)
                </label>
                <input
                  id="incident-form-due-at"
                  type="datetime-local"
                  aria-invalid={Boolean(errors.dueAt)}
                  className={fieldClass(Boolean(errors.dueAt))}
                  {...register('dueAt')}
                />
                {errors.dueAt && (
                  <p className="font-sans text-label-sm font-medium text-error-bold">
                    {errors.dueAt.message}
                  </p>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-affected-service"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Affected Service
                </label>
                <input
                  id="incident-form-affected-service"
                  type="text"
                  placeholder="postgres-primary"
                  maxLength={100}
                  aria-invalid={Boolean(errors.affectedService)}
                  className={fieldClass(Boolean(errors.affectedService))}
                  {...register('affectedService')}
                />
                {errors.affectedService && (
                  <p className="font-sans text-label-sm font-medium text-error-bold">
                    {errors.affectedService.message}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-source-system"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  Source System
                </label>
                <input
                  id="incident-form-source-system"
                  type="text"
                  placeholder="prometheus"
                  maxLength={100}
                  aria-invalid={Boolean(errors.sourceSystem)}
                  className={fieldClass(Boolean(errors.sourceSystem))}
                  {...register('sourceSystem')}
                />
                {errors.sourceSystem && (
                  <p className="font-sans text-label-sm font-medium text-error-bold">
                    {errors.sourceSystem.message}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="incident-form-external-ref"
                  className="font-sans text-label-md font-medium text-font-primary"
                >
                  External Reference
                </label>
                <input
                  id="incident-form-external-ref"
                  type="text"
                  placeholder="PD-9001"
                  maxLength={128}
                  aria-invalid={Boolean(errors.externalReference)}
                  className={fieldClass(Boolean(errors.externalReference))}
                  {...register('externalReference')}
                />
                {errors.externalReference && (
                  <p className="font-sans text-label-sm font-medium text-error-bold">
                    {errors.externalReference.message}
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="incident-form-description"
                className="font-sans text-label-md font-medium text-font-primary"
              >
                Description
              </label>
              <textarea
                id="incident-form-description"
                rows={3}
                placeholder="Timeline, blast radius, and diagnostic observations..."
                className={fieldClass(Boolean(errors.description))}
                {...register('description')}
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="incident-form-resolution-notes"
                className="font-sans text-label-md font-medium text-font-primary"
              >
                Resolution Notes
              </label>
              <textarea
                id="incident-form-resolution-notes"
                rows={2}
                placeholder="Mitigation steps taken or root cause confirmation..."
                className={fieldClass(Boolean(errors.resolutionNotes))}
                {...register('resolutionNotes')}
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-border-primary px-5 py-4">
            <button
              type="button"
              onClick={() => onOpenChange(false)}
              disabled={isSubmitting}
              className="inline-flex h-10 cursor-pointer items-center justify-center border border-border-primary bg-background-primary px-4 font-sans text-body-sm font-semibold text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:text-font-disabled transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 bg-primary px-5 font-sans text-body-sm font-semibold text-background-primary hover:bg-primary-bold focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:bg-primary-soft transition-colors"
            >
              {isSubmitting && (
                <i
                  className="ph ph-spinner animate-spin motion-reduce:animate-none text-body-md"
                  aria-hidden="true"
                />
              )}
              <span>
                {isSubmitting
                  ? 'Saving...'
                  : mode === 'edit'
                    ? 'Save Changes'
                    : 'Create Incident'}
              </span>
            </button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
