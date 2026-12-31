import React, { useState } from 'react';
import { useParams, useNavigate, useSearchParams, Link } from 'react-router-dom';
import { useEstudioDetail, useSolicitarAnalisis } from '../hooks/useEstudios';
import { useInferencia } from '../hooks/useInferencia';
import { useStore } from '../../../app/store';
import { EstadoPipeline } from '../components/EstadoPipeline';
import { CalidadBadge } from '../components/CalidadBadge';
import { Button } from '../../../shared/components/Button';
import { Badge } from '../../../shared/components/Badge';
import { Loader } from '../../../shared/components/Loader';
import { ErrorStatePage } from '../../../shared/components/ErrorStatePage';
import { formatDate, formatEstadoPipeline } from '../../../utils/formatters';
import { TIPO_EXAMEN_LABELS } from '../constants';
import { diagnosticosApi } from '../../../api/diagnosticos.api';
import {
  ArrowLeft,
  Folder,
  Image as ImageIcon,
  Sparkles,
  Plus,
  AlertCircle,
  FileText,
  ExternalLink,
  ChevronRight,
} from 'lucide-react';

export const EstudioDetail = () => {
  const { id: estudioId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const inferenciaIdParam = searchParams.get('inferencia_id');

  const {
    data: estudio,
    isLoading: isLoadingEstudio,
    error,
    refetch,
  } = useEstudioDetail(estudioId);
  const solicitarAnalisisMutation = useSolicitarAnalisis(estudioId);
  const addToast = useStore((s) => s.addToast);

  // Polling de inferencia inline en tiempo real
  const [activeInferenciaId, setActiveInferenciaId] = useState(inferenciaIdParam);
  const { inferencia } = useInferencia(activeInferenciaId, estudioId);

  const [actionError, setActionError] = useState(null);
  const [isOpeningDiagnosis, setIsOpeningDiagnosis] = useState(false);
  const [failedImageIds, setFailedImageIds] = useState(() => new Set());

  const handleSafeBack = () => {
    if (window.history.length > 2) {
      navigate(-1);
    } else {
      navigate('/estudios');
    }
  };

  const handleTriggerAnalysis = async () => {
    try {
      setActionError(null);
      // Ejecución directa del motor CDSS oficial calibrado
      const res = await solicitarAnalisisMutation.mutateAsync();
      const newInferenciaId = res?.inferencia_id || res?.id;
      setActiveInferenciaId(newInferenciaId);
      addToast?.({
        type: 'info',
        title: 'Análisis IA en progreso',
        message: 'El motor CDSS está evaluando las fotografías intraorales.',
      });
    } catch (err) {
      const msg = err.message || 'Error al solicitar análisis clínico con CDSS.';
      setActionError(msg);
      addToast?.({ type: 'error', title: 'Error al solicitar análisis', message: msg });
    }
  };

  const handleOpenLatestDiagnosis = async () => {
    try {
      setActionError(null);
      setIsOpeningDiagnosis(true);
      const { id: diagnosticoId } = await diagnosticosApi.obtenerUltimoPorEstudio(estudioId);
      navigate(`/diagnosticos/${diagnosticoId}`);
    } catch (err) {
      const msg = err.message || 'No se encontró un diagnóstico para este estudio.';
      setActionError(msg);
      addToast?.({ type: 'error', title: 'Diagnóstico no disponible', message: msg });
    } finally {
      setIsOpeningDiagnosis(false);
    }
  };


  if (isLoadingEstudio) {
    return <Loader size="lg" message="Cargando estudio fotográfico intraoral..." className="py-20" />;
  }

  if (error?.status === 403) {
    return (
      <ErrorStatePage
        code={403}
        title="Sin permisos para acceder a este estudio"
        primaryLabel="Volver a Estudios"
        primaryTo="/estudios"
      />
    );
  }

  if (error?.status === 404 || (!error && !estudio)) {
    return (
      <ErrorStatePage
        code={404}
        title="Estudio fotográfico no encontrado"
        description="El estudio que intentas consultar no existe o ya no está disponible."
        primaryLabel="Volver a Estudios"
        primaryTo="/estudios"
      />
    );
  }

  if (error) {
    return (
      <ErrorStatePage
        code={500}
        title="No fue posible cargar el estudio"
        description="Verifica tu conexión e intenta nuevamente en unos momentos."
        onRetry={() => refetch()}
        fallbackBackTo="/estudios"
      />
    );
  }

  const imagenes = estudio.imagenes || [];
  const estadoBadgeVariant = {
    PENDIENTE: 'neutral',
    EN_ANALISIS: 'warning',
    PROCESADO: 'success',
  }[estudio.estado_procesamiento] || 'neutral';

  return (
    <div className="max-w-5xl mx-auto space-y-5 min-w-0">
      {/* Breadcrumb y acciones del estudio */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs text-slate-500 font-sans min-w-0">
          <button
            type="button"
            onClick={handleSafeBack}
            className="inline-flex items-center gap-1.5 font-mono text-slate-600 hover:text-slate-900 transition-colors py-1 shrink-0"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Estudios</span>
          </button>
          <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
          <span className="font-mono text-slate-800 font-medium truncate">
            #{estudio.id?.slice(0, 8)}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          <Button
            size="sm"
            variant="outline"
            icon={Plus}
            onClick={() => navigate(`/estudios/${estudioId}/subir-imagen`)}
            className="flex-1 sm:flex-none"
          >
            Agregar Imagen
          </Button>

          {estudio.estado_procesamiento === 'PROCESADO' && (
            <Button
              size="sm"
              variant="secondary"
              icon={FileText}
              onClick={handleOpenLatestDiagnosis}
              isLoading={isOpeningDiagnosis}
              className="flex-1 sm:flex-none border-emerald-300 text-emerald-800 bg-emerald-50/70 hover:bg-emerald-50"
            >
              Ver Diagnóstico
            </Button>
          )}

          {imagenes.length > 0 && estudio.estado_procesamiento !== 'EN_ANALISIS' && (
            <Button
              size="sm"
              variant="primary"
              icon={Sparkles}
              onClick={handleTriggerAnalysis}
              isLoading={solicitarAnalisisMutation.isPending}
              className="flex-1 sm:flex-none"
            >
              {estudio.estado_procesamiento === 'PROCESADO' ? 'Reanalizar con IA' : 'Analizar con IA'}
            </Button>
          )}
        </div>
      </div>

      {actionError && (
        <div role="alert" className="p-3 bg-rose-50 border border-rose-200 rounded-lg text-xs text-rose-800 flex items-center gap-2 font-sans">
          <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" aria-hidden="true" />
          <span>{actionError}</span>
        </div>
      )}

      {/* Tarjeta de Resumen del Estudio */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-6 shadow-subtle space-y-5 min-w-0">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-4 border-b border-slate-100">
          <div className="flex items-start gap-3.5 sm:gap-4 min-w-0">
            <div className="w-12 h-12 rounded-xl bg-slate-100 border border-slate-200 flex items-center justify-center text-slate-700 shrink-0 shadow-inner">
              <Folder className="w-6 h-6 text-slate-600" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base sm:text-lg font-bold text-slate-900 tracking-tight break-words">
                  {TIPO_EXAMEN_LABELS[estudio.tipo_examen] || estudio.tipo_examen}
                </h2>
                <Badge variant={estadoBadgeVariant} showDot size="sm">
                  {formatEstadoPipeline(estudio.estado_procesamiento)}
                </Badge>
              </div>
              <p className="font-mono text-xs text-slate-500 mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                <span>Estudio #{estudio.id?.slice(0, 8)}</span>
                <span className="text-slate-300">·</span>
                <span>{formatDate(estudio.created_at, true)}</span>
              </p>
            </div>
          </div>
        </div>

        {/* Metadatos clínicos del estudio */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-mono">
          <Link
            to={`/pacientes/${estudio.paciente_id}`}
            className="group p-3 bg-slate-50/80 hover:bg-slate-100/80 rounded-lg border border-slate-200/70 hover:border-slate-300 transition-colors block"
            title="Abrir ficha clínica del paciente"
          >
            <span className="text-[10px] text-slate-500 flex items-center justify-between uppercase font-mono">
              <span>Paciente Vinculado</span>
              <ExternalLink className="w-3 h-3 text-slate-400 group-hover:text-slate-700 transition-colors" />
            </span>
            <span className="text-slate-900 font-semibold truncate block mt-0.5 group-hover:underline">
              H.C. #{estudio.paciente_id?.slice(0, 8)}
            </span>
          </Link>

          <div className="p-3 bg-slate-50/80 rounded-lg border border-slate-100">
            <span className="text-[10px] text-slate-500 block uppercase font-mono">Total Fotografías</span>
            <span className="text-slate-800 font-semibold block mt-0.5">
              {imagenes.length} {imagenes.length === 1 ? 'fotografía registrada' : 'fotografías registradas'}
            </span>
          </div>

          <div className="p-3 bg-slate-50/80 rounded-lg border border-slate-100">
            <span className="text-[10px] text-slate-500 block uppercase font-mono">Estado del Estudio</span>
            <span className="text-slate-800 font-semibold block mt-0.5">
              {formatEstadoPipeline(estudio.estado_procesamiento)}
            </span>
          </div>
        </div>
      </div>

      {/* Monitoreo inline del pipeline de inferencia IA (si está activo o completado) */}
      {inferencia && (
        <EstadoPipeline
          inferencia={inferencia}
          onVerDiagnostico={handleOpenLatestDiagnosis}
          isOpeningDiagnosis={isOpeningDiagnosis}
          onReintentar={handleTriggerAnalysis}
          isRetrying={solicitarAnalisisMutation.isPending}
        />
      )}

      {/* Galería de Fotografías intraorales asociadas */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-6 shadow-subtle space-y-4 min-w-0">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
          <div>
            <h3 className="text-sm font-bold text-slate-900 tracking-tight">
              Fotografías del Estudio ({imagenes.length})
            </h3>
            <p className="text-xs text-slate-500 font-sans mt-0.5">
              Archivo fotográfico intraoral analizado por el modelo
            </p>
          </div>
          <Button
            size="sm"
            variant="outline"
            icon={Plus}
            onClick={() => navigate(`/estudios/${estudioId}/subir-imagen`)}
            className="w-full sm:w-auto"
          >
            Subir Fotografía
          </Button>
        </div>

        {imagenes.length === 0 ? (
          <div className="py-12 text-center text-xs text-slate-400 font-mono">
            <ImageIcon className="w-8 h-8 text-slate-300 mx-auto mb-2" />
            <p>No hay fotografías cargadas en este estudio.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
            {imagenes.map((img) => (
              <div
                key={img.id}
                className="border border-slate-200 rounded-lg overflow-hidden bg-slate-50 flex flex-col"
              >
                <div className="h-40 bg-slate-900 flex items-center justify-center relative overflow-hidden">
                  {img.url && !failedImageIds.has(img.id) ? (
                    <img
                      src={img.url}
                      alt={`Fotografía intraoral ${img.tipo_vista} - ${img.nombre_archivo}`}
                      className="w-full h-full object-cover"
                      onError={() => {
                        setFailedImageIds((prev) => {
                          const next = new Set(prev);
                          next.add(img.id);
                          return next;
                        });
                      }}
                    />
                  ) : (
                    <div className="flex flex-col items-center gap-1.5 text-slate-400 p-2 text-center">
                      <ImageIcon className="w-8 h-8 text-slate-500" />
                      <span className="text-[10px] font-mono">
                        No se pudo cargar la imagen
                      </span>
                    </div>
                  )}
                  <span className="absolute bottom-2 left-2 text-[10px] font-mono text-slate-100 bg-slate-900/80 px-1.5 py-0.5 rounded">
                    {img.tipo_vista}
                  </span>
                </div>
                <div className="p-3 text-xs space-y-2 bg-white flex-1 flex flex-col justify-between">
                  <div>
                    <p className="font-semibold text-slate-900 truncate">
                      {img.nombre_archivo}
                    </p>
                    <p className="text-[10px] font-mono text-slate-400 mt-0.5">
                      {formatDate(img.created_at)}
                    </p>
                  </div>
                  <CalidadBadge calidadSuficiente={img.calidad_suficiente} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
