from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # App
    app_env: str = "development"
    max_retries: int = 5

    # Token to webhooksite para integração com api Kypcar
    webhook_site_token: str = "<token>"

    # Kypcar API
    kypcar_api_url: str = "https://dev.api.kypcar.com/v1/exam"
    kypcar_email: str = "email@mock.com"
    kypcar_password: str = "password"

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost/db"

    # RabbitMQ
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    dlqueue_ttl_hours: int = 1

    # Reservation defaults
    reservation_days: int = 1

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "+psycopg")


settings = Settings()
