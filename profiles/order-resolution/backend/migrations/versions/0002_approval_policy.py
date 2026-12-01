"""Add immutable per-case approval policy to the profile's business schema."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None
schema_manifest_sha256 = "06cc099509c7b62a402fadef9ce1b9dd8a86815d5194682fb16f2bac1bfd1d29"


def upgrade():
    op.execute("ALTER TABLE wf_cases ALTER COLUMN reviewer_id DROP NOT NULL")
    op.execute(
        "ALTER TABLE wf_cases ADD COLUMN approval_mode TEXT NOT NULL DEFAULT 'assigned_reviewer'"
    )
    op.execute("ALTER TABLE wf_cases ADD COLUMN approval_policy_version INTEGER NOT NULL DEFAULT 1")
    op.execute(
        """
        ALTER TABLE wf_cases ADD CONSTRAINT wf_cases_approval_mode_check
            CHECK (approval_mode IN ('assigned_reviewer', 'app_users'))
        """
    )
    op.execute(
        """
        ALTER TABLE wf_cases ADD CONSTRAINT wf_cases_approval_policy_version_check
            CHECK (approval_policy_version = 1)
        """
    )
    op.execute(
        """
        ALTER TABLE wf_cases ADD CONSTRAINT wf_cases_reviewer_policy_check CHECK (
            (approval_mode = 'assigned_reviewer' AND reviewer_id IS NOT NULL)
            OR (approval_mode = 'app_users' AND reviewer_id IS NULL)
        )
        """
    )


def downgrade():
    raise RuntimeError("Approval policy migration has no safe automatic downgrade.")
