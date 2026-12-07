# Supabase migrations

The hosted database is a Supabase PostgreSQL project. The files in `migrations/` create its schema.

The schema is defined in one place only: the Alembic migrations in `backend/database/migrations/`. The SQL files here are exported from them, so they are never edited by hand.

## Applying the files

Pick one of these. All three end with the same tables.

**Let the backend do it.** The backend container runs `alembic upgrade head` every time it starts, so a new Supabase project gets its tables on the first deploy. Nothing has to be run by hand.

**SQL editor.** Open the SQL editor in the Supabase dashboard, paste the whole content of a file, and run it. Run the files in the order of their names, oldest first, and run each one only once.

**Supabase CLI.**

```bash
supabase link --project-ref <project-ref>
supabase db push
```

`db push` runs the files that the project has not seen yet.

Each file also updates Alembic's `alembic_version` table. Because of that the three ways can be mixed: after a file was applied by hand, the backend sees that the database is up to date and changes nothing.

## What the first file creates

- The ten application tables: `users`, `venues`, `events`, `registrations`, `agent_sessions`, `agent_runs`, `tool_calls`, `audit_logs`, `knowledge_documents`, `knowledge_chunks`
- The `vector` extension (pgvector) and the `knowledge_chunks.embedding vector(384)` column used for policy search
- The `alembic_version` table with the current revision

Only the backend uses these tables, through `DATABASE_URL`. They are not meant to be reached through Supabase's Data API, so do not grant them to the `anon` or `authenticated` roles.

## Adding a file after a schema change

1. Change the model and create the Alembic migration as usual (see `docs/database/database-design.md`).
2. From `backend/`, export only the new part. `--from` is the revision the database was at before, which is the `down_revision` written in the new migration file:

   ```bash
   uv run python -m database.supabase_sql --name add_event_tags --from 5c782a4ff039
   ```

3. Commit the new file in `supabase/migrations/` together with the Alembic migration.

The command does not connect to a database. It asks Alembic for the SQL of the migrations (`alembic upgrade --sql`) and leaves out `BEGIN` and `COMMIT`, because Supabase runs each file in a transaction of its own.

`backend/tests/test_supabase_sql.py` fails when the newest file here does not reach the newest Alembic revision.

## Connecting the backend

Copy a pooler connection string from **Connect** in the Supabase dashboard and use it as `DATABASE_URL`. A string that starts with `postgresql://` works as it is.

| Connection | Port | Works from Render |
| :--- | :--- | :--- |
| Transaction pooler | 6543 | Yes, and the one to prefer. The backend turns prepared statements off, which this pooler needs |
| Session pooler | 5432 | Yes |
| Direct connection | 5432 | No. It is IPv6 only unless the project has Supabase's paid IPv4 add-on |
