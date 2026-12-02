import asyncio
import logging
from collections import OrderedDict

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import (
    BusinessConnection,
    BusinessMessagesDeleted,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

BOT_TOKEN = "9064235871:AAH2zoE99YoobpVCmLmUiijyE_example"
MAX_CACHE_SIZE = 5000

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()

message_cache: OrderedDict[tuple[str, int], tuple[str, str]] = OrderedDict()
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
        "sticker": f"Стикер {msg.sticker.emoji if msg.sticker else ''}",
        "animation": "GIF",
        "contact": "Контакт",
        "location": "Геолокация",
    }
    label = media_labels.get(msg.content_type, "Медиа")
    if msg.caption:
        return f"{label}: {msg.caption}"
    return label


def save_to_cache(key: tuple[str, int], value: tuple[str, str]):
    message_cache[key] = value
    message_cache.move_to_end(key)
    if len(message_cache) > MAX_CACHE_SIZE:
        message_cache.popitem(last=False)


def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Открыть настройки",
                    url="https://t.me/telegram",
                )
            ]
        ]
    )


@dp.message(CommandStart())
async def start_cmd(message: Message):
    await message.answer(
        "👁<b>INSIDER запущен</b>\n\n"
        "Я отслеживаю удаленные и отредактированные сообщения.\n"
        "Подключи меня в настройках: <b>Telegram Business -> Connected accounts</b>",
        parse_mode="HTML",
        reply_markup=settings_keyboard(),
    )


@dp.business_connection()
async def on_business_connection(conn: BusinessConnection):
    if not conn.is_enabled:
        business_owners.pop(conn.id, None)
        return
    business_owners[conn.id] = conn.user.id
    await bot.send_message(
        chat_id=conn.user.id,
        text="<b>🤖 Бот <INSIDER> успешно подключен к аккаунту!</b>",
        parse_mode="HTML",
        reply_markup=settings_keyboard(),
    )


@dp.business_message()
async def on_business_message(message: Message):
    if not message.business_connection_id or not message.from_user:
        return
    key = (message.business_connection_id, message.message_id)
    sender = get_sender_label(message)
    text = extract_content(message)
    save_to_cache(key, (sender, text))


@dp.edited_business_message()
async def on_edited_business_message(message: Message):
    owner_id = business_owners.get(message.business_connection_id)
    if not owner_id:
        return
    key = (message.business_connection_id, message.message_id)
    sender, text = message_cache.get(
        key, ("Неизвестный отправитель", "[сообщение остутствует в кэше]")
    )
    new_text = extract_content(message)
    if text == new_text:
        return
    save_to_cache(key, (sender, new_text))
    await bot.send_message(
        chat_id=owner_id,
        text=(
            "✏️ <b>Сообщение изменено</b>\n\n"
            f"Отправитель: {sender}\n"
            f"Было: {text}\n"
            f"Стало: {new_text}"
        ),
        parse_mode="HTML",
    )


@dp.deleted_business_messages()
async def on_deleted_business_messages(event: BusinessMessagesDeleted):
    owner_id = business_owners.get(event.business_connection_id)
    if not owner_id:
        return
    for msg_id in event.message_ids:
        key = (event.business_connection_id, msg_id)
        sender, text = message_cache.pop(
            key, ("Неизвестный отправитель", "[сообщение удалено]")
        )
        await bot.send_message(
            chat_id=owner_id,
            text=(
                "🗑 <b>Сообщение удалено</b>\n\n"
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


if __name__ == "__main__":
    asyncio.run(main())
