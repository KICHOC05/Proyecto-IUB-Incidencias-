-- IUB INCIDENCIAS | PostgreSQL 14 o posterior
-- Fuente: ERD_IUB_Incidencias_QR.drawio, version 2.
-- Esquema de destino: public. Ejecutar sobre una base nueva.
-- No contiene DROP, TRUNCATE ni registros de ejemplo.
-- No volver a ejecutar si este modulo ya fue creado.

BEGIN;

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

COMMIT;
