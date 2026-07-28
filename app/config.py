import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    MONGODB_URI: str = os.getenv("MONGODB_URI", "")
    MONGODB_DB_NAME: str = os.getenv("MONGODB_DB_NAME", "")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRY_MINUTES: int = int(os.getenv("JWT_EXPIRY_MINUTES", "60"))
    SLM_MODEL_NAME: str = os.getenv("SLM_MODEL_NAME", "phi4-mini")
    SLM_ENDPOINT: str = os.getenv("SLM_ENDPOINT", "http://localhost:11434/api/generate")
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))
    TEMP_DIR: str = os.getenv("TEMP_DIR", "./tmp/claims_processing")

    def validate(self):
        if not self.MONGODB_URI:
            raise ValueError("MONGODB_URI environment variable is not set")
        if not self.MONGODB_DB_NAME:
            raise ValueError("MONGODB_DB_NAME environment variable is not set")
        if not self.JWT_SECRET:
            raise ValueError("JWT_SECRET environment variable is not set")
        if not self.AWS_ACCESS_KEY_ID:
            raise ValueError("AWS_ACCESS_KEY_ID environment variable is not set")
        if not self.AWS_SECRET_ACCESS_KEY:
            raise ValueError("AWS_SECRET_ACCESS_KEY environment variable is not set")


def get_settings():
    return settings


settings = Settings()
