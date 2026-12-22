import json
import logging
import os
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, SecretStr, model_validator


class Settings(BaseModel):
    mode: Literal["demo", "servicenow"] = "demo"
    db: str = ".local/demo.sqlite"
    user: str = "dispatcher"
    password: SecretStr = SecretStr("")
    evidence: Literal["fixture", "mcp"] = "fixture"
    model: str = "rules"
    maintainiq_path: Path = Path("../maintainIQ")
    sn_url: str = ""
    sn_user: str = "fieldpilot.api"
    sn_password: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def secure(self) -> "Settings":
        if self.mode == "servicenow":
            if self.evidence != "mcp" or len(self.password.get_secret_value()) < 16:
                raise ValueError("Live mode requires MCP and a strong dispatcher password")
            if (
                not self.sn_password.get_secret_value()
                or self.sn_user != "fieldpilot.api"
                or not self.sn_url
            ):
                raise ValueError("Dedicated ServiceNow account required")
            if self.db == ".local/demo.sqlite":
                raise ValueError("Use a separate live database")
        return self


def settings() -> Settings:
    env = {**dotenv_values(os.getenv("FP_ENV", ".env"), interpolate=False), **os.environ}
    keys = {
        k: k.upper() if k.startswith("sn_") or k == "maintainiq_path" else "FP_" + k.upper()
        for k in Settings.model_fields
    }
    return Settings.model_validate({k: env[key] for k, key in keys.items() if env.get(key)})


def event(name: str, run: str = "", detail: str = "") -> None:
    logging.getLogger("uvicorn.error").info(json.dumps(dict(event=name, run=run, detail=detail)))
