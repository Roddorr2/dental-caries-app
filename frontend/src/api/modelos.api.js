import { apiClient } from './client';

/**
 * API Modelos ML y Métricas del Sistema — Bounded Context 4 & 5
 * Endpoints:
 * - GET /modelos/                    → Listar modelos registrados con métricas de entrenamiento
 * - GET /modelos/{id}/estadisticas   → Estadísticas dinámicas de producción de un modelo
 * - GET /metricas/sistema            → Métricas globales dinámicas del sistema CDSS
 */

export const modelosApi = {
  /**
   * Lista todos los modelos de aprendizaje automático registrados
   */
  listar: () => {
    return apiClient.get('/modelos/');
  },

  /**
   * Obtiene estadísticas dinámicas de rendimiento clínico y telemetría para un modelo específico
   * @param {string} modeloId - UUID del modelo
   */
  obtenerEstadisticas: (modeloId) => {
    return apiClient.get(`/modelos/${modeloId}/estadisticas`);
  },

  /**
   * Obtiene métricas globales dinámicas del sistema CDSS
   */
  obtenerMetricasSistema: () => {
    return apiClient.get('/metricas/sistema');
  },
};
