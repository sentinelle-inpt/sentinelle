"""dashboards

Revision ID: 0007
Revises: 0006
"""
import sqlalchemy as sa
from alembic import op

from app.core.rls import protect

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('dashboards',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=160), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('organisation_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['organisation_id'], ['organisations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('dashboards', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_dashboards_organisation_id'), ['organisation_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_dashboards_project_id'), ['project_id'], unique=False)

    op.create_table('dashboard_versions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('dashboard_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('spec', sa.JSON(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('organisation_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['dashboard_id'], ['dashboards.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['organisation_id'], ['organisations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('dashboard_id', 'version')
    )
    with op.batch_alter_table('dashboard_versions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_dashboard_versions_dashboard_id'), ['dashboard_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_dashboard_versions_organisation_id'), ['organisation_id'], unique=False)

    protect('dashboards', 'dashboard_versions')


def downgrade() -> None:
    with op.batch_alter_table('dashboard_versions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_dashboard_versions_organisation_id'))
        batch_op.drop_index(batch_op.f('ix_dashboard_versions_dashboard_id'))

    op.drop_table('dashboard_versions')
    with op.batch_alter_table('dashboards', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_dashboards_project_id'))
        batch_op.drop_index(batch_op.f('ix_dashboards_organisation_id'))

    op.drop_table('dashboards')
