"""Organisations, organisation_id on every tenant-owned table, row-level security

Each v1 workspace becomes one organisation (same identifier), so nobody gains or loses access.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# table -> SQL giving the organisation of a row (organisation id = v1 workspace id)
OWNER = {
    "workspaces": "id",
    "workspace_members": "workspace_id",
    "projects": "workspace_id",
    **dict.fromkeys(("project_configs", "data_sources", "executions"),
                    "(SELECT p.organisation_id FROM projects p WHERE p.id = {t}.project_id)"),
    **dict.fromkeys(("tasks", "collections", "data_records", "processed_records", "analysis_results", "reports"),
                    "(SELECT e.organisation_id FROM executions e WHERE e.id = {t}.execution_id)"),
}
ORG = "NULLIF(current_setting('app.org_id', true), '')::uuid"
USER = "NULLIF(current_setting('app.user_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table("organisations",
                    sa.Column("id", sa.Uuid(), primary_key=True),
                    sa.Column("name", sa.String(160), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("memberships",
                    sa.Column("id", sa.Uuid(), primary_key=True),
                    sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("organisation_id", sa.Uuid(),
                              sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("role", sa.String(20), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                    sa.UniqueConstraint("user_id", "organisation_id"))
    op.create_index("ix_memberships_organisation_id", "memberships", ["organisation_id"])
    op.execute("INSERT INTO organisations (id, name, created_at) SELECT id, name, CURRENT_TIMESTAMP FROM workspaces")
    op.execute("INSERT INTO memberships (id, user_id, organisation_id, role, created_at) "
               "SELECT id, user_id, workspace_id, role, CURRENT_TIMESTAMP FROM workspace_members")

    for table, owner in OWNER.items():
        op.add_column(table, sa.Column("organisation_id", sa.Uuid(), nullable=True))
        op.execute(f"UPDATE {table} SET organisation_id = {owner.format(t=table)}")
        with op.batch_alter_table(table) as b:
            b.alter_column("organisation_id", existing_type=sa.Uuid(), nullable=False)
            b.create_foreign_key(f"fk_{table}_organisation_id", "organisations", ["organisation_id"], ["id"],
                                 ondelete="CASCADE")
            b.create_index(f"ix_{table}_organisation_id", ["organisation_id"])

    if op.get_bind().dialect.name != "postgresql":
        return
    for table in OWNER:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant ON {table} USING (organisation_id = {ORG}) "
                   f"WITH CHECK (organisation_id = {ORG})")
    for table in ("organisations", "memberships", "report_analysis_results"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant ON memberships USING (organisation_id = {ORG}) "
               f"WITH CHECK (organisation_id = {ORG})")
    op.execute(f"CREATE POLICY own_rows ON memberships FOR SELECT USING (user_id = {USER})")
    op.execute(f"CREATE POLICY tenant ON organisations USING (id = {ORG}) WITH CHECK (id = {ORG})")
    op.execute("CREATE POLICY member ON organisations FOR SELECT USING (EXISTS (SELECT 1 FROM memberships m "
               f"WHERE m.organisation_id = organisations.id AND m.user_id = {USER}))")
    op.execute("CREATE POLICY tenant ON report_analysis_results "
               "USING (EXISTS (SELECT 1 FROM reports r WHERE r.id = report_id)) "
               "WITH CHECK (EXISTS (SELECT 1 FROM reports r WHERE r.id = report_id))")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY tenant ON report_analysis_results")
        op.execute("DROP POLICY member ON organisations")          # it reads memberships
        op.execute("ALTER TABLE report_analysis_results DISABLE ROW LEVEL SECURITY")
        for table in OWNER:
            op.execute(f"DROP POLICY tenant ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    for table in reversed(list(OWNER)):
        with op.batch_alter_table(table) as b:
            b.drop_index(f"ix_{table}_organisation_id")
            b.drop_constraint(f"fk_{table}_organisation_id", type_="foreignkey")
            b.drop_column("organisation_id")
    op.drop_table("memberships")
    op.drop_table("organisations")
