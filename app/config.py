import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "E2EE Chat with Eye Biometrics"
    DATABASE_URL: str = "sqlite:///./eye_secure_chat.db"
    
    # JWT Secrets (In production, load these from environment variables)
    JWT_SECRET: str = os.getenv("JWT_SECRET", "super_secret_jwt_key_eye_movement_security_final_year_project")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2 hours for standard session
    TEMP_TOKEN_EXPIRE_MINUTES: int = 10     # 10 minutes for Phase 1 to Phase 2 transition
    
    # Server-side key to encrypt eye biometric templates in DB
    EYE_TEMPLATE_ENCRYPTION_KEY: str = os.getenv(
        "EYE_TEMPLATE_ENCRYPTION_KEY", 
        "3q2W9z$B&E)H@McQfTjWnZr4u7x!A%C*" # 32-character key for AES-256
    )

    class Config:
        case_sensitive = True

settings = Settings()
