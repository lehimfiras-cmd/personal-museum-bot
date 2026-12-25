"""Drives the real bot application offline, with Telegram's API replaced by a fake."""

import asyncio
import json

from telegram import Update
from telegram.request import BaseRequest

from museum.bot import PAGE_SIZE, build_app
from museum.storage import Museum

USER = {"id": 1, "is_bot": False, "first_name": "Test"}
CHAT = {"id": 1, "type": "private"}


class FakeTelegram(BaseRequest):
    """Records every API call and answers with a minimal valid response."""

    def __init__(self):
        self.calls = []

    read_timeout = 1

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    async def do_request(self, url, method, request_data=None, **kwargs):
        name = url.rsplit("/", 1)[-1]
        self.calls.append((name, request_data.parameters if request_data else {}))
        if name == "getMe":
            result = {"id": 99, "is_bot": True, "first_name": "Museum", "username": "museum_bot"}
        elif name == "answerCallbackQuery":
            result = True
        else:
            result = {"message_id": 1, "date": 0, "chat": CHAT, "text": "ok"}
        return 200, json.dumps({"ok": True, "result": result}).encode()


def run(museum, *steps):
    """Send steps to the bot; return the API calls it made in response.

    A step is message text, "photo:<file_id>" or "tap:<callback_data>".
    """
    telegram = FakeTelegram()
    errors = []

    async def scenario():
        app = build_app("123:TEST", museum, request=telegram)

        async def record(update, context):
            errors.append(context.error)

        app.add_error_handler(record)
        async with app:
            for i, step in enumerate(steps, start=1):
                await app.process_update(Update.de_json(make_update(i, step), app.bot))

    asyncio.run(scenario())
    assert errors == []
    return [call for call in telegram.calls if call[0] not in ("getMe", "answerCallbackQuery")]


def make_update(i, step):
    message = {"message_id": i, "date": 0, "chat": CHAT, "from": USER}
    if step.startswith("tap:"):
        query = {"id": str(i), "from": USER, "chat_instance": "1", "data": step[4:]}
        return {"update_id": i, "callback_query": query | {"message": message | {"text": "x"}}}
    if step.startswith("photo:"):
        size = {"file_id": step[6:], "file_unique_id": "u", "width": 9, "height": 9}
        return {"update_id": i, "message": message | {"photo": [size]}}
    message["text"] = step
    if step.startswith("/"):
        length = len(step.split()[0])
        message["entities"] = [{"type": "bot_command", "offset": 0, "length": length}]
    return {"update_id": i, "message": message}


def test_add_with_photo():
    museum = Museum(":memory:")
    calls = run(
        museum, "/add", "photo:abc", "Old camera", "Dad's <3", "June 1987", "🏺 Objects"
    )
    (exhibit,) = museum.list(1)
    assert (exhibit.title, exhibit.description) == ("Old camera", "Dad's <3")
    assert (exhibit.date, exhibit.category, exhibit.photo_id) == ("1987-06", "Objects", "abc")
    name, params = calls[-1]
    assert name == "sendPhoto"
    assert params["photo"] == "abc"
    assert "Dad&#x27;s &lt;3" in params["caption"]


def test_bad_answers_repeat_the_step():
    museum = Museum(":memory:")
    run(
        museum,
        *("/add", "not a photo", "skip"),
        *("t" * 101, "photo:ignored", "Title"),
        *("d" * 801, "Story"),
        *("someday", "2014"),
        *("Nonsense", "Memories"),
    )
    (exhibit,) = museum.list(1)
    assert (exhibit.title, exhibit.description) == ("Title", "Story")
    assert (exhibit.date, exhibit.category, exhibit.photo_id) == ("2014", "Memories", None)


def test_cancel_saves_nothing():
    museum = Museum(":memory:")
    run(museum, "photo:abc", "Title", "/cancel", "Story")
    assert museum.list(1) == []


def test_search_view_and_remove():
    museum = Museum(":memory:")
    museum.add(1, "Blue bicycle", "Learned to ride.", "1999", "Objects")
    calls = run(museum, "/search bicy", "/view_1", "tap:remove:1", "tap:keep:1")
    assert "/view_1" in calls[0][1]["text"]
    assert "Blue bicycle" in calls[1][1]["text"]
    assert len(museum.list(1)) == 1

    calls = run(museum, "tap:remove:1", "tap:confirm:1", "/view_1")
    assert museum.list(1) == []
    assert "no exhibit" in calls[-1][1]["text"]


def test_paging_and_categories():
    museum = Museum(":memory:")
    for i in range(PAGE_SIZE + 1):
        museum.add(1, f"Item {i}", "x", str(2000 + i), "Places")
    calls = run(museum, "/museum", "tap:page::1", "/categories", "tap:page:Places:0")
    assert "Item 0" in calls[0][1]["text"]
    assert f"Item {PAGE_SIZE}" not in calls[0][1]["text"]
    assert calls[1][0] == "editMessageText"
    assert f"Item {PAGE_SIZE}" in calls[1][1]["text"]
    assert "Item 0" in calls[3][1]["text"]


def test_empty_museum_and_help():
    calls = run(Museum(":memory:"), "/start", "/museum", "/categories", "/random", "/search")
    assert len(calls) == 5
