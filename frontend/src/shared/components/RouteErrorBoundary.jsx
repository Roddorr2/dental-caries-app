import React from 'react';
import { isRouteErrorResponse, useRouteError } from 'react-router-dom';
import { ErrorStatePage } from './ErrorStatePage';

/**
 * ErrorBoundary de React Router para capturar errores inesperados sin exponer
 * detalles técnicos al usuario final.
 */
export const RouteErrorBoundary = () => {
  const error = useRouteError();

  if (isRouteErrorResponse(error)) {
    if (error.status === 404) {
      return <ErrorStatePage code={404} fullScreen />;
    }
    if (error.status === 403) {
      return <ErrorStatePage code={403} fullScreen />;
    }
  }

  return (
    <ErrorStatePage
      code={500}
      title="No fue posible mostrar esta vista"
      description="Ocurrió un problema inesperado. Tus datos guardados están seguros; intenta recargar la página."
      onRetry={() => window.location.reload()}
      fullScreen
    />
  );
};
