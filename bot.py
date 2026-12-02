import asyncio
import logging
from collections import OrderedDict

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import (
BusinessConnection,
BusinessMessageDeleted,
InlineKeyboardButton,
InlineKeyboardMarkup,
Message,
)

BOT_TOKEN = "9064235871:AAH2zoE99YoobpVCmLmUi1iy24JEpCOpWBw"
MAX_CACHE_SIZE = 5000

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()

message_cache: OrderedDict[tuple[str, int, int], tuple[str, str]] = OrderedDict()
business_owners: dict[str, int] = {}

def get_sender_label(msg: Message) -> str:
       user = msg.from_user
       if not user:
       return "Неизвестный отправитель"
       if user.username:
       return f"@{user.username}"
       full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
       if full_name:
       return f"{full_name} (ID: {user.id})"
       return f"ID: {user.id}"

def extract_content(msg: Message) -> str:
if msg.text:
return msg.text
media_labels = {
"photo": "Фото",
"video": "Видео",
"voice": "Голосовое сообщение",
"video_note": "Кружок",
"audio": "Аудио",
"document": "Документ",
"sticker": f"Стикер {msg.sticker.emoji or ''}".strip() if msg.sticker else "Стикер",
"animation": "GIF",
"contact": "Контакт",
"location": "Геолокация",
}
label = media_labels.get(msg.content_type or "", f"Вложение ({msg.content_type or 'неизвестно'})")
if msg.caption:
return f"[{label}] {msg.caption}"
return f"[{label}]"

def save_to_cache(key: tuple[str, int, int], value: tuple[str, str]) -> None:
message_cache[key] = value
message_cache.move_to_end(key)
if len(message_cache) > MAX_CACHE_SIZE:
message_cache.popitem(last=False)

def settings_keyboard() -> InlineKeyboardMarkup:
return InlineKeyboardMarkup(
inline_keyboard=[
[InlineKeyboardButton(text="Открыть настройки Telegram", url="tg://settings")]
]
)

@dp.message(CommandStart())
async def start_cmd(message: Message) -> None:
await message.answer(
"👁‍🗨 <b>INSIDER запущен</b>\n\n"
"Я отслеживаю удалённые и отредактированные сообщения в личных чатах через Telegram Business.\n\n"
"Подключи меня в настройках: <b>Telegram Business → Чат-боты</b>.",
parse_mode="HTML",
reply_markup=settings_keyboard(),
)

@dp.business_connection()
async def on_business_connection(conn: BusinessConnection, bot: Bot) -> None:
if not conn.user:
return
if conn.is_enabled:
business_owners[conn.id] = conn.user.id
await bot.send_message(
chat_id=conn.user.id,
text="✅ Бот <b>INSIDER</b> успешно подключён к вашему бизнес-аккаунту.",
parse_mode="HTML",
)
else:
business_owners.pop(conn.id, None)

@dp.business_message()
async def on_business_message(message: Message) -> None:
if not message.business_connection_id or not message.chat:
return
if message.from_user and message.from_user.is_bot:
return
key = (message.business_connection_id, message.chat.id, message.message_id)
save_to_cache(key, (get_sender_label(message), extract_content(message)))

@dp.edited_business_message()
async def on_edited_business_message(message: Message, bot: Bot) -> None:
if not message.business_connection_id or not message.chat:
return
owner_id = business_owners.get(message.business_connection_id)
key = (message.business_connection_id, message.chat.id, message.message_id)
sender = get_sender_label(message)
new_text = extract_content(message)
old_data = message_cache.get(key)
save_to_cache(key, (sender, new_text))

if not owner_id or not old_data:
    return
old_sender, old_text = old_data
if old_text == new_text:
    return

await bot.send_message(
    chat_id=owner_id,
    text=(
        f"✏️ <b>Сообщение изменено</b>\n"
        f"Отправитель: {old_sender}\n"
        f"Было: {old_text}\n"
        f"Стало: {new_text}"
    ),
    parse_mode="HTML",
    reply_markup=settings_keyboard(),
)
@dp.deleted_business_messages()
async def on_deleted_business_messages(event: BusinessMessageDeleted, bot: Bot) -> None:
owner_id = business_owners.get(event.business_connection_id)
if not owner_id:
return
for msg_id in event.message_ids:
key = (event.business_connection_id, event.chat.id, msg_id)
sender, text = message_cache.pop(
key,
("Неизвестный отправитель", "[сообщение отправлено до запуска бота]"),
)
await bot.send_message(
chat_id=owner_id,
text=(
f"🗑 <b>Сообщение удалено</b>\n"
f"Отправитель: {sender}\n"
f"Текст: {text}"
),
parse_mode="HTML",
reply_markup=settings_keyboard(),
)

async def main() -> None:
bot = Bot(token=BOT_TOKEN)
await bot.delete_webhook(drop_pending_updates=True)
await dp.start_polling(bot)

if name == "main":
asyncio.run(main())
