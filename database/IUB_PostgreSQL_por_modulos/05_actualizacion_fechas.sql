-- IUB INCIDENCIAS | PostgreSQL 14 o posterior
-- Fuente: ERD_IUB_Incidencias_QR.drawio, version 2.
-- Esquema de destino: public. Ejecutar sobre una base nueva.
-- No contiene DROP, TRUNCATE ni registros de ejemplo.
-- No volver a ejecutar si este modulo ya fue creado.

BEGIN;

-- COMPLEMENTO: mantenimiento automatico de actualizado en las 18 tablas.
-- Ejecutar despues de los cuatro modulos.
CREATE FUNCTION public.fn_iub_actualizar_timestamp()
RETURNS trigger
LANGUAGE plpgsql
AS $func$
BEGIN
    NEW.actualizado := statement_timestamp();
    RETURN NEW;
END;
$func$;

COMMENT ON FUNCTION public.fn_iub_actualizar_timestamp() IS
    'Actualiza la marca temporal de la fila antes de cada UPDATE.';

CREATE TRIGGER trg_usuarios_actualizado
    BEFORE UPDATE ON public.usuarios
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_roles_actualizado
    BEFORE UPDATE ON public.roles
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_modulos_actualizado
    BEFORE UPDATE ON public.modulos
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_usuario_rol_actualizado
    BEFORE UPDATE ON public.usuario_rol
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_moduloxrol_actualizado
    BEFORE UPDATE ON public.moduloxrol
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_edificios_actualizado
    BEFORE UPDATE ON public.edificios
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_ubicaciones_actualizado
    BEFORE UPDATE ON public.ubicaciones
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_qr_ubicacion_actualizado
    BEFORE UPDATE ON public.qr_ubicacion
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_categorias_incidencia_actualizado
    BEFORE UPDATE ON public.categorias_incidencia
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_prioridades_actualizado
    BEFORE UPDATE ON public.prioridades
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_estados_incidencia_actualizado
    BEFORE UPDATE ON public.estados_incidencia
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_incidencias_actualizado
    BEFORE UPDATE ON public.incidencias
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_areas_responsables_actualizado
    BEFORE UPDATE ON public.areas_responsables
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_asignaciones_actualizado
    BEFORE UPDATE ON public.asignaciones
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_historial_incidencia_actualizado
    BEFORE UPDATE ON public.historial_incidencia
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_comentarios_incidencia_actualizado
    BEFORE UPDATE ON public.comentarios_incidencia
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_archivos_adjuntos_actualizado
    BEFORE UPDATE ON public.archivos_adjuntos
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

CREATE TRIGGER trg_apoyos_incidencia_actualizado
    BEFORE UPDATE ON public.apoyos_incidencia
    FOR EACH ROW EXECUTE FUNCTION public.fn_iub_actualizar_timestamp();

COMMIT;
