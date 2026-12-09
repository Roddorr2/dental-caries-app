import React from 'react';
import {
  formatPiezaDental,
  formatPatologia,
  formatSeveridad,
  formatConfidence,
} from '../../../utils/formatters';
import { SEVERIDAD_COLORES } from '../constants';
import { Eye, EyeOff } from 'lucide-react';

export const HallazgosList = ({
  hallazgos = [],
  selectedHallazgoId = null,
  onSelectHallazgo = null,
  visibleHallazgoIds = null,
  onToggleVisibility = null,
}) => {
  if (hallazgos.length === 0) {
    return (
      <div className="p-6 bg-slate-50 border border-slate-200 rounded-lg text-center text-xs text-slate-600 font-sans">
        No se detectaron hallazgos patológicos en esta fotografía intraoral.
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-[11px] font-medium text-slate-500 pb-1 font-sans uppercase tracking-wider">
        <span>Patologías Detectadas ({hallazgos.length})</span>
        <span>Confianza · Ver</span>
      </div>

      <div className="divide-y divide-slate-100 border border-slate-200 rounded-lg bg-white overflow-hidden shadow-subtle">
        {hallazgos.map((h, idx) => {
          const isSelected = selectedHallazgoId === h.id;
          const isVisible = !visibleHallazgoIds || visibleHallazgoIds.has(h.id);
          const severidadColor = SEVERIDAD_COLORES[h.severidad] || SEVERIDAD_COLORES.MODERADA;

          return (
            <div
              key={h.id || idx}
              role="button"
              tabIndex={0}
              aria-pressed={isSelected}
              onClick={() => onSelectHallazgo && onSelectHallazgo(isSelected ? null : h)}
              onKeyDown={(e) => {
                if (e.target !== e.currentTarget) return;
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectHallazgo && onSelectHallazgo(isSelected ? null : h);
                }
              }}
              className={`p-3 text-xs cursor-pointer transition-colors border-l-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-slate-900 ${
                isSelected
                  ? 'bg-slate-50 border-l-slate-900'
                  : 'border-l-transparent hover:bg-slate-50/70'
              }`}
            >
              {/* Cabecera del hallazgo: patología + severidad + confianza + visibilidad */}
              <div className="flex items-start justify-between gap-2.5">
                <div className="flex items-start gap-2.5 min-w-0 flex-1">
                  <span
                    className="w-2.5 h-2.5 rounded-full mt-1 shrink-0"
                    style={{ backgroundColor: severidadColor.stroke }}
                    title={`Severidad: ${h.severidad}`}
                  />

                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-slate-900 leading-snug">
                        {formatPatologia(h.tipo_patologia)}
                      </span>
                      <span
                        className="px-1.5 py-0.5 rounded text-[10px] font-mono font-medium border leading-none shrink-0"
                        style={{
                          backgroundColor: severidadColor.bg,
                          borderColor: severidadColor.border,
                          color: severidadColor.text,
                        }}
                      >
                        {formatSeveridad(h.severidad)}
                      </span>
                    </div>

                    <p className="text-[11px] text-slate-600 font-mono leading-snug break-words">
                      {formatPiezaDental(h.diente_numero, h.cuadrante)}
                    </p>
                  </div>
                </div>

                {/* Porcentaje de confianza y toggle de visibilidad */}
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="font-mono text-xs font-semibold text-slate-800 bg-slate-100 px-1.5 py-0.5 rounded">
                    {formatConfidence(h.confianza)}
                  </span>

                  {onToggleVisibility && (
                    <button
                      type="button"
                      aria-pressed={isVisible}
                      onClick={(e) => {
                        e.stopPropagation();
                        onToggleVisibility(h.id);
                      }}
                      className={`p-1 rounded-md hover:bg-slate-200/80 transition-colors ${
                        isVisible ? 'text-slate-700' : 'text-slate-500'
                      }`}
                      title={isVisible ? 'Ocultar recuadro' : 'Mostrar recuadro'}
                      aria-label={isVisible ? 'Ocultar recuadro del hallazgo' : 'Mostrar recuadro del hallazgo'}
                    >
                      {isVisible ? (
                        <Eye className="w-4 h-4" />
                      ) : (
                        <EyeOff className="w-4 h-4" />
                      )}
                    </button>
                  )}
                </div>
              </div>

              {/* Descripción clínica completa al seleccionar o 2 líneas en reposo */}
              {h.descripcion_clinica && (
                <p
                  className={`mt-2 pl-5 text-[11px] text-slate-600 leading-relaxed italic ${
                    isSelected ? '' : 'line-clamp-2'
                  }`}
                >
                  &ldquo;{h.descripcion_clinica}&rdquo;
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
