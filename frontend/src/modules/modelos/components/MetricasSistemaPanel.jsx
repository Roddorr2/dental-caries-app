import React from 'react';
import {
  Activity,
  Users,
  FolderOpen,
  Image as ImageIcon,
  ShieldCheck,
  Clock,
  Gauge,
  CheckCircle2,
  XCircle,
  AlertOctagon,
  FileCheck2,
} from 'lucide-react';
import { Badge } from '../../../shared/components/Badge';
import { formatConfidence, formatLatency, formatDate } from '../../../utils/formatters';

function formatDurationMinutes(minutes) {
  if (minutes === null || minutes === undefined || isNaN(minutes)) return '—';
  if (minutes < 1) return `${Math.round(minutes * 60)} s`;
  if (minutes < 60) return `${Math.round(minutes)} min`;
  const hours = Math.floor(minutes / 60);
  const rem = Math.round(minutes % 60);
  return rem > 0 ? `${hours} h ${rem} m` : `${hours} h`;
}

const DistributionBars = ({ title, items, emptyText }) => {
  const total = items.reduce((acc, item) => acc + (item.count || 0), 0);

  return (
    <div className="bg-slate-50/70 border border-slate-200 rounded-lg p-3.5 space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <h5 className="text-[11px] font-mono font-semibold text-slate-700 uppercase tracking-wider">
          {title}
        </h5>
        <span className="text-[10px] font-mono text-slate-500">
          n = {total}
        </span>
      </div>

      {total === 0 ? (
        <p className="text-xs font-mono text-slate-500 py-2">{emptyText}</p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => {
            const pct = total > 0 ? Math.round((item.count / total) * 100) : 0;
            return (
              <div key={item.label} className="space-y-1">
                <div className="flex items-center justify-between text-[11px] font-mono">
                  <span className="text-slate-700 font-medium">{item.label}</span>
                  <span className="text-slate-600">
                    {item.count} ({pct}%)
                  </span>
                </div>
                <div className="w-full h-2 bg-slate-200/80 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-300 ${item.barClass}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export const MetricasSistemaPanel = ({ metricas }) => {
  if (!metricas) {
    return (
      <div className="p-6 bg-slate-50 border border-slate-200 rounded-xl text-center text-xs text-slate-600 font-mono">
        No se pudieron cargar las métricas globales del sistema.
      </div>
    );
  }

  const {
    generado_en,
    resumen_clinico: clinico,
    resumen_diagnosticos: dx,
    rendimiento_ia: ia,
    distribucion_confianza: distConf = {},
    distribucion_severidad: distSev = {},
    distribucion_patologias: distPat = {},
    auditoria,
  } = metricas;

  const tieneRevisados = (dx?.total_revisados || 0) > 0;

  return (
    <section
      aria-label="Métricas Globales del Sistema CDSS"
      className="bg-white border border-slate-200 rounded-xl p-4 sm:p-6 shadow-subtle space-y-5"
    >
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
        <div>
          <h3 className="text-sm sm:text-base font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <Activity className="w-4 h-4 text-slate-700 shrink-0" />
            <span>Métricas Globales del Sistema CDSS</span>
          </h3>
          <p className="text-xs text-slate-500 font-mono mt-0.5">
            Cálculo dinámico en tiempo real sobre registros clínicos, inferencias y auditoría forense
          </p>
        </div>

        <span className="text-[11px] font-mono text-slate-600 bg-slate-100 border border-slate-200 px-2.5 py-1 rounded-md self-start sm:self-auto">
          Corte: {formatDate(generado_en, true)}
        </span>
      </div>

      {/* Bloque 1: Operación Clínica y Gobernanza */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5 sm:gap-3.5 font-mono">
        <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1.5 text-slate-600">
            <Users className="w-4 h-4 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Pacientes</span>
          </div>
          <span className="text-lg font-bold text-slate-900 block mt-1">
            {clinico?.pacientes_activos ?? 0}
          </span>
          <span className="text-[10px] text-slate-500 block truncate">
            Activos de {clinico?.pacientes_totales ?? 0} totales
          </span>
        </div>

        <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1.5 text-slate-600">
            <FolderOpen className="w-4 h-4 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Estudios</span>
          </div>
          <span className="text-lg font-bold text-slate-900 block mt-1">
            {clinico?.estudios_totales ?? 0}
          </span>
          <span className="text-[10px] text-slate-500 block truncate">
            {clinico?.estudios_procesados ?? 0} proc · {clinico?.estudios_pendientes ?? 0} pend
          </span>
        </div>

        <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1.5 text-slate-600">
            <ImageIcon className="w-4 h-4 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Fotografías</span>
          </div>
          <span className="text-lg font-bold text-slate-900 block mt-1">
            {clinico?.imagenes_totales ?? 0}
          </span>
          <span className="text-[10px] text-slate-500 block truncate">
            Intraorales verificadas
          </span>
        </div>

        <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1.5 text-slate-600">
            <ShieldCheck className="w-4 h-4 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Auditoría</span>
          </div>
          <span className="text-lg font-bold text-slate-900 block mt-1">
            {auditoria?.total_eventos_auditoria ?? 0}
          </span>
          <span className="text-[10px] text-slate-500 block truncate">
            {auditoria?.odontologos_autorizados ?? 0} odontólogos colegiados
          </span>
        </div>
      </div>

      {/* Bloque 2: Ciclo de Validación Diagnóstica Global */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="border border-slate-200 rounded-lg p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h4 className="text-xs font-mono font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2">
              <FileCheck2 className="w-4 h-4 text-slate-600 shrink-0" />
              <span>Ciclo Clínico de Diagnósticos</span>
            </h4>
            <span className="text-[11px] font-mono text-slate-600 shrink-0">
              Total: <strong>{dx?.total_generados ?? 0}</strong>
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 font-mono">
            <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
              <span className="text-[10px] text-slate-500 uppercase block">Pendientes</span>
              <span className="text-base font-bold text-slate-900 block mt-0.5">
                {dx?.total_pendientes ?? 0}
              </span>
            </div>
            <div className="p-2.5 bg-emerald-50/70 border border-emerald-200 rounded">
              <span className="text-[10px] text-emerald-800 uppercase block">Validados</span>
              <span className="text-base font-bold text-emerald-900 block mt-0.5">
                {dx?.total_validados ?? 0}
              </span>
            </div>
            <div className="p-2.5 bg-rose-50/70 border border-rose-200 rounded">
              <span className="text-[10px] text-rose-800 uppercase block">Rechazados</span>
              <span className="text-base font-bold text-rose-900 block mt-0.5">
                {dx?.total_rechazados ?? 0}
              </span>
            </div>
            <div className="p-2.5 bg-amber-50/70 border border-amber-200 rounded">
              <span className="text-[10px] text-amber-800 uppercase block">2da Opinión</span>
              <span className="text-base font-bold text-amber-900 block mt-0.5">
                {formatConfidence(dx?.tasa_segunda_opinion ?? 0)}
              </span>
            </div>
          </div>

          <div className="pt-1 space-y-1.5 font-mono">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-700 font-semibold">
                Aceptación sobre Revisados ({dx?.total_revisados ?? 0})
              </span>
              <span className="font-bold text-emerald-800">
                {tieneRevisados ? formatConfidence(dx.tasa_validacion) : 'Sin revisiones'}
              </span>
            </div>
            {tieneRevisados ? (
              <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden flex border border-slate-200">
                <div
                  className="bg-emerald-600 transition-all duration-300"
                  style={{
                    width: `${Math.min(100, Math.max(0, (dx.tasa_validacion || 0) * 100))}%`,
                  }}
                />
                <div
                  className="bg-rose-500 transition-all duration-300"
                  style={{
                    width: `${Math.min(100, Math.max(0, 100 - (dx.tasa_validacion || 0) * 100))}%`,
                  }}
                />
              </div>
            ) : (
              <div className="w-full h-2.5 bg-slate-100 rounded-full border border-slate-200" />
            )}
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 pt-1">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 shrink-0" />
                Tiempo medio validación: <strong className="text-slate-700">{formatDurationMinutes(dx?.tiempo_validacion_promedio_min)}</strong>
              </span>
              <span>
                Confianza media: <strong className="text-slate-700">{formatConfidence(dx?.confianza_promedio)}</strong>
              </span>
            </div>
          </div>
        </div>

        {/* Bloque 3: Telemetría de Inferencia y Tiempos de Respuesta */}
        <div className="border border-slate-200 rounded-lg p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-xs font-mono font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2">
              <Gauge className="w-4 h-4 text-slate-600 shrink-0" />
              <span>Telemetría de Inferencia y Latencia</span>
            </h4>
            {ia?.sla_cpu_cumplido !== null && ia?.sla_cpu_cumplido !== undefined ? (
              <Badge
                variant={ia.sla_gpu_cumplido ? 'success' : ia.sla_cpu_cumplido ? 'info' : 'danger'}
                size="sm"
                showDot
              >
                {ia.sla_gpu_cumplido
                  ? 'Óptimo (≤ 300 ms)'
                  : ia.sla_cpu_cumplido
                  ? 'En rango (≤ 1500 ms)'
                  : 'Latencia elevada'}
              </Badge>
            ) : (
              <Badge variant="neutral" size="sm">
                Sin registros
              </Badge>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 font-mono">
            <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
              <span className="text-[10px] text-slate-500 uppercase block">Inferencias</span>
              <span className="text-base font-bold text-slate-900 block mt-0.5">
                {ia?.total_inferencias ?? 0}
              </span>
            </div>
            <div className="p-2.5 bg-emerald-50/70 border border-emerald-200 rounded">
              <span className="text-[10px] text-emerald-800 uppercase block">Éxito</span>
              <span className="text-base font-bold text-emerald-900 block mt-0.5">
                {(ia?.completadas || 0) + (ia?.fallidas || 0) > 0
                  ? formatConfidence(ia.tasa_exito)
                  : '—'}
              </span>
            </div>
            <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
              <span className="text-[10px] text-slate-500 uppercase block">Latencia Med</span>
              <span className="text-base font-bold text-slate-900 block mt-0.5">
                {formatLatency(ia?.latencia_promedio_ms)}
              </span>
            </div>
            <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
              <span className="text-[10px] text-slate-500 uppercase block">Latencia p95</span>
              <span className="text-base font-bold text-slate-900 block mt-0.5">
                {formatLatency(ia?.latencia_p95_ms)}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono text-slate-600 pt-1">
            <span className="inline-flex items-center gap-1 text-emerald-800">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              Completadas: <strong>{ia?.completadas ?? 0}</strong>
            </span>
            <span className="inline-flex items-center gap-1 text-rose-800">
              <XCircle className="w-3.5 h-3.5 text-rose-600" />
              Fallidas: <strong>{ia?.fallidas ?? 0}</strong>
            </span>
            <span className="inline-flex items-center gap-1 text-amber-800">
              <AlertOctagon className="w-3.5 h-3.5 text-amber-600" />
              En cola: <strong>{(ia?.pendientes ?? 0) + (ia?.en_proceso ?? 0)}</strong>
            </span>
          </div>
        </div>
      </div>

      {/* Bloque 4: Distribuciones Clínicas */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <DistributionBars
          title="Certeza Diagnóstica"
          emptyText="Sin diagnósticos registrados aún."
          items={[
            { label: 'Alta (>80%)', count: distConf.ALTA || 0, barClass: 'bg-emerald-600' },
            { label: 'Media (50–80%)', count: distConf.MEDIA || 0, barClass: 'bg-sky-600' },
            { label: 'Baja (<50%)', count: distConf.BAJA || 0, barClass: 'bg-amber-500' },
          ]}
        />
        <DistributionBars
          title="Severidad de Hallazgos"
          emptyText="Sin hallazgos detectados aún."
          items={[
            { label: 'Severa', count: distSev.SEVERA || 0, barClass: 'bg-rose-600' },
            { label: 'Moderada', count: distSev.MODERADA || 0, barClass: 'bg-amber-500' },
            { label: 'Leve', count: distSev.LEVE || 0, barClass: 'bg-emerald-600' },
          ]}
        />
        <DistributionBars
          title="Patologías Detectadas"
          emptyText="Sin patologías registradas aún."
          items={[
            { label: 'Caries Dental', count: distPat.CARIES || 0, barClass: 'bg-slate-800' },
            { label: 'Cálculo Dental', count: distPat.CALCULO_DENTAL || 0, barClass: 'bg-sky-600' },
            { label: 'Fractura Dental', count: distPat.FRACTURA || 0, barClass: 'bg-rose-600' },
          ]}
        />
      </div>
    </section>
  );
};
