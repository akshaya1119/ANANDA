"""unique semester number per course

Revision ID: 0002
Revises: 0001

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_unique_constraint('uq_semester_course_number', 'semesters', ['course_id', 'number'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('uq_semester_course_number', 'semesters', type_='unique')
