# Service language bot

The bot is available only to Telegram IDs listed in `ADMIN_IDS`. Its Telegram
command menu contains `/start` and `/language`; both open a Russian-first screen
with Uzbek and Russian language buttons. Selecting a button updates that screen.
All other messages and bot functions are disabled.

Set `BOT_TOKEN` and `ADMIN_IDS` in the hosting environment. Start the bot with
`python main.py`. Install dependencies from `requirements.txt`.
