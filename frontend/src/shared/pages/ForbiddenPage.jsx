import React from 'react';
import { ErrorStatePage } from '../components/ErrorStatePage';

export const ForbiddenPage = ({
  title = 'Acceso restringido',
  description = 'No tienes permisos para acceder a esta sección. Si necesitas habilitación, contacta al administrador de la clínica.',
}) => {
  return (
    <ErrorStatePage
      code={403}
      title={title}
      description={description}
      primaryLabel="Volver a Estación Clínica"
      primaryTo="/revision"
    />
  );
};
