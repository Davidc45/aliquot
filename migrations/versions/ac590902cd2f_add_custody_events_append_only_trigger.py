"""add custody_events append-only trigger

Revision ID: ac590902cd2f
Revises: 9bdcb7075d28
Create Date: 2026-09-14 03:33:14.470480

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'ac590902cd2f'
down_revision = '9bdcb7075d28'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE OR REPLACE FUNCTION prevent_custody_event_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'custody_events rows are append-only and cannot be % (id=%)', TG_OP, OLD.id;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER custody_events_no_update
        BEFORE UPDATE ON custody_events
        FOR EACH ROW EXECUTE FUNCTION prevent_custody_event_mutation();
    """)
    op.execute("""
        CREATE TRIGGER custody_events_no_delete
        BEFORE DELETE ON custody_events
        FOR EACH ROW EXECUTE FUNCTION prevent_custody_event_mutation();
    """)


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS custody_events_no_delete ON custody_events;")
    op.execute("DROP TRIGGER IF EXISTS custody_events_no_update ON custody_events;")
    op.execute("DROP FUNCTION IF EXISTS prevent_custody_event_mutation();")
