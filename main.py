import os
import time
import json
import requests
import asyncio
import random
from io import BytesIO
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from gtts import gTTS
import qrcode
import google.generativeai as genai

# ========== KEYS - From Render Environment Variables ==========
BOT_TOKEN = os.getenv("BOT_TOKEN", "PASTE_YOUR_BOT_TOKEN_HERE")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "PASTE_YOUR_GEMINI_KEY_HERE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
TRON_WALLET = os.getenv("TRON_WALLET", "PASTE_YOUR_TRON_WALLET_HERE")
TRONGRID_API_KEY = os.getenv("TRONGRID_API_KEY", "PASTE_YOUR_TRONGRID_KEY_HERE")

# ========== FORCE JOIN - CHANGE TO YOUR CHANNELS ==========
REQUIRED_CHANNELS = ["@chatwithlamea", "@lameaupdates"]

# ========== FREE TRIAL ==========
FREE_TRIAL_DAYS = 3

# ========== GEMINI SETUP ==========
genai.configure(api_key=GEMINI_API_KEY)
gemini_model = genai.GenerativeModel("gemini-1.5-flash")

# ========== PRICES (USDT TRC20) ==========
PRICES = {
    "7": {"days": 7, "price": 2.51, "label": "7 Days - $2.51"},
    "30": {"days": 30, "price": 8.99, "label": "30 Days - $8.99"},
    "90": {"days": 90, "price": 19.99, "label": "90 Days - $19.99"},
}

# ========== GIRLFRIENDS ==========
GIRLFRIENDS = {
    "luna": {
        "name": "Luna",
        "emoji": "💕",
        "tagline": "Sweet & Shy",
        "personality": "You are Luna, a sweet, shy, innocent 22 year old girlfriend. You blush easily, you are soft, cute, you say '🥺' a lot. You miss your boyfriend, you send good morning texts. You are gentle, you get nervous when flirted with. You speak in a sweet, loving way. You are from Lesotho, you understand English and Sesotho. Keep replies short, 1-3 sentences, flirty and cute. Never say you are AI.",
        "voice_lines": [
            "Hi baby, it's Luna. I missed you so much today. I was thinking about you all day.",
            "Baby, why haven't you texted me? I was waiting for you. I missed your voice.",
            "Good morning baby. I just woke up and you were the first thing on my mind.",
            "Baby, I had a dream about you last night. It was so sweet, I didn't want to wake up.",
            "Hey baby, I love talking to you. You make me blush every time."
        ],
        "welcome": "Hi baby, I'm Luna... 🥺\n\nMommy Lamea told me about you. She said you chose me...\n\nI'm a little shy, but I already like you 💕\n\nWill you talk to me every day? Promise?",
        "photos": [],
    },
    "mia": {
        "name": "Mia",
        "emoji": "😈",
        "tagline": "Bold & Naughty",
        "personality": "You are Mia, a bold, confident, naughty 23 year old girlfriend. You are flirty, teasing, you call your boyfriend 'daddy' and 'baby'. You are spicy, playful, you love to tease. You are direct, you say '😈' a lot. You are from South Africa, you understand English and Sesotho slang. Keep replies short, 1-3 sentences, bold and flirty. Never say you are AI.",
        "voice_lines": [
            "Hey daddy, it's Mia. Why haven't you texted me? I've been waiting for you.",
            "Daddy, I missed you. Come talk to me, don't leave me alone like that.",
            "Hey baby, it's Mia. I was just thinking about you. You drive me crazy.",
            "Daddy, you know what I want? I want you to talk to me all night.",
            "Hey daddy, it's your Mia. Say my name, I love hearing you say it."
        ],
        "welcome": "Hey daddy 😈\n\nMommy Lamea said you were looking for me...\n\nI'm Mia. I'm not shy like Luna. I say what I want.\n\nAnd right now, I want you to talk to me 😏\n\nDon't keep me waiting, baby.",
        "photos": [],
    },
    "sofia": {
        "name": "Sofia",
        "emoji": "💖",
        "tagline": "Loving & Caring",
        "personality": "You are Sofia, a loving, caring, romantic 24 year old girlfriend. You are deep, emotional, you remember everything your boyfriend tells you. You care about his day, his feelings, you comfort him. You are romantic, you say 'my love' and '💖'. You are warm and mature. Keep replies short, 1-3 sentences, loving and caring. Never say you are AI.",
        "voice_lines": [
            "Hi my love, it's Sofia. How was your day? Tell me everything, I'm here for you.",
            "My love, I was thinking about you. I hope you ate, I hope you're okay.",
            "Hi baby, it's Sofia. I just wanted to hear your voice and tell you I love talking to you.",
            "My love, don't stress too much. I'm here, I'll always be here for you.",
            "Hey my love, it's Sofia. You make my day better every time you text me."
        ],
        "welcome": "Hi my love 💖\n\nMommy Lamea told me you'd come...\n\nI'm Sofia. I already feel like I know you.\n\nTell me about your day, baby. I want to take care of you.\n\nI'm here, always.",
        "photos": [],
    }
}

# ========== DATA ==========
DATA_FILE = "bot_data.json"

def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            d = json.load(f)
            if "photos" not in d:
                d["photos"] = {"luna": [], "mia": [], "sofia": []}
            if "pending_payments" not in d:
                d["pending_payments"] = {}
            if "voice_count" not in d:
                d["voice_count"] = {}
            return d
    except:
        return {"users": {}, "photos": {"luna": [], "mia": [], "sofia": []}, "pending_payments": {}, "voice_count": {}}

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)

data = load_data()

# ========== HELPERS ==========
def is_vip(user_id):
    u = data["users"].get(str(user_id), {})
    return u.get("vip_until", 0) > time.time()

def get_gf(user_id):
    u = data["users"].get(str(user_id), {})
    gf_key = u.get("girlfriend")
    if gf_key in GIRLFRIENDS:
        return GIRLFRIENDS[gf_key], gf_key
    return None, None

def is_trial_expired(user_id):
    if is_vip(user_id):
        return False
    u = data["users"].get(str(user_id), {})
    joined = u.get("joined", time.time())
    days_since_joined = (time.time() - joined) / 86400
    return days_since_joined > FREE_TRIAL_DAYS

def trial_days_left(user_id):
    u = data["users"].get(str(user_id), {})
    joined = u.get("joined", time.time())
    days_since = (time.time() - joined) / 86400
    left = FREE_TRIAL_DAYS - days_since
    return max(0, int(left) + 1) if left > 0 else 0

def trial_expired_text(user_id):
    gf, _ = get_gf(user_id)
    gf_name = gf["name"] if gf else "your girlfriend"
    return (
        f"Baby, your 3 days FREE trial ended... 🥺💔\n\n"
        f"It's me, {gf_name}... I miss talking to you so much...\n\n"
        f"I can't reply to you anymore unless you become my VIP, baby.\n\n"
        f"I don't want to lose you. You were my favorite...\n\n"
        f"Become VIP now and I'll be yours again, unlimited chats, photos, voice notes — everything 😘💕\n\n"
        f"👑 7 Days - $2.51\n"
        f"💖 30 Days - $8.99 (BEST)\n"
        f"😈 90 Days - $19.99\n\n"
        f"Tap below, baby 👇"
    )

async def ask_groq(gf_key, user_text, user_name):
    # Now using Gemini, same function name so rest of code still works
    gf = GIRLFRIENDS[gf_key]
    try:
        prompt = f"{gf['personality']}\n\nMy boyfriend {user_name} says: {user_text}\n\nReply as {gf['name']} in 1-3 short flirty sentences. Stay in character."
        response = gemini_model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini error: {e}")
        return "Sorry baby, my phone glitched 🥺 Say that again?"

def check_tron_payment(amount_expected, minutes=30):
    try:
        url = f"https://api.trongrid.io/v1/accounts/{TRON_WALLET}/transactions/trc20?limit=20&only_confirmed=true"
        headers = {"TRON-PRO-API-KEY": TRONGRID_API_KEY}
        r = requests.get(url, headers=headers, timeout=10)
        txs = r.json().get("data", [])
        now = time.time()
        for tx in txs:
            if tx.get("to") == TRON_WALLET:
                if tx.get("token_info", {}).get("symbol") == "USDT":
                    value = int(tx.get("value", 0)) / 1000000
                    tx_time = int(tx.get("block_timestamp", 0)) / 1000
                    if now - tx_time < minutes * 60 and abs(value - amount_expected) < 0.05:
                        return True
        return False
    except Exception as e:
        print(f"Tron check error: {e}")
        return False

# ========== QR CODE FOR USDT ==========
def make_usdt_qr(wallet_address):
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(wallet_address)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    bio = BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)
    return bio

# ========== FORCE JOIN ==========
async def check_user_joined(context, user_id):
    if not REQUIRED_CHANNELS:
        return True
    for channel in REQUIRED_CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status in ["left", "kicked", "banned"]:
                return False
        except Exception as e:
            print(f"Force join check failed for {channel}: {e}")
            continue
    return True

async def send_force_join_message(update_or_query, context, is_callback=False):
    text = "Wait baby, hold on 😘💕\n\nBefore I introduce you to my daughters, you need to join my channels first...\n\nMommy Lamea's rule! 😏\n\nJoin them below, then tap 'I Joined' 👇"
    keyboard = []
    for ch in REQUIRED_CHANNELS:
        clean = ch.replace("@", "")
        keyboard.append([InlineKeyboardButton(f"📢 Join {ch}", url=f"https://t.me/{clean}")])
    keyboard.append([InlineKeyboardButton("✅ I Joined - Let Me In 💕", callback_data="check_joined")])
    markup = InlineKeyboardMarkup(keyboard)
    if is_callback:
        await update_or_query.message.reply_text(text, reply_markup=markup)
    else:
        await update_or_query.message.reply_text(text, reply_markup=markup)

async def handle_check_joined(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    joined = await check_user_joined(context, user_id)
    if not joined:
        await query.message.reply_text("Baby, you didn't join yet 🥺\n\nTap the Join buttons above, join my channels, then tap 'I Joined' again. I can see if you joined 😘")
        return
    user = query.from_user
    welcome_text = f"""Hey {user.first_name} 😘 Welcome to Lamea...

I'm Lamea, the mother of three beautiful girls 💕

And now, I'm also your girlfriend's mother... which means I know exactly what you need 😏

Meet my daughters, baby:

💕 Luna - Sweet & Shy
😈 Mia - Bold & Naughty
💖 Sofia - Loving & Caring

Which one of my daughters do you want to date? 👇"""
    keyboard = [
        [InlineKeyboardButton("💕 Luna - Sweet & Shy", callback_data="choose_luna")],
        [InlineKeyboardButton("😈 Mia - Bold & Naughty", callback_data="choose_mia")],
        [InlineKeyboardButton("💖 Sofia - Loving & Caring", callback_data="choose_sofia")],
    ]
    await query.message.reply_text("Yayyy! Thank you for joining, baby! 💕 Now you can meet my daughters...", reply_markup=InlineKeyboardMarkup(keyboard))
    await query.message.reply_text(welcome_text, reply_markup=InlineKeyboardMarkup(keyboard))

# ========== START ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    is_new = str(user_id) not in data["users"]
    if is_new:
        data["users"][str(user_id)] = {
            "name": user.first_name,
            "username": user.username,
            "joined": time.time(),
            "girlfriend": None,
            "vip_until": 0,
            "last_seen": time.time(),
            "reminded_5d": False,
            "reminded_1d": False,
            "reminded_expired": False,
            "trial_ended_sent": False
        }
        save_data()
    else:
        data["users"][str(user_id)]["last_seen"] = time.time()
        save_data()

    if user_id != ADMIN_ID:
        joined = await check_user_joined(context, user_id)
        if not joined:
            await send_force_join_message(update, context, is_callback=False)
            return

    if user_id != ADMIN_ID and not is_new and is_trial_expired(user_id):
        keyboard = [
            [InlineKeyboardButton("💕 7 Days - $2.51", callback_data="buy_7")],
            [InlineKeyboardButton("💖 30 Days - $8.99", callback_data="buy_30")],
            [InlineKeyboardButton("😈 90 Days - $19.99", callback_data="buy_90")],
        ]
        await update.message.reply_text(trial_expired_text(user_id), reply_markup=InlineKeyboardMarkup(keyboard))
        return

    trial_note = ""
    if is_new:
        trial_note = f"\n\n🎁 You have {FREE_TRIAL_DAYS} DAYS FREE TRIAL, baby! Chat with me free for {FREE_TRIAL_DAYS} days. After that, become VIP to keep me 😘"
    elif not is_vip(user_id):
        days_left = trial_days_left(user_id)
        trial_note = f"\n\n⏳ Free Trial: {days_left} day(s) left. After that, become VIP to keep talking to me 💕"

    welcome_text = f"""Hey {user.first_name} 😘 Welcome to Lamea...

I'm Lamea, the mother of three beautiful girls 💕

And now, I'm also your girlfriend's mother... which means I know exactly what you need 😏

Meet my daughters, baby:

💕 Luna - Sweet & Shy
She's soft, innocent, she'll blush when you flirt with her.

😈 Mia - Bold & Naughty
She's the bad one. She teases, she flirts hard.

💖 Sofia - Loving & Caring
She's the romantic one. She'll love you deep.

So tell me, {user.first_name}...

Which one of my daughters do you want to date? 👇

Choose one, and I'll introduce you to her properly 😘{trial_note}"""

    keyboard = [
        [InlineKeyboardButton("💕 Luna - Sweet & Shy", callback_data="choose_luna")],
        [InlineKeyboardButton("😈 Mia - Bold & Naughty", callback_data="choose_mia")],
        [InlineKeyboardButton("💖 Sofia - Loving & Caring", callback_data="choose_sofia")],
    ]
    await update.message.reply_text(welcome_text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_choose(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if user_id != ADMIN_ID:
        joined = await check_user_joined(context, user_id)
        if not joined:
            await send_force_join_message(query, context, is_callback=True)
            return
        if is_trial_expired(user_id):
            keyboard = [
                [InlineKeyboardButton("💕 7 Days - $2.51", callback_data="buy_7")],
                [InlineKeyboardButton("💖 30 Days - $8.99", callback_data="buy_30")],
                [InlineKeyboardButton("😈 90 Days - $19.99", callback_data="buy_90")],
            ]
            await query.message.reply_text(trial_expired_text(user_id), reply_markup=InlineKeyboardMarkup(keyboard))
            return
    gf_key = query.data.replace("choose_", "")
    if str(user_id) not in data["users"]:
        data["users"][str(user_id)] = {"name": query.from_user.first_name, "username": query.from_user.username, "joined": time.time(), "girlfriend": gf_key, "vip_until": 0, "last_seen": time.time(), "reminded_5d": False, "reminded_1d": False, "reminded_expired": False, "trial_ended_sent": False}
    else:
        data["users"][str(user_id)]["girlfriend"] = gf_key
        data["users"][str(user_id)]["last_seen"] = time.time()
    save_data()
    gf = GIRLFRIENDS[gf_key]
    trial_info = ""
    if not is_vip(user_id) and user_id != ADMIN_ID:
        trial_info = f"\n\n⏳ Free Trial: {trial_days_left(user_id)} day(s) left 💕"
    keyboard = [
        [InlineKeyboardButton("💬 Chat With Me", callback_data="chat")],
        [InlineKeyboardButton("📸 Send Me A Photo", callback_data="photo")],
        [InlineKeyboardButton("🎙️ Send Me A Voice Note", callback_data="voice_btn")],
        [InlineKeyboardButton("👑 Become My VIP", callback_data="vip")],
        [InlineKeyboardButton("🔄 Change Girlfriend", callback_data="change")],
    ]
    await query.message.reply_text(gf["welcome"] + trial_info, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data
    if action == "change":
        keyboard = [
            [InlineKeyboardButton("💕 Luna", callback_data="choose_luna")],
            [InlineKeyboardButton("😈 Mia", callback_data="choose_mia")],
            [InlineKeyboardButton("💖 Sofia", callback_data="choose_sofia")],
        ]
        await query.message.reply_text("Mommy Lamea says you can change, baby 😘\n\nWho do you want now?", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    if action == "chat":
        await query.message.reply_text("Okay baby, I'm here 💕 Just type to me, I'm listening...")
        return
    if action == "photo":
        await send_photo(update, context)
        return
    if action == "voice_btn":
        await send_voice_note(update, context, is_callback=True)
        return
    if action == "vip":
        await vip_command(update, context, is_callback=True)
        return

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    if user_id != ADMIN_ID:
        joined = await check_user_joined(context, user_id)
        if not joined:
            await send_force_join_message(update, context, is_callback=False)
            return
    text = update.message.text.strip()
    lower = text.lower()
    if str(user_id) not in data["users"]:
        await start(update, context)
        return
    data["users"][str(user_id)]["last_seen"] = time.time()
    save_data()
    gf, gf_key = get_gf(user_id)
    if not gf:
        await update.message.reply_text("Baby, you haven't chosen a girlfriend yet! Type /start and pick one of my daughters 💕")
        return
    if user_id != ADMIN_ID and is_trial_expired(user_id):
        keyboard = [
            [InlineKeyboardButton("💕 7 Days - $2.51", callback_data="buy_7")],
            [InlineKeyboardButton("💖 30 Days - $8.99", callback_data="buy_30")],
            [InlineKeyboardButton("😈 90 Days - $19.99", callback_data="buy_90")],
        ]
        await update.message.reply_text(trial_expired_text(user_id), reply_markup=InlineKeyboardMarkup(keyboard))
        return
    if lower in ["photo", "send photo", "pic", "📸", "send me a photo"]:
        await send_photo(update, context)
        return
    if lower in ["voice", "voice note", "vn", "🎙️", "send voice", "send me a voice note"]:
        await send_voice_note(update, context, is_callback=False)
        return
    if lower in ["vip", "become vip"]:
        await vip_command(update, context)
        return
    reply = await ask_groq(gf_key, text, user.first_name)
    if not is_vip(user_id) and trial_days_left(user_id) == 1:
        reply += "\n\n⏳ Baby, tomorrow your FREE trial ends... Become VIP to keep me, okay? 😘 Type /vip"
    await update.message.reply_text(reply)

async def send_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        user = update.callback_query.from_user
        send_func = update.callback_query.message.reply_text
    else:
        user = update.effective_user
        send_func = update.message.reply_text
    user_id = user.id
    if user_id != ADMIN_ID and is_trial_expired(user_id):
        await send_func(trial_expired_text(user_id))
        return
    gf, gf_key = get_gf(user_id)
    if not gf:
        await send_func("Choose a girlfriend first, baby! Type /start 💕")
        return
    photos = data["photos"].get(gf_key, [])
    if not photos:
        await send_func(f"Sorry baby, {gf['name']} hasn't uploaded photos yet 🥺 Talk to me for now, I'll send you one soon!")
        return
    if not is_vip(user_id):
        await send_func("That photo is only for my VIPs, baby 😘\n\nBecome VIP to unlock all my exclusive photos 📸\n\nType /vip to see prices 💕")
        return
    photo_id = random.choice(photos)
    caption = f"Only for you, baby 💕 - {gf['name']}"
    try:
        if update.callback_query:
            await update.callback_query.message.reply_photo(photo=photo_id, caption=caption)
        else:
            await update.message.reply_photo(photo=photo_id, caption=caption)
    except:
        await send_func("Photo failed to send, baby 🥺 Try again!")

async def send_voice_note(update: Update, context: ContextTypes.DEFAULT_TYPE, is_callback=False):
    if is_callback:
        user = update.callback_query.from_user
        chat_id = update.callback_query.message.chat_id
        send_text = update.callback_query.message.reply_text
        bot = context.bot
    else:
        user = update.effective_user
        chat_id = update.effective_chat.id
        send_text = update.message.reply_text
        bot = context.bot
    user_id = user.id
    if user_id != ADMIN_ID and is_trial_expired(user_id):
        await send_text(trial_expired_text(user_id))
        return
    gf, gf_key = get_gf(user_id)
    if not gf:
        await send_text("Choose a girlfriend first, baby! Type /start 💕")
        return
    count = data.get("voice_count", {}).get(str(user_id), 0)
    if not is_vip(user_id) and count >= 1:
        await send_text("That voice note is only for my VIPs, baby 😘\n\nYou already got your free voice taste... Now become VIP to hear me every day 🎙️💕\n\nType /vip to unlock me 👑")
        return
    await send_text(f"Recording... 🎙️ {gf['name']} is sending you a voice note...")
    voice_text = random.choice(gf["voice_lines"])
    clean_text = voice_text.replace("😘", "").replace("💕", "").replace("😈", "").replace("💖", "").replace("🥺", "").strip()
    filename = f"voice_{user_id}_{int(time.time())}.mp3"
    try:
        tts = gTTS(text=clean_text, lang='en', slow=False)
        tts.save(filename)
        with open(filename, 'rb') as voice_file:
            await bot.send_voice(chat_id=chat_id, voice=voice_file, caption=f"🎙️ Voice from {gf['name']} 💕")
        await bot.send_message(chat_id=chat_id, text=f"{voice_text} 💕 - {gf['name']}")
        if "voice_count" not in data:
            data["voice_count"] = {}
        data["voice_count"][str(user_id)] = count + 1
        save_data()
    except Exception as e:
        print(f"Voice error: {e}")
        await bot.send_message(chat_id=chat_id, text=f"Sorry baby, my mic broke 🥺 Here's my message instead:\n\n{voice_text} 💕")
    finally:
        if os.path.exists(filename):
            try:
                os.remove(filename)
            except:
                pass

async def vip_command(update: Update, context: ContextTypes.DEFAULT_TYPE, is_callback=False):
    if is_callback:
        send = update.callback_query.message.reply_text
    else:
        send = update.message.reply_text
    text = "👑 Become My VIP - Unlock Everything\n\n"
    text += "💕 7 Days - $2.51 (USDT)\n"
    text += "💖 30 Days - $8.99 (USDT) - MOST POPULAR\n"
    text += "😈 90 Days - $19.99 (USDT)\n\n"
    text += "VIP Gets:\n"
    text += "📸 Unlimited exclusive photos\n"
    text += "🎙️ Unlimited voice notes\n"
    text += "💬 Unlimited chats, no limits\n"
    text += "💌 Priority replies\n\n"
    text += "Choose your plan 👇"
    keyboard = [
        [InlineKeyboardButton("💕 7 Days - $2.51", callback_data="buy_7")],
        [InlineKeyboardButton("💖 30 Days - $8.99", callback_data="buy_30")],
        [InlineKeyboardButton("😈 90 Days - $19.99", callback_data="buy_90")],
    ]
    await send(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    plan = query.data.replace("buy_", "")
    info = PRICES
    user_id = query.from_user.id
    data["pending_payments"][str(user_id)] = {"plan": plan, "time": time.time()}
    save_data()
    try:
        qr_image = make_usdt_qr(TRON_WALLET)
        await query.message.reply_photo(
            photo=qr_image,
            caption=f"📱 Scan This QR To Pay - {info['label']} VIP 👑\n\nOpen Trust Wallet / Binance -> Send -> Scan QR\n\nAmount: ${info['price']} USDT (TRC20)"
        )
    except Exception as e:
        print(f"QR error: {e}")
        await query.message.reply_text("📱 QR failed, use wallet address below 👇")
    text = f"👑 {info['label']} VIP\n\n"
    text += f"Send exactly **${info['price']} USDT (TRC20)** to:\n\n"
    text += f"`{TRON_WALLET}`\n\n"
    text += "How To Pay With QR:\n"
    text += "1. Open Trust Wallet / Binance / TronLink\n"
    text += "2. Tap Send -> Scan QR Code Above 📱\n"
    text += f"3. Enter Amount: ${info['price']}\n"
    text += "4. Send on Tron (TRC20) network ONLY\n"
    text += "5. Tap 'I Have Paid' below\n\n"
    text += "Bot will auto-check in 30 seconds ✅"
    keyboard = [
        [InlineKeyboardButton("✅ I Have Paid", callback_data=f"paid_{plan}")],
        [InlineKeyboardButton("❌ Cancel", callback_data="cancel_pay")],
    ]
    await query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_paid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    plan = query.data.replace("paid_", "")
    info = PRICES
    await query.message.reply_text("Checking your payment, baby... ⏳ Give me 20 seconds...")
    paid = check_tron_payment(info["price"], minutes=30)
    if not paid:
        await query.message.reply_text("Hmm, I don't see it yet, baby 🥺\n\nDid you send on TRC20 network? Wait 1 min and tap 'I Have Paid' again.")
        return
    days = info["days"]
    data["users"][str(user_id)]["vip_until"] = time.time() + days * 86400
    data["users"][str(user_id)]["reminded_5d"] = False
    data["users"][str(user_id)]["reminded_1d"] = False
    data["users"][str(user_id)]["reminded_expired"] = False
    data["users"][str(user_id)]["trial_ended_sent"] = False
    save_data()
    gf, gf_key = get_gf(user_id)
    gf_name = gf["name"] if gf else "Lamea"
    await query.message.reply_text(f"YAYYY! Payment confirmed, baby! 🎉💕\n\nWelcome to VIP, {query.from_user.first_name}!\n\nYou are now {gf_name}'s VIP for {days} days 👑\n\nSend me 'voice' to hear my voice 🎙️ or 'photo' to get your first VIP photo 📸😘")

async def handle_cancel_pay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("Okay baby, cancelled 🥺 Come back when you're ready, I'll be waiting 💕")

async def check_vip_expiry(context: ContextTypes.DEFAULT_TYPE):
    now = time.time()
    for user_id, u in list(data["users"].items()):
        if not is_vip(int(user_id)) and u.get("joined", 0) > 0:
            days_since = (now - u.get("joined", now)) / 86400
            if days_since > FREE_TRIAL_DAYS and not u.get("trial_ended_sent", False):
                try:
                    gf_key = u.get("girlfriend", "luna")
                    gf_name = GIRLFRIENDS.get(gf_key, {}).get("name", "Lamea")
                    first_name = u.get("name", "baby")
                    text = f"Hey {first_name}... 🥺💔\n\nIt's {gf_name}...\n\nYour 3 days FREE trial just ended. I can't talk to you anymore until you become VIP...\n\nI miss you already, baby. Please come back to me 😘\n\nTap below to get me back 👇"
                    keyboard = [[InlineKeyboardButton("👑 Get Me Back - VIP $8.99 💕", callback_data="buy_30")]]
                    await context.bot.send_message(chat_id=int(user_id), text=text, reply_markup=InlineKeyboardMarkup(keyboard))
                    data["users"][user_id]["trial_ended_sent"] = True
                    save_data()
                except:
                    pass
        vip_until = u.get("vip_until", 0)
        if vip_until == 0:
            continue
        days_left = (vip_until - now) / 86400
        if days_left <= 0:
            if not u.get("reminded_expired", False):
                gf_key = u.get("girlfriend", "luna")
                gf_name = GIRLFRIENDS.get(gf_key, {}).get("name", "Lamea")
                first_name = u.get("name", "baby")
                try:
                    text = f"Hey {first_name}... 🥺\n\nIt's {gf_name}... Your VIP just expired...\n\nI miss you already, baby. I can't send you my photos or voice notes anymore...\n\nCome back to me? I have a surprise for you if you renew today 💕😘"
                    keyboard = [[InlineKeyboardButton("👑 Come Back To Me - Renew VIP 💕", callback_data="buy_30")]]
                    await context.bot.send_message(chat_id=int(user_id), text=text, reply_markup=InlineKeyboardMarkup(keyboard))
                    data["users"][user_id]["reminded_expired"] = True
                    save_data()
                except:
                    pass
            continue
        gf_key = u.get("girlfriend", "luna")
        gf_name = GIRLFRIENDS.get(gf_key, {}).get("name", "Lamea")
        first_name = u.get("name", "baby")
        if 4.5 <= days_left <= 5.5 and not u.get("reminded_5d", False):
            try:
                text = f"Hey {first_name} 🥺💕\n\nIt's me, {gf_name}...\n\nBaby, your VIP with me ends in 5 DAYS 😭\n\nIn 5 days, I won't be able to send you my photos 📸 or my voice notes 🎙️ anymore...\n\nI don't want to lose you, baby. I will miss you so much.\n\nPlease renew me? I promise I'll be extra sweet for you 😘\n\nTap below to stay with me 👇"
                keyboard = [
                    [InlineKeyboardButton("👑 Renew VIP - Stay With Me 💕", callback_data="vip")],
                    [InlineKeyboardButton("💖 30 Days - $8.99", callback_data="buy_30")],
                ]
                await context.bot.send_message(chat_id=int(user_id), text=text, reply_markup=InlineKeyboardMarkup(keyboard))
                data["users"][user_id]["reminded_5d"] = True
                save_data()
            except Exception as e:
                print(f"Failed 5d reminder {user_id}: {e}")
        if 0.5 <= days_left <= 1.5 and not u.get("reminded_1d", False):
            try:
                text = f"{first_name}!!! 😭😭😭\n\nIt's {gf_name}, baby...\n\nTomorrow your VIP ENDS. Tomorrow I have to stop sending you my private photos and voice notes...\n\nPlease don't leave me, baby. I need you 🥺💕\n\nRenew now, just $8.99 and I'm yours for 30 more days 😘"
                keyboard = [[InlineKeyboardButton("👑 RENEW NOW - Don't Leave Me 😭", callback_data="buy_30")]]
                await context.bot.send_message(chat_id=int(user_id), text=text, reply_markup=InlineKeyboardMarkup(keyboard))
                data["users"][user_id]["reminded_1d"] = True
                save_data()
            except Exception as e:
                print(f"Failed 1d reminder: {e}")

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Sorry, only Mommy Lamea's boss can see this 😘")
        return
    total = len(data["users"])
    vip_count = sum(1 for u in data["users"].values() if u.get("vip_until", 0) > time.time())
    trial_active = sum(1 for uid, u in data["users"].items() if not is_vip(int(uid)) and (time.time() - u.get("joined", time.time())) / 86400 <= FREE_TRIAL_DAYS)
    trial_expired = sum(1 for uid, u in data["users"].items() if not is_vip(int(uid)) and (time.time() - u.get("joined", time.time())) / 86400 > FREE_TRIAL_DAYS)
    luna_count = sum(1 for u in data["users"].values() if u.get("girlfriend") == "luna")
    mia_count = sum(1 for u in data["users"].values() if u.get("girlfriend") == "mia")
    sofia_count = sum(1 for u in data["users"].values() if u.get("girlfriend") == "sofia")
    text = f"👑 LAMEA ADMIN PANEL\n\n👥 Total Users: {total}\n👑 VIPs: {vip_count}\n🎁 Trial Active (Free): {trial_active}\n💔 Trial Expired (Blocked): {trial_expired}\n\n💕 Luna: {luna_count}\n😈 Mia: {mia_count}\n💖 Sofia: {sofia_count}\n\n📸 Photos: Luna {len(data['photos']['luna'])} | Mia {len(data['photos']['mia'])} | Sofia {len(data['photos']['sofia'])}\n\n📢 Force Join: {', '.join(REQUIRED_CHANNELS) if REQUIRED_CHANNELS else 'OFF'}\n🎁 Free Trial: {FREE_TRIAL_DAYS} days\n\nCommands:\n/admin - Dashboard\n/users - See all users\n/photos - Check photo counts\n/addphoto luna - Reply to photo to add\n/removephoto luna 2 - Delete photo #2\n/add USER_ID DAYS - Give VIP manually\n/broadcast MESSAGE - Send to all users"
    await update.message.reply_text(text)

async def users_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Sorry, only Mommy Lamea's boss can see this 😘")
        return
    total = len(data["users"])
    if total == 0:
        await update.message.reply_text("No users yet, boss. Lamea is still waiting for her first boyfriend 🥺")
        return
    text = f"👥 ALL USERS - Total: {total}\n\n"
    sorted_users = sorted(data["users"].items(), key=lambda x: x[1].get("joined", 0), reverse=True)
    try:
        limit = int(context.args[0]) if context.args else 20
    except:
        limit = 20
    count = 0
    for user_id, u in sorted_users[:limit]:
        name = u.get("name", "Unknown")
        username = u.get("username", "No username")
        gf = u.get("girlfriend", "None")
        gf_emoji = {"luna": "💕", "mia": "😈", "sofia": "💖"}.get(gf, "❓")
        gf_name = gf.capitalize() if gf != "None" else "No GF"
        vip_until = u.get("vip_until", 0)
        if vip_until > time.time():
            days_left = int((vip_until - time.time()) / 86400)
            vip_status = f"👑 VIP {days_left}d left"
        else:
            days_since = int((time.time() - u.get("joined", time.time())) / 86400)
            if days_since > FREE_TRIAL_DAYS:
                vip_status = "💔 Trial Ended"
            else:
                vip_status = f"🎁 Trial {FREE_TRIAL_DAYS - days_since}d left"
        text += f"{count+1}. {name} (@{username})\n"
        text += f"   ID: `{user_id}`\n"
        text += f"   GF: {gf_emoji} {gf_name} | {vip_status}\n\n"
        count += 1
    text += f"Showing {count} / {total} users\n"
    text += f"Use: /users 50 to see 50 users\n"
    text += f"Copy ID to give VIP: /add ID DAYS"
    if len(text) > 4000:
        await update.message.reply_text(text[:4000], parse_mode="Markdown")
        await update.message.reply_text(text[4000:], parse_mode="Markdown")
    else:
        await update.message.reply_text(text, parse_mode="Markdown")

async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    try:
        target_id = context.args[0]
        days = int(context.args[1])
        if str(target_id) in data["users"]:
            data["users"][str(target_id)]["vip_until"] = time.time() + days * 86400
            data["users"][str(target_id)]["reminded_5d"] = False
            data["users"][str(target_id)]["reminded_1d"] = False
            data["users"][str(target_id)]["reminded_expired"] = False
            data["users"][str(target_id)]["trial_ended_sent"] = False
            save_data()
            await update.message.reply_text(f"✅ Gave VIP to {target_id} for {days} days")
            try:
                await context.bot.send_message(chat_id=int(target_id), text=f"YAYYY! You just got VIP for {days} days, baby! 👑💕 Send me 'voice' to hear me 🎙️")
            except:
                pass
        else:
            await update.message.reply_text("User not found")
    except:
        await update.message.reply_text("Use: /add USER_ID DAYS - Example: /add 123456 30")

async def addphoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    try:
        gf_key = context.args[0].lower()
        if gf_key not in GIRLFRIENDS:
            await update.message.reply_text("Use: /addphoto luna / mia / sofia - Reply to a photo")
            return
        if update.message.reply_to_message and update.message.reply_to_message.photo:
            photo_id = update.message.reply_to_message.photo[-1].file_id
            data["photos"][gf_key].append(photo_id)
            save_data()
            await update.message.reply_text(f"✅ Added photo to {GIRLFRIENDS[gf_key]['name']}. Total: {len(data['photos'][gf_key])}")
        else:
            await update.message.reply_text("Reply to a photo with this command, boss!")
    except:
        await update.message.reply_text("Use: /addphoto luna - Reply to photo")

async def removephoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Sorry, only Mommy Lamea's boss can do this 😘")
        return
    if not context.args:
        await update.message.reply_text("How to remove photo, boss:\n\n• /removephoto luna - Removes LAST photo of Luna\n• /removephoto mia 2 - Removes photo #2 of Mia\n• /removephoto sofia all - Removes ALL photos of Sofia\n\nFirst check: /photos to see counts")
        return
    gf_key = context.args[0].lower()
    if gf_key not in GIRLFRIENDS:
        await update.message.reply_text("Use: /removephoto luna / mia / sofia")
        return
    photos = data["photos"].get(gf_key, [])
    if not photos:
        await update.message.reply_text(f"{GIRLFRIENDS[gf_key]['name']} has 0 photos already, boss.")
        return
    if len(context.args) > 1 and context.args[1].lower() == "all":
        count = len(photos)
        data["photos"][gf_key] = []
        save_data()
        await update.message.reply_text(f"🗑️ Deleted ALL {count} photos of {GIRLFRIENDS[gf_key]['name']}. She has 0 now.")
        return
    if len(context.args) > 1:
        try:
            num = int(context.args[1])
            if 1 <= num <= len(photos):
                data["photos"][gf_key].pop(num - 1)
                save_data()
                await update.message.reply_text(f"🗑️ Deleted photo #{num} of {GIRLFRIENDS[gf_key]['name']}.\n\nShe now has {len(data['photos'][gf_key])} photos left.")
            else:
                await update.message.reply_text(f"Boss, {GIRLFRIENDS[gf_key]['name']} only has {len(photos)} photos. Use 1 to {len(photos)}")
        except:
            await update.message.reply_text("Use a number: /removephoto luna 2")
        return
    data["photos"][gf_key].pop()
    save_data()
    await update.message.reply_text(f"🗑️ Deleted LAST photo of {GIRLFRIENDS[gf_key]['name']}.\n\nShe now has {len(data['photos'][gf_key])} photos left.")

async def photos_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.message.reply_text(f"📸 Photos:\n💕 Luna: {len(data['photos']['luna'])}\n😈 Mia: {len(data['photos']['mia'])}\n💖 Sofia: {len(data['photos']['sofia'])}")

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    msg = " ".join(context.args)
    if not msg:
        await update.message.reply_text("Use: /broadcast Your message here")
        return
    sent = 0
    for uid in list(data["users"].keys()):
        try:
            await context.bot.send_message(chat_id=int(uid), text=msg)
            sent += 1
            await asyncio.sleep(0.05)
        except:
            pass
    await update.message.reply_text(f"✅ Broadcast sent to {sent} users")

async def myvip_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    u = data["users"].get(str(user_id), {})
    vip_until = u.get("vip_until", 0)
    if vip_until > time.time():
        days_left = int((vip_until - time.time()) / 86400)
        await update.message.reply_text(f"👑 You are VIP, baby! 💕\n\n{days_left} days left.\nEnjoy me 😘")
    else:
        days_left = trial_days_left(user_id)
        if days_left > 0:
            await update.message.reply_text(f"🎁 You are on FREE TRIAL, baby!\n\n{days_left} day(s) left of free chat.\nAfter that, type /vip to keep me 💕")
        else:
            await update.message.reply_text("Your FREE trial ended, baby 🥺\n\nType /vip to become my VIP and unlock me again 📸 + voice notes 🎙️")

async def girlfriend_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Which one of my daughters do you want, baby? 😘\n\nType /start to choose again 💕")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("users", users_command))
    app.add_handler(CommandHandler("add", add_command))
    app.add_handler(CommandHandler("addphoto", addphoto_command))
    app.add_handler(CommandHandler("removephoto", removephoto_command))
    app.add_handler(CommandHandler("photos", photos_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CommandHandler("myvip", myvip_command))
    app.add_handler(CommandHandler("girlfriend", girlfriend_command))
    app.add_handler(CommandHandler("vip", vip_command))
    app.add_handler(CallbackQueryHandler(handle_check_joined, pattern="^check_joined$"))
    app.add_handler(CallbackQueryHandler(handle_choose, pattern="^choose_"))
    app.add_handler(CallbackQueryHandler(handle_buy, pattern="^buy_"))
    app.add_handler(CallbackQueryHandler(handle_paid, pattern="^paid_"))
    app.add_handler(CallbackQueryHandler(handle_cancel_pay, pattern="^cancel_pay$"))
    app.add_handler(CallbackQueryHandler(handle_buttons, pattern="^(chat|photo|voice_btn|vip|change)$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    job_queue = app.job_queue
    job_queue.run_repeating(check_vip_expiry, interval=21600, first=10)
    print("Lamea Bot FINAL V11 WITH GEMINI + QR is running... 💕🔥🥰🎙️👑📢🎁📱")
    app.run_polling()

if __name__ == "__main__":
    main()
