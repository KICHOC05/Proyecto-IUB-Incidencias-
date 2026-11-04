-- VERIFICACION DE SOLO LECTURA. Ejecutar despues de crear el modelo.
-- La primera consulta debe devolver cero filas: campos faltantes, adicionales o distintos.
WITH esperados(tabla, campo, posicion, tipo, obligatorio) AS (VALUES
    ('modulos', 'id', 1, 'bigint', true),
    ('modulos', 'public_id', 2, 'uuid', true),
    ('modulos', 'codigo', 3, 'character varying(50)', true),
    ('modulos', 'nombre', 4, 'character varying(80)', true),
    ('modulos', 'estado', 5, 'boolean', true),
    ('modulos', 'creado', 6, 'timestamp with time zone', true),
    ('modulos', 'actualizado', 7, 'timestamp with time zone', true),
    ('moduloxrol', 'id', 1, 'bigint', true),
    ('moduloxrol', 'public_id', 2, 'uuid', true),
    ('moduloxrol', 'rol_id', 3, 'bigint', true),
    ('moduloxrol', 'modulo_id', 4, 'bigint', true),
    ('moduloxrol', 'puede_leer', 5, 'boolean', true),
    ('moduloxrol', 'puede_crear', 6, 'boolean', true),
    ('moduloxrol', 'puede_editar', 7, 'boolean', true),
    ('moduloxrol', 'puede_eliminar', 8, 'boolean', true),
    ('moduloxrol', 'estado', 9, 'boolean', true),
    ('moduloxrol', 'creado', 10, 'timestamp with time zone', true),
    ('moduloxrol', 'actualizado', 11, 'timestamp with time zone', true),
    ('roles', 'id', 1, 'bigint', true),
    ('roles', 'public_id', 2, 'uuid', true),
    ('roles', 'codigo', 3, 'character varying(40)', true),
    ('roles', 'nombre', 4, 'character varying(80)', true),
    ('roles', 'estado', 5, 'boolean', true),
    ('roles', 'creado', 6, 'timestamp with time zone', true),
    ('roles', 'actualizado', 7, 'timestamp with time zone', true),
    ('usuario_rol', 'id', 1, 'bigint', true),
    ('usuario_rol', 'public_id', 2, 'uuid', true),
    ('usuario_rol', 'usuario_id', 3, 'bigint', true),
    ('usuario_rol', 'rol_id', 4, 'bigint', true),
    ('usuario_rol', 'estado', 5, 'boolean', true),
    ('usuario_rol', 'creado', 6, 'timestamp with time zone', true),
    ('usuario_rol', 'actualizado', 7, 'timestamp with time zone', true),
    ('usuarios', 'id', 1, 'bigint', true),
    ('usuarios', 'public_id', 2, 'uuid', true),
    ('usuarios', 'correo', 3, 'character varying(254)', true),
    ('usuarios', 'nombres', 4, 'character varying(100)', true),
    ('usuarios', 'apellidos', 5, 'character varying(100)', true),
    ('usuarios', 'contrasena_hash', 6, 'character varying(255)', true),
    ('usuarios', 'estado', 7, 'boolean', true),
    ('usuarios', 'creado', 8, 'timestamp with time zone', true),
    ('usuarios', 'actualizado', 9, 'timestamp with time zone', true),
    ('qr_ubicacion', 'id', 1, 'bigint', true),
    ('qr_ubicacion', 'public_id', 2, 'uuid', true),
    ('qr_ubicacion', 'ubicacion_id', 3, 'bigint', true),
    ('qr_ubicacion', 'creado_por_id', 4, 'bigint', true),
    ('qr_ubicacion', 'etiqueta', 5, 'character varying(100)', true),
    ('qr_ubicacion', 'vence_en', 6, 'timestamp with time zone', false),
    ('qr_ubicacion', 'estado', 7, 'boolean', true),
    ('qr_ubicacion', 'creado', 8, 'timestamp with time zone', true),
    ('qr_ubicacion', 'actualizado', 9, 'timestamp with time zone', true),
    ('asignaciones', 'id', 1, 'bigint', true),
    ('asignaciones', 'public_id', 2, 'uuid', true),
    ('asignaciones', 'incidencia_id', 3, 'bigint', true),
    ('asignaciones', 'area_id', 4, 'bigint', true),
    ('asignaciones', 'responsable_id', 5, 'bigint', false),
    ('asignaciones', 'asignado_por_id', 6, 'bigint', true),
    ('asignaciones', 'asignado_en', 7, 'timestamp with time zone', true),
    ('asignaciones', 'finalizado_en', 8, 'timestamp with time zone', false),
    ('asignaciones', 'observaciones', 9, 'text', false),
    ('asignaciones', 'estado', 10, 'boolean', true),
    ('asignaciones', 'creado', 11, 'timestamp with time zone', true),
    ('asignaciones', 'actualizado', 12, 'timestamp with time zone', true),
    ('historial_incidencia', 'id', 1, 'bigint', true),
    ('historial_incidencia', 'public_id', 2, 'uuid', true),
    ('historial_incidencia', 'incidencia_id', 3, 'bigint', true),
    ('historial_incidencia', 'cambiado_por_id', 4, 'bigint', true),
    ('historial_incidencia', 'estado_anterior_id', 5, 'bigint', false),
    ('historial_incidencia', 'estado_nuevo_id', 6, 'bigint', true),
    ('historial_incidencia', 'observacion', 7, 'text', false),
    ('historial_incidencia', 'estado', 8, 'boolean', true),
    ('historial_incidencia', 'creado', 9, 'timestamp with time zone', true),
    ('historial_incidencia', 'actualizado', 10, 'timestamp with time zone', true),
    ('comentarios_incidencia', 'id', 1, 'bigint', true),
    ('comentarios_incidencia', 'public_id', 2, 'uuid', true),
    ('comentarios_incidencia', 'incidencia_id', 3, 'bigint', true),
    ('comentarios_incidencia', 'autor_id', 4, 'bigint', true),
    ('comentarios_incidencia', 'contenido', 5, 'text', true),
    ('comentarios_incidencia', 'visible_reportante', 6, 'boolean', true),
    ('comentarios_incidencia', 'estado', 7, 'boolean', true),
    ('comentarios_incidencia', 'creado', 8, 'timestamp with time zone', true),
    ('comentarios_incidencia', 'actualizado', 9, 'timestamp with time zone', true),
    ('archivos_adjuntos', 'id', 1, 'bigint', true),
    ('archivos_adjuntos', 'public_id', 2, 'uuid', true),
    ('archivos_adjuntos', 'incidencia_id', 3, 'bigint', true),
    ('archivos_adjuntos', 'subido_por_id', 4, 'bigint', true),
    ('archivos_adjuntos', 'ruta_almacenamiento', 5, 'character varying(500)', true),
    ('archivos_adjuntos', 'nombre_original', 6, 'character varying(255)', true),
    ('archivos_adjuntos', 'tipo_mime', 7, 'character varying(100)', true),
    ('archivos_adjuntos', 'tamano_bytes', 8, 'bigint', true),
    ('archivos_adjuntos', 'estado', 9, 'boolean', true),
    ('archivos_adjuntos', 'creado', 10, 'timestamp with time zone', true),
    ('archivos_adjuntos', 'actualizado', 11, 'timestamp with time zone', true),
    ('apoyos_incidencia', 'id', 1, 'bigint', true),
    ('apoyos_incidencia', 'public_id', 2, 'uuid', true),
    ('apoyos_incidencia', 'incidencia_id', 3, 'bigint', true),
    ('apoyos_incidencia', 'usuario_id', 4, 'bigint', true),
    ('apoyos_incidencia', 'estado', 5, 'boolean', true),
    ('apoyos_incidencia', 'creado', 6, 'timestamp with time zone', true),
    ('apoyos_incidencia', 'actualizado', 7, 'timestamp with time zone', true),
    ('areas_responsables', 'id', 1, 'bigint', true),
    ('areas_responsables', 'public_id', 2, 'uuid', true),
    ('areas_responsables', 'codigo', 3, 'character varying(40)', true),
    ('areas_responsables', 'nombre', 4, 'character varying(100)', true),
    ('areas_responsables', 'estado', 5, 'boolean', true),
    ('areas_responsables', 'creado', 6, 'timestamp with time zone', true),
    ('areas_responsables', 'actualizado', 7, 'timestamp with time zone', true),
    ('estados_incidencia', 'id', 1, 'bigint', true),
    ('estados_incidencia', 'public_id', 2, 'uuid', true),
    ('estados_incidencia', 'codigo', 3, 'character varying(30)', true),
    ('estados_incidencia', 'nombre', 4, 'character varying(50)', true),
    ('estados_incidencia', 'orden', 5, 'smallint', true),
    ('estados_incidencia', 'es_final', 6, 'boolean', true),
    ('estados_incidencia', 'estado', 7, 'boolean', true),
    ('estados_incidencia', 'creado', 8, 'timestamp with time zone', true),
    ('estados_incidencia', 'actualizado', 9, 'timestamp with time zone', true),
    ('incidencias', 'id', 1, 'bigint', true),
    ('incidencias', 'public_id', 2, 'uuid', true),
    ('incidencias', 'folio', 3, 'character varying(30)', true),
    ('incidencias', 'reportado_por_id', 4, 'bigint', true),
    ('incidencias', 'ubicacion_id', 5, 'bigint', true),
    ('incidencias', 'qr_id', 6, 'bigint', false),
    ('incidencias', 'categoria_id', 7, 'bigint', true),
    ('incidencias', 'prioridad_id', 8, 'bigint', true),
    ('incidencias', 'estado_incidencia_id', 9, 'bigint', true),
    ('incidencias', 'duplicada_de_id', 10, 'bigint', false),
    ('incidencias', 'titulo', 11, 'character varying(160)', true),
    ('incidencias', 'descripcion', 12, 'text', true),
    ('incidencias', 'resuelta_en', 13, 'timestamp with time zone', false),
    ('incidencias', 'estado', 14, 'boolean', true),
    ('incidencias', 'creado', 15, 'timestamp with time zone', true),
    ('incidencias', 'actualizado', 16, 'timestamp with time zone', true),
    ('ubicaciones', 'id', 1, 'bigint', true),
    ('ubicaciones', 'public_id', 2, 'uuid', true),
    ('ubicaciones', 'edificio_id', 3, 'bigint', true),
    ('ubicaciones', 'codigo', 4, 'character varying(30)', true),
    ('ubicaciones', 'nombre', 5, 'character varying(100)', true),
    ('ubicaciones', 'piso', 6, 'character varying(20)', true),
    ('ubicaciones', 'tipo', 7, 'character varying(40)', true),
    ('ubicaciones', 'estado', 8, 'boolean', true),
    ('ubicaciones', 'creado', 9, 'timestamp with time zone', true),
    ('ubicaciones', 'actualizado', 10, 'timestamp with time zone', true),
    ('edificios', 'id', 1, 'bigint', true),
    ('edificios', 'public_id', 2, 'uuid', true),
    ('edificios', 'codigo', 3, 'character varying(30)', true),
    ('edificios', 'nombre', 4, 'character varying(100)', true),
    ('edificios', 'estado', 5, 'boolean', true),
    ('edificios', 'creado', 6, 'timestamp with time zone', true),
    ('edificios', 'actualizado', 7, 'timestamp with time zone', true),
    ('categorias_incidencia', 'id', 1, 'bigint', true),
    ('categorias_incidencia', 'public_id', 2, 'uuid', true),
    ('categorias_incidencia', 'codigo', 3, 'character varying(40)', true),
    ('categorias_incidencia', 'nombre', 4, 'character varying(80)', true),
    ('categorias_incidencia', 'descripcion', 5, 'text', false),
    ('categorias_incidencia', 'estado', 6, 'boolean', true),
    ('categorias_incidencia', 'creado', 7, 'timestamp with time zone', true),
    ('categorias_incidencia', 'actualizado', 8, 'timestamp with time zone', true),
    ('prioridades', 'id', 1, 'bigint', true),
    ('prioridades', 'public_id', 2, 'uuid', true),
    ('prioridades', 'codigo', 3, 'character varying(30)', true),
    ('prioridades', 'nombre', 4, 'character varying(50)', true),
    ('prioridades', 'nivel', 5, 'smallint', true),
    ('prioridades', 'estado', 6, 'boolean', true),
    ('prioridades', 'creado', 7, 'timestamp with time zone', true),
    ('prioridades', 'actualizado', 8, 'timestamp with time zone', true)
), reales AS (
    SELECT c.relname::text AS tabla, a.attname::text AS campo,
           a.attnum::integer AS posicion, format_type(a.atttypid, a.atttypmod) AS tipo,
           a.attnotnull AS obligatorio
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_attribute a ON a.attrelid = c.oid
    WHERE n.nspname = 'public' AND c.relkind = 'r'
      AND a.attnum > 0 AND NOT a.attisdropped
      AND c.relname IN ('modulos', 'moduloxrol', 'roles', 'usuario_rol', 'usuarios', 'qr_ubicacion', 'asignaciones', 'historial_incidencia', 'comentarios_incidencia', 'archivos_adjuntos', 'apoyos_incidencia', 'areas_responsables', 'estados_incidencia', 'incidencias', 'ubicaciones', 'edificios', 'categorias_incidencia', 'prioridades')
)
SELECT COALESCE(e.tabla, r.tabla) AS tabla, COALESCE(e.campo, r.campo) AS campo,
       e.posicion AS posicion_esperada, r.posicion AS posicion_real,
       e.tipo AS tipo_esperado, r.tipo AS tipo_real,
       e.obligatorio AS obligatorio_esperado, r.obligatorio AS obligatorio_real
FROM esperados e FULL JOIN reales r USING (tabla, campo)
WHERE e.posicion IS DISTINCT FROM r.posicion OR e.tipo IS DISTINCT FROM r.tipo
   OR e.obligatorio IS DISTINCT FROM r.obligatorio
ORDER BY tabla, posicion_esperada;

-- Las relaciones esperadas se comparan por tablas y campos, no solo por su cantidad.
-- La segunda consulta tambien debe devolver cero filas.
WITH esperadas(nombre, hija, campos_hija, padre, campos_padre) AS (VALUES
    ('fk_r01_moduloxrol_modulo_id', 'moduloxrol', 'modulo_id', 'modulos', 'id'),
    ('fk_r02_moduloxrol_rol_id', 'moduloxrol', 'rol_id', 'roles', 'id'),
    ('fk_r03_usuario_rol_rol_id', 'usuario_rol', 'rol_id', 'roles', 'id'),
    ('fk_r04_usuario_rol_usuario_id', 'usuario_rol', 'usuario_id', 'usuarios', 'id'),
    ('fk_r05_ubicaciones_edificio_id', 'ubicaciones', 'edificio_id', 'edificios', 'id'),
    ('fk_r06_qr_ubicacion_ubicacion_id', 'qr_ubicacion', 'ubicacion_id', 'ubicaciones', 'id'),
    ('fk_r07_qr_ubicacion_creado_por_id', 'qr_ubicacion', 'creado_por_id', 'usuarios', 'id'),
    ('fk_r08_incidencias_reportado_por_id', 'incidencias', 'reportado_por_id', 'usuarios', 'id'),
    ('fk_r09_incidencias_ubicacion_id', 'incidencias', 'ubicacion_id', 'ubicaciones', 'id'),
    ('fk_r10_incidencias_qr_id', 'incidencias', 'qr_id,ubicacion_id', 'qr_ubicacion', 'id,ubicacion_id'),
    ('fk_r11_incidencias_categoria_id', 'incidencias', 'categoria_id', 'categorias_incidencia', 'id'),
    ('fk_r12_incidencias_prioridad_id', 'incidencias', 'prioridad_id', 'prioridades', 'id'),
    ('fk_r13_incidencias_estado_incidencia_id', 'incidencias', 'estado_incidencia_id', 'estados_incidencia', 'id'),
    ('fk_r14_incidencias_duplicada_de_id', 'incidencias', 'duplicada_de_id', 'incidencias', 'id'),
    ('fk_r15_asignaciones_incidencia_id', 'asignaciones', 'incidencia_id', 'incidencias', 'id'),
    ('fk_r16_asignaciones_area_id', 'asignaciones', 'area_id', 'areas_responsables', 'id'),
    ('fk_r17_asignaciones_responsable_id', 'asignaciones', 'responsable_id', 'usuarios', 'id'),
    ('fk_r18_asignaciones_asignado_por_id', 'asignaciones', 'asignado_por_id', 'usuarios', 'id'),
    ('fk_r19_historial_incidencia_incidencia_id', 'historial_incidencia', 'incidencia_id', 'incidencias', 'id'),
    ('fk_r20_historial_incidencia_cambiado_por_id', 'historial_incidencia', 'cambiado_por_id', 'usuarios', 'id'),
    ('fk_r21_historial_incidencia_estado_anterior_id', 'historial_incidencia', 'estado_anterior_id', 'estados_incidencia', 'id'),
    ('fk_r22_historial_incidencia_estado_nuevo_id', 'historial_incidencia', 'estado_nuevo_id', 'estados_incidencia', 'id'),
    ('fk_r23_comentarios_incidencia_incidencia_id', 'comentarios_incidencia', 'incidencia_id', 'incidencias', 'id'),
    ('fk_r24_comentarios_incidencia_autor_id', 'comentarios_incidencia', 'autor_id', 'usuarios', 'id'),
    ('fk_r25_archivos_adjuntos_incidencia_id', 'archivos_adjuntos', 'incidencia_id', 'incidencias', 'id'),
    ('fk_r26_archivos_adjuntos_subido_por_id', 'archivos_adjuntos', 'subido_por_id', 'usuarios', 'id'),
    ('fk_r27_apoyos_incidencia_incidencia_id', 'apoyos_incidencia', 'incidencia_id', 'incidencias', 'id'),
    ('fk_r28_apoyos_incidencia_usuario_id', 'apoyos_incidencia', 'usuario_id', 'usuarios', 'id')
), reales AS (
    SELECT con.conname::text AS nombre, h.relname::text AS hija,
           (SELECT string_agg(a.attname, ',' ORDER BY x.ord)
            FROM unnest(con.conkey) WITH ORDINALITY AS x(num,ord)
            JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = x.num) AS campos_hija,
           p.relname::text AS padre,
           (SELECT string_agg(a.attname, ',' ORDER BY x.ord)
            FROM unnest(con.confkey) WITH ORDINALITY AS x(num,ord)
            JOIN pg_attribute a ON a.attrelid = con.confrelid AND a.attnum = x.num) AS campos_padre,
           con.convalidated, con.confmatchtype, con.confdeltype, con.confupdtype
    FROM pg_constraint con
    JOIN pg_class h ON h.oid = con.conrelid
    JOIN pg_namespace hn ON hn.oid = h.relnamespace
    JOIN pg_class p ON p.oid = con.confrelid
    JOIN pg_namespace pn ON pn.oid = p.relnamespace
    WHERE con.contype = 'f' AND hn.nspname = 'public' AND pn.nspname = 'public'
      AND h.relname IN ('modulos', 'moduloxrol', 'roles', 'usuario_rol', 'usuarios', 'qr_ubicacion', 'asignaciones', 'historial_incidencia', 'comentarios_incidencia', 'archivos_adjuntos', 'apoyos_incidencia', 'areas_responsables', 'estados_incidencia', 'incidencias', 'ubicaciones', 'edificios', 'categorias_incidencia', 'prioridades')
)
SELECT COALESCE(e.nombre, r.nombre) AS restriccion, e.hija AS hija_esperada, r.hija AS hija_real,
       e.campos_hija AS campos_hija_esperados, r.campos_hija AS campos_hija_reales,
       e.padre AS padre_esperado, r.padre AS padre_real,
       e.campos_padre AS campos_padre_esperados, r.campos_padre AS campos_padre_reales
FROM esperadas e FULL JOIN reales r USING (nombre)
WHERE e.hija IS DISTINCT FROM r.hija OR e.campos_hija IS DISTINCT FROM r.campos_hija
   OR e.padre IS DISTINCT FROM r.padre OR e.campos_padre IS DISTINCT FROM r.campos_padre
   OR r.convalidated IS DISTINCT FROM TRUE OR r.confmatchtype IS DISTINCT FROM 's'
   OR r.confdeltype IS DISTINCT FROM 'r' OR r.confupdtype IS DISTINCT FROM 'r'
ORDER BY restriccion;

-- Resumen final esperado: 18 tablas, 164 campos, 18 PK y 28 FK.
SELECT count(*) AS tablas,
       sum((SELECT count(*) FROM pg_attribute a WHERE a.attrelid = c.oid
            AND a.attnum > 0 AND NOT a.attisdropped)) AS campos,
       sum((SELECT count(*) FROM pg_constraint x WHERE x.conrelid = c.oid AND x.contype = 'p')) AS pk,
       sum((SELECT count(*) FROM pg_constraint x WHERE x.conrelid = c.oid AND x.contype = 'f')) AS fk
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
  AND c.relname IN ('modulos', 'moduloxrol', 'roles', 'usuario_rol', 'usuarios', 'qr_ubicacion', 'asignaciones', 'historial_incidencia', 'comentarios_incidencia', 'archivos_adjuntos', 'apoyos_incidencia', 'areas_responsables', 'estados_incidencia', 'incidencias', 'ubicaciones', 'edificios', 'categorias_incidencia', 'prioridades');
