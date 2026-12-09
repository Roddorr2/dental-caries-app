import React from 'react';
import { formatConfidence, formatLatency } from '../../../utils/formatters';
import {
  CheckCircle2,
  XCircle,
  AlertOctagon,
  BarChart2,
  Clock,
  Gauge,
} from 'lucide-react';

export const EstadisticasModelo = ({ estadisticas }) => {
  if (!estadisticas || estadisticas.length === 0) {
    return (
      <div className="p-8 bg-slate-50 border border-slate-200 rounded-lg text-center text-xs text-slate-600 font-mono">
        Aún no hay registros de producción disponibles para este modelo.
      </div>
    );
  }

  const stats = Array.isArray(estadisticas) ? estadisticas[0] : estadisticas;

  const {
    nombre_modelo,
    version,
    total_diagnosticos = 0,
    total_pendientes = 0,
    total_validados = 0,
    total_rechazados = 0,
    total_revisados = total_validados + total_rechazados,
    total_segunda_opinion = 0,
    tasa_validacion = 0,
    tasa_segunda_opinion = 0,
    confianza_promedio = null,
    total_inferencias = 0,
    inferencias_completadas = 0,
    inferencias_fallidas = 0,
    tasa_exito_inferencias = 0,
    latencia_promedio_ms = null,
    latencia_p95_ms = null,
  } = stats;

  const tieneRevisados = total_revisados > 0;
  const tieneInferenciasTerminadas = inferencias_completadas + inferencias_fallidas > 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-6 shadow-subtle space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 pb-3 border-b border-slate-100">
        <div>
          <h4 className="text-sm font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <BarChart2 className="w-4 h-4 text-slate-700" />
            <span>Desempeño Diagnóstico en Práctica Clínica</span>
          </h4>
          <p className="text-xs text-slate-500 font-mono mt-0.5">
            Métricas dinámicas calculadas sobre diagnósticos e inferencias reales de este modelo
          </p>
        </div>

        <span className="text-xs font-mono text-slate-700 bg-slate-100 border border-slate-200 px-2.5 py-1 rounded-md self-start sm:self-auto font-medium">
          {nombre_modelo} v{version}
        </span>
      </div>

      {/* Tarjetas de indicadores de producción */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 sm:gap-3 font-mono">
        <div className="p-2.5 sm:p-3 bg-slate-50 border border-slate-200 rounded-lg min-w-0">
          <span className="text-[10px] text-slate-500 block uppercase truncate">Generados</span>
          <span className="text-base sm:text-lg font-bold text-slate-900 block mt-1">
            {total_diagnosticos}
          </span>
          <span className="text-[10px] text-slate-500 truncate block">Total IA</span>
        </div>

        <div className="p-2.5 sm:p-3 bg-sky-50/60 border border-sky-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1 text-sky-900">
            <Clock className="w-3.5 h-3.5 text-sky-700 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Pendientes</span>
          </div>
          <span className="text-base sm:text-lg font-bold text-sky-950 block mt-1">
            {total_pendientes}
          </span>
          <span className="text-[10px] text-sky-800 truncate block">En cola</span>
        </div>

        <div className="p-2.5 sm:p-3 bg-emerald-50/60 border border-emerald-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1 text-emerald-900">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Validados</span>
          </div>
          <span className="text-base sm:text-lg font-bold text-emerald-950 block mt-1">
            {total_validados}
          </span>
          <span className="text-[10px] text-emerald-800 truncate block">Aceptados</span>
        </div>

        <div className="p-2.5 sm:p-3 bg-rose-50/60 border border-rose-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1 text-rose-900">
            <XCircle className="w-3.5 h-3.5 text-rose-700 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Rechazados</span>
          </div>
          <span className="text-base sm:text-lg font-bold text-rose-950 block mt-1">
            {total_rechazados}
          </span>
          <span className="text-[10px] text-rose-800 truncate block">Desestimados</span>
        </div>

        <div className="col-span-2 sm:col-span-1 p-2.5 sm:p-3 bg-amber-50/60 border border-amber-200 rounded-lg min-w-0">
          <div className="flex items-center gap-1 text-amber-900">
            <AlertOctagon className="w-3.5 h-3.5 text-amber-700 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">2da Opinión</span>
          </div>
          <span className="text-base sm:text-lg font-bold text-amber-950 block mt-1">
            {total_diagnosticos > 0 ? formatConfidence(tasa_segunda_opinion) : '—'}
          </span>
          <span className="text-[10px] text-amber-800 truncate block">
            {total_segunda_opinion} baja conf.
          </span>
        </div>
      </div>

      {/* Telemetría de inferencia del modelo */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-3 pt-1 font-mono">
        <div className="p-2.5 bg-slate-50/70 border border-slate-200/80 rounded-lg">
          <div className="flex items-center gap-1.5 text-slate-600">
            <Gauge className="w-4 h-4 shrink-0" />
            <span className="text-[10px] uppercase font-semibold truncate">Inferencias</span>
          </div>
          <span className="text-sm font-bold text-slate-900 block mt-1">
            {total_inferencias}
          </span>
          <span className="text-[10px] text-slate-500">
            {inferencias_completadas} ok · {inferencias_fallidas} err
          </span>
        </div>

        <div className="p-2.5 bg-slate-50/70 border border-slate-200/80 rounded-lg">
          <span className="text-[10px] text-slate-500 uppercase font-semibold block">Tasa Éxito IA</span>
          <span className="text-sm font-bold text-slate-900 block mt-1">
            {tieneInferenciasTerminadas ? formatConfidence(tasa_exito_inferencias) : '—'}
          </span>
          <span className="text-[10px] text-slate-500">Motor de análisis</span>
        </div>

        <div className="p-2.5 bg-slate-50/70 border border-slate-200/80 rounded-lg">
          <span className="text-[10px] text-slate-500 uppercase font-semibold block">Latencia Media</span>
          <span className="text-sm font-bold text-slate-900 block mt-1">
            {formatLatency(latencia_promedio_ms)}
          </span>
          <span className="text-[10px] text-slate-500">
            Conf. media: {formatConfidence(confianza_promedio)}
          </span>
        </div>

        <div className="p-2.5 bg-slate-50/70 border border-slate-200/80 rounded-lg">
          <span className="text-[10px] text-slate-500 uppercase font-semibold block">Latencia p95</span>
          <span className="text-sm font-bold text-slate-900 block mt-1">
            {formatLatency(latencia_p95_ms)}
          </span>
          <span className="text-[10px] text-slate-500">Objetivo ≤ 1500 ms</span>
        </div>
      </div>

      {/* Barra visual de Tasa de Validación (solo sobre casos revisados) */}
      <div className="space-y-2 pt-2 border-t border-slate-100">
        <div className="flex items-center justify-between text-xs font-mono gap-2">
          <span className="text-slate-700 font-semibold">
            Tasa de Aceptación Clínica (sobre {total_revisados} revisados)
          </span>
          <span className={`font-bold ${tieneRevisados ? 'text-emerald-800' : 'text-slate-500'}`}>
            {tieneRevisados ? formatConfidence(tasa_validacion) : 'Sin revisiones aún'}
          </span>
        </div>

        {tieneRevisados ? (
          <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden flex border border-slate-200">
            <div
              className="bg-emerald-600 transition-all duration-300"
              style={{ width: `${Math.min(100, Math.max(0, tasa_validacion * 100))}%` }}
            />
            <div
              className="bg-rose-500 transition-all duration-300"
              style={{ width: `${Math.min(100, Math.max(0, 100 - tasa_validacion * 100))}%` }}
            />
          </div>
        ) : (
          <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs font-mono text-slate-600 text-center">
            Aún no hay diagnósticos validados ni rechazados para este modelo. La tasa de aceptación se calculará al completarse la primera revisión odontológica.
          </div>
        )}

        <div className="flex justify-between text-[10px] font-mono text-slate-500">
          <span>0%</span>
          <span>Objetivo clínico mínimo: 85%</span>
          <span>100%</span>
        </div>
      </div>
    </div>
  );
};
