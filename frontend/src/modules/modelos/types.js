/**
 * @typedef {Object} ModeloML
 * @property {string} id - UUID
 * @property {string} nombre
 * @property {string} version
 * @property {'YOLO'|'SVM'|'RANDOM_FOREST'|'MOBILENET'|'EFFICIENTNET'} tipo
 * @property {number} f1_score
 * @property {number} precision_score
 * @property {number} recall_score
 * @property {boolean} aprobado_produccion
 * @property {string} created_at
 */

/**
 * @typedef {Object} EstadisticasModelo
 * @property {string} modelo_ml_id
 * @property {string} nombre_modelo
 * @property {string} version
 * @property {number} total_diagnosticos
 * @property {number} total_pendientes
 * @property {number} total_validados
 * @property {number} total_rechazados
 * @property {number} total_revisados
 * @property {number} total_segunda_opinion
 * @property {number} tasa_validacion
 * @property {number} tasa_segunda_opinion
 * @property {number|null} confianza_promedio
 * @property {number} total_inferencias
 * @property {number} inferencias_completadas
 * @property {number} inferencias_fallidas
 * @property {number} tasa_exito_inferencias
 * @property {number|null} latencia_promedio_ms
 * @property {number|null} latencia_p95_ms
 */

/**
 * @typedef {Object} MetricasSistema
 * @property {string} generado_en
 * @property {{
 *   pacientes_totales: number,
 *   pacientes_activos: number,
 *   estudios_totales: number,
 *   estudios_pendientes: number,
 *   estudios_en_analisis: number,
 *   estudios_procesados: number,
 *   imagenes_totales: number
 * }} resumen_clinico
 * @property {{
 *   total_generados: number,
 *   total_pendientes: number,
 *   total_en_revision: number,
 *   total_validados: number,
 *   total_rechazados: number,
 *   total_revisados: number,
 *   total_segunda_opinion: number,
 *   tasa_validacion: number,
 *   tasa_segunda_opinion: number,
 *   confianza_promedio: number|null,
 *   tiempo_validacion_promedio_min: number|null
 * }} resumen_diagnosticos
 * @property {{
 *   total_inferencias: number,
 *   completadas: number,
 *   fallidas: number,
 *   en_proceso: number,
 *   pendientes: number,
 *   tasa_exito: number,
 *   latencia_promedio_ms: number|null,
 *   latencia_p95_ms: number|null,
 *   sla_cpu_cumplido: boolean|null,
 *   sla_gpu_cumplido: boolean|null
 * }} rendimiento_ia
 * @property {Record<string, number>} distribucion_confianza
 * @property {Record<string, number>} distribucion_severidad
 * @property {Record<string, number>} distribucion_patologias
 * @property {{
 *   total_eventos_auditoria: number,
 *   odontologos_autorizados: number,
 *   modelos_registrados: number,
 *   modelos_produccion: number
 * }} auditoria
 */
export {};
