# 🏛 Personal Museum Bot

A Telegram bot that turns objects, memories, photos and stories into museum
exhibits, and builds a searchable museum of your life.

<p>
  <img src="docs/exhibit.png" height="420" alt="An exhibit in Telegram: a photo of a white cat with its title, year, story and gallery">
  <img src="docs/place.png" height="420" alt="An exhibit in Telegram: a photo of a beach pool with its title, year, story and gallery">
</p>

Search for any word to find an exhibit again:

<img src="docs/search.png" width="700" alt="Searching for the word cat returns the matching exhibit">

## Features

- **Guided curation:** send a photo or `/add`, and the bot asks for a title, story, date and gallery.
- **Full-text search:** `/search grandma` ranks title matches first, matches partial words and ignores accents.
- **Honest dates:** "2014", "June 2014" and "21/06/2014" all work, and are shown only as precisely as you gave them.
- **Browsing:** a chronological tour, six galleries, and `/random` to rediscover something.
- **Private museums:** each Telegram user sees only their own exhibits, and the bot works only in private chats.

| Command | What it does |
| --- | --- |
| `/add` | Add a new exhibit |
| `/museum` | Walk through everything, oldest first |
| `/categories` | Browse by gallery |
| `/search <words>` | Search titles, stories, galleries and dates |
| `/random` | Revisit a random exhibit |
| `/cancel` | Stop adding an exhibit |

## Run it

Needs Python 3.10 or newer.

1. Message [@BotFather](https://t.me/BotFather) on Telegram, send `/newbot`, and copy the token.
2. Install the dependencies (Windows PowerShell):

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   Copy-Item .env.example .env
   ```

   On macOS or Linux, use `.venv/bin/python` and `cp`.
3. Paste the token into `.env`.
4. Start the bot:

   ```powershell
   .venv\Scripts\python -m museum
   ```

Run the tests with `.venv\Scripts\python -m pytest`. They need no token or network.

## How it works

```
museum/
  bot.py         Telegram handlers and the /add conversation
  storage.py     SQLite storage and FTS5 search
  formatting.py  Date parsing and exhibit placards
  __main__.py    Configuration and startup
```

- **Search** uses SQLite's FTS5 index, kept in sync by triggers and ranked with BM25. User input is
  quoted word by word, so search syntax can't break a query.
- **Photos** stay on Telegram's servers. The database stores only their `file_id`, which works only
  for the bot that received it, so changing to a different bot loses the photos.
- **Tests** drive the real bot application through whole conversations with the Telegram API faked.

Exhibits are stored unencrypted in `data/museum.db`, so whoever hosts the bot can read them.
