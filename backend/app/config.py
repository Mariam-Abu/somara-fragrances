from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Somara Fragrances API"
    environment: str = "development"
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    admin_email: str = "admin@somara.test"
    admin_password: str
    cors_origins: str = "http://localhost:5173"
    paystack_mode: str = "test"
    paystack_test_secret_key: str | None = None
    paystack_test_public_key: str | None = None
    paystack_live_secret_key: str | None = None
    paystack_live_public_key: str | None = None
    paystack_test_callback_url: str | None = None
    paystack_live_callback_url: str | None = None
    paystack_secret_key: str | None = None
    paystack_public_key: str | None = None
    paystack_callback_url: str | None = None
    order_reservation_minutes: int = 30
    low_stock_threshold_10ml: int = Field(default=5, ge=0)
    low_stock_threshold_50ml: int = Field(default=5, ge=0)
    upload_directory: str = "uploads"
    max_upload_size_bytes: int = 5_000_000
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_starttls: bool = True
    email_delivery_mode: str = "preview"
    rate_limit_storage_uri: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def paystack_configuration(self, mode: str | None = None) -> tuple[str | None, str | None, str | None]:
        selected_mode = mode or self.paystack_mode
        if selected_mode == "test":
            secret_key = self.paystack_test_secret_key
            public_key = self.paystack_test_public_key
            callback_url = self.paystack_test_callback_url
        elif selected_mode == "live":
            secret_key = self.paystack_live_secret_key
            public_key = self.paystack_live_public_key
            callback_url = self.paystack_live_callback_url
        else:
            return None, None, None

        if selected_mode == self.paystack_mode:
            secret_key = secret_key or self.paystack_secret_key
            public_key = public_key or self.paystack_public_key
            callback_url = callback_url or self.paystack_callback_url
        return secret_key or None, public_key or None, callback_url or None

settings = Settings()
