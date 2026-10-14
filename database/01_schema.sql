-- IUB Incidencias: esquema principal de PostgreSQL
-- Ejecutar sobre una base de datos vacía o de pruebas.
-- Todas las tablas incluyen estado (borrado lógico), creado y actualizado.

BEGIN;

-- ============================================================
-- 1. Roles, usuarios, módulos y permisos (requisito de clase)
-- ============================================================
CREATE TABLE IF NOT EXISTS roles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    codigo VARCHAR(40) NOT NULL UNIQUE,
    nombre VARCHAR(80) NOT NULL UNIQUE,
    descripcion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS usuarios (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    rol_id BIGINT NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    correo VARCHAR(254) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    apellido VARCHAR(100) NOT NULL,
    password_hash TEXT NOT NULL,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_usuarios_correo_no_vacio CHECK (btrim(correo) <> '')
);

CREATE TABLE IF NOT EXISTS modulos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    codigo VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Un registro indica qué acciones puede realizar un rol en un módulo.
CREATE TABLE IF NOT EXISTS moduloxrol (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    rol_id BIGINT NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    modulo_id BIGINT NOT NULL REFERENCES modulos(id) ON DELETE RESTRICT,
    puede_leer BOOLEAN NOT NULL DEFAULT FALSE,
    puede_crear BOOLEAN NOT NULL DEFAULT FALSE,
    puede_actualizar BOOLEAN NOT NULL DEFAULT FALSE,
    puede_eliminar BOOLEAN NOT NULL DEFAULT FALSE,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_moduloxrol_rol_modulo UNIQUE (rol_id, modulo_id)
);

-- =============================
-- 2. Catálogos de la universidad
-- =============================
CREATE TABLE IF NOT EXISTS edificios (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    codigo VARCHAR(30) NOT NULL UNIQUE,
    nombre VARCHAR(120) NOT NULL UNIQUE,
    descripcion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ubicaciones (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    edificio_id BIGINT NOT NULL REFERENCES edificios(id) ON DELETE RESTRICT,
    codigo VARCHAR(30) NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    tipo VARCHAR(30) NOT NULL,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_ubicaciones_edificio_codigo UNIQUE (edificio_id, codigo),
    CONSTRAINT ck_ubicaciones_tipo CHECK (tipo IN ('AULA', 'LABORATORIO', 'BAÑO', 'OFICINA', 'ZONA_COMUN', 'OTRO'))
);

CREATE TABLE IF NOT EXISTS areas_responsables (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    codigo VARCHAR(40) NOT NULL UNIQUE,
    nombre VARCHAR(120) NOT NULL UNIQUE,
    descripcion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS categorias_incidencia (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    area_responsable_id BIGINT REFERENCES areas_responsables(id) ON DELETE RESTRICT,
    codigo VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(120) NOT NULL UNIQUE,
    descripcion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prioridades (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    codigo VARCHAR(30) NOT NULL UNIQUE,
    nombre VARCHAR(60) NOT NULL UNIQUE,
    nivel SMALLINT NOT NULL UNIQUE,
    descripcion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_prioridades_nivel CHECK (nivel BETWEEN 1 AND 4)
);

CREATE TABLE IF NOT EXISTS estados_incidencia (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    codigo VARCHAR(40) NOT NULL UNIQUE,
    nombre VARCHAR(80) NOT NULL UNIQUE,
    orden SMALLINT NOT NULL UNIQUE,
    es_final BOOLEAN NOT NULL DEFAULT FALSE,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- =======================
-- 3. Gestión de incidencias
-- =======================
CREATE TABLE IF NOT EXISTS incidencias (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    folio VARCHAR(30) NOT NULL UNIQUE,
    reportante_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    ubicacion_id BIGINT NOT NULL REFERENCES ubicaciones(id) ON DELETE RESTRICT,
    categoria_id BIGINT NOT NULL REFERENCES categorias_incidencia(id) ON DELETE RESTRICT,
    prioridad_id BIGINT NOT NULL REFERENCES prioridades(id) ON DELETE RESTRICT,
    estado_incidencia_id BIGINT NOT NULL REFERENCES estados_incidencia(id) ON DELETE RESTRICT,
    titulo VARCHAR(160) NOT NULL,
    descripcion TEXT NOT NULL,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_incidencias_titulo CHECK (btrim(titulo) <> ''),
    CONSTRAINT ck_incidencias_descripcion CHECK (btrim(descripcion) <> '')
);

CREATE TABLE IF NOT EXISTS asignaciones (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    incidencia_id BIGINT NOT NULL REFERENCES incidencias(id) ON DELETE RESTRICT,
    area_responsable_id BIGINT NOT NULL REFERENCES areas_responsables(id) ON DELETE RESTRICT,
    asignado_a BIGINT REFERENCES usuarios(id) ON DELETE RESTRICT,
    asignado_por BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    fecha_asignacion TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    observacion TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS historial_incidencia (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    incidencia_id BIGINT NOT NULL REFERENCES incidencias(id) ON DELETE RESTRICT,
    estado_anterior_id BIGINT REFERENCES estados_incidencia(id) ON DELETE RESTRICT,
    estado_nuevo_id BIGINT NOT NULL REFERENCES estados_incidencia(id) ON DELETE RESTRICT,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    nota TEXT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS comentarios (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    incidencia_id BIGINT NOT NULL REFERENCES incidencias(id) ON DELETE RESTRICT,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    comentario TEXT NOT NULL,
    es_interno BOOLEAN NOT NULL DEFAULT FALSE,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_comentarios_no_vacio CHECK (btrim(comentario) <> '')
);

CREATE TABLE IF NOT EXISTS archivos_adjunto (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    incidencia_id BIGINT NOT NULL REFERENCES incidencias(id) ON DELETE RESTRICT,
    cargado_por BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    nombre_archivo VARCHAR(255) NOT NULL,
    tipo_mime VARCHAR(120) NOT NULL,
    clave_almacenamiento TEXT NOT NULL UNIQUE,
    tamano_bytes BIGINT NOT NULL,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_archivo_tamano CHECK (tamano_bytes >= 0)
);

-- Opcional: registra a otras personas afectadas por la misma incidencia.
-- Sirve para apoyar el aviso de posibles reportes duplicados sin borrar reportes.
CREATE TABLE IF NOT EXISTS incidencias_confirmaciones (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    incidencia_id BIGINT NOT NULL REFERENCES incidencias(id) ON DELETE RESTRICT,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_confirmacion_incidencia_usuario UNIQUE (incidencia_id, usuario_id)
);

-- Índices para consultas comunes de la API.
CREATE INDEX IF NOT EXISTS ix_incidencias_reportante_creado
    ON incidencias (reportante_id, creado DESC);
CREATE INDEX IF NOT EXISTS ix_incidencias_estado_categoria
    ON incidencias (estado_incidencia_id, categoria_id);
CREATE INDEX IF NOT EXISTS ix_incidencias_ubicacion_creado
    ON incidencias (ubicacion_id, creado DESC);
CREATE INDEX IF NOT EXISTS ix_asignaciones_incidencia_estado
    ON asignaciones (incidencia_id, estado);
CREATE INDEX IF NOT EXISTS ix_historial_incidencia_creado
    ON historial_incidencia (incidencia_id, creado DESC);

-- Actualiza automáticamente la fecha de modificación.
CREATE OR REPLACE FUNCTION actualizar_fecha_modificacion()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    tabla TEXT;
BEGIN
    FOREACH tabla IN ARRAY ARRAY[
        'roles', 'usuarios', 'modulos', 'moduloxrol', 'edificios',
        'ubicaciones', 'areas_responsables', 'categorias_incidencia',
        'prioridades', 'estados_incidencia', 'incidencias', 'asignaciones',
        'historial_incidencia', 'comentarios', 'archivos_adjunto',
        'incidencias_confirmaciones'
    ] LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS %I ON %I',
            'trg_' || tabla || '_actualizado', tabla
        );
        EXECUTE format(
            'CREATE TRIGGER %I BEFORE UPDATE ON %I '
            'FOR EACH ROW EXECUTE FUNCTION actualizar_fecha_modificacion()',
            'trg_' || tabla || '_actualizado', tabla
        );
    END LOOP;
END;
$$;

-- ==========================
-- 4. Datos iniciales del sistema
-- ==========================
INSERT INTO roles (codigo, nombre, descripcion) VALUES
    ('ESTUDIANTE', 'Estudiante', 'Puede registrar incidencias y consultar su seguimiento.'),
    ('DOCENTE', 'Docente', 'Puede registrar incidencias y consultar su seguimiento.'),
    ('RESPONSABLE', 'Personal responsable', 'Puede revisar, asignar y actualizar incidencias.'),
    ('ADMINISTRADOR', 'Administrador', 'Puede administrar usuarios, roles, módulos, catálogos y permisos.')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO modulos (codigo, nombre, descripcion) VALUES
    ('INCIDENCIAS', 'Incidencias', 'Registro y consulta de incidencias.'),
    ('ASIGNACIONES', 'Asignaciones', 'Asignación y atención de incidencias.'),
    ('CATALOGOS', 'Catálogos', 'Gestión de ubicaciones, categorías, prioridades y estados.'),
    ('REPORTES', 'Reportes', 'Consulta de métricas y reportes administrativos.'),
    ('USUARIOS', 'Usuarios', 'Gestión de cuentas de usuario.'),
    ('PERMISOS', 'Permisos', 'Gestión de roles y permisos por módulo.')
ON CONFLICT (codigo) DO NOTHING;

WITH permisos(codigo_rol, codigo_modulo, leer, crear, actualizar, eliminar) AS (
    VALUES
      ('ESTUDIANTE','INCIDENCIAS', TRUE, TRUE, FALSE, FALSE),
      ('DOCENTE','INCIDENCIAS', TRUE, TRUE, FALSE, FALSE),
      ('RESPONSABLE','INCIDENCIAS', TRUE, FALSE, TRUE, FALSE),
      ('RESPONSABLE','ASIGNACIONES', TRUE, TRUE, TRUE, FALSE),
      ('RESPONSABLE','CATALOGOS', TRUE, FALSE, FALSE, FALSE),
      ('RESPONSABLE','REPORTES', TRUE, FALSE, FALSE, FALSE),
      ('ADMINISTRADOR','INCIDENCIAS', TRUE, TRUE, TRUE, TRUE),
      ('ADMINISTRADOR','ASIGNACIONES', TRUE, TRUE, TRUE, TRUE),
      ('ADMINISTRADOR','CATALOGOS', TRUE, TRUE, TRUE, TRUE),
      ('ADMINISTRADOR','REPORTES', TRUE, TRUE, TRUE, TRUE),
      ('ADMINISTRADOR','USUARIOS', TRUE, TRUE, TRUE, TRUE),
      ('ADMINISTRADOR','PERMISOS', TRUE, TRUE, TRUE, TRUE)
)
INSERT INTO moduloxrol (
    rol_id, modulo_id, puede_leer, puede_crear, puede_actualizar, puede_eliminar
)
SELECT r.id, m.id, p.leer, p.crear, p.actualizar, p.eliminar
FROM permisos p
JOIN roles r ON r.codigo = p.codigo_rol
JOIN modulos m ON m.codigo = p.codigo_modulo
ON CONFLICT (rol_id, modulo_id) DO UPDATE SET
    puede_leer = EXCLUDED.puede_leer,
    puede_crear = EXCLUDED.puede_crear,
    puede_actualizar = EXCLUDED.puede_actualizar,
    puede_eliminar = EXCLUDED.puede_eliminar,
    estado = TRUE;

INSERT INTO prioridades (codigo, nombre, nivel, descripcion) VALUES
    ('BAJA', 'Baja', 1, 'Puede atenderse en una fecha programada.'),
    ('MEDIA', 'Media', 2, 'Afecta parcialmente el uso de un espacio o servicio.'),
    ('ALTA', 'Alta', 3, 'Afecta de forma importante las actividades.'),
    ('URGENTE', 'Urgente', 4, 'Requiere atención prioritaria por riesgo o interrupción crítica.')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO estados_incidencia (codigo, nombre, orden, es_final) VALUES
    ('RECIBIDA', 'Recibida', 1, FALSE),
    ('EN_REVISION', 'En revisión', 2, FALSE),
    ('ASIGNADA', 'Asignada', 3, FALSE),
    ('EN_PROCESO', 'En proceso', 4, FALSE),
    ('RESUELTA', 'Resuelta', 5, TRUE)
ON CONFLICT (codigo) DO NOTHING;

COMMIT;
