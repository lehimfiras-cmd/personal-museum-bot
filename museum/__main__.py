"""Entry point: python -m museum"""

import logging
import os
import sys

from dotenv import load_dotenv

from .bot import build_app
from .storage import Museum


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
    )
    # httpx logs full request URLs at INFO, and those contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")

    museum = Museum(os.getenv("MUSEUM_DB", "data/museum.db"))
    try:
        build_app(token, museum).run_polling()
    finally:
        museum.close()


if __name__ == "__main__":
    main()
