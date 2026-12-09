import React, { useState, useMemo, useEffect, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  useDiagnosticoDetail,
  useValidarDiagnostico,
  useRechazarDiagnostico,
} from '../hooks/useDiagnosticos';
import { useEstudioDetail } from '../../estudios/hooks/useEstudios';
import { useStore } from '../../../app/store';
import { HallazgoBbox } from '../components/HallazgoBbox';
import { HallazgosList } from '../components/HallazgosList';
import { ConfidenceBadge } from '../components/ConfidenceBadge';
import { ValidarForm } from '../components/ValidarForm';
import { RechazarForm } from '../components/RechazarForm';
import { Modal } from '../../../shared/components/Modal';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { Loader } from '../../../shared/components/Loader';
import { ErrorStatePage } from '../../../shared/components/ErrorStatePage';
import { formatDate, formatEstadoDiagnostico } from '../../../utils/formatters';
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  Eye,
  EyeOff,
  SunMedium,
  Contrast,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  ExternalLink,
} from 'lucide-react';

const ZOOM_LEVELS = [1, 1.5, 2, 3];

export const DiagnosticoDetail = () => {
  const { id: diagnosticoId } = useParams();
  const navigate = useNavigate();
  const addToast = useStore((s) => s.addToast);

  const { data: diagnostico, isLoading, error, refetch } = useDiagnosticoDetail(diagnosticoId);
  const estudioId = diagnostico?.estudio_id;
  const { data: estudioDetalle } = useEstudioDetail(estudioId);

  const validarMutation = useValidarDiagnostico();
  const rechazarMutation = useRechazarDiagnostico();

  // Estados locales del visor clínico
  const [selectedHallazgoId, setSelectedHallazgoId] = useState(null);
  const [visibleHallazgoIds, setVisibleHallazgoIds] = useState(new Set());
  const [invertContrast, setInvertContrast] = useState(false);
  const [contrastHigh, setContrastHigh] = useState(false);
  const [zoomIndex, setZoomIndex] = useState(0);
  const [activeImageId, setActiveImageId] = useState(null);

  // Modales clínicos
  const [isValidarOpen, setIsValidarOpen] = useState(false);
  const [isRechazarOpen, setIsRechazarOpen] = useState(false);
  const [mutationError, setMutationError] = useState(null);

  const zoom = ZOOM_LEVELS[zoomIndex];

  // Inicializar visibilidad de todos los hallazgos al cargar
  useEffect(() => {
    if (diagnostico?.hallazgos) {
      setVisibleHallazgoIds(new Set(diagnostico.hallazgos.map((h) => h.id)));
    }
  }, [diagnostico]);

  // Seleccionar imagen inicial vinculada a los hallazgos o la primera del estudio
  const imagenesEstudio = estudioDetalle?.imagenes || [];
  useEffect(() => {
    if (imagenesEstudio.length === 0) return;
    if (activeImageId && imagenesEstudio.some((img) => img.id === activeImageId)) return;

    const primaryImageId = diagnostico?.hallazgos?.[0]?.imagen_id;
    const matched = primaryImageId
      ? imagenesEstudio.find((img) => img.id === primaryImageId)
      : null;
    setActiveImageId(matched?.id || imagenesEstudio[0].id);
  }, [imagenesEstudio, diagnostico, activeImageId]);

  const activeImage = useMemo(() => {
    if (imagenesEstudio.length === 0) return null;
    return imagenesEstudio.find((img) => img.id === activeImageId) || imagenesEstudio[0];
  }, [imagenesEstudio, activeImageId]);

  const hallazgos = diagnostico?.hallazgos || [];

  // Si hay múltiples imágenes y los hallazgos tienen imagen_id, filtrar por la vista activa
  const displayedHallazgos = useMemo(() => {
    if (imagenesEstudio.length <= 1 || !activeImage?.id) return hallazgos;
    const hasImageLinks = hallazgos.some((h) => Boolean(h.imagen_id));
    if (!hasImageLinks) return hallazgos;
    return hallazgos.filter((h) => !h.imagen_id || h.imagen_id === activeImage.id);
  }, [hallazgos, imagenesEstudio.length, activeImage]);

  const toggleFindingVisibility = useCallback((id) => {
    setVisibleHallazgoIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }, []);

  const toggleAllVisibility = useCallback(() => {
    if (!hallazgos.length) return;
    setVisibleHallazgoIds((prev) => {
      if (prev.size === hallazgos.length) {
        return new Set();
      }
      return new Set(hallazgos.map((h) => h.id));
    });
  }, [hallazgos]);

  const zoomIn = useCallback(() => {
    setZoomIndex((idx) => Math.min(ZOOM_LEVELS.length - 1, idx + 1));
  }, []);

  const zoomOut = useCallback(() => {
    setZoomIndex((idx) => Math.max(0, idx - 1));
  }, []);

  const resetViewer = useCallback(() => {
    setZoomIndex(0);
    setInvertContrast(false);
    setContrastHigh(false);
  }, []);

  // Atajos de teclado clínicos en el visor (inactivos con modales abiertos o dentro de inputs)
  useEffect(() => {
    if (isValidarOpen || isRechazarOpen) return;

    const handleKeyDown = (e) => {
      const tag = e.target?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.metaKey || e.ctrlKey || e.altKey) {
        return;
      }

      if (e.key === 'h' || e.key === 'H') {
        e.preventDefault();
        toggleAllVisibility();
      } else if (e.key === 'i' || e.key === 'I') {
        e.preventDefault();
        setInvertContrast((v) => !v);
      } else if (e.key === 'c' || e.key === 'C') {
        e.preventDefault();
        setContrastHigh((v) => !v);
      } else if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        zoomIn();
      } else if (e.key === '-') {
        e.preventDefault();
        zoomOut();
      } else if (e.key === '0') {
        e.preventDefault();
        setZoomIndex(0);
      } else if (e.key === 'Escape') {
        setSelectedHallazgoId(null);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isValidarOpen, isRechazarOpen, toggleAllVisibility, zoomIn, zoomOut]);

  const handleValidarSubmit = async (payload) => {
    try {
      setMutationError(null);
      await validarMutation.mutateAsync({
        id: diagnosticoId,
        odontologo_id: payload.odontologo_id,
        notas: payload.notas,
      });
      setIsValidarOpen(false);
      addToast?.({
        type: 'success',
        title: 'Diagnóstico validado',
        message: 'El dictamen clínico fue registrado correctamente.',
      });
      refetch();
    } catch (err) {
      setMutationError(err.message || 'Error al validar el diagnóstico');
    }
  };

  const handleRechazarSubmit = async (payload) => {
    try {
      setMutationError(null);
      await rechazarMutation.mutateAsync({
        id: diagnosticoId,
        odontologo_id: payload.odontologo_id,
        motivo: payload.motivo,
      });
      setIsRechazarOpen(false);
      addToast?.({
        type: 'info',
        title: 'Diagnóstico rechazado',
        message: 'Se registró la desestimación clínica para calibración del modelo.',
      });
      refetch();
    } catch (err) {
      setMutationError(err.message || 'Error al rechazar el diagnóstico');
    }
  };

  if (isLoading) {
    return <Loader size="lg" message="Cargando estudio fotográfico y hallazgos..." className="py-24" />;
  }

  if (error?.status === 403) {
    return (
      <ErrorStatePage
        code={403}
        title="Sin permisos para revisar este diagnóstico"
        primaryLabel="Volver a Cola de Revisión"
        primaryTo="/revision"
      />
    );
  }

  if (error?.status === 404 || (!error && !diagnostico)) {
    return (
      <ErrorStatePage
        code={404}
        title="Diagnóstico clínico no encontrado"
        description="El diagnóstico que intentas consultar no existe o ya no está disponible."
        primaryLabel="Volver a Cola de Revisión"
        primaryTo="/revision"
      />
    );
  }

  if (error) {
    return (
      <ErrorStatePage
        code={500}
        title="No fue posible cargar el diagnóstico"
        description="Verifica tu conexión e intenta nuevamente en unos momentos."
        onRetry={() => refetch()}
        fallbackBackTo="/revision"
      />
    );
  }

  const {
    estado,
    confianza_global,
    categoria_confianza,
    fecha_validacion,
    notas_validacion,
    motivo_rechazo,
    estudio_id,
  } = diagnostico;

  const isPendingReview = estado === 'SUGERIDO_IA' || estado === 'EN_REVISION';
  const isValidated = estado === 'VALIDADO';
  const isRejected = estado === 'RECHAZADO';

  const radiographySrc = activeImage?.url || null;

  const imageFilterClass = [
    invertContrast ? 'invert' : '',
    contrastHigh ? 'contrast-125 brightness-105' : '',
  ]
    .filter(Boolean)
    .join(' ');

  const visibleDisplayedCount = displayedHallazgos.filter((h) => visibleHallazgoIds.has(h.id)).length;
  const hasActiveFilters = invertContrast || contrastHigh || zoomIndex > 0;

  return (
    <div className="space-y-4 max-w-7xl mx-auto flex flex-col min-h-full lg:h-[calc(100vh-6rem)]">
      {/* Barra superior de herramientas clínicas */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3.5 bg-white border border-slate-200 rounded-xl px-4 py-3 shadow-subtle shrink-0">
        <div className="flex items-start sm:items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => navigate('/revision')}
            className="w-8 h-8 flex items-center justify-center rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition-colors shrink-0 mt-0.5 sm:mt-0"
            title="Volver a la cola de revisión"
            aria-label="Volver a la cola de revisión"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>

          <div className="hidden sm:block h-5 w-[1px] bg-slate-200 shrink-0" />

          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-bold text-sm text-slate-900 tracking-tight">
                Diagnóstico Asistido por IA
              </span>
              <ConfidenceBadge
                categoria={categoria_confianza}
                confianza={confianza_global}
                size="sm"
              />
              <Badge
                variant={
                  isValidated ? 'success' : isRejected ? 'danger' : 'warning'
                }
                showDot
                size="sm"
              >
                {formatEstadoDiagnostico(estado)}
              </Badge>
            </div>
            <div className="text-[11px] font-mono text-slate-500 mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <span>Caso #{diagnosticoId?.slice(0, 8)}</span>
              {estudio_id && (
                <>
                  <span className="text-slate-300">·</span>
                  <Link
                    to={`/estudios/${estudio_id}`}
                    className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900 underline decoration-slate-300 underline-offset-2 transition-colors"
                  >
                    <span>Estudio #{estudio_id.slice(0, 8)}</span>
                    <ExternalLink className="w-3 h-3" />
                  </Link>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Acciones principales de validación (solo si está pendiente) */}
        {isPendingReview && (
          <div className="flex items-center gap-2 w-full sm:w-auto shrink-0 pt-2 sm:pt-0 border-t sm:border-t-0 border-slate-100">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setIsRechazarOpen(true)}
              className="text-xs border-slate-300 text-rose-700 hover:bg-rose-50 flex-1 sm:flex-none"
              icon={XCircle}
            >
              Rechazar
            </Button>
            <Button
              size="sm"
              variant="primary"
              onClick={() => setIsValidarOpen(true)}
              className="text-xs bg-slate-900 text-white flex-1 sm:flex-none shadow-sm"
              icon={CheckCircle2}
            >
              Validar Diagnóstico
            </Button>
          </div>
        )}
      </div>

      {/* Grid principal: Visor Fotográfico a la izquierda + Panel Clínico a la derecha */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-4 min-h-0 lg:overflow-hidden">
        {/* Lado izquierdo: Visor Intraoral con SVG overlay */}
        <div className="lg:col-span-8 bg-slate-950 rounded-xl border border-slate-300 flex flex-col overflow-hidden relative shadow-subtle min-h-[340px] sm:min-h-[440px] lg:h-full">
          {/* Controles del visor */}
          <div className="min-h-[42px] px-3 py-1.5 bg-slate-900/95 border-b border-slate-800 flex flex-wrap items-center justify-between text-xs text-slate-300 font-mono z-10 gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-[10px] text-slate-400 uppercase tracking-widest font-sans font-semibold truncate">
                Visor Fotográfico
              </span>
              <span className="hidden sm:inline text-slate-600">·</span>
              <span className="hidden sm:inline text-[11px] text-slate-300 font-sans truncate">
                {visibleDisplayedCount} de {displayedHallazgos.length} delimitaciones
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-1 sm:gap-1.5 shrink-0">
              {/* Controles de Zoom */}
              <div className="inline-flex items-center rounded-md bg-slate-800/80 border border-slate-700/80 p-0.5">
                <button
                  type="button"
                  onClick={zoomOut}
                  disabled={zoomIndex === 0}
                  className="p-1 rounded text-slate-300 hover:text-white hover:bg-slate-700 disabled:opacity-35 disabled:pointer-events-none transition-colors"
                  title="Alejar (-)"
                  aria-label="Alejar imagen"
                >
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setZoomIndex(0)}
                  className="px-1.5 py-0.5 text-[10px] font-mono text-slate-200 hover:text-white transition-colors min-w-[42px] text-center"
                  title="Restablecer zoom (0)"
                >
                  {Math.round(zoom * 100)}%
                </button>
                <button
                  type="button"
                  onClick={zoomIn}
                  disabled={zoomIndex === ZOOM_LEVELS.length - 1}
                  className="p-1 rounded text-slate-300 hover:text-white hover:bg-slate-700 disabled:opacity-35 disabled:pointer-events-none transition-colors"
                  title="Acercar (+)"
                  aria-label="Acercar imagen"
                >
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
              </div>

              {/* Alto Contraste (solo sobre <img>) */}
              <button
                type="button"
                aria-pressed={contrastHigh}
                onClick={() => setContrastHigh((v) => !v)}
                className={`px-2 py-1 rounded-md text-xs transition-colors flex items-center gap-1 ${
                  contrastHigh
                    ? 'text-sky-300 bg-slate-800 ring-1 ring-sky-400/40'
                    : 'text-slate-300 hover:text-white hover:bg-slate-800'
                }`}
                title="Alto contraste (C)"
              >
                <Contrast className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="hidden sm:inline text-[10px]">Contraste</span>
              </button>

              {/* Inversión de contraste (solo sobre <img>) */}
              <button
                type="button"
                aria-pressed={invertContrast}
                onClick={() => setInvertContrast((v) => !v)}
                className={`px-2 py-1 rounded-md text-xs transition-colors flex items-center gap-1 ${
                  invertContrast
                    ? 'text-amber-300 bg-slate-800 ring-1 ring-amber-400/40'
                    : 'text-slate-300 hover:text-white hover:bg-slate-800'
                }`}
                title="Invertir fotografía sin alterar delimitaciones (I)"
              >
                <SunMedium className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="hidden sm:inline text-[10px]">Invertir</span>
              </button>

              {/* Toggle de todas las delimitaciones */}
              <button
                type="button"
                aria-pressed={visibleHallazgoIds.size > 0}
                onClick={toggleAllVisibility}
                className="px-2 py-1 rounded-md text-xs text-slate-300 hover:text-white hover:bg-slate-800 transition-colors flex items-center gap-1"
                title="Alternar todas las delimitaciones (H)"
              >
                {visibleHallazgoIds.size > 0 ? (
                  <>
                    <Eye className="w-3.5 h-3.5" />
                    <span className="hidden sm:inline text-[10px]">Ocultar</span>
                  </>
                ) : (
                  <>
                    <EyeOff className="w-3.5 h-3.5" />
                    <span className="hidden sm:inline text-[10px]">Mostrar</span>
                  </>
                )}
              </button>

              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={resetViewer}
                  className="p-1 rounded-md text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
                  title="Restablecer vista"
                  aria-label="Restablecer zoom y filtros"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Área de imagen con scroll para zoom */}
          <div className="flex-1 flex items-center justify-center p-3 sm:p-4 overflow-auto bg-slate-950 min-h-[260px]">
            <HallazgoBbox
              src={radiographySrc}
              alt="Fotografía Intraoral del Estudio"
              hallazgos={displayedHallazgos}
              selectedHallazgoId={selectedHallazgoId}
              onSelectHallazgo={(h) => setSelectedHallazgoId(h.id)}
              visibleHallazgoIds={visibleHallazgoIds}
              imageFilterClass={imageFilterClass}
              zoom={zoom}
            />
          </div>

          {/* Tira de miniaturas si el estudio cuenta con múltiples vistas intraorales */}
          {imagenesEstudio.length > 1 && (
            <div className="px-3 py-2 bg-slate-900/95 border-t border-slate-800 flex items-center gap-2 overflow-x-auto shrink-0">
              <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400 shrink-0 mr-1">
                Vistas ({imagenesEstudio.length})
              </span>
              {imagenesEstudio.map((img, idx) => {
                const isActive = img.id === activeImage?.id;
                return (
                  <button
                    key={img.id}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => {
                      setActiveImageId(img.id);
                      setZoomIndex(0);
                      setSelectedHallazgoId(null);
                    }}
                    className={`flex items-center gap-2 px-2 py-1 rounded-lg border text-left transition-all shrink-0 ${
                      isActive
                        ? 'bg-slate-800 border-sky-400 text-white ring-1 ring-sky-400/40'
                        : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-slate-200 hover:border-slate-500'
                    }`}
                  >
                    {img.url && (
                      <img
                        src={img.url}
                        alt={img.tipo_vista || `Vista ${idx + 1}`}
                        className="w-8 h-8 rounded object-cover bg-black shrink-0"
                      />
                    )}
                    <div className="min-w-0">
                      <span className="block text-[10px] font-mono font-semibold truncate max-w-[110px]">
                        {img.tipo_vista || `Vista ${idx + 1}`}
                      </span>
                      <span className="block text-[9px] text-slate-400 truncate max-w-[110px]">
                        {img.nombre_archivo}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Lado derecho: Panel clínico de hallazgos y dictamen */}
        <div className="lg:col-span-4 flex flex-col gap-4 overflow-y-auto min-h-0">
          {/* Tarjeta de estado de validación si ya fue procesado */}
          {isValidated && (
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl text-xs space-y-2 shadow-subtle">
              <div className="flex items-center gap-2 text-emerald-800 font-semibold">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                <span>Validado Clínicamente</span>
              </div>
              <p className="text-emerald-900 font-mono text-[11px]">
                Validado el {formatDate(fecha_validacion, true)}
              </p>
              {notas_validacion && (
                <div className="pt-2 border-t border-emerald-200 text-emerald-950">
                  <span className="text-[10px] font-mono text-emerald-700 uppercase block">
                    Notas del Odontólogo:
                  </span>
                  <p className="italic mt-0.5 font-sans">&ldquo;{notas_validacion}&rdquo;</p>
                </div>
              )}
            </div>
          )}

          {isRejected && (
            <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-xs space-y-2 shadow-subtle">
              <div className="flex items-center gap-2 text-rose-800 font-semibold">
                <XCircle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>Diagnóstico Rechazado</span>
              </div>
              {motivo_rechazo && (
                <div className="pt-2 border-t border-rose-200 text-rose-950">
                  <span className="text-[10px] font-mono text-rose-700 uppercase block">
                    Motivo Clínico:
                  </span>
                  <p className="italic mt-0.5 font-sans">&ldquo;{motivo_rechazo}&rdquo;</p>
                </div>
              )}
            </div>
          )}

          {/* Lista de Hallazgos con selección y toggle individual */}
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-subtle flex-1 flex flex-col min-h-0">
            <div className="flex items-center justify-between gap-2 mb-3">
              <h3 className="text-xs font-semibold text-slate-800 uppercase tracking-wider font-mono">
                Hallazgos Intraorales ({displayedHallazgos.length})
              </h3>
              <span className="hidden xl:inline text-[10px] font-mono text-slate-400">
                Atajos: H · I · C · +/-
              </span>
            </div>

            <div className="flex-1 overflow-y-auto pr-0.5">
              <HallazgosList
                hallazgos={displayedHallazgos}
                selectedHallazgoId={selectedHallazgoId}
                onSelectHallazgo={(h) => setSelectedHallazgoId(h ? h.id : null)}
                visibleHallazgoIds={visibleHallazgoIds}
                onToggleVisibility={toggleFindingVisibility}
              />
            </div>
          </div>
        </div>
      </div>

      {/* Modal de Validación */}
      <Modal
        isOpen={isValidarOpen}
        onClose={() => {
          setIsValidarOpen(false);
          setMutationError(null);
        }}
        title="Validar Diagnóstico Clínico"
        subtitle="Confirmación clínica médica y emisión de dictamen"
      >
        {mutationError && (
          <div role="alert" className="mb-3 p-3 bg-rose-50 border border-rose-200 rounded-lg text-xs text-rose-700 font-sans">
            {mutationError}
          </div>
        )}
        <ValidarForm
          diagnostico={diagnostico}
          onValidar={handleValidarSubmit}
          isLoading={validarMutation.isPending}
          onCancel={() => {
            setIsValidarOpen(false);
            setMutationError(null);
          }}
        />
      </Modal>

      {/* Modal de Rechazo */}
      <Modal
        isOpen={isRechazarOpen}
        onClose={() => {
          setIsRechazarOpen(false);
          setMutationError(null);
        }}
        title="Rechazar Diagnóstico Sugerido"
        subtitle="Registro de desestimación clínica para calibración de IA"
      >
        {mutationError && (
          <div role="alert" className="mb-3 p-3 bg-rose-50 border border-rose-200 rounded-lg text-xs text-rose-700 font-sans">
            {mutationError}
          </div>
        )}
        <RechazarForm
          diagnostico={diagnostico}
          onRechazar={handleRechazarSubmit}
          isLoading={rechazarMutation.isPending}
          onCancel={() => {
            setIsRechazarOpen(false);
            setMutationError(null);
          }}
        />
      </Modal>
    </div>
  );
};
