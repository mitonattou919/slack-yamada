import os
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Config:
    slack_bot_token: str
    slack_app_token: str
    openai_endpoint: str
    openai_api_key: str
    openai_model: str
    system_prompt: str


def load_config() -> Config:
    kv_uri = os.environ.get("KEY_VAULT_URI")
    if kv_uri:
        logger.info("loading config from Key Vault: %s", kv_uri)
        return _load_from_keyvault(kv_uri)
    logger.info("loading config from environment variables")
    return _load_from_env()


def _load_from_keyvault(vault_url: str) -> Config:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    client = SecretClient(vault_url=vault_url, credential=DefaultAzureCredential())
    return Config(
        slack_bot_token=client.get_secret("SLACK-BOT-TOKEN").value,
        slack_app_token=client.get_secret("SLACK-APP-TOKEN").value,
        openai_endpoint=client.get_secret("OPENAI-ENDPOINT").value,
        openai_api_key=client.get_secret("OPENAI-API-KEY").value,
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-5.4-nano"),
        system_prompt=os.environ.get(
            "SYSTEM_PROMPT",
            "You are a helpful assistant for the engineering team. Answer concisely and clearly.",
        ),
    )


def _load_from_env() -> Config:
    return Config(
        slack_bot_token=os.environ["SLACK_BOT_TOKEN"],
        slack_app_token=os.environ["SLACK_APP_TOKEN"],
        openai_endpoint=os.environ["OPENAI_ENDPOINT"],
        openai_api_key=os.environ["OPENAI_API_KEY"],
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-5.4-nano"),
        system_prompt=os.environ.get(
            "SYSTEM_PROMPT",
            "You are a helpful assistant for the engineering team. Answer concisely and clearly.",
        ),
    )
