import re
from dotenv import dotenv_values
from pydantic.v1 import BaseSettings, Field
from dotenv import load_dotenv
from loguru import logger
import os
from typing import Optional

logger.debug("Status load env {e}", e=load_dotenv(".env", override=True))

# All env keys in `.env` / `.env.example` are namespaced with this prefix
# (e.g. BE_DATABASE_URL). Field names in `BaseSetting` stay unprefixed, so app
# code keeps reading `settings.DATABASE_URL`.
ENV_PREFIX = "BE_"


def strip_env_prefix(key):
    return key[len(ENV_PREFIX):] if key.startswith(ENV_PREFIX) else key


def build_routers(routers):
    result = {}
    for router in routers.split(","):
        selected_end_point = re.findall(r"\[([^\]]+)\]", router)
        if selected_end_point:
            router = router.split("[")[0]
            result[router] = selected_end_point[0].split(":")
        else:
            result[router] = None

    return result


class BaseSetting(BaseSettings):
    
    EXCLUDE_UPLOAD_EXTENSIONS: Optional[str] = Field(default=None)
    
    KAFKA_SERVER: Optional[str] = Field(default=None)
    KAFKA_TOPIC_FILE_EXTRACTION: Optional[str] = Field(default=None)
    KAFKA_MAX_REQUEST: Optional[int] = Field(default=1048576)

    # SQLAlchemy (PostgreSQL) connection — the single database backend.
    DATABASE_URL: str

    REDIS_HOST: str
    REDIS_PORT: int
    REDIS_PASSWORD: str
    REDIS_DB: int

    GOOGLE_CLIENT_ID: Optional[str] = Field(default=None)
    GOOGLE_CLIENT_SECRET: Optional[str] = Field(default=None)


    JWT_SECRET: str
    JWT_ALGORITH: str
    JWT_EXPIRED: int
    JWT_REFRESH: int = Field(default=604800)
    JWT_ACTIVE: bool

    BASE_RESPONSE_CASE: str
    CORS_ORIGINS: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173"
    )

    ACTIVE_ROUTERS: dict
    ENABLED_ROUTERS: str = Field(default="")


    PROOFY_API_KEY: str
    PROOFY_URL: str

    ENC_ACTIVE: bool = Field(default=False)
    ENC_SECRET: str
    ENC_SECRET_PERMISSION: str

    RATE_LIMIT: int = Field(default=100000)
    RATE_LIMIT_WINDOW: int = Field(default=60)
    ACCOUNT_LOCK_TIME: int = Field(default=600)
    ACCOUNT_FAIL_LIMIT: int = Field(default=5)

    COPYRIGHT: str = Field(
        default="Copyright (c) 2023 eBdesk Teknologi. All Rights Reserved."
    )


    MAX_THREADS_WORKERS: int = Field(default=64)
    SMTP_EMAIL: str
    SMTP_PASSWORD: Optional[str] = Field(default=None)
    SMTP_HOST: str
    SMTP_PORT: int
    SMTP_USE_TLS: Optional[bool] = Field(default=None)
    SMTP_TYPE: Optional[str] = Field(default=None)
    SMTP_SENDER: Optional[str] = Field(default=None)
    S3FS_KEY: str
    S3FS_SECRET: str
    S3FS_END_POINT: str
    S3FS_PATH_AGENT: str  

    class Config:
        env_file = ".env"
        env_prefix = ENV_PREFIX


class Setting:
    instance = None

    def __new__(cls, *args, **kwargs):
        global settings
        if cls.instance is None:
            if kwargs.get("file"):
                file_env = dotenv_values(kwargs["file"])
                current_env = BaseSetting().dict()
                env_values = {}
                for _key in file_env.keys():
                    if not _key.startswith(ENV_PREFIX):
                        logger.warning(
                            "Ignoring env key {k} — expected {p} prefix", k=_key, p=ENV_PREFIX
                        )
                        continue
                    _field = strip_env_prefix(_key)
                    if _field in current_env:
                        env_values[_field] = os.getenv(_key, "")

                if kwargs.get("update_env"):
                    new_env = {}
                    for env in kwargs.get("update_env").split(" "):
                        _key, _, _value = env.partition("=")
                        _field = strip_env_prefix(_key)
                        if _field in env_values:
                            new_env[_field] = _value
                    env_values.update(new_env)

                if kwargs.get("routers"):
                    env_values["ACTIVE_ROUTERS"] = build_routers(kwargs.get("routers"))
                else:
                    env_values["ACTIVE_ROUTERS"] = ""
                cls.instance = BaseSetting(**env_values)
                settings = cls.instance
        return cls.instance


settings = Setting()
