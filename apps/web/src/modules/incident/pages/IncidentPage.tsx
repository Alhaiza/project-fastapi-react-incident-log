import { useCallback, useEffect, useRef, useState } from 'react';
import type { ApiPagination } from '@/types/api';
import {
  DEFAULT_INCIDENT_SEARCH_FIELDS,
  type Incident,
  type IncidentEnvironmentValue,
  type IncidentOrderDirection,
  type IncidentOrderField,
  type IncidentSeverity,
  type IncidentStatus,
} from '@/types/incident';
import { extractIncidentApiError, incidentService } from '@/services/incident.service';
import { IncidentDeleteDialog } from '@/modules/incident/components/IncidentDeleteDialog';
import { IncidentFilterBar } from '@/modules/incident/components/IncidentFilterBar';
import { IncidentFormModal } from '@/modules/incident/components/IncidentFormModal';
import { IncidentTable } from '@/modules/incident/components/IncidentTable';

const EMPTY_PAGINATION: ApiPagination = {
  size: 10,
  totalElements: 0,
  totalPages: 0,
  scrollId: '',
};

export function IncidentPage() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [pagination, setPagination] = useState<ApiPagination>(EMPTY_PAGINATION);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [severity, setSeverity] = useState<IncidentSeverity | ''>('');
  const [status, setStatus] = useState<IncidentStatus | ''>('');
  const [environment, setEnvironment] = useState<IncidentEnvironmentValue | ''>('');
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(10);
  const [orderBy, setOrderBy] = useState<IncidentOrderField>('createdAt');
  const [order, setOrder] = useState<IncidentOrderDirection>('desc');

  const [formOpen, setFormOpen] = useState(false);
  const [formMode, setFormMode] = useState<'create' | 'edit'>('create');
  const [editingIncident, setEditingIncident] = useState<Incident | null>(null);

  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deletingIncident, setDeletingIncident] = useState<Incident | null>(null);

  const requestCounterRef = useRef(0);

  useEffect(() => {
    const htmlElement = document.documentElement;
    const hadDarkClass = htmlElement.classList.contains('dark');
    const previousTitle = document.title;

    htmlElement.classList.add('dark');
    document.title = 'Tactical Incident & Operations Log';

    return () => {
      if (!hadDarkClass) {
        htmlElement.classList.remove('dark');
      }
      document.title = previousTitle;
    };
  }, []);

  const fetchIncidents = useCallback(async () => {
    const requestId = requestCounterRef.current + 1;
    requestCounterRef.current = requestId;
    setIsLoading(true);
    setErrorMessage(null);

    try {
      const response = await incidentService.getAll({
        search,
        search_by: DEFAULT_INCIDENT_SEARCH_FIELDS,
        orderBy,
        order,
        page,
        size,
        severity: severity || undefined,
        status: status || undefined,
        environment: environment || undefined,
      });

      if (requestId !== requestCounterRef.current) {
        return;
      }

      const rows = Array.isArray(response.data) ? response.data : [];
      setIncidents(rows);
      setPagination(
        response.metaData?.pagination ?? {
          size,
          totalElements: rows.length,
          totalPages: rows.length > 0 ? 1 : 0,
          scrollId: '',
        }
      );
    } catch (error) {
      if (requestId !== requestCounterRef.current) {
        return;
      }
      setErrorMessage(extractIncidentApiError(error));
    } finally {
      if (requestId === requestCounterRef.current) {
        setIsLoading(false);
      }
    }
  }, [search, severity, status, environment, page, size, orderBy, order]);

  useEffect(() => {
    void fetchIncidents();
  }, [fetchIncidents]);

  const hasActiveFilters =
    search.trim().length > 0 || severity !== '' || status !== '' || environment !== '';

  const handleSearchChange = useCallback((nextSearch: string) => {
    setSearch(nextSearch);
    setPage(1);
  }, []);

  const handleSeverityChange = useCallback((nextSeverity: IncidentSeverity | '') => {
    setSeverity(nextSeverity);
    setPage(1);
  }, []);

  const handleStatusChange = useCallback((nextStatus: IncidentStatus | '') => {
    setStatus(nextStatus);
    setPage(1);
  }, []);

  const handleEnvironmentChange = useCallback((nextEnvironment: IncidentEnvironmentValue | '') => {
    setEnvironment(nextEnvironment);
    setPage(1);
  }, []);

  const handleResetFilters = useCallback(() => {
    setSearch('');
    setSeverity('');
    setStatus('');
    setEnvironment('');
    setPage(1);
  }, []);

  const handleSizeChange = useCallback((nextSize: number) => {
    setSize(nextSize);
    setPage(1);
  }, []);

  const handleSortChange = useCallback(
    (nextOrderBy: IncidentOrderField, nextOrder: IncidentOrderDirection) => {
      setOrderBy(nextOrderBy);
      setOrder(nextOrder);
      setPage(1);
    },
    []
  );

  const handleOpenCreate = useCallback(() => {
    setFormMode('create');
    setEditingIncident(null);
    setFormOpen(true);
  }, []);

  const handleOpenEdit = useCallback((incident: Incident) => {
    setFormMode('edit');
    setEditingIncident(incident);
    setFormOpen(true);
  }, []);

  const handleOpenDelete = useCallback((incident: Incident) => {
    setDeletingIncident(incident);
    setDeleteOpen(true);
  }, []);

  const handleSaved = useCallback(
    (savedIncident: Incident) => {
      const actionVerb = formMode === 'edit' ? 'updated' : 'created';
      setStatusNotice(`Incident ${savedIncident.code} ${actionVerb}.`);
      void fetchIncidents();
    },
    [formMode, fetchIncidents]
  );

  const handleDeleted = useCallback(
    (deletedId: number) => {
      const deletedCode = deletingIncident?.code ?? `#${deletedId}`;
      setStatusNotice(`Incident ${deletedCode} deleted.`);
      if (incidents.length <= 1 && page > 1) {
        setPage(page - 1);
      } else {
        void fetchIncidents();
      }
    },
    [deletingIncident, incidents.length, page, fetchIncidents]
  );

  return (
    <div className="dark min-h-screen bg-background-primary text-font-primary font-sans">
      <header className="border-b border-border-primary bg-card">
        <div className="max-w-7xl mx-auto w-full px-5 py-4 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h1 className="font-sans text-h4 font-bold leading-tight text-font-primary">
              Tactical Incident &amp; Operations Log
            </h1>
            <p className="mt-1 font-sans text-body-md text-font-secondary">
              Centralized tracking for active alerts, severity triage, and service recovery.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="border border-border-primary bg-background-primary px-4 py-2.5">
              <div className="font-sans text-label-sm font-medium text-font-secondary">
                Total Incidents
              </div>
              <div className="mt-0.5 font-sans text-h3 font-bold leading-tight text-font-primary">
                {pagination.totalElements}
              </div>
            </div>

            <button
              type="button"
              onClick={() => void fetchIncidents()}
              disabled={isLoading}
              aria-label="Refresh incident list"
              className="inline-flex h-11 cursor-pointer items-center gap-2 border border-border-primary bg-background-primary px-4 font-sans text-body-sm font-semibold text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:text-font-disabled transition-colors"
            >
              <i
                className={`ph ph-arrows-clockwise text-body-md ${
                  isLoading ? 'animate-spin motion-reduce:animate-none' : ''
                }`}
                aria-hidden="true"
              />
              <span>Refresh</span>
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto w-full px-5 py-6 flex flex-col gap-6">
        {statusNotice && (
          <div
            role="status"
            aria-live="polite"
            className="flex items-center justify-between gap-3 border border-success-soft bg-success-light px-5 py-3 text-success-bold"
          >
            <div className="flex items-center gap-2 font-sans text-body-md font-medium">
              <i className="ph-duotone ph-check-circle text-h6" aria-hidden="true" />
              <span>{statusNotice}</span>
            </div>
            <button
              type="button"
              onClick={() => setStatusNotice(null)}
              aria-label="Dismiss notification"
              className="inline-flex h-8 w-8 cursor-pointer items-center justify-center text-success-bold hover:text-font-primary focus-visible:outline-2 focus-visible:outline-primary"
            >
              <i className="ph ph-x text-body-md" aria-hidden="true" />
            </button>
          </div>
        )}

        <IncidentFilterBar
          search={search}
          severity={severity}
          status={status}
          environment={environment}
          hasActiveFilters={hasActiveFilters}
          onSearchChange={handleSearchChange}
          onSeverityChange={handleSeverityChange}
          onStatusChange={handleStatusChange}
          onEnvironmentChange={handleEnvironmentChange}
          onResetFilters={handleResetFilters}
          onCreateClick={handleOpenCreate}
        />

        <IncidentTable
          incidents={incidents}
          pagination={pagination}
          page={page}
          size={size}
          orderBy={orderBy}
          order={order}
          isLoading={isLoading}
          errorMessage={errorMessage}
          hasActiveFilters={hasActiveFilters}
          onPageChange={setPage}
          onSizeChange={handleSizeChange}
          onSortChange={handleSortChange}
          onEdit={handleOpenEdit}
          onDelete={handleOpenDelete}
          onRetry={() => void fetchIncidents()}
          onResetFilters={handleResetFilters}
          onCreateClick={handleOpenCreate}
        />
      </main>

      <IncidentFormModal
        open={formOpen}
        mode={formMode}
        incident={editingIncident}
        onOpenChange={setFormOpen}
        onSaved={handleSaved}
      />

      <IncidentDeleteDialog
        open={deleteOpen}
        incident={deletingIncident}
        onOpenChange={setDeleteOpen}
        onDeleted={handleDeleted}
      />
    </div>
  );
}

export default IncidentPage;
