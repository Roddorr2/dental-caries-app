import React, { useId, useState } from 'react';
import { Button } from '../../../shared/components/Button';
import { AlertCircle } from 'lucide-react';

export const PacienteForm = ({ onSubmit, isLoading = false, onCancel = null }) => {
  const formId = useId();
  const [formData, setFormData] = useState({
    dni: '',
    nombres: '',
    apellidos: '',
    fecha_nacimiento: '',
    sexo: 'M',
    telefono: '',
    email: '',
  });

  const [errors, setErrors] = useState({});

  const validate = () => {
    const newErrors = {};
    if (!/^\d{8}$/.test(formData.dni.trim())) {
      newErrors.dni = 'El DNI debe tener exactamente 8 dígitos numéricos.';
    }
    if (!formData.nombres.trim()) {
      newErrors.nombres = 'El nombre es obligatorio.';
    }
    if (!formData.apellidos.trim()) {
      newErrors.apellidos = 'Los apellidos son obligatorios.';
    }
    if (!formData.fecha_nacimiento) {
      newErrors.fecha_nacimiento = 'La fecha de nacimiento es requerida.';
    }
    if (!formData.telefono.trim()) {
      newErrors.telefono = 'El teléfono de contacto es obligatorio.';
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email.trim())) {
      newErrors.email = 'Ingrese un correo electrónico válido.';
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: null }));
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (validate()) {
      onSubmit(formData);
    }
  };

  const fieldId = (name) => `${formId}-${name}`;
  const errorId = (name) => `${formId}-${name}-error`;

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 sm:gap-4">
        {/* DNI */}
        <div>
          <label
            htmlFor={fieldId('dni')}
            className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
          >
            DNI (8 dígitos) <span aria-hidden="true">*</span>
          </label>
          <input
            id={fieldId('dni')}
            type="text"
            inputMode="numeric"
            name="dni"
            value={formData.dni}
            onChange={handleChange}
            maxLength={8}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.dni)}
            aria-describedby={errors.dni ? errorId('dni') : undefined}
            placeholder="72849102"
            className={`w-full h-10 px-3 text-base sm:text-sm font-mono border rounded-lg focus:outline-none focus:ring-1 ${
              errors.dni
                ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
                : 'border-slate-300 focus:ring-slate-900 bg-white'
            }`}
          />
          {errors.dni && (
            <p id={errorId('dni')} role="alert" className="mt-1 text-xs text-rose-700 flex items-center gap-1 font-sans">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" /> {errors.dni}
            </p>
          )}
        </div>

        {/* Sexo Biológico */}
        <div>
          <label
            htmlFor={fieldId('sexo')}
            className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
          >
            Sexo Biológico <span aria-hidden="true">*</span>
          </label>
          <select
            id={fieldId('sexo')}
            name="sexo"
            value={formData.sexo}
            onChange={handleChange}
            required
            aria-required="true"
            className="w-full h-10 px-3 text-base sm:text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-slate-900 bg-white"
          >
            <option value="M">Masculino</option>
            <option value="F">Femenino</option>
            <option value="OTRO">Otro</option>
          </select>
        </div>

        {/* Nombres */}
        <div>
          <label
            htmlFor={fieldId('nombres')}
            className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
          >
            Nombres <span aria-hidden="true">*</span>
          </label>
          <input
            id={fieldId('nombres')}
            type="text"
            name="nombres"
            value={formData.nombres}
            onChange={handleChange}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.nombres)}
            aria-describedby={errors.nombres ? errorId('nombres') : undefined}
            placeholder="Juan Alberto"
            className={`w-full h-10 px-3 text-base sm:text-sm border rounded-lg focus:outline-none focus:ring-1 ${
              errors.nombres
                ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
                : 'border-slate-300 focus:ring-slate-900 bg-white'
            }`}
          />
          {errors.nombres && (
            <p id={errorId('nombres')} role="alert" className="mt-1 text-xs text-rose-700 flex items-center gap-1">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" /> {errors.nombres}
            </p>
          )}
        </div>

        {/* Apellidos */}
        <div>
          <label
            htmlFor={fieldId('apellidos')}
            className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
          >
            Apellidos <span aria-hidden="true">*</span>
          </label>
          <input
            id={fieldId('apellidos')}
            type="text"
            name="apellidos"
            value={formData.apellidos}
            onChange={handleChange}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.apellidos)}
            aria-describedby={errors.apellidos ? errorId('apellidos') : undefined}
            placeholder="Pérez Vargas"
            className={`w-full h-10 px-3 text-base sm:text-sm border rounded-lg focus:outline-none focus:ring-1 ${
              errors.apellidos
                ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
                : 'border-slate-300 focus:ring-slate-900 bg-white'
            }`}
          />
          {errors.apellidos && (
            <p id={errorId('apellidos')} role="alert" className="mt-1 text-xs text-rose-700 flex items-center gap-1">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" /> {errors.apellidos}
            </p>
          )}
        </div>

        {/* Fecha de Nacimiento */}
        <div>
          <label
            htmlFor={fieldId('fecha_nacimiento')}
            className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
          >
            Fecha de Nacimiento <span aria-hidden="true">*</span>
          </label>
          <input
            id={fieldId('fecha_nacimiento')}
            type="date"
            name="fecha_nacimiento"
            value={formData.fecha_nacimiento}
            onChange={handleChange}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.fecha_nacimiento)}
            aria-describedby={errors.fecha_nacimiento ? errorId('fecha_nacimiento') : undefined}
            max={new Date().toISOString().split('T')[0]}
            className={`w-full h-10 px-3 text-base sm:text-sm font-mono border rounded-lg focus:outline-none focus:ring-1 ${
              errors.fecha_nacimiento
                ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
                : 'border-slate-300 focus:ring-slate-900 bg-white'
            }`}
          />
          {errors.fecha_nacimiento && (
            <p id={errorId('fecha_nacimiento')} role="alert" className="mt-1 text-xs text-rose-700 flex items-center gap-1">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" /> {errors.fecha_nacimiento}
            </p>
          )}
        </div>

        {/* Teléfono */}
        <div>
          <label
            htmlFor={fieldId('telefono')}
            className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
          >
            Teléfono de Contacto <span aria-hidden="true">*</span>
          </label>
          <input
            id={fieldId('telefono')}
            type="tel"
            name="telefono"
            value={formData.telefono}
            onChange={handleChange}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.telefono)}
            aria-describedby={errors.telefono ? errorId('telefono') : undefined}
            placeholder="987654321"
            className={`w-full h-10 px-3 text-base sm:text-sm font-mono border rounded-lg focus:outline-none focus:ring-1 ${
              errors.telefono
                ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
                : 'border-slate-300 focus:ring-slate-900 bg-white'
            }`}
          />
          {errors.telefono && (
            <p id={errorId('telefono')} role="alert" className="mt-1 text-xs text-rose-700 flex items-center gap-1">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" /> {errors.telefono}
            </p>
          )}
        </div>
      </div>

      {/* Correo Electrónico */}
      <div>
        <label
          htmlFor={fieldId('email')}
          className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1"
        >
          Correo Electrónico <span aria-hidden="true">*</span>
        </label>
        <input
          id={fieldId('email')}
          type="email"
          name="email"
          value={formData.email}
          onChange={handleChange}
          required
          aria-required="true"
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? errorId('email') : undefined}
          placeholder="paciente@correo.pe"
          className={`w-full h-10 px-3 text-base sm:text-sm border rounded-lg focus:outline-none focus:ring-1 ${
            errors.email
              ? 'border-rose-400 focus:ring-rose-500 bg-rose-50/30'
              : 'border-slate-300 focus:ring-slate-900 bg-white'
          }`}
        />
        {errors.email && (
          <p id={errorId('email')} role="alert" className="mt-1 text-xs text-rose-700 flex items-center gap-1">
            <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" /> {errors.email}
          </p>
        )}
      </div>

      {/* Acciones */}
      <div className="pt-4 border-t border-slate-200 flex flex-col-reverse sm:flex-row sm:items-center sm:justify-end gap-2.5">
        {onCancel && (
          <Button variant="secondary" onClick={onCancel} type="button" className="w-full sm:w-auto">
            Cancelar
          </Button>
        )}
        <Button variant="primary" type="submit" isLoading={isLoading} className="w-full sm:w-auto">
          Registrar Paciente
        </Button>
      </div>
    </form>
  );
};
