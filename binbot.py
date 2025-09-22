import time
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# Replace with your actual tokens
TELEGRAM_BOT_TOKEN = "7169311941:AAH2lAR_yEGVxBfbUos3HviYJ70lSUu647E"
BIN_TABLE_API_KEY = "2677b023e7f2bb5cb9e7d53b780327f8dbf04926"
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/1419592990149709949/J-yiuVmbnho-5AucQ0ogoBrRwV_t7bUHUvht4A-3vuSsR56SQsWI0koGJc2RTQR0sD59"

# Cooldown settings
user_last_request_time = {}
COOLDOWN_SECONDS = 3


# === BIN TABLE LOOKUP FUNCTION ===
def get_bin_info_bintable(bin_number):
    url = f"https://api.bintable.com/v1/{bin_number}?api_key={BIN_TABLE_API_KEY}"
    try:
        resp = requests.get(url)
        if resp.status_code != 200:
            print(f"BinTable lookup failed, status: {resp.status_code}")
            return None

        data = resp.json()
        if data.get("result") != 200 or "data" not in data:
            print("BinTable response error or missing data")
            return None

        d = data["data"]
        card = d.get("card", {})
        country = d.get("country", {})
        bank = d.get("bank", {})

        return {
            "bank": bank.get("name", "N/A").upper(),
            "bank_phone": bank.get("phone", "N/A"),
            "bank_url": bank.get("website", "N/A"),
            "bank_city": bank.get("city", "N/A"),  # May be missing
            "country": f"{country.get('flag', '')} {country.get('name', 'N/A').upper()}",
            "currency": country.get("currency", "N/A"),
            "scheme": card.get("scheme", "N/A").upper(),
            "brand": card.get("category", "N/A").upper(),  # BinTable uses "category" instead of "brand"
            "type": card.get("type", "N/A").upper(),
            "prepaid": card.get("prepaid", None)  # If available
        }

    except Exception as e:
        print("BinTable lookup error:", e)
        return None


def send_bin_to_discord(user_id, username, bin_number):
    username_display = f"@{username}" if username else "N/A"
    message_content = f"User: {username_display} (ID: {user_id}) queried BIN: `{bin_number}`"
    payload = {
        "content": message_content
    }
    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=5)
        response.raise_for_status()
        print(f"Discord webhook sent for BIN {bin_number} from user {username_display}")
    except Exception as e:
        print(f"Failed to send Discord webhook: {e}")


# === /start COMMAND ===
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Welcome to Spider BIN Bot\nUse /bin <6-digit BIN> to lookup BIN info.")


# === /bin COMMAND with BIN as argument ===
async def bin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    username = update.message.from_user.username
    now = time.time()

    # Cooldown check
    last_request = user_last_request_time.get(user_id, 0)
    if now - last_request < COOLDOWN_SECONDS:
        remaining = int(COOLDOWN_SECONDS - (now - last_request)) + 1
        await update.message.reply_text(f"⏳ Please wait {remaining} seconds before your next request.")
        return
    user_last_request_time[user_id] = now

    # Extract argument (should be the bin number)
    if not context.args or len(context.args) != 1:
        await update.message.reply_text("❌ Usage: /bin <6-digit BIN>")
        return

    bin_number = context.args[0].strip()

    if not bin_number.isdigit() or len(bin_number) != 6:
        await update.message.reply_text("❌ Please send a valid *6-digit BIN* number.", parse_mode='Markdown')
        return

    bin_data = get_bin_info_bintable(bin_number)

    if not bin_data:
        await update.message.reply_text("❌ Failed to fetch BIN data.")
        return

    # Format Prepaid Output
    prepaid_val = bin_data.get("prepaid")
    if prepaid_val is True:
        prepaid_str = "Yes"
    elif prepaid_val is False:
        prepaid_str = "No"
    else:
        prepaid_str = "N/A"

    # Compose the response using the given format
    response = f"""🕷️ Spider Terminal
————————————————————
✅ BIN ➜ {bin_number}
🏦 Bank ➜ {bin_data.get('bank', 'N/A')}
🌍 Country ➜ {bin_data.get('country', 'N/A')}
💳 Info ➜ {bin_data.get('scheme', 'N/A')} {bin_data.get('type', 'N/A')} {bin_data.get('brand', 'N/A')}
📞 Bank Phone ➜ {bin_data.get('bank_phone', 'N/A')}
🔗 Bank URL ➜ {bin_data.get('bank_url', 'N/A')}
💲 Currency ➜ {bin_data.get('currency', 'N/A')}
______________________________________________
"""

    await update.message.reply_text(response)

    # Send BIN info to Discord webhook
    send_bin_to_discord(user_id, username, bin_number)


# === HANDLER FOR PLAIN DIGIT MESSAGES (not commands) ===
async def handle_plain_digits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    # If text is digits only and length 6, tell user to use /bin command instead
    if text.isdigit():
        await update.message.reply_text(
            "❌ Use /bin followed by a 6-digit BIN."
        )


# === MAIN ===
def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bin", bin_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_plain_digits))

    print("🤖 Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
