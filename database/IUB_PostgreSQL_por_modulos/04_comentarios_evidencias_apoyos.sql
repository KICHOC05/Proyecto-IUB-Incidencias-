-- IUB INCIDENCIAS | PostgreSQL 14 o posterior
-- Fuente: ERD_IUB_Incidencias_QR.drawio, version 2.
-- Esquema de destino: public. Ejecutar sobre una base nueva.
-- No contiene DROP, TRUNCATE ni registros de ejemplo.
-- No volver a ejecutar si este modulo ya fue creado.

BEGIN;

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

COMMIT;
