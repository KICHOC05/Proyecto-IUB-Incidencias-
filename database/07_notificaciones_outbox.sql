-- Migracion incremental: no vuelve a ejecutar los modulos 01-06.
CREATE TABLE IF NOT EXISTS public.notificacion_outbox (
    incidencia_public_id uuid PRIMARY KEY REFERENCES public.incidencias(public_id),
    payload jsonb NOT NULL,
    intentos integer NOT NULL DEFAULT 0 CHECK (intentos >= 0),
    disponible_desde timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    entregado_en timestamptz NULL,
    ultimo_error_codigo varchar(80) NULL,
    creado timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_notificacion_outbox_pendientes
    ON public.notificacion_outbox (disponible_desde, creado) WHERE entregado_en IS NULL;
