import React from 'react';
import { ForbiddenPage } from '../pages/ForbiddenPage';

/**
 * RoleGuard.jsx
 * =============
 * Wrapper preparatorio para RBAC (ODONTOLOGO, ADMINISTRADOR, AUDITOR).
 * Mientras `enforce` sea false (sin Auth/RBAC activo), deja pasar la ruta de forma transparente.
 */
export const RoleGuard = ({
  allowedRoles = [],
  userRole = null,
  enforce = false,
  children,
}) => {
  if (!enforce) {
    return children;
  }

  if (!userRole || (allowedRoles.length > 0 && !allowedRoles.includes(userRole))) {
    return <ForbiddenPage />;
  }

  return children;
};
