import { useEffect, useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { extractIncidentApiError, incidentService } from '@/services/incident.service';
import type { Incident } from '@/types/incident';

export interface IncidentDeleteDialogProps {
  open: boolean;
  incident: Incident | null;
  onOpenChange: (open: boolean) => void;
  onDeleted: (deletedId: number) => void;
}

export function IncidentDeleteDialog({
  open,
  incident,
  onOpenChange,
  onDeleted,
}: IncidentDeleteDialogProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setDeleteError(null);
      setIsDeleting(false);
    }
  }, [open, incident]);

  const handleConfirmDelete = async () => {
    if (!incident || isDeleting) {
      return;
    }
    setIsDeleting(true);
    setDeleteError(null);
    try {
      await incidentService.delete({ id: incident.id });
      onDeleted(incident.id);
      onOpenChange(false);
    } catch (error) {
      setDeleteError(extractIncidentApiError(error));
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="dark max-w-md max-h-[90vh] flex flex-col gap-0 overflow-hidden p-0 bg-card border border-border-primary text-font-primary font-sans">
        <DialogHeader className="border-b border-border-primary px-5 py-4 text-left space-y-1">
          <DialogTitle className="font-sans text-h5 font-semibold text-font-primary">
            Delete Incident
          </DialogTitle>
          <DialogDescription className="font-sans text-body-md text-font-secondary">
            This permanently removes the incident record from the operations log.
          </DialogDescription>
        </DialogHeader>

        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          {incident && (
            <div className="border border-border-primary bg-background-primary px-4 py-3 space-y-1">
              <div className="font-mono text-label-md font-semibold text-error-bold">
                {incident.code}
              </div>
              <div className="font-sans text-body-md font-medium text-font-primary">
                {incident.title}
              </div>
            </div>
          )}

          {deleteError && (
            <div
              role="alert"
              className="flex items-start gap-2 border border-error-soft bg-error-light px-4 py-3 font-sans text-body-md font-medium text-error-bold"
            >
              <i className="ph-duotone ph-x-circle text-h6 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{deleteError}</span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-border-primary px-5 py-4">
          <button
            type="button"
            onClick={() => onOpenChange(false)}
            disabled={isDeleting}
            className="inline-flex h-10 cursor-pointer items-center justify-center border border-border-primary bg-background-primary px-4 font-sans text-body-sm font-semibold text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:text-font-disabled transition-colors"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleConfirmDelete}
            disabled={isDeleting || !incident}
            className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 bg-error px-4 font-sans text-body-sm font-semibold text-font-primary hover:bg-error-bold focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:bg-error-soft transition-colors"
          >
            {isDeleting && (
              <i
                className="ph ph-spinner animate-spin motion-reduce:animate-none text-body-md"
                aria-hidden="true"
              />
            )}
            <span>{isDeleting ? 'Deleting...' : 'Delete Incident'}</span>
          </button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
