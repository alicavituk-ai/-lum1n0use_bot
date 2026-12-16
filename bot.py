# -*- coding: utf-8 -*-
import asyncio
import json
import os
import random
import time
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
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
GROUP_LINK = "https://t.me/+tMVps6HP1mxjMjEy"
DATA_FILE = "bot_data.json"

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN")
if not ADMIN_ID:
    raise RuntimeError("Не задан ADMIN_ID")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ---------- данные ----------
def load_data():
    base = {
        "aura": {},
        "aura_cd": {},
        "roles": [],          # список ролей: [{"name": "...", "fandom": "..."}]
        "waiting": {},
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
        json.dump(data, f, ensure_ascii=False, indent=4)

data = load_data()

# ---------- тексты ----------
WELCOME_TEXT = (
    "приветик! это фандомный бот\n"
    "выбирай, что нужно, кнопками ниже 👇\n"
    "а ещё в чате работают команды (начинаются с !)"
)

RULES_TEXT = (
    "📜 правила:\n"
    "1. быть внимательным\n"
    "2. не спамить и не флудить\n"
    "3. не оскорблять участников\n"
    "4. слушать администраторов\n"
    "5. контент 18+ запрещен\n"
)

COMMANDS_TEXT = (
    "⚙️ Команды:\n\n"
    "!правила — показывает правила\n"
    "!нафармить ауру — выбивает рандомную ауру от 1 до 100000, фармить можно раз в час. Вся аура складывается и по ней считается топ\n"
    "!топ фармеров ауры — показывает топ всех, кто фармил ауру\n"
    "!список ролей — показывает все роли с отдельными по фандомам\n"
    "!зазыв — админ отмечает всех участников смайликами. можно с текстом: !зазыв и текст\n"
)

# ---------- клавиатура ----------
def menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚪 хочу вступить", callback_data="menu:join")],
        [
            InlineKeyboardButton(text="📋 роли", callback_data="menu:roles"),
            InlineKeyboardButton(text="✅ правила", callback_data="menu:rules"),
        ],
        [
            InlineKeyboardButton(text="📋 список элементов", callback_data="menu:roles_full"),
            InlineKeyboardButton(text="⚙️ команда", callback_data="menu:commands"),
        ],
        [
            InlineKeyboardButton(text="👤 поддержка", callback_data="menu:support"),
            InlineKeyboardButton(text="🛡️ заявка на админку", callback_data="menu:admin"),
        ],
    ])

def roles_text_full():
    if not data["roles"]:
        return "ролей пока нет!! владелец может добавить их командой +роль название фандом"

    by_fandom = {}
    for r in data["roles"]:
        fandom = r.get("fandom", "без фандома")
        if fandom not in by_fandom:
            by_fandom[fandom] = []
        by_fandom[fandom].append(r["name"])

    lines = ["📋 ролик чата (по фандомам):\n"]
    for fandom, names in by_fandom.items():
        lines.append(f"🎭 {fandom}:")
        for i, name in enumerate(names, 1):
            lines.append(f"  {i}. {name}")
        lines.append("")
    return "\n".join(lines)

def roles_text_short():
    if not data["roles"]:
        return "ролей пока нет!! владелец может добавить их командой +роль название фандом"
    lines = ["📋 роли чата:\n"]
    for i, r in enumerate(data["roles"], 1):
        fandom_part = f" ({r['fandom']})" if r.get("fandom") else ""
        lines.append(f"{i}. {r['name']}{fandom_part}")
    return "\n".join(lines)

def name_of(user: User) -> str:
    return f"@{user.username}" if user.username else user.full_name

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
    await cb.message.answer(
        "анкета на вступление! в любой момент можно написать «отмена»\n\n1/3. какую роль хочешь?"
    )
    await cb.answer()

@dp.message(JoinForm.role, F.text)
async def join_role(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.update_data(role=message.text)
    await state.set_state(JoinForm.source)
    await message.answer("2/3. откуда нашел наш бот?")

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
    data["waiting"][str(uid)] = {
        "name": name_of(message.from_user),
        "role": answers["role"],
        "source": answers["source"],
        "why": message.text,
    }
    save_data()
    await state.clear()

    text = (
        f"📩 новая заявка на вступление!\n"
        f"от: {name_of(message.from_user)} (id: {uid})\n"
        f"1. роль: {answers['role']}\n"
        f"2. откуда нашёл: {answers['source']}\n"
        f"3. почему: {message.text}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ одобрить", callback_data=f"app:ok:{uid}"),
            InlineKeyboardButton(text="❌ отклонить", callback_data=f"app:no:{uid}"),
        ]
    ])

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
    data["waiting"].pop(uid, None)
    save_data()
    try:
        await bot.send_message(int(uid), f"тебя принял! 🎉 вот ссылка на группу: {GROUP_LINK}")
    except Exception:
        pass
    if cb.message:
        await cb.message.edit_text(cb.message.text + "\n\n✅ жить")
    await cb.answer("реализо")

@dp.callback_query(F.data.startswith("app:no:"))
async def app_no(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("это может решить только владелец", show_alert=True)
        return
    uid = cb.data.split(":")[2]
    data["waiting"].pop(uid, None)
    save_data()
    try:
        await bot.send_message(int(uid), "пока что отклонили заявку на вступление 😔 попробуй позже!")
    except Exception:
        pass
    if cb.message:
        await cb.message.edit_text(cb.message.text + "\n\n❌ открыть")
    await cb.answer("отклонено")

# ---------- поддержка (анонимно) ----------
@dp.callback_query(F.data == "menu:support")
async def support_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(SupportForm.text)
    await cb.message.answer(
        "напиши сообщение — оно придёт владельцу анонимно (без имени). «отмена» — выйти"
    )
    await cb.answer()

@dp.message(SupportForm.text, F.text)
async def support_text(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.clear()
    try:
        await bot.send_message(
            ADMIN_ID, f"💬 сообщение из службы поддержки (анонимно):\n\n{message.text}"
        )
    except Exception:
        pass
    await message.answer("отправила владельцу! 💌", reply_markup=menu_kb())

# ---------- заявка на админку ----------
@dp.callback_query(F.data == "menu:admin")
async def admin_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AdminForm.text)
    await cb.message.answer(
        "напиши пару слов о себе — почему хочешь в админки. «отмена» — выйти"
    )
    await cb.answer()

@dp.message(AdminForm.text, F.text)
async def admin_text(message: Message, state: FSMContext):
    if message.text.lower() == "отмена":
        await state.clear()
        await message.answer("ладно, отменили", reply_markup=menu_kb())
        return
    await state.clear()
    try:
        await bot.send_message(
            ADMIN_ID,
            f"🛡️ заявка на админку от {name_of(message.from_user)} (id: {message.from_user.id})\n\n{message.text}",
        )
    except Exception:
        pass
    await message.answer("отправила владельцу с тобой свяжется", reply_markup=menu_kb())

# ---------- фарм ауры ----------
@dp.message(F.text.regexp(r"^\s*!нафармить\s+ауру\s*$"))
async def farm_aura(message: Message):
    uid = str(message.from_user.id)
    now = time.time()
    last = data["aura_cd"].get(uid, 0)
    if now - last < 3600:
        mins = int((3600 - (now - last)) // 60) + 1
        await message.answer(f"⚡ аура пока устала 😴 фармить можно раз в час, попробуй через {mins} мин")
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

    await message.answer(
        f"✨ тебе выбилось {value} ауры!\n"
        f"всего ауры: {entry['sum']} | фармил(а): {entry['count']} раз(а) | лучшая аура: {entry['best']}"
    )

# ---------- +роль и -роль ----------
@dp.message(F.text.regexp(r"^\s*\+роль\s+\S+"))
async def role_add(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("роль может поддерживать только владелец 😎")
        return

    parts = message.text.strip().split()
    if len(parts) < 3:
        await message.answer("формат: +роль название фандома (например: +роль кобени Deathnote)")
        return

    role_name = parts[1]
    fandom = " ".join(parts[2:])

    if len(role_name) > 50 or len(fandom) > 50:
        await message.answer("название и фандом не должны быть длиннее 50 символов")
        return

    if any(r["name"] == role_name for r in data["roles"]):
        await message.answer("роль с таким названием уже есть!")
        return

    data["roles"].append({"name": role_name, "fandom": fandom})
    save_data()
    await message.answer(f"✅ роль «{role_name}» (фандом: {fandom}) добавлена! всего ролей: {len(data['roles'])}")

@dp.message(F.text.regexp(r"^\s*\-роль\s+\S+"))
async def role_del(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("роли может убирать только владелец 😎")
        return

    parts = message.text.strip().split()
    if len(parts) < 2:
        await message.answer("формат: -роль название (например: -роль кобени)")
        return

    role_name = parts[1]
    for i, r in enumerate(data["roles"]):
        if r["name"] == role_name:
            removed = data["roles"].pop(i)
            save_data()
            await message.answer(f"🗑 роль «{removed['name']}» (фандом: {removed['fandom']}) убрана из списка")
            return

    await message.answer("такого ролика в списке и не было 😔")

# ---------- зазыв ----------
def utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2

def remember_member(message: Message):
    u = message.from_user
    if u and not u.is_bot:
        data["members"][str(u.id)] = {
            "name": u.full_name,
            "username": u.username or "",
        }

CALL_EMOJI = "🔔"

async def send_summon(message: Message, content: str):
    participants = data["members"]
    if not participants:
        await message.answer("я пока не знаю никого из чата! люди должны написать хоть одно сообщение, чтобы попасть")
        return

    if data.get("summon_sticker"):
        try:
            await message.answer_sticker(data["summon_sticker"])
        except Exception:
            pass

    step = utf16_len(CALL_EMOJI) + 1
    elements = list(participants.keys())
    chunk_size = 90

    for start_idx in range(0, len(elements), chunk_size):
        fragment = elements[start_idx:start_idx + chunk_size]
        tokens = []
        entities = []
        pos = 0
        for uid in fragment:
            entities.append(MessageEntity(
                type="text_mention",
                offset=pos,
                length=utf16_len(CALL_EMOJI),
                user=User(id=int(uid), is_bot=False, first_name=participants[uid].get("name") or "Показано"),
            ))
            tokens.append(CALL_EMOJI)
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
@dp.message(F.text.regexp(r"^\s*!"))
async def commands_handler(message: Message):
    low = message.text.lower()

    if low.startswith("!правила"):
        await message.answer(RULES_TEXT)
        return

    if low.startswith("!зазыв"):
        if message.chat.type not in ("group", "supergroup"):
            await message.answer("зазыв работает только в группе!")
            return
        if message.from_user.id != ADMIN_ID:
            await message.answer("зазыв может запустить только владелец 😎")
            return
        rest = message.text[len("!зазыв"):].strip()
        if low.startswith("!зазыв стикер"):
            if message.reply_to_message and message.reply_to_message.sticker:
                data["summon_sticker"] = message.reply_to_message.sticker.file_id
                save_data()
                await message.answer("стикер для зазывов сохранён! ✅")
            else:
                await message.answer("Эта команда должна быть ответом (ответом) на стикер!")
                return
            return
        content = rest if rest else f"{name_of(message.from_user)} запустил зазыв!"
        await send_summon(message, content)
        return

    if low.startswith("!топ фармеров ауры"):
        if not data["aura"]:
            await message.answer("пока никто не фармил ауру!! будь первым — !нафармить ауру")
            return
        sorted_items = sorted(data["aura"].values(), key=lambda kv: kv["sum"], reverse=True)
        lines = ["🏆 топ фармеров ауры\n"]
        medals = ["🥇", "🥈", "🥉"]
        for i, e in enumerate(sorted_items[:10]):
            icon = medals[i] if i < 3 else f"{i+1}."
            lines.append(
                f"{icon} {e.get('name', 'без имени')} — всего ауры: {e['sum']} | "
                f"фармил(а): {e['count']} раз(а) | лучшая фарм: {e['best']}"
            )
        await message.answer("\n".join(lines))
        return

    if low.startswith("!список ролей"):
        await message.answer(roles_text_full())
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
