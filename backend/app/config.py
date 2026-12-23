from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "postgresql+asyncpg://user:password@localhost/calorie_tracker"

    # Shared key every client must send in X-API-Key. Empty means every
    # /api/v1 request is refused (fail closed), never that the check is off.
    app_api_key: str = ""

    # External API keys
    usda_api_key: str = ""
    anthropic_api_key: str = ""
    nutritionix_app_id: str = ""
    nutritionix_api_key: str = ""

    # Provider selection
    barcode_provider: str = "open_food_facts"
    food_search_providers: list[str] = ["usda"]
    llm_provider: str = "claude"

    # Claude model for AI endpoints
    claude_model: str = "claude-sonnet-4-5-20250929"

    # Hardcoded user_id for single-user mode (auth stubbed)
    default_user_id: int = 1

    # RAG / Vector Database
    openai_api_key: str = ""
    vector_db_provider: str = "chroma"
    chroma_persist_dir: str = "./chroma_db"
    embedding_model: str = "text-embedding-3-small"
    rag_top_k: int = 5
    pinecone_api_key: str = ""
    pinecone_index_name: str = "calorie-tracker-nutrition"


settings = Settings()
