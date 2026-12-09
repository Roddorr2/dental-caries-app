import { useQuery } from '@tanstack/react-query';
import { modelosApi } from '../../../api/modelos.api';

/**
 * Hook para listar los modelos ML registrados en el sistema
 */
export function useModelosList() {
  return useQuery({
    queryKey: ['modelos'],
    queryFn: () => modelosApi.listar(),
    staleTime: 1000 * 60 * 5, // 5 minutos
  });
}

/**
 * Hook para consultar las métricas dinámicas de producción de un modelo
 */
export function useModeloEstadisticas(modeloId) {
  return useQuery({
    queryKey: ['modelo_estadisticas', modeloId],
    queryFn: () => modelosApi.obtenerEstadisticas(modeloId),
    enabled: !!modeloId,
    staleTime: 1000 * 30, // 30 segundos
  });
}

/**
 * Hook para consultar las métricas globales dinámicas del sistema CDSS
 */
export function useMetricasSistema() {
  return useQuery({
    queryKey: ['metricas_sistema'],
    queryFn: () => modelosApi.obtenerMetricasSistema(),
    staleTime: 1000 * 30, // 30 segundos
  });
}
