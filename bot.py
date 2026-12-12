import asyncio
import logging
import os
import json
import time
import random
import re

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup, default_state
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

GROUP_LINK = "https://t.me/+tMVps6HPlmxjMjEy"
DATA_FILE = "bot_data.json"

DEFAULT_RULES = (
    "правила нашего флуда\n\n"
    "1. без оскорблений. шутливые подколы разрешены только если вы друзья и оба не против. если человеку неприятно — шутка прекращается.\n"
    "2. конфликты решаются только в личных сообщениях. не устраивайте драмы и скандалы в чате.\n"
    "3. запрещен контент 18+, а также жестокость и шок-контент.\n"
    "4. без спама и рекламы своих каналов или ботов без разрешения админов.\n"
    "5. не засоряйте чат бесконечными длинными голосовыми.\n"
    "6. слушай админов, если не согласен — пиши в лс\n\n"
    "за нарушение правил вам выдается варн, мут или бан, это зависит от решения админа и ситуации"
)

ADMIN_TEXT = (
    "👑 администрация\n\n"
    "💫 владелец 1/1 @lilili_777\n"
    "— следит за всем происходящим в чате, самый главный, меняется только в крайнем случае\n\n"
    "💫 совладелец 1/1 @rassrots\n"
    "— помогает владельцу, на нем те же обязанности, что и у владельца\n\n"
    "💫 монтажер 0/?\n"
    "— придумывает идеи для видео, осуществляет их в реальность, продвигает флуд\n\n"
    "💫 админ по нью 0/3\n"
    "— принимает нью в чат, помогает влиться в коллектив\n\n"
    "!примечание: у администрации норма немного выше, чтобы был актив, она составляет 120 сообщений в неделю\n\n"
    "как проходит отбор в админку?!\n"
    "— первую неделю ты проходишь «стажировку», если все проходит замечательно и ты выполняешь все свои обязанности, то тебя утверждают"
)

CLEANS_TEXT = (
    "🧹 чистки\n\n"
    "норма — 100 сообщений в неделю\n\n"
    "чистки будут проводиться каждое воскресенье в 16:00 по московскому времени\n\n"
    "если недобор до 15 сообщений — вам выдают варн на 15 дней\n"
    "если больше 15 — вам дают бан"
)

COMMANDS_TEXT = (
    "⌨️ команды\n\n"
    "!правила — показывает правила чата\n"
    "!нафармить ауру — выбивает рандомную ауру от 1 до 100000, фармить можно раз в час. вся аура складывается и по ней строится топ\n\n"
    "(для владельца)\n"
    "+роль название | фандом — добавляет роль в список\n"
    "-роль название | фандом — убирает роль из списка\n"
    "+правила — меняет правила (новый текст — следующим сообщением)\n"
    "-правила — показывает текущие правила"
)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- СОХРАНЕНИЕ ДАННЫХ (роли, правила, аура переживают перезапуск) ---
data = {"roles": {}, "rules": DEFAULT_RULES, "aura": {}}

def load_data():
    global data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("roles", {})
        data.setdefault("rules", DEFAULT_RULES)
        data.setdefault("aura", {})
    except Exception:
        pass

def save_data():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception as e:
        logging.error(f"Не удалось сохранить данные: {e}")

load_data()

pending_join = {}  # заявки на вступление: user_id -> данные

class JoinForm(StatesGroup):
    role = State()
    source = State()
    reason = State()

class AdminForm(StatesGroup):
    position = State()
    role = State()
    reason = State()

class Extra(StatesGroup):
    support = State()
    rules_edit = State()

# --- КЛАВИАТУРЫ ---
def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎭 список ролей", callback_data="menu_roles")],
        [InlineKeyboardButton(text="👑 администрация", callback_data="menu_admins")],
        [InlineKeyboardButton(text="🧹 чистки", callback_data="menu_cleans")],
        [InlineKeyboardButton(text="📜 правила", callback_data="menu_rules")],
        [InlineKeyboardButton(text="🚪 хочу вступить", callback_data="menu_join")],
        [InlineKeyboardButton(text="⌨️ команды", callback_data="menu_commands")],
        [InlineKeyboardButton(text="💬 поддержка", callback_data="menu_support")],
    ])

def back_kb(cb="back_main", extra_row=None):
    rows = []
    if extra_row:
        rows.append(extra_row)
    rows.append([InlineKeyboardButton(text="⬅️ назад", callback_data=cb)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def roles_text():
    if not data["roles"]:
        return "🎭 список ролей\n\nролей пока нет. владелец добавляет их командой:\n+роль название | фандом"
    lines = ["🎭 список ролей\n"]
    for fandom in sorted(data["roles"].keys()):
        lines.append(f"📌 {fandom}:")
        for r in data["roles"][fandom]:
            lines.append(f"• {r}")
        lines.append("")
    return "\n".join(lines).strip()

def role_taken(text: str) -> bool:
    t = text.lower().strip()
    for roles in data["roles"].values():
        for r in roles:
            rr = r.lower().strip()
            if rr and (rr in t or t in rr):
                return True
    return False

def parse_role(text: str):
    # "название | фандом" или "название, фандом" — иначе фандом = без фандома
    if "|" in text:
        name, fandom = text.split("|", 1)
    elif "," in text:
        name, fandom = text.split(",", 1)
    else:
        name, fandom = text, "без фандома"
    return name.strip(), fandom.strip()

# --- СТАРТ ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "всем привет!! на связи LUMINOUSE FLOOD, мы очень рады что вы выбрали именно нас\n\n"
        "ниже — вкладки, выбирай что нужно:",
        reply_markup=main_kb()
    )

# --- НАВИГАЦИЯ ---
@dp.callback_query(F.data == "back_main")
async def back_main(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("главное меню:", reply_markup=main_kb())
    await callback.answer()

@dp.callback_query(F.data == "menu_roles")
async def menu_roles(callback: types.CallbackQuery):
    await callback.message.edit_text(roles_text(), reply_markup=back_kb())
    await callback.answer()

@dp.callback_query(F.data == "menu_admins")
async def menu_admins(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌟 хочу стать админом", callback_data="want_admin")],
        [InlineKeyboardButton(text="⬅️ назад", callback_data="back_main")]
    ])
    await callback.message.edit_text(ADMIN_TEXT, reply_markup=kb)
    await callback.answer()

@dp.callback_query(F.data == "menu_cleans")
async def menu_cleans(callback: types.CallbackQuery):
    await callback.message.edit_text(CLEANS_TEXT, reply_markup=back_kb())
    await callback.answer()

@dp.callback_query(F.data == "menu_rules")
async def menu_rules(callback: types.CallbackQuery):
    await callback.message.edit_text(data["rules"], reply_markup=back_kb())
    await callback.answer()

@dp.callback_query(F.data == "menu_commands")
async def menu_commands(callback: types.CallbackQuery):
    await callback.message.edit_text(COMMANDS_TEXT, reply_markup=back_kb())
    await callback.answer()

@dp.callback_query(F.data == "menu_support")
async def menu_support(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(Extra.support)
    await callback.message.edit_text(
        "💬 поддержка\n\n"
        "сюда вы можете написать что угодно! отзыв о флуде, высказать свое мнение, пожаловаться на участников, это анонимно!!\n\n"
        "просто напиши свое сообщение — я передам его владельцу анонимно.",
        reply_markup=back_kb()
    )
    await callback.answer()

# --- АНКЕТА АДМИНА ---
@dp.callback_query(F.data == "want_admin")
async def want_admin(callback: types.CallbackQuery, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="монтажер", callback_data="pos_montager"),
         InlineKeyboardButton(text="совладелец", callback_data="pos_sov")],
        [InlineKeyboardButton(text="админ по нью", callback_data="pos_new")],
        [InlineKeyboardButton(text="⬅️ назад", callback_data="back_main")]
    ])
    await callback.message.edit_text("каким админом ты хочешь стать?", reply_markup=kb)
    await state.set_state(AdminForm.position)
    await callback.answer()

@dp.callback_query(AdminForm.position, F.data.startswith("pos_"))
async def admin_pos(callback: types.CallbackQuery, state: FSMContext):
    positions = {"pos_montager": "монтажер", "pos_sov": "совладелец", "pos_new": "админ по нью"}
    await state.update_data(position=positions.get(callback.data, "неизвестно"))
    await callback.message.edit_text("какая твоя роль?\n(напиши роль и фандом)")
    await state.set_state(AdminForm.role)
    await callback.answer()

@dp.message(AdminForm.role)
async def admin_role(message: types.Message, state: FSMContext):
    await state.update_data(role=(message.text or "").strip())
    await message.answer("почему захотел стать админом?")
    await state.set_state(AdminForm.reason)

@dp.message(AdminForm.reason)
async def admin_reason(message: types.Message, state: FSMContext):
    d = await state.get_data()
    text = (
        "📋 заявка на админство!\n\n"
        f"1. позиция: {d.get('position')}\n"
        f"2. роль: «{d.get('role')}»\n"
        f"3. почему: «{message.text}»\n\n"
        f"👤 @{message.from_user.username} (ID: {message.from_user.id})"
    )
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=text)
    except Exception as e:
        logging.error(f"Ошибка отправки админу: {e}")
    await message.answer("твоя анкета отправлена!! если тебя утвердят, с тобой свяжутся.")
    await state.clear()

# --- АНКЕТА НА ВСТУПЛЕНИЕ ---
@dp.callback_query(F.data == "menu_join")
async def menu_join(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(JoinForm.role)
    await callback.message.edit_text(
        "отлично!! тогда выбирай роль и заполняй анкету:\n\n"
        "1. какую роль ты выбрал?\n(обязательно укажи, из какого она фандома)"
    )
    await callback.answer()

@dp.message(JoinForm.role)
async def join_role(message: types.Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text:
        return
    if role_taken(text):
        await message.answer("эта роль уже занята!! выбери другую.")
        return
    await state.update_data(role=text)
    await message.answer("2. откуда вы нас нашли?")
    await state.set_state(JoinForm.source)

@dp.message(JoinForm.source)
async def join_source(message: types.Message, state: FSMContext):
    await state.update_data(source=(message.text or "").strip())
    await message.answer("3. почему решили вступить?")
    await state.set_state(JoinForm.reason)

@dp.message(JoinForm.reason)
async def join_reason(message: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = message.from_user.id
    pending_join[str(uid)] = {
        "user_id": uid,
        "username": message.from_user.username,
        "role": d.get("role", ""),
        "source": d.get("source", ""),
        "reason": (message.text or "").strip(),
    }
    text = (
        "📋 новая заявка на вступление!\n\n"
        f"1. «{d.get('role')}»\n"
        f"2. «{d.get('source')}»\n"
        f"3. «{message.text}»\n\n"
        f"👤 @{message.from_user.username} (ID: {uid})"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ принять", callback_data=f"jyes_{uid}"),
         InlineKeyboardButton(text="❌ отклонить", callback_data=f"jno_{uid}")]
    ])
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=text, reply_markup=kb)
    except Exception as e:
        logging.error(f"Ошибка отправки админу: {e}")
    await message.answer("твоя анкета отправлена, когда админ ее примет, сюда придет ссылка на группу")
    await state.clear()

@dp.callback_query(F.data.startswith("jyes_"))
async def join_accept(callback: types.CallbackQuery):
    uid = callback.data.split("_")[1]
    app = pending_join.get(uid)
    if not app:
        await callback.answer("Заявка не найдена.", show_alert=True)
        return
    role_name, fandom = parse_role(app["role"])
    if role_name and role_name not in data["roles"].get(fandom, []):
        data["roles"].setdefault(fandom, []).append(role_name)
        save_data()
    try:
        await bot.send_message(chat_id=app["user_id"], text=f"поздравляю, тебя приняли во флуд!! вот ссылка на группу {GROUP_LINK}")
    except Exception:
        pass
    await callback.message.edit_text("✅ заявка принята, роль добавлена в список.")
    del pending_join[uid]
    await callback.answer()

@dp.callback_query(F.data.startswith("jno_"))
async def join_decline(callback: types.CallbackQuery):
    uid = callback.data.split("_")[1]
    app = pending_join.get(uid)
    if app:
        try:
            await bot.send_message(chat_id=app["user_id"], text="к сожалению, в этот раз тебе отказали. можешь попробовать снова позже.")
        except Exception:
            pass
        del pending_join[uid]
    await callback.message.edit_text("❌ заявка отклонена.")
    await callback.answer()

# --- ПОДДЕРЖКА (анонимно) ---
@dp.message(Extra.support)
async def support_forward(message: types.Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text:
        return
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=f"📨 сообщение из поддержки (анонимно):\n\n{text}")
    except Exception as e:
        logging.error(f"Ошибка отправки админу: {e}")
    await message.answer("сообщение отправлено!! спасибо, что помогаешь нам стать лучше 💌")
    await state.clear()

# --- СМЕНА ПРАВИЛ (владелец) ---
@dp.message(Extra.rules_edit)
async def rules_edit(message: types.Message, state: FSMContext):
    data["rules"] = (message.text or "").strip()
    save_data()
    await message.answer("✅ правила обновлены!")
    await state.clear()

# --- АУРА ---
AURA_COOLDOWN = 3600  # 1 час

@dp.message(default_state, F.text.regexp(r"^\s*!нафармить\s+ауру\s*$", re.IGNORECASE))
async def aura(message: types.Message):
    uid = str(message.from_user.id)
    entry = data["aura"].get(uid)
    if not entry:
        entry = {"sum": 0, "best": 0, "count": 0, "last": 0.0,
                 "name": "@" + message.from_user.username if message.from_user.username else message.from_user.first_name}
    now = time.time()
    if now - entry.get("last", 0) < AURA_COOLDOWN:
        left = int(AURA_COOLDOWN - (now - entry.get("last", 0)))
        mins = left // 60
        await message.reply(f"ауру можно фармить раз в час!! подожди еще {mins} мин.")
        return
    num = random.randint(1, 100000)
    entry["sum"] += num
    entry["best"] = max(entry["best"], num)
    entry["count"] += 1
    entry["last"] = now
    data["aura"][uid] = entry
    save_data()

    place = sorted(data["aura"].items(), key=lambda kv: kv[1]["sum"], reverse=True)
    my_place = [i + 1 for i, (k, v) in enumerate(place) if k == uid][0]

    first_line = f"{num} — мало" if num <= 1000 else str(num)
    await message.reply(
        f"{first_line}\n"
        f"фармил ауру: {entry['count']} раз\n"
        f"лучшая аура: {entry['best']}\n"
        f"твое место в чате: {my_place}\n"
        "в следующий раз сможешь нафармить ауру через час"
    )

# --- ОБЫЧНЫЕ КОМАНДЫ И КОМАНДЫ ВЛАДЕЛЬЦА ---
@dp.message(default_state, F.text)
async def commands_handler(message: types.Message, state: FSMContext):
    text = (message.text or "").strip()
    low = text.lower()

    if low.startswith("!правила"):
        await message.reply(data["rules"])
        return

    if message.from_user.id == ADMIN_ID:
        if low.startswith("+роль "):
            role_name, fandom = parse_role(text[6:].strip())
            if not role_name:
                await message.reply("формат: +роль название | фандом")
                return
            if role_name.lower() in [r.lower() for r in data["roles"].get(fandom, [])]:
                await message.reply("такая роль уже есть в списке.")
                return
            data["roles"].setdefault(fandom, []).append(role_name)
            save_data()
            await message.reply(f"✅ роль «{role_name}» добавлена в раздел «{fandom}»")
            return

        if low.startswith("-роль "):
            role_name, fandom = parse_role(text[6:].strip())
            removed = False
            for fd in list(data["roles"].keys()):
                for r in data["roles"][fd]:
                    if r.lower() == role_name.lower():
                        data["roles"][fd].remove(r)
                        removed = True
                        if not data["roles"][fd]:
                            del data["roles"][fd]
                        break
                if removed:
                    break
            if removed:
                save_data()
                await message.reply(f"✅ роль «{role_name}» убрана из списка")
            else:
                await message.reply("такой роли нет в списке.")
            return

        if low.startswith("+правила"):
            await state.set_state(Extra.rules_edit)
            await message.reply("пришли новый текст правил одним сообщением.")
            return

        if low.startswith("-правила"):
            await message.reply(data["rules"])
            return

    if message.chat.type == "private":
        await message.answer("не поняла эту команду 🤔 напиши /start, чтобы открыть меню.")

# --- ЗАПУСК ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен")
