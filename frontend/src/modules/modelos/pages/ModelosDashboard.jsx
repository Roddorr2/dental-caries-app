import React, { useState, useEffect } from 'react';
import {
  useModelosList,
  useModeloEstadisticas,
  useMetricasSistema,
} from '../hooks/useModelos';
import { ModeloCard } from '../components/ModeloCard';
import { EstadisticasModelo } from '../components/EstadisticasModelo';
import { MetricasSistemaPanel } from '../components/MetricasSistemaPanel';
import { Loader } from '../../../shared/components/Loader';
import { PageHeader } from '../../../shared/components/PageHeader';
import { AlertCircle, RefreshCw, ShieldCheck } from 'lucide-react';

export const ModelosDashboard = () => {
  const { data: modelos = [], isLoading, error, refetch } = useModelosList();
  const {
    data: metricasSistema,
    isLoading: isLoadingSistema,
    error: errorSistema,
    refetch: refetchSistema,
  } = useMetricasSistema();

  const [selectedModeloId, setSelectedModeloId] = useState(null);

  useEffect(() => {
    if (modelos.length > 0 && !selectedModeloId) {
      const prod = modelos.find((m) => m.aprobado_produccion) || modelos[0];
      setSelectedModeloId(prod.id);
    }
  }, [modelos, selectedModeloId]);

  const {
    data: estadisticas,
    isLoading: isLoadingStats,
    refetch: refetchStats,
  } = useModeloEstadisticas(selectedModeloId);

  if (isLoading) {
    return (
      <Loader
        size="lg"
        message="Cargando modelos y métricas dinámicas del sistema..."
        className="py-24"
      />
    );
  }

  const selectedModelo = modelos.find((m) => m.id === selectedModeloId);

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <PageHeader
        icon={ShieldCheck}
        title="Auditoría Técnica del Motor CDSS & Gobernanza"
        subtitle="Supervisión en tiempo real del rendimiento clínico, tiempos de respuesta y validación diagnóstica"
        breadcrumbs={[
          { label: 'Estación Clínica', to: '/revision' },
          { label: 'Auditoría del Modelo CDSS' },
        ]}
        badge={
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-semibold border border-slate-200">
            SaMD / MLOps
          </span>
        }
        actions={
          <button
            type="button"
            onClick={() => {
              refetch();
              refetchSistema();
              if (selectedModeloId) refetchStats();
            }}
            className="inline-flex items-center justify-center gap-2 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-mono text-slate-700 hover:bg-slate-50 active:bg-slate-100 transition-colors w-full sm:w-auto shadow-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
          >
            <RefreshCw className="w-3.5 h-3.5 text-slate-500 shrink-0" />
            <span>Actualizar Métricas</span>
          </button>
        }
      />

      {(error || errorSistema) && (
        <div
          role="alert"
          className="p-3 bg-rose-50 border border-rose-200 rounded-lg text-xs text-rose-800 flex items-center gap-2 font-sans"
        >
          <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" aria-hidden="true" />
          <span>
            No fue posible consultar las métricas del sistema en este momento. Intenta actualizar nuevamente.
          </span>
        </div>
      )}

      {/* Bloque 1: Métricas Globales del Sistema */}
      <div className="space-y-3">
        {isLoadingSistema ? (
          <Loader
            size="md"
            message="Calculando métricas globales del sistema..."
            className="py-12 bg-white rounded-xl border border-slate-200"
          />
        ) : (
          <MetricasSistemaPanel metricas={metricasSistema} />
        )}
      </div>

      {/* Bloque 2: Grid de Modelos Registrados */}
      <div className="space-y-3">
        <h3 className="text-xs font-semibold text-slate-700 uppercase tracking-wider font-mono">
          Modelos Registrados ({modelos.length})
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {modelos.map((m) => (
            <ModeloCard
              key={m.id}
              modelo={m}
              isSelected={selectedModeloId === m.id}
              onSelect={(mod) => setSelectedModeloId(mod.id)}
            />
          ))}
        </div>
      </div>

      {/* Bloque 3: Estadísticas de Producción del Modelo Seleccionado */}
      <div className="space-y-3 pt-2">
        <h3 className="text-xs font-semibold text-slate-700 uppercase tracking-wider font-mono">
          Validación en Producción — {selectedModelo?.nombre || 'Seleccione un modelo'}
        </h3>

        {isLoadingStats ? (
          <Loader
            size="md"
            message="Consultando métricas clínicas de producción..."
            className="py-12 bg-white rounded-xl border border-slate-200"
          />
        ) : (
          <EstadisticasModelo estadisticas={estadisticas} />
        )}
      </div>
    </div>
  );
};
