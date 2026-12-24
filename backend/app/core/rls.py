"""Row-level security for tables created by a migration."""
from alembic import op

ORG = "NULLIF(current_setting('app.org_id', true), '')::uuid"


def protect(*tables: str) -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for t in tables:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant ON {t} USING (organisation_id = {ORG}) WITH CHECK (organisation_id = {ORG})")
