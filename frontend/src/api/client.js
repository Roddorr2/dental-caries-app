import axios from 'axios';

const baseURL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

export const apiClient = axios.create({
  baseURL,
  timeout: 15000,
  headers: {
    Accept: 'application/json',
  },
});

// Interceptor de peticiones para permitir multipart/form-data con boundary automático
apiClient.interceptors.request.use((config) => {
  if (config.data instanceof FormData) {
    if (config.headers) {
      delete config.headers['Content-Type'];
    }
  }
  return config;
});

const TECHNICAL_LEAK_PATTERN =
  /\b(EN_ANALISIS|SUGERIDO_IA|EN_REVISION|PENDIENTE|PROCESADO|MODEL_PATH|YOLO|Traceback|Exception|SQLAlchemy|psycopg2|value_error|Input should|String should)\b|\.env|\.pt\b|srv-[a-z0-9]+/i;

const sanitizeClinicalErrorMessage = (rawMessage, status) => {
  if (status >= 500) {
    return 'Ocurrió un inconveniente temporal en el servidor clínico. Intenta nuevamente en unos momentos.';
  }

  if (typeof rawMessage !== 'string' || !rawMessage.trim()) {
    if (status === 403) {
      return 'No cuentas con permisos suficientes para realizar esta operación.';
    }
    if (status === 404) {
      return 'No se encontró el registro solicitado.';
    }
    if (status === 409) {
      return 'No se pudo completar la operación debido al estado actual del registro. Recarga la página e intenta nuevamente.';
    }
    if (status === 422) {
      return 'Algunos datos ingresados no son válidos. Revisa el formulario e intenta nuevamente.';
    }
    return 'No se pudo completar la solicitud. Intenta nuevamente.';
  }

  const trimmed = rawMessage.trim();
  if (TECHNICAL_LEAK_PATTERN.test(trimmed)) {
    if (status === 422) {
      return 'Algunos datos ingresados no son válidos. Revisa el formulario e intenta nuevamente.';
    }
    if (status === 409) {
      return 'No se pudo completar la operación debido al estado actual del registro. Recarga la página e intenta nuevamente.';
    }
    return 'Ocurrió un inconveniente al procesar tu solicitud. Intenta nuevamente en unos momentos.';
  }

  return trimmed;
};

// Interceptor de respuestas para estandarizar datos y manejar errores clínicos contextualmente
apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    let message = 'No se pudo completar la solicitud en el servidor clínico.';
    let isNetworkError = false;

    if (!error.response) {
      isNetworkError = true;
      message = 'No fue posible conectar con el servidor clínico. Verifica tu conexión a internet e intenta nuevamente.';
    } else {
      const status = error.response.status;
      const detail = error.response.data?.detail;
      if (typeof detail === 'string') {
        message = sanitizeClinicalErrorMessage(detail, status);
      } else if (Array.isArray(detail)) {
        message = sanitizeClinicalErrorMessage('', 422);
      } else {
        message = sanitizeClinicalErrorMessage('', status);
      }
    }

    const clinicalError = new Error(message);
    clinicalError.status = error.response?.status;
    clinicalError.isNetworkError = isNetworkError;
    clinicalError.originalError = error;

    return Promise.reject(clinicalError);
  }
);
