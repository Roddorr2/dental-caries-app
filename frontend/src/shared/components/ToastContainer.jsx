import React from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';
import { useStore } from '../../app/store';

const TOAST_STYLES = {
  success: {
    wrapper: 'bg-white border-emerald-200 text-slate-900',
    accent: 'bg-emerald-500',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
  },
  error: {
    wrapper: 'bg-white border-rose-200 text-slate-900',
    accent: 'bg-rose-500',
    icon: AlertCircle,
    iconColor: 'text-rose-600',
  },
  info: {
    wrapper: 'bg-white border-slate-200 text-slate-900',
    accent: 'bg-slate-800',
    icon: Info,
    iconColor: 'text-slate-700',
  },
};

export const ToastContainer = () => {
  const toasts = useStore((s) => s.toasts);
  const removeToast = useStore((s) => s.removeToast);

  if (!toasts || toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      aria-atomic="false"
      className="fixed bottom-20 md:bottom-5 right-3 sm:right-5 z-50 flex flex-col gap-2 w-[calc(100vw-1.5rem)] sm:w-80 max-w-sm pointer-events-none"
    >
      {toasts.map((toast) => {
        const style = TOAST_STYLES[toast.type] || TOAST_STYLES.info;
        const Icon = style.icon;

        return (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto relative overflow-hidden flex items-start gap-3 p-3.5 pl-4 rounded-xl border shadow-lg transition-all ${style.wrapper}`}
          >
            <span className={`absolute left-0 top-0 bottom-0 w-1 ${style.accent}`} aria-hidden="true" />
            <Icon className={`w-4 h-4 mt-0.5 shrink-0 ${style.iconColor}`} />

            <div className="min-w-0 flex-1 space-y-0.5">
              {toast.title && (
                <p className="text-xs font-semibold text-slate-900 leading-snug">
                  {toast.title}
                </p>
              )}
              {toast.message && (
                <p className="text-xs text-slate-600 leading-relaxed">
                  {toast.message}
                </p>
              )}
            </div>

            <button
              type="button"
              onClick={() => removeToast(toast.id)}
              className="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors shrink-0 -mr-1 -mt-0.5"
              aria-label="Cerrar notificación"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
