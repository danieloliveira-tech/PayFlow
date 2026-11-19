DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'gold_readonly'
    ) THEN
        CREATE ROLE gold_readonly NOLOGIN;
    END IF;
END $$;

REVOKE ALL ON SCHEMA bronze, silver, pipeline FROM gold_readonly;

GRANT USAGE ON SCHEMA gold TO gold_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA gold TO gold_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA gold
    GRANT SELECT ON TABLES TO gold_readonly;