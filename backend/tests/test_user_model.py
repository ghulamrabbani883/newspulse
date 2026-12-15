import pytest
from sqlalchemy import text

from app.core.database import engine


@pytest.mark.asyncio
async def test_users_table_exists():
    async with engine.connect() as connection:
        result = await connection.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = 'users'
                )
                """
            )
        )

    assert result.scalar_one() is True
