import React from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Activity,
  Users,
  FolderOpen,
  Menu,
  ShieldCheck,
  WifiOff,
} from "lucide-react";
import { useStore } from "../app/store";
import { ToastContainer } from "../shared/components/ToastContainer";
import { useBackendHealth } from "../shared/hooks/useBackendHealth";

export const DashboardLayout = () => {
  const {
    sidebarCollapsed,
    toggleSidebar,
  } = useStore();
  const location = useLocation();
  const health = useBackendHealth();

  const navigation = [
    {
      name: "Cola de Revisión",
      shortName: "Revisión",
      to: "/revision",
      icon: Activity,
      description: "Diagnósticos IA pendientes",
    },
    {
      name: "Pacientes",
      shortName: "Pacientes",
      to: "/pacientes",
      icon: Users,
      description: "Historias clínicas y fichas",
    },
    {
      name: "Estudios Fotográficos",
      shortName: "Estudios",
      to: "/estudios",
      icon: FolderOpen,
      description: "Adquisición y archivo de fotos intraorales",
    },
  ];

  const isOffline = health.status === "offline";
  const isChecking = health.status === "checking";

  const statusDotClass = isOffline
    ? "bg-rose-500"
    : isChecking
    ? "bg-amber-400"
    : "bg-emerald-500";

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-slate-50 text-slate-900 font-sans">
      {/* WCAG 2.4.1: Enlace de salto directo al contenido principal */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[60] focus:px-4 focus:py-2 focus:rounded-lg focus:bg-slate-900 focus:text-white focus:text-xs focus:font-semibold focus:shadow-lg"
      >
        Saltar al contenido principal
      </a>

      {/* ======================================================== */}
      {/* 1. Desktop Sidebar (md:flex) */}
      {/* ======================================================== */}
      <aside
        aria-label="Barra lateral de navegación"
        className={`hidden md:flex flex-col border-r border-slate-200 bg-white transition-all duration-150 z-20 shrink-0 ${
          sidebarCollapsed ? "w-16" : "w-64"
        }`}
      >
        {/* Cabecera del sidebar desktop */}
        <div
          className={`flex items-center h-14 border-b border-slate-200 bg-white transition-all ${
            sidebarCollapsed ? "justify-center px-0" : "justify-between px-4"
          }`}
        >
          {!sidebarCollapsed ? (
            <>
              <div className="flex items-center gap-2.5 overflow-hidden">
                <div className="w-8 h-8 rounded-lg bg-slate-900 text-white flex items-center justify-center font-bold text-xs shrink-0 tracking-wider shadow-sm">
                  DA
                </div>
                <div className="truncate">
                  <span className="font-bold text-xs text-slate-900 tracking-tight block">
                    DENTAL APP
                  </span>
                  <span className="font-sans text-[10px] text-slate-500 uppercase tracking-wider block font-medium">
                    CDSS Clínico
                  </span>
                </div>
              </div>
              <button
                type="button"
                onClick={toggleSidebar}
                aria-expanded={!sidebarCollapsed}
                className="p-1.5 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition-colors"
                title="Colapsar menú"
                aria-label="Colapsar barra lateral"
              >
                <Menu className="w-4 h-4" aria-hidden="true" />
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={toggleSidebar}
              aria-expanded={!sidebarCollapsed}
              className="w-10 h-10 rounded-lg flex items-center justify-center text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors"
              title="Expandir menú"
              aria-label="Expandir barra lateral"
            >
              <Menu className="w-5 h-5" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Lista de navegación principal desktop */}
        <nav aria-label="Navegación principal" className="flex-1 px-2 py-3 space-y-1.5 overflow-y-auto">
          {navigation.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  sidebarCollapsed
                    ? `w-10 h-10 mx-auto flex items-center justify-center rounded-lg transition-colors ${
                        isActive
                          ? "bg-slate-900 text-white shadow-sm"
                          : "text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                      }`
                    : `flex items-center gap-3 px-3 py-2 text-xs font-medium rounded-lg transition-colors ${
                        isActive
                          ? "bg-slate-900 text-white shadow-sm"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      }`
                }
                title={item.name}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!sidebarCollapsed && (
                  <span className="truncate">{item.name}</span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Footer del sidebar desktop: Estado CDSS real y Auditoría Técnica */}
        <div
          className={`border-t border-slate-200 bg-slate-50/70 transition-all ${
            sidebarCollapsed
              ? "p-2 flex flex-col items-center justify-center"
              : "p-3 space-y-2"
          }`}
        >
          {!sidebarCollapsed ? (
            <div className="space-y-2">
              <div className="flex items-start gap-2 px-1">
                <span className="relative flex h-2 w-2 mt-1 shrink-0">
                  {health.status === "online" && (
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  )}
                  <span className={`relative inline-flex rounded-full h-2 w-2 ${statusDotClass}`}></span>
                </span>
                <div className="min-w-0">
                  <p
                    className={`text-[11px] font-semibold leading-tight ${
                      isOffline ? "text-rose-700" : "text-slate-800"
                    }`}
                  >
                    Motor CDSS: {health.label}
                  </p>
                  <p className="text-[10px] font-sans text-slate-500 leading-tight mt-0.5">
                    Protocolo: Caries Coronal (OMS CPO-D / ceo-d)
                  </p>
                </div>
              </div>

              {/* Enlace secundario discreto de auditoría y gobernanza médica */}
              <div className="pt-1.5 border-t border-slate-200/60">
                <NavLink
                  to="/admin/auditoria-modelo"
                  className={({ isActive }) =>
                    `flex items-center gap-1.5 text-[10px] font-mono px-1.5 py-1.5 rounded-md transition-colors ${
                      isActive
                        ? "text-slate-900 font-semibold bg-slate-200/70"
                        : "text-slate-500 hover:text-slate-800 hover:bg-slate-100"
                    }`
                  }
                  title="Auditoría técnica de modelos y métricas SaMD"
                >
                  <ShieldCheck className="w-3.5 h-3.5 shrink-0 text-slate-500" />
                  <span className="truncate">Auditoría del Modelo CDSS</span>
                </NavLink>
              </div>
            </div>
          ) : (
            <NavLink
              to="/admin/auditoria-modelo"
              title={`Motor CDSS: ${health.label} | Clic para Auditoría Técnica`}
              className="w-10 h-10 rounded-lg flex items-center justify-center hover:bg-slate-200/70 transition-colors relative text-slate-600 hover:text-slate-900"
            >
              <ShieldCheck className="w-5 h-5 text-slate-600" />
              <span className="absolute top-2 right-2 flex h-2 w-2">
                {health.status === "online" && (
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                )}
                <span className={`relative inline-flex rounded-full h-2 w-2 ${statusDotClass}`}></span>
              </span>
            </NavLink>
          )}
        </div>
      </aside>

      {/* ======================================================== */}
      {/* 2. Main Workspace Area */}
      {/* ======================================================== */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden relative">
        {/* Cabecera superior clínica responsiva */}
        <header className="h-14 bg-white border-b border-slate-200 px-3.5 sm:px-6 flex items-center justify-between shrink-0 z-10">
          <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
            {/* Logo en mobile */}
            <div className="w-8 h-8 rounded-lg bg-slate-900 text-white flex md:hidden items-center justify-center font-bold text-xs shrink-0 tracking-wider shadow-sm">
              DA
            </div>

            <div className="min-w-0">
              <h1 className="text-xs sm:text-sm font-semibold text-slate-900 tracking-tight truncate">
                <span className="sm:hidden">DentalApp CDSS</span>
                <span className="hidden sm:inline">Sistema de Apoyo al Diagnóstico Odontológico</span>
              </h1>
              <p className="hidden md:block text-[11px] text-slate-500 font-sans truncate">
                Fotografía Clínica Intraoral &amp; Detección con IA
              </p>
            </div>
          </div>

          {/* Indicador de salud real del servicio clínico */}
          <div className="flex items-center gap-2 shrink-0">
            {/* Acceso discreto a auditoría en mobile */}
            <NavLink
              to="/admin/auditoria-modelo"
              className={({ isActive }) =>
                `md:hidden p-1.5 rounded-lg border transition-colors ${
                  isActive
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-slate-50 text-slate-600 border-slate-200 hover:text-slate-900"
                }`
              }
              title="Auditoría del Modelo CDSS"
              aria-label="Auditoría del Modelo CDSS"
            >
              <ShieldCheck className="w-4 h-4" />
            </NavLink>

            {/* Indicador desktop */}
            <div
              role="status"
              aria-live="polite"
              className={`hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-[11px] font-mono ${
                isOffline
                  ? "bg-rose-50 border-rose-200 text-rose-800"
                  : isChecking
                  ? "bg-amber-50 border-amber-200 text-amber-800"
                  : "bg-slate-100 border-slate-200 text-slate-700"
              }`}
              title={
                isOffline
                  ? "No fue posible conectar con el servicio clínico"
                  : "Servicio clínico operativo"
              }
            >
              {isOffline ? (
                <WifiOff className="w-3.5 h-3.5 text-rose-600" aria-hidden="true" />
              ) : (
                <span className={`w-2 h-2 rounded-full ${statusDotClass}`} aria-hidden="true" />
              )}
              <span>
                {isOffline ? "Servidor Desconectado" : isChecking ? "Conectando..." : "Estación Clínica"}
              </span>
            </div>

            {/* Indicador mobile compacto */}
            <div
              role="status"
              aria-live="polite"
              className={`flex sm:hidden items-center gap-1 px-2 py-1 rounded-md border text-[10px] font-mono ${
                isOffline
                  ? "bg-rose-50 border-rose-200 text-rose-800"
                  : isChecking
                  ? "bg-amber-50 border-amber-200 text-amber-800"
                  : "bg-emerald-50 border-emerald-200 text-emerald-800"
              }`}
              title={`Estado del servidor: ${health.label}`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${statusDotClass}`} aria-hidden="true" />
              <span className="font-semibold">
                {isOffline ? "OFFLINE" : isChecking ? "..." : "ONLINE"}
              </span>
            </div>
          </div>
        </header>

        {/* Canvas de trabajo médico responsivo */}
        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 overflow-y-auto overflow-x-hidden bg-slate-50 p-3 sm:p-5 md:p-6 pb-20 md:pb-6 max-w-full focus:outline-none"
        >
          <Outlet />
        </main>

        {/* ======================================================== */}
        {/* 3. Mobile Bottom Navigation Bar (md:hidden) */}
        {/* ======================================================== */}
        <nav
          aria-label="Navegación inferior móvil"
          className="md:hidden fixed bottom-0 left-0 right-0 h-16 bg-white/95 backdrop-blur-md border-t border-slate-200 z-30 flex items-center justify-around px-1 shadow-[0_-2px_12px_rgba(0,0,0,0.06)]"
        >
          {navigation.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname.startsWith(item.to);
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={`flex-1 flex flex-col items-center justify-center py-1 px-1 rounded-lg transition-colors select-none ${
                  isActive
                    ? "text-slate-900 font-semibold"
                    : "text-slate-500 hover:text-slate-700 active:text-slate-900 font-normal"
                }`}
              >
                <div
                  className={`relative p-1 rounded-full transition-all ${
                    isActive ? "bg-slate-900 text-white scale-105 shadow-sm" : ""
                  }`}
                >
                  <Icon className="w-4 h-4" />
                </div>
                <span className="text-[10px] tracking-tight mt-0.5 truncate max-w-[70px]">
                  {item.shortName}
                </span>
              </NavLink>
            );
          })}
        </nav>

        {/* Contenedor global de notificaciones clínicas */}
        <ToastContainer />
      </div>
    </div>
  );
};
