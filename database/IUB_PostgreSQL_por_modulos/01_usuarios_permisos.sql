-- IUB INCIDENCIAS | PostgreSQL 14 o posterior
-- Fuente: ERD_IUB_Incidencias_QR.drawio, version 2.
-- Esquema de destino: public. Ejecutar sobre una base nueva.
-- No contiene DROP, TRUNCATE ni registros de ejemplo.
-- No volver a ejecutar si este modulo ya fue creado.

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

COMMIT;
