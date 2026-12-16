# -*- coding: utf-8 -*-
import asyncio
import json
import os
import random
import time

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup, default_state
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    MessageEntity,
    User,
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
        "aura": {},
        "aura_cd": {},
        "roles": ,          # список ролей: {"name": "...", "fandom": "..."}
        "pending": {},
        "members": {},
        "summon_sticker": "",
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
    "!список ролей — показывает все роли чата с разделением по фандомам\n"
    "!зазыв — админ отмечает всех участников смайликами. можно с текстом: !зазыв и текст\n"
    "\n"
    "роли добавляет владелец:\n"
    "+роль название фандом — добавить роль с фандомом\n"
    "-роль название — убрать роль по названию\n"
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
        [
            InlineKeyboardButton(text="📋 список ролей", callback_data="menu:roles_full"),
            InlineKeyboardButton(text="⚙️ команды", callback_data="menu:commands"),
        ],
        [
            InlineKeyboardButton(text="💬 поддержка", callback_data="menu:support"),
            InlineKeyboardButton(text="🛡 заявка на админку", callback_data="menu:admin"),
        ],
    ])

def roles_text_full():
    if not data["roles"]:
        return "ролей пока нет!! владелец может добавить их командой +роль название фандом"
    
    # группируем по фандомам
    by_fandom = {}
    for r in data["roles"]:
        fandom = r.get("fandom", "без фандома")
        by_fandom.setdefault(fandom, ).append(r["name"])
    
    lines = ["📜 роли чата (по фандомам):\n"]
    for fandom, names in by_fandom.items():
        lines.append(f"🎮 {fandom}:")
        for i, name in enumerate(names, 1):
            lines.append(f"   {i}. {name}")
        lines.append("")
    return "\n".join(lines)

def roles_text_short():
    if not data["roles"]:
        return "ролей пока нет!! владелец может добавить их командой +роль название фандом"
    lines = ["📜 роли чата:\n"]
    for i, r in enumerate(data["roles"], 1):
        fandom_part = f" ({r['fandom']})" if r.get("fandom") else ""
        lines.append(f"{i}. {r['name']}{fandom_part}")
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
async def menu_roles_short(cb: CallbackQuery):
    await cb.message.answer(roles_text_short())
    await cb.answer()

@dp.callback_query(F.data == "menu:roles_full")
async def menu_roles_full(cb: CallbackQuery):
    await cb.message.answer(roles_text_full())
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
    uid = cb.data.split(":")
    entry = data["pending"].pop(uid, None)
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
    uid = cb.data.split(":")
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

@dp.message(default_state, F.text.regexp(r"^\s*!нафармить\s+ауру\s*\$"))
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

# ---------- +роль и -роль ----------

@dp.message(default_state, F.text.regexp(r"^\s*\+роль\s+\S"))
async def role_add(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("роли может добавлять только владелец 😌")
        return
    
    # парсим: +роль название фандом
    # если фандома нет — ставим "без фандома"
    parts = message.text.strip().split()
    if len(parts) < 3:
        await message.reply("формат: +роль название фандом (например: +роль кобени deathnote)")
        return
    
    role_name = parts
    fandom = " ".join(parts[2:])
    
    if len(role_name) > 50 or len(fandom) > 50:
        await message.reply("название и фандом не должны быть длиннее 50 символов")
        return
    
    # проверка на дубликат по названию
    if any(r["name"] == role_name for r in data["roles"]):
        await message.reply("роль с таким названием уже есть!")
        return
    
    data["roles"].append({"name": role_name, "fandom": fandom})
    save_data()
    await message.reply(f"✅ роль «{role_name}» (фандом: {fandom}) добавлена! всего ролей: {len(data['roles'])}")

@dp.message(default_state, F.text.regexp(r"^\s*\+роль\s*\$"))
async def role_add_empty(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("роли может добавлять только владелец 😌")
        return
    await message.reply("напиши так: +роль кобени deathnote — и роль появится в списке")

@dp.message(default_state, F.text.regexp(r"^\s*\-роль\s+\S"))
async def role_del(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("роли может убирать только владелец 😌")
        return
    
    parts = message.text.strip().split()
    if len(parts) < 2:
        await message.reply("формат: -роль название (например: -роль кобени)")
        return
    
    role_name = parts
    
    for i, r in enumerate(data["roles"]):
        if r["name"] == role_name:
            removed = data["roles"].pop(i)
            save_data()
            await message.reply(f"🗑 роль «{removed['name']}» (фандом: {removed['fandom']}) убрана из списка")
            return
    
    await message.reply("такой роли в списке и не было 🤔")

# ---------- зазыв ----------

def utf16_len(s):
    return len(s.encode("utf-16-le")) // 2

def remember_member(message: Message):
    u = message.from_user
    if u and not u.is_bot:
        data["members"][str(u.id)] = {
            "name": u.full_name,
            "username": u.username or "",
        }

SUMMON_EMOJI = "👤"

async def send_summon(message: Message, content: str):
    members = data["members"]
    if not members:
        await message.reply("я пока не знаю никого из чата!! люди должны написать хоть одно сообщение, чтобы попасть в зазыв")
        return
    if data.get("summon_sticker"):
        try:
            await message.answer_sticker(data["summon_sticker"])
        except Exception:
            pass
    step = utf16_len(SUMMON_EMOJI) + 1
    items = list(members.items())
    chunk_size = 90
    for start in range(0, len(items), chunk_size):
        chunk = items[start:start + chunk_size]
        tokens = 
        entities = 
        pos = 0
        for uid, m in chunk:
            entities.append(MessageEntity(
                type="text_mention",
                offset=pos,
                length=utf16_len(SUMMON_EMOJI),
                user=User(id=int(uid), is_bot=False, first_name=m.get("name") or "участник"),
            ))
            tokens.append(SUMMON_EMOJI)
            pos += step
        text = " ".join(tokens) + "\n\n" + content
        try:
            await message.answer(text, entities=entities)
        except Exception:
            pass
    try:
        await message.delete()
    except Exception:
        pass

# ---------- команды ----------

@dp.message(StateFilter(None), F.text.regexp(r"^\s*!"))
async def commands_handler(message: Message):
    low = message.text.lower()

    if low.startswith("!правила"):
        await message.reply(RULES_TEXT)
        return

    if low.startswith("!зазыв"):
        if message.chat.type not in ("group", "supergroup"):
            await message.reply("зазыв работает только в группе!")
            return
        if message.from_user.id != ADMIN_ID:
            await message.reply("зазыв может запускать только владелец 😌")
            return
        rest = message.text[len("!зазыв"):].strip()
        if low.startswith("!зазыв стикер"):
            if message.reply_to_message and message.reply_to_message.sticker:
                data["summon_sticker"] = message.reply_to_message.sticker.file_id
                save_data()
                await message.reply("стикер для зазывов сохранён! ✅")
            else:
                await message.reply("эта команда должна быть ответом (reply) на стикер!")
            return
        content = rest if rest else f"{name_of(message.from_user)} запустил зазыв!"
        await send_summon(message, content)
        return

    if low.startswith("!топ фармеров ауры"):
        if not data["aura"]:
            await message.reply("пока никто не нафармил ауру!! будь первым — !нафармить ауру")
            return
        place = sorted(data["aura"].items(), key=lambda kv: kv["sum"], reverse=True)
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
        await message.reply(roles_text_full())
        return

# ---------- запоминаем участников группы ----------

@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text)
async def track_member(message: Message):
    remember_member(message)
    save_data()

# ---------- запуск ----------

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот остановлен")
    
