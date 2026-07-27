from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

client: AsyncIOMotorClient = None
db = None


async def connect_db():
    global client, db
    settings.validate()
    client = AsyncIOMotorClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=5000,
    )
    db = client[settings.MONGODB_DB_NAME]
    await client.server_info()


async def close_db():
    global client
    if client:
        client.close()


def get_claims_collection():
    return db["claims"]


def get_audit_collection():
    return db["audit_log"]


def get_users_collection():
    return db["users"]
