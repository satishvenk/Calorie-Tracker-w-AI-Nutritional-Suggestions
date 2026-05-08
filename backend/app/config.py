from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "postgresql+asyncpg://user:password@localhost/calorie_tracker"

    # External API keys
    usda_api_key: str = ""
    anthropic_api_key: str = ""
    nutritionix_app_id: str = ""
    nutritionix_api_key: str = ""

    # Provider selection
    barcode_provider: str = "open_food_facts"
    llm_provider: str = "claude"

    # Claude model for AI endpoints
    claude_model: str = "claude-sonnet-4-5-20250929"

    # Hardcoded user_id for single-user mode (auth stubbed)
    default_user_id: int = 1


settings = Settings()
