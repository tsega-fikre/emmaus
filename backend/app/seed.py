import asyncio
import logging
from app.db.session import AsyncSessionLocal
from app.db.init_db import init_db_data

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    logger.info("Seeding database...")
    async with AsyncSessionLocal() as session:
        await init_db_data(session)
    logger.info("Seeding completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())

