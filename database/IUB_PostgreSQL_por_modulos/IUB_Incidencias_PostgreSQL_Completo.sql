-- IUB INCIDENCIAS | PostgreSQL 14 o posterior
-- Fuente: ERD_IUB_Incidencias_QR.drawio, version 2.
-- Esquema de destino: public. Ejecutar sobre una base nueva.
-- No contiene DROP, TRUNCATE ni registros de ejemplo.
-- No volver a ejecutar si este modulo ya fue creado.
-- ALTERNATIVA: este archivo ejecuta los cuatro modulos y el complemento 05.
-- No ejecutar ademas los archivos 01 a 05 sobre la misma base.

BEGIN;

-- MODULO: Usuarios y permisos

-- Este es el primer modulo. Los demas deben ejecutarse en orden numerico.

CREATE TABLE public.usuarios (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    correo varchar(254) NOT NULL,
    nombres varchar(100) NOT NULL,
    apellidos varchar(100) NOT NULL,
    contrasena_hash varchar(255) NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_usuarios PRIMARY KEY (id),
    CONSTRAINT uq_usuarios_public_id UNIQUE (public_id)
);

COMMENT ON TABLE public.usuarios IS 'Correo único sin distinguir mayúsculas.';

COMMENT ON COLUMN public.usuarios.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

-- Conserva varchar(254); el indice aplica la unicidad sin distinguir mayusculas.
CREATE UNIQUE INDEX uq_usuarios_correo_ci ON public.usuarios (lower(correo));

CREATE TABLE public.roles (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(40) NOT NULL,
    nombre varchar(80) NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_roles PRIMARY KEY (id),
    CONSTRAINT uq_roles_public_id UNIQUE (public_id),
    CONSTRAINT uq_roles_codigo UNIQUE (codigo)
);

COMMENT ON COLUMN public.roles.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.modulos (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(50) NOT NULL,
    nombre varchar(80) NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_modulos PRIMARY KEY (id),
    CONSTRAINT uq_modulos_public_id UNIQUE (public_id),
    CONSTRAINT uq_modulos_codigo UNIQUE (codigo)
);

COMMENT ON COLUMN public.modulos.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.usuario_rol (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id bigint NOT NULL,
    rol_id bigint NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_usuario_rol PRIMARY KEY (id),
    CONSTRAINT uq_usuario_rol_public_id UNIQUE (public_id),
    CONSTRAINT uq_usuario_rol_usuario_id_rol_id UNIQUE (usuario_id, rol_id),
    -- R03: relacion del diagrama.
    CONSTRAINT fk_r03_usuario_rol_rol_id
        FOREIGN KEY (rol_id)
        REFERENCES public.roles (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R04: relacion del diagrama.
    CONSTRAINT fk_r04_usuario_rol_usuario_id
        FOREIGN KEY (usuario_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.usuario_rol IS 'UQ (usuario_id, rol_id)';

COMMENT ON COLUMN public.usuario_rol.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_usuario_rol_rol_id ON public.usuario_rol (rol_id);

CREATE TABLE public.moduloxrol (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    rol_id bigint NOT NULL,
    modulo_id bigint NOT NULL,
    puede_leer boolean DEFAULT FALSE NOT NULL,
    puede_crear boolean DEFAULT FALSE NOT NULL,
    puede_editar boolean DEFAULT FALSE NOT NULL,
    puede_eliminar boolean DEFAULT FALSE NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_moduloxrol PRIMARY KEY (id),
    CONSTRAINT uq_moduloxrol_public_id UNIQUE (public_id),
    CONSTRAINT uq_moduloxrol_rol_id_modulo_id UNIQUE (rol_id, modulo_id),
    -- R01: relacion del diagrama.
    CONSTRAINT fk_r01_moduloxrol_modulo_id
        FOREIGN KEY (modulo_id)
        REFERENCES public.modulos (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R02: relacion del diagrama.
    CONSTRAINT fk_r02_moduloxrol_rol_id
        FOREIGN KEY (rol_id)
        REFERENCES public.roles (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.moduloxrol IS 'UQ (rol_id, modulo_id)';

COMMENT ON COLUMN public.moduloxrol.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_moduloxrol_modulo_id ON public.moduloxrol (modulo_id);


-- MODULO: Registro de incidencias, ubicaciones y QR

-- Requiere los modulos numericamente anteriores en la misma base de datos.

CREATE TABLE public.edificios (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(30) NOT NULL,
    nombre varchar(100) NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_edificios PRIMARY KEY (id),
    CONSTRAINT uq_edificios_public_id UNIQUE (public_id),
    CONSTRAINT uq_edificios_codigo UNIQUE (codigo)
);

COMMENT ON COLUMN public.edificios.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.ubicaciones (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    edificio_id bigint NOT NULL,
    codigo varchar(30) NOT NULL,
    nombre varchar(100) NOT NULL,
    piso varchar(20) NOT NULL,
    tipo varchar(40) NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_ubicaciones PRIMARY KEY (id),
    CONSTRAINT uq_ubicaciones_public_id UNIQUE (public_id),
    CONSTRAINT uq_ubicaciones_edificio_id_codigo UNIQUE (edificio_id, codigo),
    -- R05: relacion del diagrama.
    CONSTRAINT fk_r05_ubicaciones_edificio_id
        FOREIGN KEY (edificio_id)
        REFERENCES public.edificios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.ubicaciones IS 'UQ (edificio_id, codigo)';

COMMENT ON COLUMN public.ubicaciones.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.qr_ubicacion (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    ubicacion_id bigint NOT NULL,
    creado_por_id bigint NOT NULL,
    etiqueta varchar(100) NOT NULL,
    vence_en timestamptz NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_qr_ubicacion PRIMARY KEY (id),
    CONSTRAINT uq_qr_ubicacion_public_id UNIQUE (public_id),
    CONSTRAINT uq_qr_ubicacion_id_ubicacion_id UNIQUE (id, ubicacion_id),
    CONSTRAINT ck_qr_vencimiento CHECK (vence_en IS NULL OR vence_en > creado),
    -- R06: relacion del diagrama.
    CONSTRAINT fk_r06_qr_ubicacion_ubicacion_id
        FOREIGN KEY (ubicacion_id)
        REFERENCES public.ubicaciones (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R07: relacion del diagrama.
    CONSTRAINT fk_r07_qr_ubicacion_creado_por_id
        FOREIGN KEY (creado_por_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.qr_ubicacion IS 'public_id identifica el QR en la URL.
UQ (id, ubicacion_id): valida la FK compuesta.';

COMMENT ON COLUMN public.qr_ubicacion.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_qr_ubicacion_ubicacion_id ON public.qr_ubicacion (ubicacion_id);

CREATE INDEX ix_qr_ubicacion_creado_por_id ON public.qr_ubicacion (creado_por_id);

CREATE TABLE public.categorias_incidencia (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(40) NOT NULL,
    nombre varchar(80) NOT NULL,
    descripcion text NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_categorias_incidencia PRIMARY KEY (id),
    CONSTRAINT uq_categorias_incidencia_public_id UNIQUE (public_id),
    CONSTRAINT uq_categorias_incidencia_codigo UNIQUE (codigo)
);

COMMENT ON COLUMN public.categorias_incidencia.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.prioridades (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(30) NOT NULL,
    nombre varchar(50) NOT NULL,
    nivel smallint NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_prioridades PRIMARY KEY (id),
    CONSTRAINT uq_prioridades_public_id UNIQUE (public_id),
    CONSTRAINT uq_prioridades_codigo UNIQUE (codigo),
    CONSTRAINT uq_prioridades_nivel UNIQUE (nivel),
    CONSTRAINT ck_prioridades_nivel_positivo CHECK (nivel > 0)
);

COMMENT ON COLUMN public.prioridades.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.estados_incidencia (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(30) NOT NULL,
    nombre varchar(50) NOT NULL,
    orden smallint NOT NULL,
    es_final boolean DEFAULT FALSE NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_estados_incidencia PRIMARY KEY (id),
    CONSTRAINT uq_estados_incidencia_public_id UNIQUE (public_id),
    CONSTRAINT uq_estados_incidencia_codigo UNIQUE (codigo)
);

COMMENT ON COLUMN public.estados_incidencia.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.incidencias (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    folio varchar(30) NOT NULL,
    reportado_por_id bigint NOT NULL,
    ubicacion_id bigint NOT NULL,
    qr_id bigint NULL,
    categoria_id bigint NOT NULL,
    prioridad_id bigint NOT NULL,
    estado_incidencia_id bigint NOT NULL,
    duplicada_de_id bigint NULL,
    titulo varchar(160) NOT NULL,
    descripcion text NOT NULL,
    resuelta_en timestamptz NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_incidencias PRIMARY KEY (id),
    CONSTRAINT uq_incidencias_public_id UNIQUE (public_id),
    CONSTRAINT uq_incidencias_folio UNIQUE (folio),
    CONSTRAINT ck_incidencias_no_autoduplicado CHECK (duplicada_de_id IS NULL OR duplicada_de_id <> id),
    CONSTRAINT ck_incidencias_fecha_resolucion CHECK (resuelta_en IS NULL OR resuelta_en >= creado),
    -- R08: relacion del diagrama.
    CONSTRAINT fk_r08_incidencias_reportado_por_id
        FOREIGN KEY (reportado_por_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R09: relacion del diagrama.
    CONSTRAINT fk_r09_incidencias_ubicacion_id
        FOREIGN KEY (ubicacion_id)
        REFERENCES public.ubicaciones (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R10: relacion del diagrama.
    CONSTRAINT fk_r10_incidencias_qr_id
        FOREIGN KEY (qr_id, ubicacion_id)
        REFERENCES public.qr_ubicacion (id, ubicacion_id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R11: relacion del diagrama.
    CONSTRAINT fk_r11_incidencias_categoria_id
        FOREIGN KEY (categoria_id)
        REFERENCES public.categorias_incidencia (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R12: relacion del diagrama.
    CONSTRAINT fk_r12_incidencias_prioridad_id
        FOREIGN KEY (prioridad_id)
        REFERENCES public.prioridades (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R13: relacion del diagrama.
    CONSTRAINT fk_r13_incidencias_estado_incidencia_id
        FOREIGN KEY (estado_incidencia_id)
        REFERENCES public.estados_incidencia (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R14: relacion del diagrama.
    CONSTRAINT fk_r14_incidencias_duplicada_de_id
        FOREIGN KEY (duplicada_de_id)
        REFERENCES public.incidencias (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.incidencias IS 'FK (qr_id, ubicacion_id) → qr_ubicacion
Reportante y ubicación siempre obligatorios.';

COMMENT ON COLUMN public.incidencias.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_incidencias_reportado_por_id ON public.incidencias (reportado_por_id);

CREATE INDEX ix_incidencias_ubicacion_id ON public.incidencias (ubicacion_id);

CREATE INDEX ix_incidencias_qr_id_ubicacion_id ON public.incidencias (qr_id, ubicacion_id);

CREATE INDEX ix_incidencias_categoria_id ON public.incidencias (categoria_id);

CREATE INDEX ix_incidencias_prioridad_id ON public.incidencias (prioridad_id);

CREATE INDEX ix_incidencias_estado_incidencia_id ON public.incidencias (estado_incidencia_id);

CREATE INDEX ix_incidencias_duplicada_de_id ON public.incidencias (duplicada_de_id);

COMMENT ON COLUMN public.incidencias.reportado_por_id IS 'Usuario registrado obligatorio. La API debe obtenerlo de la sesion autenticada y validar que este activo.';
COMMENT ON COLUMN public.incidencias.qr_id IS 'Opcional. Con QR, la FK compuesta exige que el codigo pertenezca a ubicacion_id. Sin QR, usar NULL.';
COMMENT ON COLUMN public.incidencias.duplicada_de_id IS 'Referencia al reporte principal confirmado. El CHECK evita autorreferencia; la aplicacion debe evitar ciclos indirectos.';


-- MODULO: Asignaciones y seguimiento

-- Requiere los modulos numericamente anteriores en la misma base de datos.

CREATE TABLE public.areas_responsables (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo varchar(40) NOT NULL,
    nombre varchar(100) NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_areas_responsables PRIMARY KEY (id),
    CONSTRAINT uq_areas_responsables_public_id UNIQUE (public_id),
    CONSTRAINT uq_areas_responsables_codigo UNIQUE (codigo)
);

COMMENT ON COLUMN public.areas_responsables.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE TABLE public.asignaciones (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    incidencia_id bigint NOT NULL,
    area_id bigint NOT NULL,
    responsable_id bigint NULL,
    asignado_por_id bigint NOT NULL,
    asignado_en timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    finalizado_en timestamptz NULL,
    observaciones text NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_asignaciones PRIMARY KEY (id),
    CONSTRAINT uq_asignaciones_public_id UNIQUE (public_id),
    CONSTRAINT ck_asignaciones_fechas CHECK (finalizado_en IS NULL OR finalizado_en >= asignado_en),
    -- R15: relacion del diagrama.
    CONSTRAINT fk_r15_asignaciones_incidencia_id
        FOREIGN KEY (incidencia_id)
        REFERENCES public.incidencias (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R16: relacion del diagrama.
    CONSTRAINT fk_r16_asignaciones_area_id
        FOREIGN KEY (area_id)
        REFERENCES public.areas_responsables (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R17: relacion del diagrama.
    CONSTRAINT fk_r17_asignaciones_responsable_id
        FOREIGN KEY (responsable_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R18: relacion del diagrama.
    CONSTRAINT fk_r18_asignaciones_asignado_por_id
        FOREIGN KEY (asignado_por_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.asignaciones IS 'Una asignación vigente por incidencia.
Reasignar: cerrar la anterior y crear otra.';

COMMENT ON COLUMN public.asignaciones.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_asignaciones_incidencia_id ON public.asignaciones (incidencia_id);

CREATE INDEX ix_asignaciones_area_id ON public.asignaciones (area_id);

CREATE INDEX ix_asignaciones_responsable_id ON public.asignaciones (responsable_id);

CREATE INDEX ix_asignaciones_asignado_por_id ON public.asignaciones (asignado_por_id);

-- Como indica el diagrama: una sola asignacion activa y sin finalizar por incidencia.
CREATE UNIQUE INDEX uq_asignaciones_vigente
    ON public.asignaciones (incidencia_id)
    WHERE finalizado_en IS NULL AND estado = TRUE;

CREATE TABLE public.historial_incidencia (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    incidencia_id bigint NOT NULL,
    cambiado_por_id bigint NOT NULL,
    estado_anterior_id bigint NULL,
    estado_nuevo_id bigint NOT NULL,
    observacion text NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_historial_incidencia PRIMARY KEY (id),
    CONSTRAINT uq_historial_incidencia_public_id UNIQUE (public_id),
    CONSTRAINT ck_historial_cambio_estado CHECK (estado_anterior_id IS NULL OR estado_anterior_id <> estado_nuevo_id),
    -- R19: relacion del diagrama.
    CONSTRAINT fk_r19_historial_incidencia_incidencia_id
        FOREIGN KEY (incidencia_id)
        REFERENCES public.incidencias (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R20: relacion del diagrama.
    CONSTRAINT fk_r20_historial_incidencia_cambiado_por_id
        FOREIGN KEY (cambiado_por_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R21: relacion del diagrama.
    CONSTRAINT fk_r21_historial_incidencia_estado_anterior_id
        FOREIGN KEY (estado_anterior_id)
        REFERENCES public.estados_incidencia (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R22: relacion del diagrama.
    CONSTRAINT fk_r22_historial_incidencia_estado_nuevo_id
        FOREIGN KEY (estado_nuevo_id)
        REFERENCES public.estados_incidencia (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.historial_incidencia IS 'Estado anterior NULL en el primer registro.';

COMMENT ON COLUMN public.historial_incidencia.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_historial_incidencia_incidencia_id ON public.historial_incidencia (incidencia_id);

CREATE INDEX ix_historial_incidencia_cambiado_por_id ON public.historial_incidencia (cambiado_por_id);

CREATE INDEX ix_historial_incidencia_estado_anterior_id ON public.historial_incidencia (estado_anterior_id);

CREATE INDEX ix_historial_incidencia_estado_nuevo_id ON public.historial_incidencia (estado_nuevo_id);


-- MODULO: Comentarios, evidencias y apoyos

-- Requiere los modulos numericamente anteriores en la misma base de datos.

CREATE TABLE public.comentarios_incidencia (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    incidencia_id bigint NOT NULL,
    autor_id bigint NOT NULL,
    contenido text NOT NULL,
    visible_reportante boolean DEFAULT TRUE NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_comentarios_incidencia PRIMARY KEY (id),
    CONSTRAINT uq_comentarios_incidencia_public_id UNIQUE (public_id),
    -- R23: relacion del diagrama.
    CONSTRAINT fk_r23_comentarios_incidencia_incidencia_id
        FOREIGN KEY (incidencia_id)
        REFERENCES public.incidencias (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R24: relacion del diagrama.
    CONSTRAINT fk_r24_comentarios_incidencia_autor_id
        FOREIGN KEY (autor_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON COLUMN public.comentarios_incidencia.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_comentarios_incidencia_incidencia_id ON public.comentarios_incidencia (incidencia_id);

CREATE INDEX ix_comentarios_incidencia_autor_id ON public.comentarios_incidencia (autor_id);

CREATE TABLE public.archivos_adjuntos (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    incidencia_id bigint NOT NULL,
    subido_por_id bigint NOT NULL,
    ruta_almacenamiento varchar(500) NOT NULL,
    nombre_original varchar(255) NOT NULL,
    tipo_mime varchar(100) NOT NULL,
    tamano_bytes bigint NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_archivos_adjuntos PRIMARY KEY (id),
    CONSTRAINT uq_archivos_adjuntos_public_id UNIQUE (public_id),
    CONSTRAINT uq_archivos_adjuntos_ruta_almacenamiento UNIQUE (ruta_almacenamiento),
    CONSTRAINT ck_archivos_tamano_no_negativo CHECK (tamano_bytes >= 0),
    -- R25: relacion del diagrama.
    CONSTRAINT fk_r25_archivos_adjuntos_incidencia_id
        FOREIGN KEY (incidencia_id)
        REFERENCES public.incidencias (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R26: relacion del diagrama.
    CONSTRAINT fk_r26_archivos_adjuntos_subido_por_id
        FOREIGN KEY (subido_por_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON COLUMN public.archivos_adjuntos.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_archivos_adjuntos_incidencia_id ON public.archivos_adjuntos (incidencia_id);

CREATE INDEX ix_archivos_adjuntos_subido_por_id ON public.archivos_adjuntos (subido_por_id);

CREATE TABLE public.apoyos_incidencia (
    id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
    public_id uuid DEFAULT gen_random_uuid() NOT NULL,
    incidencia_id bigint NOT NULL,
    usuario_id bigint NOT NULL,
    estado boolean DEFAULT TRUE NOT NULL,
    creado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    actualizado timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT pk_apoyos_incidencia PRIMARY KEY (id),
    CONSTRAINT uq_apoyos_incidencia_public_id UNIQUE (public_id),
    CONSTRAINT uq_apoyos_incidencia_incidencia_id_usuario_id UNIQUE (incidencia_id, usuario_id),
    -- R27: relacion del diagrama.
    CONSTRAINT fk_r27_apoyos_incidencia_incidencia_id
        FOREIGN KEY (incidencia_id)
        REFERENCES public.incidencias (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT,
    -- R28: relacion del diagrama.
    CONSTRAINT fk_r28_apoyos_incidencia_usuario_id
        FOREIGN KEY (usuario_id)
        REFERENCES public.usuarios (id)
        MATCH SIMPLE ON UPDATE RESTRICT ON DELETE RESTRICT
);

COMMENT ON TABLE public.apoyos_incidencia IS 'UQ (incidencia_id, usuario_id)';

COMMENT ON COLUMN public.apoyos_incidencia.estado IS 'Registro activo/inactivo; no es el estado de avance de la incidencia.';

CREATE INDEX ix_apoyos_incidencia_usuario_id ON public.apoyos_incidencia (usuario_id);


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
