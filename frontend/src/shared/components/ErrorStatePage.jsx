import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Home,
  RefreshCw,
  ShieldAlert,
  FileQuestion,
  AlertOctagon,
} from 'lucide-react';
import { Button } from './Button';

const VARIANT_CONFIG = {
  403: {
    icon: ShieldAlert,
    badge: 'Acceso restringido',
    iconBg: 'bg-amber-50 border-amber-200 text-amber-700',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
    defaultTitle: 'No tienes acceso a esta sección',
    defaultDescription:
      'Tu perfil actual no cuenta con los permisos necesarios para consultar este contenido.',
  },
  404: {
    icon: FileQuestion,
    badge: 'No disponible',
    iconBg: 'bg-slate-100 border-slate-200 text-slate-700',
    badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    defaultTitle: 'No encontramos lo que buscas',
    defaultDescription:
      'La página o el registro solicitado no existe o ya no está disponible.',
  },
  500: {
    icon: AlertOctagon,
    badge: 'Incidencia temporal',
    iconBg: 'bg-rose-50 border-rose-200 text-rose-700',
    badgeClass: 'bg-rose-50 text-rose-800 border-rose-200',
    defaultTitle: 'No fue posible cargar esta vista',
    defaultDescription:
      'Ocurrió un inconveniente temporal. Intenta nuevamente en unos momentos o regresa al inicio.',
  },
};

/**
 * Plantilla clínica limpia para estados de error (403, 404, incidencia temporal).
 */
export const ErrorStatePage = ({
  code = 404,
  title,
  description,
  primaryLabel = 'Ir a Cola de Revisión',
  primaryTo = '/revision',
  showBackButton = true,
  fallbackBackTo = '/revision',
  onRetry = null,
  fullScreen = false,
}) => {
  const navigate = useNavigate();
  const config = VARIANT_CONFIG[code] || VARIANT_CONFIG[500];
  const Icon = config.icon;
  const showCode = code === 403 || code === 404;

  const handleGoBack = () => {
    if (window.history.length > 2) {
      navigate(-1);
    } else {
      navigate(fallbackBackTo, { replace: true });
    }
  };

  return (
    <div
      className={`w-full flex items-center justify-center p-4 sm:p-6 ${
        fullScreen ? 'min-h-screen bg-slate-50' : 'min-h-[65vh]'
      }`}
    >
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-2xl shadow-card overflow-hidden">
        {/* Franja superior limpia */}
        <div className="px-6 py-3.5 bg-slate-50/90 border-b border-slate-200 flex items-center justify-between gap-3">
          <span
            className={`inline-flex items-center px-2.5 py-0.5 rounded-md border text-xs font-medium ${config.badgeClass}`}
          >
            {config.badge}
          </span>
          <span className="text-xs text-slate-500 font-medium">
            DentalApp
          </span>
        </div>

        {/* Contenido principal */}
        <div className="p-6 sm:p-8 text-center space-y-5">
          <div className="flex flex-col items-center gap-3">
            <div
              className={`w-14 h-14 rounded-2xl border flex items-center justify-center shadow-subtle ${config.iconBg}`}
            >
              <Icon className="w-7 h-7" />
            </div>

            {showCode && (
              <p className="font-mono text-4xl sm:text-5xl font-bold text-slate-900 tracking-tight leading-none">
                {code}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <h1 className="text-base sm:text-lg font-bold text-slate-900 tracking-tight">
              {title || config.defaultTitle}
            </h1>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed max-w-sm mx-auto">
              {description || config.defaultDescription}
            </p>
          </div>

          {/* Acciones de recuperación */}
          <div className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-center gap-2.5 pt-2">
            {showBackButton && (
              <Button
                variant="secondary"
                size="md"
                icon={ArrowLeft}
                onClick={handleGoBack}
              >
                Volver atrás
              </Button>
            )}

            {onRetry ? (
              <Button
                variant="primary"
                size="md"
                icon={RefreshCw}
                onClick={onRetry}
              >
                Reintentar
              </Button>
            ) : (
              <Button
                variant="primary"
                size="md"
                icon={Home}
                onClick={() => navigate(primaryTo)}
              >
                {primaryLabel}
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
