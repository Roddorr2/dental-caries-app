import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../api/client';

/**
 * Consulta ligera contra GET /api/v1/estado del backend FastAPI.
 * Usa la ruta versionada bajo /api/v1 (en lugar de /health) para evitar
 * bloqueos de falsos positivos por bloqueadores de anuncios (ERR_BLOCKED_BY_CLIENT).
 */
export const useBackendHealth = () => {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['system', 'health'],
    queryFn: async () => {
      return apiClient.get('/estado', {
        timeout: 5000,
      });
    },
    refetchInterval: 30000,
    retry: 0,
    staleTime: 15000,
    refetchOnWindowFocus: true,
  });

  if (isLoading && !data && !isError) {
    return { status: 'checking', label: 'Verificando...', isOnline: null };
  }

  if (isError || data?.status !== 'ok') {
    return { status: 'offline', label: 'Sin conexión', isOnline: false };
  }

  return {
    status: 'online',
    label: 'Operativo',
    version: data?.version,
    isOnline: true,
  };
};
