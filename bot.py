import asyncio
import logging
import os
import socket
import sys
import tempfile
import zipfile

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums.parse_mode import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from src.config import Config
from src.extractor import build_context
from src.llm import generate_post
from src import packer, telegram

logging.basicConfig(level=logging.INFO)
cfg = Config.load()
router = Router()


class PostFlow(StatesGroup):
    review = State()


def confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Опубликовать", callback_data="publish"),
        InlineKeyboardButton(text="🔁 Переписать", callback_data="regen"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="cancel"),
    ]])


def is_admin(user_id: int) -> bool:
    return cfg.admin_id == 0 or user_id == cfg.admin_id


@router.message(CommandStart())
async def start(msg: Message):
    if not is_admin(msg.from_user.id):
        return
    await msg.answer(
        "👋 Пришли мне <b>zip-архив проекта</b> — я прочитаю его, "
        "сам напишу пост через нейросеть и предложу опубликовать в канал."
    )


@router.message(F.document)
async def on_document(msg: Message, state: FSMContext, bot: Bot):
    if not is_admin(msg.from_user.id):
        return
    doc = msg.document
    if not doc.file_name.lower().endswith(".zip"):
        await msg.answer("Нужен .zip с проектом 🙏")
        return

    if doc.file_size and doc.file_size > 19 * 1024 * 1024:
        await msg.answer(
            "Архив больше 20 МБ — Telegram не даёт ботам скачивать такие.\n"
            "Убери из проекта node_modules / venv / target и заархивируй заново."
        )
        return

    status = await msg.answer("⏳ Скачиваю и распаковываю…")

    tmp = tempfile.mkdtemp(prefix="autopost-")
    zip_path = os.path.join(tmp, doc.file_name)
    try:
        file = await bot.get_file(doc.file_id)
        await bot.download_file(file.file_path, zip_path)
    except Exception as e:  # noqa: BLE001
        await status.edit_text(f"Не смог скачать файл: {e}")
        return

    extract_dir = os.path.join(tmp, "project")
    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extract_dir)
    except zipfile.BadZipFile:
        await status.edit_text("Это не похоже на zip-архив 😕")
        return

    project_dir = _find_root(extract_dir)

    await status.edit_text("🧠 Пишу пост через нейросеть… (это может занять до минуты)")
    try:
        context = await asyncio.to_thread(build_context, project_dir)
        text, model = await asyncio.to_thread(
            generate_post, cfg.api_key, cfg.models_to_try(), context
        )
    except Exception as e:  # noqa: BLE001
        await status.edit_text(f"Не удалось сгенерировать пост:\n{e}")
        return

    await state.update_data(text=text, project_dir=project_dir, zip_path=zip_path, context=context)
    await state.set_state(PostFlow.review)

    await status.edit_text(f"Готово (модель: {model}). Вот черновик:")
    await msg.answer(text, reply_markup=confirm_kb())


@router.callback_query(PostFlow.review, F.data == "publish")
async def publish(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await cb.answer("Публикую…")

    def _do():
        with tempfile.TemporaryDirectory() as out:
            zip_out = packer.zip_project(data["project_dir"], out)
            return telegram.send_document(cfg.bot_token, cfg.channel_id, data["text"], zip_out)

    try:
        res = await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        await cb.message.edit_text(f"Ошибка публикации: {e}")
        await state.clear()
        return

    if res.get("ok"):
        await cb.message.edit_text("✅ Опубликовано в канал!")
    else:
        await cb.message.edit_text(f"Ошибка Telegram: {res}")
    await state.clear()


@router.callback_query(PostFlow.review, F.data == "regen")
async def regen(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await cb.answer("Переписываю…")
    try:
        text, model = await asyncio.to_thread(
            generate_post, cfg.api_key, cfg.models_to_try(), data["context"]
        )
    except Exception as e:  # noqa: BLE001
        await cb.message.answer(f"Не вышло: {e}")
        return
    await state.update_data(text=text)
    await cb.message.answer(text, reply_markup=confirm_kb())


@router.callback_query(PostFlow.review, F.data == "cancel")
async def cancel(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text("Отменено.")
    await cb.answer()


def _find_root(extract_dir: str) -> str:
    entries = [os.path.join(extract_dir, e) for e in os.listdir(extract_dir)]
    dirs = [e for e in entries if os.path.isdir(e)]
    files = [e for e in entries if os.path.isfile(e)]
    if len(dirs) == 1 and not files:
        return dirs[0]
    return extract_dir


def acquire_single_instance_lock():
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(("127.0.0.1", 47654))
        lock.listen(1)
        return lock
    except OSError:
        return None


async def main():
    if not cfg.bot_token:
        raise RuntimeError("BOT_TOKEN is not set — copy .env.example to .env")

    lock = acquire_single_instance_lock()
    if lock is None:
        print("Бот уже запущен в другом окне. Закрой тот экземпляр и запусти снова.")
        sys.exit(1)

    bot = Bot(token=cfg.bot_token, parse_mode=ParseMode.HTML)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
