-- IUB Incidencias | Datos iniciales de roles, modulos y permisos
-- Requiere 01_usuarios_permisos.sql. Puede ejecutarse despues de 01 o al terminar 05.
-- No crea usuarios ni asigna roles a personas concretas.
-- Se puede ejecutar de nuevo: conserva los registros existentes con el mismo codigo/par.

BEGIN;

INSERT INTO public.roles (codigo, nombre) VALUES
    ('ESTUDIANTE', 'Estudiante'),
    ('DOCENTE', 'Docente'),
    ('RESPONSABLE', 'Personal responsable'),
    ('ADMINISTRADOR', 'Administrador')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO public.modulos (codigo, nombre) VALUES
    ('USUARIOS', 'Usuarios y roles'),
    ('UBICACIONES_QR', 'Edificios, ubicaciones y codigos QR'),
    ('INCIDENCIAS', 'Incidencias y catalogos'),
    ('ASIGNACIONES', 'Asignaciones y seguimiento'),
    ('COMENTARIOS_EVIDENCIAS', 'Comentarios y archivos adjuntos'),
    ('APOYOS', 'Apoyos a incidencias')
ON CONFLICT (codigo) DO NOTHING;

-- Permisos: leer, crear, editar, eliminar, en ese orden.
-- Un rol sin permiso sobre un modulo sigue teniendo una fila con todos en false.
WITH matriz (rol_codigo, modulo_codigo, leer, crear, editar, eliminar) AS (
    VALUES
    ('ESTUDIANTE', 'USUARIOS', FALSE, FALSE, FALSE, FALSE),
    ('ESTUDIANTE', 'UBICACIONES_QR', TRUE, FALSE, FALSE, FALSE),
    ('ESTUDIANTE', 'INCIDENCIAS', TRUE, TRUE, FALSE, FALSE),
    ('ESTUDIANTE', 'ASIGNACIONES', FALSE, FALSE, FALSE, FALSE),
    ('ESTUDIANTE', 'COMENTARIOS_EVIDENCIAS', TRUE, TRUE, FALSE, FALSE),
    ('ESTUDIANTE', 'APOYOS', TRUE, TRUE, FALSE, FALSE),

    ('DOCENTE', 'USUARIOS', FALSE, FALSE, FALSE, FALSE),
    ('DOCENTE', 'UBICACIONES_QR', TRUE, FALSE, FALSE, FALSE),
    ('DOCENTE', 'INCIDENCIAS', TRUE, TRUE, FALSE, FALSE),
    ('DOCENTE', 'ASIGNACIONES', FALSE, FALSE, FALSE, FALSE),
    ('DOCENTE', 'COMENTARIOS_EVIDENCIAS', TRUE, TRUE, FALSE, FALSE),
    ('DOCENTE', 'APOYOS', TRUE, TRUE, FALSE, FALSE),

    ('RESPONSABLE', 'USUARIOS', FALSE, FALSE, FALSE, FALSE),
    ('RESPONSABLE', 'UBICACIONES_QR', TRUE, FALSE, FALSE, FALSE),
    ('RESPONSABLE', 'INCIDENCIAS', TRUE, FALSE, TRUE, FALSE),
    ('RESPONSABLE', 'ASIGNACIONES', TRUE, FALSE, TRUE, FALSE),
    ('RESPONSABLE', 'COMENTARIOS_EVIDENCIAS', TRUE, TRUE, FALSE, FALSE),
    ('RESPONSABLE', 'APOYOS', TRUE, FALSE, FALSE, FALSE),

    ('ADMINISTRADOR', 'USUARIOS', TRUE, TRUE, TRUE, TRUE),
    ('ADMINISTRADOR', 'UBICACIONES_QR', TRUE, TRUE, TRUE, TRUE),
    ('ADMINISTRADOR', 'INCIDENCIAS', TRUE, TRUE, TRUE, TRUE),
    ('ADMINISTRADOR', 'ASIGNACIONES', TRUE, TRUE, TRUE, TRUE),
    ('ADMINISTRADOR', 'COMENTARIOS_EVIDENCIAS', TRUE, TRUE, TRUE, TRUE),
    ('ADMINISTRADOR', 'APOYOS', TRUE, TRUE, TRUE, TRUE)
)
INSERT INTO public.moduloxrol
    (rol_id, modulo_id, puede_leer, puede_crear, puede_editar, puede_eliminar)
SELECT r.id, m.id, p.leer, p.crear, p.editar, p.eliminar
FROM matriz AS p
JOIN public.roles AS r ON r.codigo = p.rol_codigo
JOIN public.modulos AS m ON m.codigo = p.modulo_codigo
ON CONFLICT (rol_id, modulo_id) DO NOTHING;

COMMIT;

-- Comprobacion opcional (consulta de solo lectura):
-- SELECT r.codigo AS rol, m.codigo AS modulo, mr.puede_leer,
--        mr.puede_crear, mr.puede_editar, mr.puede_eliminar
-- FROM public.moduloxrol AS mr
-- JOIN public.roles AS r ON r.id = mr.rol_id
-- JOIN public.modulos AS m ON m.id = mr.modulo_id
-- WHERE r.codigo IN ('ESTUDIANTE', 'DOCENTE', 'RESPONSABLE', 'ADMINISTRADOR')
-- ORDER BY r.codigo, m.codigo;
