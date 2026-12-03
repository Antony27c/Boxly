"""plan elegido por el taller para el próximo período

El cambio de plan que pide el taller ya no rige al instante: queda en
``talleres.plan_proximo_codigo`` y se aplica con el próximo pago aprobado
(docs/Suscripciones.md). Así una demo o un piloto no suben de plan gratis y un
taller pago no usa un plan más caro que el que pagó. NULL = sin cambio pendiente.

Revision ID: b3e6d9f2a4c7
Revises: d8f1a3c5b7e2
Create Date: 2026-12-03 14:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "b3e6d9f2a4c7"
down_revision: Union[str, Sequence[str], None] = "d8f1a3c5b7e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("talleres") as batch_op:
        batch_op.add_column(sa.Column("plan_proximo_codigo", sa.String(length=20), nullable=True))
        batch_op.create_foreign_key(
            "fk_talleres_plan_proximo_codigo_planes", "planes",
            ["plan_proximo_codigo"], ["codigo"],
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("talleres") as batch_op:
        batch_op.drop_constraint("fk_talleres_plan_proximo_codigo_planes", type_="foreignkey")
        batch_op.drop_column("plan_proximo_codigo")
