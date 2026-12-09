import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useColaRevision } from '../hooks/useColaRevision';
import { DiagnosticoCard } from '../components/DiagnosticoCard';
import { EmptyState } from '../../../shared/components/EmptyState';
import { ConfidenceBadge } from '../components/ConfidenceBadge';
import { Badge } from '../../../shared/components/Badge';
import { Table } from '../../../shared/components/Table';
import { Button } from '../../../shared/components/Button';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Loader';
import { usePagination } from '../../../shared/hooks/usePagination';
import { formatDate } from '../../../utils/formatters';
import {
  Activity,
  AlertOctagon,
  AlertCircle,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

export const ColaRevision = () => {
  const navigate = useNavigate();
  const [soloSegundaOpinion, setSoloSegundaOpinion] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);

  const { page, setPage, pageSize, limit, offset } = usePagination(1, 20);

  const {
    data: items = [],
    isLoading,
    isRefetching,
    refetch,
    error,
  } = useColaRevision({
    soloSegundaOpinion,
    limit,
    offset,
    autoRefresh,
  });

  const hasNextPage = items.length === pageSize;
  const estimatedTotal = hasNextPage ? page * pageSize + 1 : (page - 1) * pageSize + items.length;

  const columns = [
    {
      header: 'Confianza del Modelo',
      accessor: 'categoria_confianza',
      className: 'w-48',
      render: (item) => (
        <div className="flex items-center gap-2">
          <ConfidenceBadge
            categoria={item.categoria_confianza}
            confianza={item.confianza_global}
            size="sm"
          />
        </div>
      ),
    },
    {
      header: 'Paciente',
      accessor: 'paciente_nombre',
      render: (item) => (
        <div>
          <span className="font-semibold text-slate-900 block">
            {item.paciente_nombre || 'Paciente sin nombre'}
          </span>
          <span className="font-mono text-[11px] text-slate-500">
            H.C. #{item.paciente_id?.slice(0, 8)}
          </span>
        </div>
      ),
    },
    {
      header: 'Estudio Clínico',
      accessor: 'tipo_examen',
      render: (item) => (
        <span className="font-medium text-slate-700 text-xs">
          {item.tipo_examen}
        </span>
      ),
    },
    {
      header: 'Fecha de Análisis',
      accessor: 'fecha_generacion',
      className: 'w-40 text-xs text-slate-600 font-sans',
      render: (item) => formatDate(item.fecha_generacion, true),
    },
    {
      header: 'Condición Clínica',
      accessor: 'segunda_opinion',
      className: 'w-44 text-center',
      render: (item) =>
        item.segunda_opinion ? (
          <Badge variant="danger" showDot size="sm">
            2da Opinión
          </Badge>
        ) : (
          <Badge variant="warning" showDot size="sm">
            Pendiente
          </Badge>
        ),
    },
    {
      header: '',
      key: 'actions',
      className: 'w-24 text-right',
      render: (item) => (
        <Button
          size="sm"
          variant="primary"
          onClick={(e) => {
            e.stopPropagation();
            navigate(`/diagnosticos/${item.diagnostico_id}`);
          }}
          className="text-xs h-7 px-2.5"
        >
          Revisar
        </Button>
      ),
    },
  ];

  return (
    <div className="max-w-6xl mx-auto space-y-5">
      {/* Cabecera clínica unificada */}
      <PageHeader
        icon={Activity}
        title="Cola de Revisión Diagnóstica"
        subtitle="Diagnósticos asistidos por IA pendientes de validación médica colegiada"
        actions={
          <div className="flex items-center justify-between sm:justify-end gap-3 w-full sm:w-auto">
            <label className="inline-flex items-center gap-2 text-xs font-mono text-slate-600 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="rounded border-slate-300 text-slate-900 focus:ring-slate-900 h-3.5 w-3.5"
              />
              <span>Auto-actualizar (5s)</span>
            </label>

            <button
              type="button"
              onClick={() => refetch()}
              disabled={isRefetching}
              className="p-2 rounded-lg border border-slate-300 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900 disabled:opacity-50 transition-colors"
              title="Actualizar cola"
              aria-label="Actualizar cola de revisión"
            >
              <RefreshCw className={`w-4 h-4 ${isRefetching ? 'animate-spin' : ''}`} />
            </button>
          </div>
        }
      />

      {/* Barra de filtros clínicos */}
      <div className="bg-white p-3 sm:p-3.5 border border-slate-200 rounded-xl shadow-subtle flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filtrar cola de revisión">
          <button
            type="button"
            aria-pressed={!soloSegundaOpinion}
            onClick={() => {
              setSoloSegundaOpinion(false);
              setPage(1);
            }}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              !soloSegundaOpinion
                ? 'bg-slate-900 text-white shadow-sm'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            Todos los Pendientes
          </button>

          <button
            type="button"
            aria-pressed={soloSegundaOpinion}
            onClick={() => {
              setSoloSegundaOpinion(true);
              setPage(1);
            }}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${
              soloSegundaOpinion
                ? 'bg-rose-600 text-white shadow-sm'
                : 'bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200'
            }`}
          >
            <AlertOctagon className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Segunda Opinión Requerida</span>
          </button>
        </div>

        <span className="font-mono text-xs text-slate-600">
          {error ? 'Sin sincronización' : `Mostrando ${items.length} casos en espera`}
        </span>
      </div>

      {/* Estado de error explícito (nunca confundir error de red con cola vacía) */}
      {error ? (
        <div role="alert" className="bg-white border border-rose-200 rounded-xl p-6 sm:p-8 shadow-subtle flex flex-col items-center justify-center text-center space-y-3">
          <div className="w-11 h-11 rounded-full bg-rose-50 border border-rose-200 flex items-center justify-center text-rose-600">
            <AlertCircle className="w-5 h-5" />
          </div>
          <div className="space-y-1">
            <h3 className="text-sm font-semibold text-slate-900">
              No fue posible consultar la cola de revisión clínica
            </h3>
            <p className="text-xs text-slate-600 max-w-md font-sans leading-relaxed">
              No fue posible sincronizar los casos pendientes en este momento. Verifica tu conexión o intenta nuevamente.
            </p>
          </div>
          <Button
            size="sm"
            variant="secondary"
            icon={RefreshCw}
            onClick={() => refetch()}
            isLoading={isRefetching}
            className="mt-1 text-xs"
          >
            Reintentar sincronización
          </Button>
        </div>
      ) : (
        <>
          {/* Vista Desktop: Tabla clínica de pendientes con paginación */}
          <div className="hidden md:block">
            <Table
              columns={columns}
              data={items}
              isLoading={isLoading}
              keyExtractor={(item, idx) => item.diagnostico_id || idx}
              emptyMessage="Cola de revisión vacía"
              emptyDescription={
                soloSegundaOpinion
                  ? 'No existen casos de confianza baja que requieran segunda opinión.'
                  : 'Todos los diagnósticos sugeridos por la IA han sido revisados y validados.'
              }
              onRowClick={(item) => navigate(`/diagnosticos/${item.diagnostico_id}`)}
              pagination={
                items.length > 0 || page > 1
                  ? {
                      page,
                      pageSize,
                      total: estimatedTotal,
                      onPageChange: setPage,
                    }
                  : null
              }
            />
          </div>

          {/* Vista Mobile (< md): Lista de tarjetas táctiles de diagnóstico */}
          <div className="md:hidden space-y-3">
            {isLoading ? (
              <div className="space-y-2.5">
                {Array.from({ length: 3 }).map((_, idx) => (
                  <div
                    key={`mobile-sk-${idx}`}
                    className="bg-white border border-slate-200 rounded-xl p-4 space-y-2.5 shadow-subtle"
                  >
                    <Skeleton className="h-4 w-36" />
                    <Skeleton className="h-3.5 w-48" />
                    <Skeleton className="h-3 w-28" />
                  </div>
                ))}
              </div>
            ) : items.length === 0 ? (
              <EmptyState
                title="Cola de revisión vacía"
                description={
                  soloSegundaOpinion
                    ? 'No existen casos de confianza baja que requieran segunda opinión.'
                    : 'Todos los diagnósticos sugeridos por la IA han sido revisados y validados.'
                }
              />
            ) : (
              <>
                <div className="space-y-2.5">
                  {items.map((item) => (
                    <DiagnosticoCard
                      key={item.diagnostico_id}
                      diagnostico={item}
                      onSelect={(d) => navigate(`/diagnosticos/${d.diagnostico_id || d.id}`)}
                    />
                  ))}
                </div>

                {(page > 1 || hasNextPage) && (
                  <div className="flex items-center justify-between px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-600">
                    <span>
                      Página <strong className="text-slate-900">{page}</strong>
                    </span>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={page <= 1}
                        onClick={() => setPage(page - 1)}
                        className="w-8 h-8 flex items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-700 disabled:opacity-40"
                        aria-label="Página anterior"
                      >
                        <ChevronLeft className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        disabled={!hasNextPage}
                        onClick={() => setPage(page + 1)}
                        className="w-8 h-8 flex items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-700 disabled:opacity-40"
                        aria-label="Página siguiente"
                      >
                        <ChevronRight className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
};
