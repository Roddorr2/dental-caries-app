import { create } from 'zustand';

/**
 * store.js
 * ========
 * Store global exclusivo para estado de UI del cliente (sin autenticación ni sesiones simuladas).
 * Regla de arquitectura: El estado del servidor NUNCA va aquí (va en React Query).
 */

let toastCounter = 0;

export const useStore = create((set, get) => ({
  // Control visual del layout clínico
  sidebarCollapsed: false,
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
  mobileMenuOpen: false,
  toggleMobileMenu: () => set((state) => ({ mobileMenuOpen: !state.mobileMenuOpen })),
  closeMobileMenu: () => set({ mobileMenuOpen: false }),

  // Preferencias visuales del visor fotográfico intraoral
  viewerPreferences: {
    showBoundingBoxes: true,
    showLabels: true,
    invertColors: false, // Inversión de imagen para inspección de contraste
    opacity: 0.9,
  },
  setViewerPreference: (key, value) =>
    set((state) => ({
      viewerPreferences: {
        ...state.viewerPreferences,
        [key]: value,
      },
    })),

  // Sistema global de notificaciones clínicas (Toasts)
  toasts: [],
  addToast: ({ type = 'info', title, message, duration = 4500 }) => {
    const id = `toast-${Date.now()}-${++toastCounter}`;
    set((state) => ({
      toasts: [...state.toasts.slice(-3), { id, type, title, message }],
    }));

    if (duration > 0) {
      setTimeout(() => {
        get().removeToast(id);
      }, duration);
    }

    return id;
  },
  removeToast: (id) =>
    set((state) => ({
      toasts: state.toasts.filter((t) => t.id !== id),
    })),
}));
