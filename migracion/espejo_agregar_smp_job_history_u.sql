-- ============================================================================
-- Tabla del espejo `sismai` necesaria para TEMP.T_AUDITORIA.
--
-- El legacy arma TEMP.T_AUDITORIA con (migracion/cliente_windows/cr_repli.sql):
--   SELECT ID,NOMBREFORMA,NOMBRETABLA,EVENTO,NOMBREREGISTRO,IDREGISTRO,PC,
--          HUSUARIO,FECHA_OPE,STATUS
--     FROM SISMAI.SMP_JOB_HISTORY_U
--    WHERE STATUS IS NULL AND TO_CHAR(FECHA_OPE,'YYYY') >= '2019'
--
-- SMP_JOB_HISTORY_U no venia en el espejo inicial (se habia excluido por el
-- prefijo SMP_* como ruido de Enterprise Manager). Se crea antes de generar los
-- artefactos del pipeline para que `espejo_generar.py` la incluya en el parfile
-- de `imp`, en la exportacion CSV y en la carga a PostgreSQL.
--
-- Idempotente. La aplica `migracion/actualizar_espejo_pg.sh`; tambien se puede
-- ejecutar a mano:
--   docker exec -i sis_postgres_dev psql -U sis_user -d sis_salud_db \
--     -v ON_ERROR_STOP=1 < migracion/espejo_agregar_smp_job_history_u.sql
-- ============================================================================
CREATE TABLE IF NOT EXISTS "sismai"."SMP_JOB_HISTORY_U" (
    "ID"            double precision NOT NULL,
    "NOMBREFORMA"   character varying(60) NOT NULL,
    "NOMBRETABLA"   character varying(30) NOT NULL,
    "EVENTO"        numeric NOT NULL,
    "NOMBREREGISTRO" character varying(200) NOT NULL,
    "IDREGISTRO"    numeric NOT NULL,
    "PC"            character varying(20),
    "HUSUARIO"      numeric,
    "FECHA_OPE"     timestamp without time zone,
    "STATUS"        numeric
);
