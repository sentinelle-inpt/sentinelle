"""general entities and exchange rates

Revision ID: 0003
Revises: 0002
"""
import uuid

import sqlalchemy as sa
from alembic import op

from app.core.rls import protect

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def _backfill() -> None:
    """Give v1 records an entity, a variant, a date and observations. Runs as the table owner."""
    c = op.get_bind()
    meta = sa.MetaData()
    pr, ex, dr, ent, obs = (sa.Table(n, meta, autoload_with=c) for n in
                            ("processed_records", "executions", "data_records", "entities", "observations"))
    rows = c.execute(sa.select(pr, ex.c.project_id, dr.c.collected_at)
                     .join(ex, ex.c.id == pr.c.execution_id).join(dr, dr.c.id == pr.c.raw_record_id)
                     .order_by(dr.c.collected_at)).mappings().all()
    entities: dict = {}

    def new_id():                       # reflected SQLite tables hold UUIDs as text
        return uuid.uuid4() if c.dialect.name == "postgresql" else uuid.uuid4().hex

    for r in rows:
        offer = r["record_type"] == "product_offer" and r["entity"]
        variant = (r["attributes"] or {}).get("storage") if offer else None
        metrics = {"price": {"value": r["price"], "unit": None, "currency": r["currency"]}} if r["price"] is not None else {}
        c.execute(pr.update().where(pr.c.id == r["id"]).values(
            entity_type="smartphone" if offer else None, variant=variant, observed_at=r["collected_at"], metrics=metrics))
        if not offer:
            continue
        key = (r["project_id"], r["entity"])
        if key not in entities:
            entities[key] = new_id()
            c.execute(ent.insert().values(id=entities[key], project_id=key[0], entity_type="smartphone", name=key[1],
                                          first_seen=r["collected_at"], organisation_id=r["organisation_id"]))
        common = {"project_id": key[0], "execution_id": r["execution_id"], "processed_id": r["id"],
                  "entity_id": entities[key], "variant": variant, "competitor": r["competitor"],
                  "observed_at": r["collected_at"], "organisation_id": r["organisation_id"]}
        if r["price"] is not None:
            c.execute(obs.insert().values(id=new_id(), metric="price", value=r["price"], currency=r["currency"], **common))
        if r["availability"]:
            c.execute(obs.insert().values(id=new_id(), metric="availability", text_value=r["availability"], **common,
                                          value=None if r["availability"] == "unknown" else float(r["availability"] == "in_stock")))


def upgrade() -> None:
    op.create_table('fx_rates',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('base', sa.String(length=3), nullable=False),
    sa.Column('quote', sa.String(length=3), nullable=False),
    sa.Column('rate', sa.Float(), nullable=False),
    sa.Column('source', sa.String(length=120), nullable=False),
    sa.Column('organisation_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['organisation_id'], ['organisations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('organisation_id', 'day', 'base', 'quote')
    )
    with op.batch_alter_table('fx_rates', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_fx_rates_organisation_id'), ['organisation_id'], unique=False)

    op.create_table('entities',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('entity_type', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=300), nullable=False),
    sa.Column('first_seen', sa.DateTime(timezone=True), nullable=False),
    sa.Column('organisation_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['organisation_id'], ['organisations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('project_id', 'entity_type', 'name')
    )
    with op.batch_alter_table('entities', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_entities_organisation_id'), ['organisation_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_entities_project_id'), ['project_id'], unique=False)

    op.create_table('observations',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('execution_id', sa.Uuid(), nullable=False),
    sa.Column('processed_id', sa.Uuid(), nullable=False),
    sa.Column('entity_id', sa.Uuid(), nullable=False),
    sa.Column('variant', sa.String(length=120), nullable=True),
    sa.Column('competitor', sa.String(length=120), nullable=True),
    sa.Column('country', sa.String(length=2), nullable=True),
    sa.Column('metric', sa.String(length=40), nullable=False),
    sa.Column('value', sa.Float(), nullable=True),
    sa.Column('text_value', sa.String(length=120), nullable=True),
    sa.Column('unit', sa.String(length=20), nullable=True),
    sa.Column('currency', sa.String(length=3), nullable=True),
    sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('organisation_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['entity_id'], ['entities.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['execution_id'], ['executions.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['organisation_id'], ['organisations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['processed_id'], ['processed_records.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('observations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_observations_entity_id'), ['entity_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_observations_execution_id'), ['execution_id'], unique=False)
        batch_op.create_index('ix_observations_lookup', ['project_id', 'metric', 'observed_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_observations_organisation_id'), ['organisation_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_observations_processed_id'), ['processed_id'], unique=False)

    with op.batch_alter_table('data_sources', schema=None) as batch_op:
        batch_op.add_column(sa.Column('country', sa.String(length=2), nullable=True))
        batch_op.add_column(sa.Column('currency', sa.String(length=3), nullable=True))
        batch_op.add_column(sa.Column('entity_type', sa.String(length=40), nullable=True))

    with op.batch_alter_table('processed_records', schema=None) as batch_op:
        batch_op.add_column(sa.Column('entity_type', sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column('variant', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('country', sa.String(length=2), nullable=True))
        batch_op.add_column(sa.Column('observed_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('metrics', sa.JSON(), nullable=True))

    protect('fx_rates', 'entities', 'observations')
    _backfill()


def downgrade() -> None:
    with op.batch_alter_table('processed_records', schema=None) as batch_op:
        batch_op.drop_column('metrics')
        batch_op.drop_column('observed_at')
        batch_op.drop_column('country')
        batch_op.drop_column('variant')
        batch_op.drop_column('entity_type')

    with op.batch_alter_table('data_sources', schema=None) as batch_op:
        batch_op.drop_column('entity_type')
        batch_op.drop_column('currency')
        batch_op.drop_column('country')

    with op.batch_alter_table('observations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_observations_processed_id'))
        batch_op.drop_index(batch_op.f('ix_observations_organisation_id'))
        batch_op.drop_index('ix_observations_lookup')
        batch_op.drop_index(batch_op.f('ix_observations_execution_id'))
        batch_op.drop_index(batch_op.f('ix_observations_entity_id'))

    op.drop_table('observations')
    with op.batch_alter_table('entities', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_entities_project_id'))
        batch_op.drop_index(batch_op.f('ix_entities_organisation_id'))

    op.drop_table('entities')
    with op.batch_alter_table('fx_rates', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_fx_rates_organisation_id'))

    op.drop_table('fx_rates')
