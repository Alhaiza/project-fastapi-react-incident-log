import { useMemo } from 'react';
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  type SortingState,
  useReactTable,
} from '@tanstack/react-table';
import type { ApiPagination } from '@/types/api';
import {
  INCIDENT_ORDER_FIELDS,
  type Incident,
  type IncidentOrderDirection,
  type IncidentOrderField,
} from '@/types/incident';
import { EnvironmentBadge, SeverityBadge, StatusBadge } from '@/modules/incident/components/IncidentBadges';

export interface IncidentTableProps {
  incidents: Incident[];
  pagination: ApiPagination;
  page: number;
  size: number;
  orderBy: IncidentOrderField;
  order: IncidentOrderDirection;
  isLoading: boolean;
  errorMessage: string | null;
  hasActiveFilters: boolean;
  onPageChange: (nextPage: number) => void;
  onSizeChange: (nextSize: number) => void;
  onSortChange: (nextOrderBy: IncidentOrderField, nextOrder: IncidentOrderDirection) => void;
  onEdit: (incident: Incident) => void;
  onDelete: (incident: Incident) => void;
  onRetry: () => void;
  onResetFilters: () => void;
  onCreateClick: () => void;
}

const PAGE_SIZE_OPTIONS = [10, 20, 50] as const;
const SORTABLE_FIELD_SET = new Set<string>(INCIDENT_ORDER_FIELDS);
const columnHelper = createColumnHelper<Incident>();

function formatDueDate(isoValue: string | null): string {
  if (!isoValue) {
    return '-';
  }
  const parsed = new Date(isoValue);
  if (Number.isNaN(parsed.getTime())) {
    return isoValue;
  }
  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(parsed);
}

function isIncidentOverdue(incident: Incident): boolean {
  if (!incident.dueAt) {
    return false;
  }
  if (incident.status === 'RESOLVED' || incident.status === 'CLOSED') {
    return false;
  }
  const parsed = new Date(incident.dueAt);
  return !Number.isNaN(parsed.getTime()) && parsed.getTime() < Date.now();
}

export function IncidentTable({
  incidents,
  pagination,
  page,
  size,
  orderBy,
  order,
  isLoading,
  errorMessage,
  hasActiveFilters,
  onPageChange,
  onSizeChange,
  onSortChange,
  onEdit,
  onDelete,
  onRetry,
  onResetFilters,
  onCreateClick,
}: IncidentTableProps) {
  const sorting = useMemo<SortingState>(
    () => [{ id: orderBy, desc: order === 'desc' }],
    [orderBy, order]
  );

  const columns = useMemo(
    () => [
      columnHelper.accessor('code', {
        id: 'code',
        header: 'Code',
        enableSorting: true,
        cell: (info) => (
          <span className="font-mono text-body-md font-semibold text-font-primary whitespace-nowrap">
            {info.getValue()}
          </span>
        ),
      }),
      columnHelper.accessor('title', {
        id: 'title',
        header: 'Title & Service',
        enableSorting: true,
        cell: (info) => {
          const incident = info.row.original;
          return (
            <div className="min-w-[220px] max-w-[380px]">
              <p className="font-sans text-body-md font-medium text-font-primary leading-snug">
                {incident.title}
              </p>
              <div className="mt-1 flex flex-wrap items-center gap-2 font-sans text-label-sm text-font-secondary">
                <span className="inline-flex items-center gap-1">
                  <i className="ph ph-cube text-body-sm" aria-hidden="true" />
                  <span>{incident.affectedService ?? 'Unassigned service'}</span>
                </span>
                {incident.externalReference && (
                  <span className="font-mono text-label-sm text-font-secondary">
                    [{incident.externalReference}]
                  </span>
                )}
              </div>
            </div>
          );
        },
      }),
      columnHelper.accessor('severity', {
        id: 'severity',
        header: 'Severity',
        enableSorting: true,
        cell: (info) => <SeverityBadge severity={info.getValue()} />,
      }),
      columnHelper.accessor('status', {
        id: 'status',
        header: 'Status',
        enableSorting: true,
        cell: (info) => <StatusBadge status={info.getValue()} />,
      }),
      columnHelper.accessor('environment', {
        id: 'environment',
        header: 'Environment',
        enableSorting: true,
        cell: (info) => <EnvironmentBadge environment={info.getValue()} />,
      }),
      columnHelper.accessor('assigneeName', {
        id: 'assigneeName',
        header: 'Assignee',
        enableSorting: true,
        cell: (info) => {
          const assignee = info.getValue();
          return (
            <span
              className={
                assignee
                  ? 'font-sans text-body-md font-regular text-font-primary whitespace-nowrap'
                  : 'font-sans text-body-md font-regular text-font-secondary'
              }
            >
              {assignee ?? '-'}
            </span>
          );
        },
      }),
      columnHelper.accessor('dueAt', {
        id: 'dueAt',
        header: 'Due Date',
        enableSorting: true,
        cell: (info) => {
          const incident = info.row.original;
          const overdue = isIncidentOverdue(incident);
          return (
            <span
              className={`font-sans text-body-md whitespace-nowrap ${
                overdue
                  ? 'font-semibold text-error-bold'
                  : 'font-regular text-font-secondary'
              }`}
            >
              {formatDueDate(info.getValue())}
            </span>
          );
        },
      }),
      columnHelper.display({
        id: 'actions',
        header: 'Actions',
        enableSorting: false,
        cell: (info) => {
          const incident = info.row.original;
          return (
            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => onEdit(incident)}
                aria-label={`Edit incident ${incident.code}`}
                className="inline-flex h-9 cursor-pointer items-center gap-1.5 border border-border-primary bg-background-primary px-3 font-sans text-label-sm font-medium text-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary transition-colors"
              >
                <i className="ph ph-pencil-simple text-body-md" aria-hidden="true" />
                <span>Edit</span>
              </button>
              <button
                type="button"
                onClick={() => onDelete(incident)}
                aria-label={`Delete incident ${incident.code}`}
                className="inline-flex h-9 cursor-pointer items-center gap-1.5 border border-error-soft bg-error-light px-3 font-sans text-label-sm font-medium text-error-bold hover:bg-error hover:text-font-primary focus-visible:outline-2 focus-visible:outline-primary transition-colors"
              >
                <i className="ph ph-trash text-body-md" aria-hidden="true" />
                <span>Delete</span>
              </button>
            </div>
          );
        },
      }),
    ],
    [onEdit, onDelete]
  );

  const table = useReactTable({
    data: incidents,
    columns,
    state: {
      sorting,
      pagination: {
        pageIndex: Math.max(page - 1, 0),
        pageSize: size,
      },
    },
    pageCount: Math.max(pagination.totalPages, 1),
    manualPagination: true,
    manualSorting: true,
    getCoreRowModel: getCoreRowModel(),
  });

  const handleHeaderSort = (columnId: string) => {
    if (!SORTABLE_FIELD_SET.has(columnId)) {
      return;
    }
    const targetField = columnId as IncidentOrderField;
    const nextDirection: IncidentOrderDirection =
      orderBy === targetField && order === 'asc' ? 'desc' : 'asc';
    onSortChange(targetField, nextDirection);
  };

  const totalElements = pagination.totalElements;
  const totalPages = Math.max(pagination.totalPages, 1);
  const startIndex = totalElements === 0 ? 0 : (page - 1) * size + 1;
  const endIndex = Math.min(page * size, totalElements);

  return (
    <section
      aria-label="Incident operations log table"
      className="bg-card border border-border-primary"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-primary px-5 py-4">
        <div className="flex items-center gap-2">
          <h2 className="font-sans text-h6 font-semibold text-font-primary">
            Operations Log
          </h2>
          <span className="border border-border-primary bg-background-primary px-2 py-0.5 font-sans text-label-sm font-semibold text-font-secondary">
            {totalElements} {totalElements === 1 ? 'record' : 'records'}
          </span>
        </div>
        <div className="font-sans text-label-sm text-font-secondary">
          Sorted by <span className="font-semibold text-font-primary">{orderBy}</span> (
          {order.toUpperCase()})
        </div>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 border-b border-error-soft bg-error-light px-5 py-3 text-error-bold"
        >
          <div className="flex items-center gap-2 font-sans text-body-md font-medium">
            <i className="ph-duotone ph-warning-circle text-h6" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex h-9 cursor-pointer items-center gap-1.5 border border-error bg-background-primary px-3 font-sans text-label-sm font-semibold text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary transition-colors"
          >
            <i className="ph ph-arrows-clockwise text-body-md" aria-hidden="true" />
            <span>Retry</span>
          </button>
        </div>
      )}

      <div className="w-full overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <thead>
            {table.getHeaderGroups().map((headerGroup) => (
              <tr
                key={headerGroup.id}
                className="border-b border-border-primary bg-background-primary"
              >
                {headerGroup.headers.map((header) => {
                  const columnId = header.column.id;
                  const canSort = header.column.getCanSort();
                  const isSorted = orderBy === columnId;
                  const isActionsColumn = columnId === 'actions';

                  return (
                    <th
                      key={header.id}
                      scope="col"
                      aria-sort={
                        canSort
                          ? isSorted
                            ? order === 'asc'
                              ? 'ascending'
                              : 'descending'
                            : 'none'
                          : undefined
                      }
                      className={`px-4 py-3 font-sans text-label-md font-semibold text-font-secondary whitespace-nowrap ${
                        isActionsColumn ? 'text-right' : 'text-left'
                      }`}
                    >
                      {canSort ? (
                        <button
                          type="button"
                          onClick={() => handleHeaderSort(columnId)}
                          className={`inline-flex cursor-pointer items-center gap-1.5 hover:text-font-primary focus-visible:outline-2 focus-visible:outline-primary ${
                            isSorted ? 'text-primary' : 'text-font-secondary'
                          }`}
                        >
                          <span>
                            {flexRender(header.column.columnDef.header, header.getContext())}
                          </span>
                          <i
                            className={`ph ${
                              isSorted
                                ? order === 'asc'
                                  ? 'ph-arrow-up text-primary'
                                  : 'ph-arrow-down text-primary'
                                : 'ph-arrows-down-up text-font-secondary'
                            } text-body-sm`}
                            aria-hidden="true"
                          />
                        </button>
                      ) : (
                        flexRender(header.column.columnDef.header, header.getContext())
                      )}
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>

          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={columns.length} className="px-5 py-12 text-center">
                  <div
                    role="status"
                    aria-live="polite"
                    className="inline-flex items-center gap-2 font-sans text-body-md text-font-secondary"
                  >
                    <i
                      className="ph ph-spinner animate-spin motion-reduce:animate-none text-h6 text-primary"
                      aria-hidden="true"
                    />
                    <span>Loading incident records...</span>
                  </div>
                </td>
              </tr>
            ) : table.getRowModel().rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-5 py-12 text-center">
                  <div className="mx-auto flex max-w-md flex-col items-center gap-3">
                    <div className="flex h-11 w-11 items-center justify-center border border-border-primary bg-background-primary text-font-secondary">
                      <i className="ph ph-clipboard-text text-h5" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="font-sans text-body-lg font-semibold text-font-primary">
                        {hasActiveFilters
                          ? 'No matching incidents found'
                          : 'No incidents logged yet'}
                      </p>
                      <p className="mt-1 font-sans text-body-md text-font-secondary">
                        {hasActiveFilters
                          ? 'Adjust or clear your active search and filter criteria to inspect other logs.'
                          : 'Create the first incident record to begin tracking operational response.'}
                      </p>
                    </div>
                    {hasActiveFilters ? (
                      <button
                        type="button"
                        onClick={onResetFilters}
                        className="mt-1 inline-flex h-10 cursor-pointer items-center gap-2 border border-border-primary bg-background-primary px-4 font-sans text-body-sm font-semibold text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary transition-colors"
                      >
                        <i className="ph ph-arrow-counter-clockwise text-body-md" aria-hidden="true" />
                        <span>Reset Filter</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={onCreateClick}
                        className="mt-1 inline-flex h-10 cursor-pointer items-center gap-2 bg-primary px-4 font-sans text-body-sm font-semibold text-background-primary hover:bg-primary-bold focus-visible:outline-2 focus-visible:outline-primary transition-colors"
                      >
                        <i className="ph-bold ph-plus text-body-md" aria-hidden="true" />
                        <span>New Incident</span>
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr
                  key={row.id}
                  className="border-b border-border-primary hover:bg-muted transition-colors"
                >
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-4 py-3 align-middle">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-col gap-3 border-t border-border-primary px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="font-sans text-label-md text-font-secondary">
          {totalElements > 0 ? (
            <span>
              Showing <span className="font-semibold text-font-primary">{startIndex}</span> to{' '}
              <span className="font-semibold text-font-primary">{endIndex}</span> of{' '}
              <span className="font-semibold text-font-primary">{totalElements}</span> incidents
            </span>
          ) : (
            <span>Showing 0 incidents</span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <label
              htmlFor="incident-page-size"
              className="font-sans text-label-sm font-medium text-font-secondary"
            >
              Rows
            </label>
            <select
              id="incident-page-size"
              value={size}
              onChange={(event) => onSizeChange(Number(event.target.value))}
              className="h-9 cursor-pointer border border-border-primary bg-background-primary px-2.5 font-sans text-body-sm font-medium text-font-primary focus:border-primary focus-visible:outline-2 focus-visible:outline-primary"
            >
              {PAGE_SIZE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <span className="font-sans text-label-sm text-font-secondary">
            Page <span className="font-semibold text-font-primary">{page}</span> of{' '}
            <span className="font-semibold text-font-primary">{totalPages}</span>
          </span>

          <div className="flex items-center">
            <button
              type="button"
              onClick={() => onPageChange(page - 1)}
              disabled={page <= 1 || isLoading}
              aria-label="Previous page"
              className="inline-flex h-9 cursor-pointer items-center gap-1 border border-border-primary bg-background-primary px-3 font-sans text-label-sm font-medium text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:text-font-disabled disabled:hover:bg-background-primary transition-colors"
            >
              <i className="ph ph-caret-left text-body-sm" aria-hidden="true" />
              <span>Prev</span>
            </button>
            <button
              type="button"
              onClick={() => onPageChange(page + 1)}
              disabled={page >= totalPages || isLoading}
              aria-label="Next page"
              className="inline-flex h-9 cursor-pointer items-center gap-1 border-y border-r border-border-primary bg-background-primary px-3 font-sans text-label-sm font-medium text-font-primary hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:text-font-disabled disabled:hover:bg-background-primary transition-colors"
            >
              <span>Next</span>
              <i className="ph ph-caret-right text-body-sm" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
