-- IUB INCIDENCIAS | PostgreSQL 14 o posterior
-- Fuente: ERD_IUB_Incidencias_QR.drawio, version 2.
-- Esquema de destino: public. Ejecutar sobre una base nueva.
-- No contiene DROP, TRUNCATE ni registros de ejemplo.
-- No volver a ejecutar si este modulo ya fue creado.

BEGIN;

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

COMMIT;
