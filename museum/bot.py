"""Telegram handlers: the guided /add conversation, browsing and search."""

from __future__ import annotations

import logging

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from telegram.request import BaseRequest

from .formatting import CATEGORIES, icon, listing_line, parse_date, placard
from .storage import Exhibit, Museum

log = logging.getLogger(__name__)

Context = ContextTypes.DEFAULT_TYPE

PHOTO, TITLE, DESCRIPTION, DATE, CATEGORY = range(5)

PAGE_SIZE = 8
MAX_TITLE = 100
MAX_DESCRIPTION = 800  # Telegram caps photo captions at 1024 characters.

# Private chats only: a museum is personal, and a group would see every reply.
PRIVATE = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
TEXT = PRIVATE & filters.TEXT & ~filters.COMMAND

COMMANDS = {
    "add": "Add a new exhibit",
    "museum": "Walk through your museum",
    "categories": "Browse by gallery",
    "search": "Search, e.g. /search grandma",
    "random": "Revisit a random exhibit",
    "cancel": "Stop adding an exhibit",
    "help": "Show this guide",
}


def _museum(context: Context) -> Museum:
    return context.bot_data["museum"]


# --- Adding an exhibit -------------------------------------------------------


async def add_start(update: Update, context: Context) -> int:
    context.user_data["draft"] = {}
    await update.message.reply_text(
        "🏛 A new exhibit! Send a photo of it, or tap Skip.",
        reply_markup=ReplyKeyboardMarkup(
            [["Skip"]], resize_keyboard=True, one_time_keyboard=True
        ),
    )
    return PHOTO


async def add_photo(update: Update, context: Context) -> int:
    """Also an entry point, so sending any photo starts a new exhibit."""
    photo_id = update.message.photo[-1].file_id  # Last one is the largest size.
    context.user_data["draft"] = {"photo_id": photo_id}
    return await _ask_title(update)


async def skip_photo(update: Update, context: Context) -> int:
    return await _ask_title(update)


async def _ask_title(update: Update) -> int:
    await update.message.reply_text(
        "What is the title of this exhibit?", reply_markup=ReplyKeyboardRemove()
    )
    return TITLE


async def add_title(update: Update, context: Context) -> int:
    title = " ".join(update.message.text.split())
    if len(title) > MAX_TITLE:
        await update.message.reply_text(f"Please keep the title under {MAX_TITLE} characters.")
        return TITLE
    context.user_data["draft"]["title"] = title
    await update.message.reply_text("Tell me its story. Why does it belong in your museum?")
    return DESCRIPTION


async def add_description(update: Update, context: Context) -> int:
    description = update.message.text.strip()
    if len(description) > MAX_DESCRIPTION:
        await update.message.reply_text(
            f"That's {len(description)} characters and the placard fits {MAX_DESCRIPTION}. "
            "Could you shorten it?"
        )
        return DESCRIPTION
    context.user_data["draft"]["description"] = description
    await update.message.reply_text(
        "When is it from? A year is enough: 2014, June 2014 or 21/06/2014.",
        reply_markup=ReplyKeyboardMarkup(
            [["Today"]], resize_keyboard=True, one_time_keyboard=True
        ),
    )
    return DATE


async def add_date(update: Update, context: Context) -> int:
    parsed = parse_date(update.message.text)
    if parsed is None:
        await update.message.reply_text(
            "I couldn't use that as a past date. Try 2014, June 2014 or 21/06/2014."
        )
        return DATE
    context.user_data["draft"]["date"] = parsed
    labels = [f"{emoji} {name}" for name, emoji in CATEGORIES.items()]
    await update.message.reply_text(
        "Which gallery should it hang in?",
        reply_markup=ReplyKeyboardMarkup(
            [labels[i : i + 2] for i in range(0, len(labels), 2)],
            resize_keyboard=True,
            one_time_keyboard=True,
        ),
    )
    return CATEGORY


async def add_category(update: Update, context: Context) -> int:
    words = update.message.text.split()
    category = words[-1].capitalize() if words else ""
    if category not in CATEGORIES:
        await update.message.reply_text("Please pick one of: " + ", ".join(CATEGORIES))
        return CATEGORY
    draft = context.user_data.pop("draft")
    exhibit = _museum(context).add(update.effective_user.id, category=category, **draft)
    await update.message.reply_text(
        "✨ Your exhibit is now on display.", reply_markup=ReplyKeyboardRemove()
    )
    await _show(update.message, exhibit)
    return ConversationHandler.END


async def add_cancel(update: Update, context: Context) -> int:
    context.user_data.pop("draft", None)
    await update.message.reply_text(
        "Okay, nothing was saved.", reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END


async def add_unexpected(update: Update, context: Context) -> None:
    """Returning None keeps the conversation on its current step."""
    await update.message.reply_text(
        "That doesn't fit this step. Answer the question above, or /cancel."
    )


# --- Browsing ----------------------------------------------------------------


async def help_command(update: Update, context: Context) -> None:
    commands = "\n".join(f"/{name}: {text}" for name, text in COMMANDS.items())
    await update.message.reply_text(
        "🏛 Welcome to your Personal Museum.\n\n"
        "Save objects, memories, photos and stories as exhibits, then search and "
        "revisit them. Send me a photo to begin, or use a command:\n\n" + commands
    )


async def _show(message: Message, exhibit: Exhibit) -> None:
    text = placard(exhibit)
    keyboard = _remove_button(exhibit.number)
    if exhibit.photo_id:
        await message.reply_photo(
            exhibit.photo_id, caption=text, parse_mode=ParseMode.HTML, reply_markup=keyboard
        )
    else:
        await message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard)


async def view(update: Update, context: Context) -> None:
    number = int(context.matches[0].group(1))
    exhibit = _museum(context).get(update.effective_user.id, number)
    if exhibit:
        await _show(update.message, exhibit)
    else:
        await update.message.reply_text(f"There is no exhibit No. {number} in your museum.")


async def random_exhibit(update: Update, context: Context) -> None:
    exhibit = _museum(context).random(update.effective_user.id)
    if exhibit:
        await _show(update.message, exhibit)
    else:
        await update.message.reply_text("Your museum is empty. /add your first exhibit!")


async def search(update: Update, context: Context) -> None:
    text = " ".join(context.args)
    if not text:
        await update.message.reply_text("What should I look for? Try /search grandma")
        return
    found = _museum(context).search(update.effective_user.id, text)
    if not found:
        await update.message.reply_text("Nothing in the archives matches that.")
        return
    lines = "\n".join(listing_line(exhibit) for exhibit in found)
    await update.message.reply_text(
        f"🔎 <b>Top matches</b>\n\n{lines}", parse_mode=ParseMode.HTML
    )


def _museum_page(
    museum: Museum, user_id: int, category: str, page: int
) -> tuple[str, InlineKeyboardMarkup | None]:
    """One page of the chronological tour. An empty category means all of them."""
    exhibits = museum.list(user_id, category or None)
    if not exhibits:
        return "Nothing on display here yet. /add an exhibit!", None

    last = (len(exhibits) - 1) // PAGE_SIZE
    page = min(page, last)  # The page may be gone if exhibits were removed.
    heading = f"{icon(category)} {category}" if category else "🏛 Your museum"
    lines = [listing_line(e) for e in exhibits[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]]
    text = f"<b>{heading}</b> · {len(exhibits)} on display\n\n" + "\n".join(lines)

    buttons = []
    if page > 0:
        buttons.append(InlineKeyboardButton("◀", callback_data=f"page:{category}:{page - 1}"))
    if page < last:
        buttons.append(InlineKeyboardButton("▶", callback_data=f"page:{category}:{page + 1}"))
    return text, InlineKeyboardMarkup([buttons]) if buttons else None


async def tour(update: Update, context: Context) -> None:
    text, keyboard = _museum_page(_museum(context), update.effective_user.id, "", 0)
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard)


async def turn_page(update: Update, context: Context) -> None:
    query = update.callback_query
    await query.answer()
    category, page = context.matches[0].groups()
    text, keyboard = _museum_page(
        _museum(context), update.effective_user.id, category, int(page)
    )
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard)


async def categories(update: Update, context: Context) -> None:
    counts = _museum(context).categories(update.effective_user.id)
    if not counts:
        await update.message.reply_text("Your museum is empty. /add your first exhibit!")
        return
    buttons = [
        [InlineKeyboardButton(f"{icon(name)} {name} ({n})", callback_data=f"page:{name}:0")]
        for name, n in counts
    ]
    await update.message.reply_text(
        "Choose a gallery:", reply_markup=InlineKeyboardMarkup(buttons)
    )


# --- Removing an exhibit -----------------------------------------------------


def _remove_button(number: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🗑 Remove", callback_data=f"remove:{number}")]]
    )


async def remove(update: Update, context: Context) -> None:
    """Remove -> Yes / Keep it, all on the buttons below the exhibit."""
    query = update.callback_query
    await query.answer()
    action, number = context.matches[0].group(1), int(context.matches[0].group(2))
    if action == "remove":
        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("Yes, remove it", callback_data=f"confirm:{number}"),
                    InlineKeyboardButton("Keep it", callback_data=f"keep:{number}"),
                ]
            ]
        )
        await query.edit_message_reply_markup(keyboard)
    elif action == "keep":
        await query.edit_message_reply_markup(_remove_button(number))
    else:
        removed = _museum(context).delete(update.effective_user.id, number)
        await query.edit_message_reply_markup(None)
        await context.bot.send_message(
            update.effective_chat.id,
            f"Exhibit No. {number} was removed."
            if removed
            else f"Exhibit No. {number} was already gone.",
        )


# --- Wiring ------------------------------------------------------------------


async def on_error(update: object, context: Context) -> None:
    log.error("Error while handling an update", exc_info=context.error)


async def _publish_commands(app: Application) -> None:
    await app.bot.set_my_commands([BotCommand(*item) for item in COMMANDS.items()])


def build_app(token: str, museum: Museum, request: BaseRequest | None = None) -> Application:
    """Build the application. Tests pass a fake `request` to stay offline."""
    builder = Application.builder().token(token).post_init(_publish_commands)
    if request is not None:
        builder = builder.request(request).get_updates_request(request)
    app = builder.build()
    app.bot_data["museum"] = museum

    photo = MessageHandler(PRIVATE & filters.PHOTO, add_photo)
    add = CommandHandler("add", add_start, PRIVATE)
    app.add_handler(
        ConversationHandler(
            entry_points=[add, photo],
            states={
                PHOTO: [
                    photo,
                    MessageHandler(TEXT & filters.Regex(r"(?i)^\s*skip\s*$"), skip_photo),
                ],
                TITLE: [MessageHandler(TEXT, add_title)],
                DESCRIPTION: [MessageHandler(TEXT, add_description)],
                DATE: [MessageHandler(TEXT, add_date)],
                CATEGORY: [MessageHandler(TEXT, add_category)],
            },
            fallbacks=[
                CommandHandler("cancel", add_cancel, PRIVATE),
                add,
                MessageHandler(PRIVATE & ~filters.COMMAND, add_unexpected),
            ],
        )
    )
    app.add_handler(CommandHandler(["start", "help"], help_command, PRIVATE))
    app.add_handler(CommandHandler("museum", tour, PRIVATE))
    app.add_handler(CommandHandler("categories", categories, PRIVATE))
    app.add_handler(CommandHandler("search", search, PRIVATE))
    app.add_handler(CommandHandler("random", random_exhibit, PRIVATE))
    app.add_handler(CommandHandler("cancel", add_cancel, PRIVATE))
    app.add_handler(MessageHandler(PRIVATE & filters.Regex(r"^/view_(\d{1,9})$"), view))
    app.add_handler(CallbackQueryHandler(turn_page, r"^page:(\w*):(\d+)$"))
    app.add_handler(CallbackQueryHandler(remove, r"^(remove|confirm|keep):(\d+)$"))
    app.add_error_handler(on_error)
    return app
