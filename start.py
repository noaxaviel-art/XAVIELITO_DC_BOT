import os
import sys
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOT_DIR = os.path.join(BASE_DIR, 'discord-font-bot')
sys.path.insert(0, BOT_DIR)

os.chdir(BOT_DIR)

from bot import bot
from webhook_panel import app


@app.route('/health')
def health():
    return 'ok'


def run_bot():
    token = os.environ.get('DISCORD_TOKEN')
    if not token:
        token_path = os.path.join(BOT_DIR, 'token.txt')
        if os.path.exists(token_path):
            with open(token_path, 'r', encoding='utf-8') as f:
                token = f.read().strip()
    if not token:
        print("ERROR: Token de Discord no encontrado. Pon DISCORD_TOKEN en env o en token.txt")
        return
    print("Bot de Discord iniciando...")
    bot.run(token)


if __name__ == '__main__':
    t = threading.Thread(target=run_bot, daemon=True)
    t.start()

    port = int(os.environ.get('PORT', 5050))
    print(f"Panel web en http://0.0.0.0:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
