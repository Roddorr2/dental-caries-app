import { useQuery } from '@tanstack/react-query';
import axios from 'axios';

const resolveHealthUrl = () => {
  const apiBase = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';
  return apiBase.replace(/\/api\/v1\/?$/, '') + '/health';
};

/**
 * Consulta real y ligera contra GET /health del backend FastAPI.
 * Permite reflejar el estado real del servicio CDSS en la interfaz clínica.
 */
export const useBackendHealth = () => {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['system', 'health'],
    queryFn: async () => {
      const response = await axios.get(resolveHealthUrl(), {
        timeout: 4000,
        headers: { Accept: 'application/json' },
      });
      return response.data;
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
