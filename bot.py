# -*- coding: utf-8 -*-
import asyncio
import json
import os
import random
import time

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, StateFilter, default_state
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

# ---------- настройки ----------

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
GROUP_LINK = "https://t.me/+tMVps6HPlmxjMjEy"
DATA_FILE = "bot_data.json"

if not BOT_TOKEN:
    raise RuntimeError("нет переменной BOT_TOKEN! добавь её в Railway во вкладке Variables")
if not ADMIN_ID:
    raise RuntimeError("нет переменной ADMIN_ID! добавь её в Railway во вкладке Variables")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ---------- данные ----------

def load_data():
    base = {
        "aura": {},     # id пользователя: {"sum", "count", "best", "name"}
        "aura_cd": {},  # id пользователя: время последнего фарма
        "roles": [],    # {"name", "role", "fandom"}
        "pending": {},  # анкеты, ждущие решения админа
    }
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            base.update(json.load(f))
    except Exception:
        pass
    return base

def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

data = load_data()

# ---------- тексты ----------

WELCOME_TEXT = (
    "приветик! это фандомный бот\n"
    "выбирай, что нужно, кнопками ниже 👇\n"
    "а ещё в чате работают команды (начинаются с !)"
)

RULES_TEXT = (
    "📜 правила:\n"
    "1. быть вежливым\n"
    "2. не спамить и не флудить\n"
    "3. не оскорблять участников\n"
    "4. слушать админов\n"
    "5. админ всегда прав 😌"
)

COMMANDS_TEXT = (
    "⚙️ команды:\n"
    "\n"
    "!правила — показывает правила\n"
    "!нафармить ауру — выбивает рандомную ауру от 1 до 100000, фармить можно раз в час. вся аура складывается и по ней строится топ\n"
    "!топ фармеров ауры — показывает топ всех, кто фармил ауру\n"
    "!список ролей — показывает все роли в чате\n"
    "\n"
    "заявки на вступление и сообщения из поддержки приходят владельцу бота в личку"
)

# ---------- клавиатура ----------

def menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚪 хочу вступить", callback_data="menu:join")],
        [
            InlineKeyboardButton(text="📜 роли", callback_data="menu:roles"),
            InlineKeyboardButton(text="✅ правила", callback_data="menu:rules"),
        ],
        [InlineKeyboardButton(text="⚙️ команды", callback_data="menu:commands")],
        [
            InlineKeyboardButton(text="💬 поддержка", callback_data="menu:support"),
            InlineKeyboardButton(text="🛡 заявка на админку", callback_data="menu:admin"),
        ],
    ])

def roles_text():
    if not data["roles"]:
        return "пока ролей нет!! они появятся, когда одобрит первую заявку на вступление"
    lines = ["📜 список ролей"]
    by_fandom = {}
    for r in data["roles"]:
        by_fandom.setdefault(r["fandom"], []).append(r)
    for fandom, rs in by_fandom.items():
        lines.append(f"\n{fandom}:")
        for r in rs:
            lines.append(f"• {r['name']} — {r['role']}")
    return "\n".join(lines)

def name_of(user):
    return "@" + user.username if user.username else user.full_name

# ---------- состояния ----------

class JoinForm(StatesGroup):
    role = State()
    source = State()
    why = State()

class SupportForm(StatesGroup):
    text = State()

class AdminForm(StatesGroup):
    text = State()

# ---------- старт и меню ----------

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(WELCOME_TEXT, reply_markup=menu_kb())

@dp.callback_query(F.data == "menu:roles")
async def menu_roles(cb: CallbackQuery):
    await cb.message.answer(roles_text())
    await cb.answer()

@dp.callback_query(F.data == "menu:rules")
async def menu_rules(cb: CallbackQuery):
    await cb.message.answer(RULES_TEXT)
    await cb.answer()

@dp.callback_query(F.data == "menu:commands")
async def menu_commands(cb: CallbackQuery):
    await cb.message.answer(COMMANDS_TEXT)
    await cb.answer()

# ---------- анкета на вступление ----------

@dp.callback_query(F.data == "menu:join")
async def join_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(JoinForm.role)
    await cb.message.answer("анкета на вступление! в любой момент можно написать «отмена»\n\n1/3. какую роль хочешь?")
    await cb.answer()

@dp.message(JoinForm.role, F.text)
async def join_role(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.update_data(role=message.text)
    await state.set_state(JoinForm.source)
    await message.answer("2/3. откуда нашёл наш бот?")

@dp.message(JoinForm.source, F.text)
async def join_source(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.update_data(source=message.text)
    await state.set_state(JoinForm.why)
    await message.answer("3/3. почему хочешь вступить?")

@dp.message(JoinForm.why, F.text)
async def join_why(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    answers = await state.get_data()
    uid = message.from_user.id
    data["pending"][str(uid)] = {
        "name": name_of(message.from_user),
        "role": answers["role"],
        "source": answers["source"],
        "why": message.text,
    }
    save_data()
    await state.clear()
    text = (
        "📋 новая заявка на вступление!\n"
        f"от: {name_of(message.from_user)} (id: {uid})\n"
        f"1. роль: {answers['role']}\n"
        f"2. откуда нашёл: {answers['source']}\n"
        f"3. почему: {message.text}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ принять", callback_data=f"app:ok:{uid}"),
        InlineKeyboardButton(text="❌ отклонить", callback_data=f"app:no:{uid}"),
    ]])
    try:
        await bot.send_message(ADMIN_ID, text, reply_markup=kb)
    except Exception:
        pass
    await message.answer("заявка отправлена! ждём решения владельца 🙏")

@dp.callback_query(F.data.startswith("app:ok:"))
async def app_ok(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("это может решить только владелец", show_alert=True)
        return
    uid = cb.data.split(":")[2]
    entry = data["pending"].pop(uid, None)
    if entry:
        data["roles"].append({"name": entry["name"], "role": entry["role"], "fandom": "новенькие"})
        save_data()
    try:
        await bot.send_message(int(uid), f"тебя приняли! 🎉 вот ссылка на группу: {GROUP_LINK}")
    except Exception:
        pass
    if cb.message:
        await cb.message.edit_text(cb.message.text + "\n\n✅ принято")
    await cb.answer("принято")

@dp.callback_query(F.data.startswith("app:no:"))
async def app_no(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("это может решить только владелец", show_alert=True)
        return
    uid = cb.data.split(":")[2]
    data["pending"].pop(uid, None)
    save_data()
    try:
        await bot.send_message(int(uid), "пока что отклонили заявку на вступление 😔 попробуй позже!")
    except Exception:
        pass
    if cb.message:
        await cb.message.edit_text(cb.message.text + "\n\n❌ отклонено")
    await cb.answer("отклонено")

# ---------- поддержка (анонимно) ----------

@dp.callback_query(F.data == "menu:support")
async def support_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(SupportForm.text)
    await cb.message.answer("напиши сообщение — оно придёт владельцу анонимно (без имени). «отмена» — выйти")
    await cb.answer()

@dp.message(SupportForm.text, F.text)
async def support_text(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.clear()
    try:
        await bot.send_message(ADMIN_ID, f"💬 сообщение из поддержки (анонимно):\n\n{message.text}")
    except Exception:
        pass
    await message.answer("отправила владельцу! 💌", reply_markup=menu_kb())

# ---------- заявка на админку ----------

@dp.callback_query(F.data == "menu:admin")
async def admin_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AdminForm.text)
    await cb.message.answer("напиши пару слов о себе — почему хочешь в админки. «отмена» — выйти")
    await cb.answer()

@dp.message(AdminForm.text, F.text)
async def admin_text(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.clear()
    try:
        await bot.send_message(ADMIN_ID, f"🛡 заявка на админку от {name_of(message.from_user)} (id: {message.from_user.id}):\n\n{message.text}")
    except Exception:
        pass
    await message.answer("отправила! владелец с тобой свяжется", reply_markup=menu_kb())

# ---------- фарм ауры ----------

@dp.message(default_state, F.text.regexp(r"^\s*!нафармить\s+ауру\s*$"))
async def farm_aura(message: Message):
    uid = str(message.from_user.id)
    now = time.time()
    last = data["aura_cd"].get(uid, 0)
    if now - last < 3600:
        mins = int((3600 - (now - last)) // 60) + 1
        await message.reply(f"аура пока устала 😴 фармить можно раз в час, попробуй через ~{mins} мин")
        return
    value = random.randint(1, 100000)
    entry = data["aura"].get(uid, {"sum": 0, "count": 0, "best": 0, "name": name_of(message.from_user)})
    entry["sum"] += value
    entry["count"] += 1
    entry["best"] = max(entry["best"], value)
    entry["name"] = name_of(message.from_user)
    data["aura"][uid] = entry
    data["aura_cd"][uid] = now
    save_data()
    await message.reply(
        f"✨ тебе выбилось {value} ауры!\n"
        f"всего ауры: {entry['sum']} | фармил(а): {entry['count']} раз(а) | лучший фарм: {entry['best']}"
    )

# ---------- команды ----------

@dp.message(StateFilter(None), F.text.regexp(r"^\s*!"))
async def commands_handler(message: Message):
    low = message.text.lower()

    if low.startswith("!правила"):
        await message.reply(RULES_TEXT)
        return

    if low.startswith("!топ фармеров ауры"):
        if not data["aura"]:
            await message.reply("пока никто не нафармил ауру!! будь первым — !нафармить ауру")
            return
        place = sorted(data["aura"].items(), key=lambda kv: kv[1]["sum"], reverse=True)
        lines = ["🏆 топ фармеров ауры\n"]
        medals = ["🥇", "🥈", "🥉"]
        for i, (_, e) in enumerate(place[:10]):
            icon = medals[i] if i < 3 else f"{i + 1}."
            lines.append(
                f"{icon} {e.get('name', 'без имени')} — всего ауры: {e['sum']} | "
                f"фармил(а): {e['count']} раз(а) | лучший фарм: {e['best']}"
            )
        await message.reply("\n".join(lines))
        return

    if low.startswith("!список ролей"):
        await message.reply(roles_text())
        return

# ---------- запуск ----------

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот остановлен")
    
