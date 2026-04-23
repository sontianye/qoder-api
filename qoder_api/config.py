from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # qodercli
    qoder_personal_access_token: str = ""
    qodercli_path: str = "qodercli"
    qoder_timeout: float = 120.0
    default_model_tier: str = "auto"
    max_conversation_turns: int = 20

    # NEW: Security controls
    disallowed_tools: list[str] = [
        "Bash", "Edit", "Write", "Read", "Glob", "Grep",
    ]
    max_turns: int = 1
    max_concurrent_requests: int = 10

    # NEW: Feature flags
    enable_images: bool = False
    enable_native_tools: bool = True

    # proxy auth (optional)
    api_key: str = ""

    # server
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    @property
    def qoder_pat(self) -> str:
        return self.qoder_personal_access_token


settings = Settings()
