import React from 'react';
import { ErrorStatePage } from '../components/ErrorStatePage';

export const NotFoundPage = ({
  title = 'Página no encontrada',
  description = 'La dirección que intentas abrir no existe o fue movida. Puedes volver a la cola de revisión para continuar.',
}) => {
  return (
    <ErrorStatePage
      code={404}
      title={title}
      description={description}
      primaryLabel="Ir a Cola de Revisión"
      primaryTo="/revision"
    />
  );
};
