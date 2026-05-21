import asyncio
import re
import logging
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
from openai import AsyncOpenAI
from .config import load_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

config = load_config()

app = AsyncApp(token=config.slack_bot_token)

openai_client = AsyncOpenAI(
    base_url=config.openai_endpoint,
    api_key=config.openai_api_key,
)


@app.event("app_mention")
async def handle_mention(event, say, client):
    user = event["user"]
    text = re.sub(r"<@[A-Z0-9]+>", "", event["text"]).strip()
    thread_ts = event.get("thread_ts", event["ts"])
    logger.info("mention received user=%s text=%s", user, text)

    await client.reactions_add(channel=event["channel"], name="thinking_face", timestamp=event["ts"])

    try:
        response = await openai_client.chat.completions.create(
            model=config.openai_model,
            messages=[
                {"role": "system", "content": config.system_prompt},
                {"role": "user", "content": text},
            ],
        )
        reply = response.choices[0].message.content
    except Exception as e:
        logger.error("openai error: %s", e)
        reply = f"Sorry, an error occurred: {e}"

    await client.reactions_remove(channel=event["channel"], name="thinking_face", timestamp=event["ts"])
    await say(reply, thread_ts=thread_ts)


async def main():
    handler = AsyncSocketModeHandler(app, config.slack_app_token)
    await handler.start_async()


if __name__ == "__main__":
    asyncio.run(main())
