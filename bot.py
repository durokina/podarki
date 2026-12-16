import asyncio
import logging
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

# ==================== CONFIG ====================
BOT_TOKEN = "9121419826:AAEryiU_NWEftvSFRy53BcK_JnVA8b503Mo"
ADMIN_IDS = [8356284598]  # Замените на ID админов
CHANNEL_ID = "@your_channel"  # Канал для итогов

# ==================== LOGGING ====================
logging.basicConfig(level=logging.INFO)

# ==================== DATABASE ====================
conn = sqlite3.connect("giveaway.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS tickets (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    tickets INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending'
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS prizes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    prize TEXT,
    awarded INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
)
""")
conn.commit()

# ==================== PRIZES ====================
PRIZES = [
    "🎁 500💲 на баланс",
    "🎁 1500💲 на баланс",
    "🎁 1500💲 на баланс",
    "👑 5000💲 на баланс",
]

# ==================== STATES ====================
class TicketStates(StatesGroup):
    waiting_tickets = State()

# ==================== KEYBOARDS ====================
def main_keyboard():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("🎫 Получить билет"))
    kb.add(KeyboardButton("📊 Мои билеты"))
    kb.add(KeyboardButton("❓ Как принять участие"))
    return kb

def admin_keyboard():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("👥 Пользователи"))
    kb.add(KeyboardButton("🎁 Назначить приз"))
    kb.add(KeyboardButton("🎲 Провести розыгрыш"))
    kb.add(KeyboardButton("📋 Заявки"))
    kb.add(KeyboardButton("⬅️ Назад"))
    return kb

def approve_keyboard(user_id):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton("✅ Да", callback_data=f"approve_{user_id}"),
         InlineKeyboardButton("❌ Нет", callback_data=f"reject_{user_id}")]
    ])
    return kb

def prize_keyboard(user_id):
    buttons = []
    for i, prize in enumerate(PRIZES):
        buttons.append([InlineKeyboardButton(prize, callback_data=f"setprize_{user_id}_{i}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ==================== BOT ====================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ==================== HELPERS ====================
def get_user(user_id):
    cursor.execute("SELECT * FROM tickets WHERE user_id = ?", (user_id,))
    return cursor.fetchone()

def get_all_users():
    cursor.execute("SELECT * FROM tickets ORDER BY tickets DESC")
    return cursor.fetchall()

def update_tickets(user_id, amount, status="approved"):
    cursor.execute(
        "UPDATE tickets SET tickets = tickets + ?, status = ? WHERE user_id = ?",
        (amount, status, user_id)
    )
    conn.commit()

def approve_user(user_id, amount):
    cursor.execute(
        "UPDATE tickets SET tickets = ?, status = 'approved' WHERE user_id = ?",
        (amount, user_id)
    )
    conn.commit()

# ==================== START ====================
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username or "без_ника"
    full_name = message.from_user.full_name

    if not get_user(user_id):
        cursor.execute(
            "INSERT INTO tickets (user_id, username, full_name, tickets, status) VALUES (?, ?, ?, 0, 'pending')",
            (user_id, username, full_name)
        )
        conn.commit()

    text = (
        "🎉 <b>РОЗЫГРЫШ ПРИЗОВ!</b> 🎉\n\n"
        "🎁 Призы:\n"
        "• 500💲 на баланс\n"
        "• 1500💲 на баланс\n"
        "• 1500💲 на баланс\n"
        "• 👑 5000💲 на баланс\n\n"
        "📅 Итоги: 1 Января 00:00\n\n"
        "Нажми <b>«🎫 Получить билет»</b>, чтобы подать заявку!"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=main_keyboard())


@dp.message(F.text == "❓ Как принять участие")
async def how_to(message: types.Message):
    text = (
        "<b>Как принять участие❓</b>\n\n"
        "1. Пополнить баланс от 250💲 (в любом из ботов: @lewin_robot или @Lebett_bot)\n"
        "2. 250💲 = 1🎫\n"
        "3. Чем больше билетов — тем больше шансы 🎫\n\n"
        "<b>Итоги:</b> 1 Января 00:00 — результаты будут в каналах\n\n"
        "Всем удачи😎"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "📊 Мои билеты")
async def my_tickets(message: types.Message):
    user = get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала нажми /start")
        return

    status_text = {
        "pending": "⏳ Ожидает подтверждения",
        "approved": "✅ Подтверждён",
        "rejected": "❌ Отклонён"
    }.get(user[4], user[4])

    text = (
        f"📊 <b>Ваши билеты</b>\n\n"
        f"👤 {user[2]}\n"
        f"🎫 Билетов: <b>{user[3]}</b>\n"
        f"📌 Статус: {status_text}"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "🎫 Получить билет")
async def get_ticket(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    user = get_user(user_id)

    if user and user[4] == "pending":
        await message.answer("⏳ Ваша заявка уже на рассмотрении у админов. Ожидайте!")
        return

    if user and user[4] == "approved":
        await message.answer(
            "✅ Вы уже участвуете в розыгрыше!\n"
            f"🎫 Ваших билетов: <b>{user[3]}</b>\n\n"
            "Хочешь больше билетов? Пополни баланс и нажми кнопку снова!",
            parse_mode="HTML"
        )

    await state.set_state(TicketStates.waiting_tickets)
    await message.answer(
        "🎫 <b>Заявка на билеты</b>\n\n"
        "Напиши, сколько билетов ты хочешь получить (250💲 = 1 билет).\n"
        "Например: <code>4</code>",
        parse_mode="HTML"
    )


@dp.message(TicketStates.waiting_tickets)
async def process_tickets(message: types.Message, state: FSMContext):
    try:
        amount = int(message.text.strip())
        if amount <= 0 or amount > 1000:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введи корректное число билетов (1–1000)")
        return

    user_id = message.from_user.id
    user = get_user(user_id)

    if user:
        update_tickets(user_id, amount, status="pending")
    else:
        cursor.execute(
            "INSERT INTO tickets (user_id, username, full_name, tickets, status) VALUES (?, ?, ?, ?, 'pending')",
            (user_id, message.from_user.username or "без_ника", message.from_user.full_name, amount)
        )
        conn.commit()

    await state.clear()

    await message.answer(
        f"✅ Заявка на <b>{amount}🎫</b> отправлена админам!\n"
        "Ожидайте подтверждения.",
        parse_mode="HTML"
    )

    # Уведомление админам
    admin_text = (
        f"🆕 <b>Новая заявка!</b>\n\n"
        f"👤 {message.from_user.full_name}\n"
        f"🔗 @{message.from_user.username or 'без_ника'}\n"
        f"🆔 <code>{user_id}</code>\n"
        f"🎫 Запрошено билетов: <b>{amount}</b>\n"
        f"💰 Сумма: {amount * 250}💲"
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text, parse_mode="HTML",
                                   reply_markup=approve_keyboard(user_id))
        except Exception as e:
            logging.error(f"Не удалось отправить админу {admin_id}: {e}")


# ==================== ADMIN PANEL ====================
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Доступ запрещён")
        return
    await message.answer("🛠 <b>Админ-панель</b>", parse_mode="HTML", reply_markup=admin_keyboard())


@dp.message(F.text == "⬅️ Назад")
async def back_to_main(message: types.Message):
    await message.answer("Главное меню", reply_markup=main_keyboard())


@dp.message(F.text == "👥 Пользователи")
async def list_users(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return

    users = get_all_users()
    if not users:
        await message.answer("Пользователей пока нет.")
        return

    text = "👥 <b>Все пользователи:</b>\n\n"
    for u in users[:50]:
        status_emoji = {"pending": "⏳", "approved": "✅", "rejected": "❌"}.get(u[4], "❓")
        text += (
            f"{status_emoji} <b>{u[2]}</b> (@{u[1] or '—'})\n"
            f"   🆔 <code>{u[0]}</code> | 🎫 {u[3]}\n\n"
        )

    if len(users) > 50:
        text += f"...и ещё {len(users) - 50} пользователей"

    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "📋 Заявки")
async def list_requests(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return

    cursor.execute("SELECT * FROM tickets WHERE status = 'pending'")
    users = cursor.fetchall()

    if not users:
        await message.answer("📋 Нет новых заявок.")
        return

    for u in users:
        text = (
            f"👤 {u[2]}\n"
            f"🔗 @{u[1] or 'без_ника'}\n"
            f"🆔 <code>{u[0]}</code>\n"
            f"🎫 Билетов: <b>{u[3]}</b>"
        )
        await message.answer(text, parse_mode="HTML", reply_markup=approve_keyboard(u[0]))


@dp.callback_query(F.data.startswith("approve_"))
async def cb_approve(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split("_")[1])
    cursor.execute("UPDATE tickets SET status = 'approved' WHERE user_id = ?", (user_id,))
    conn.commit()

    await callback.message.edit_text(callback.message.text + "\n\n✅ <b>ОДОБРЕНО</b>", parse_mode="HTML")

    try:
        await bot.send_message(
            user_id,
            "✅ <b>Ваша заявка одобрена!</b>\n🎫 Билеты зачислены. Удачи в розыгрыше!",
            parse_mode="HTML"
        )
    except Exception:
        pass

    await callback.answer("Одобрено")


@dp.callback_query(F.data.startswith("reject_"))
async def cb_reject(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split("_")[1])
    cursor.execute("UPDATE tickets SET status = 'rejected', tickets = 0 WHERE user_id = ?", (user_id,))
    conn.commit()

    await callback.message.edit_text(callback.message.text + "\n\n❌ <b>ОТКЛОНЕНО</b>", parse_mode="HTML")

    try:
        await bot.send_message(user_id, "❌ Ваша заявка отклонена.", parse_mode="HTML")
    except Exception:
        pass

    await callback.answer("Отклонено")


@dp.message(F.text == "🎁 Назначить приз")
async def assign_prize(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return

    cursor.execute("SELECT * FROM tickets WHERE status = 'approved' AND tickets > 0")
    users = cursor.fetchall()

    if not users:
        await message.answer("Нет участников с билетами.")
        return

    await message.answer("Выбери пользователя для назначения приза:")

    for u in users[:30]:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                f"{u[2]} — 🎫{u[3]}",
                callback_data=f"userselect_{u[0]}"
            )]
        ])
        await message.answer(f"👤 {u[2]} (@{u[1] or '—'}) | 🆔 <code>{u[0]}</code>",
                             parse_mode="HTML", reply_markup=kb)


@dp.callback_query(F.data.startswith("userselect_"))
async def cb_userselect(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split("_")[1])
    await callback.message.edit_text(
        callback.message.text + "\n\n🎁 Выбери приз:",
        reply_markup=prize_keyboard(user_id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("setprize_"))
async def cb_setprize(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    parts = callback.data.split("_")
    user_id = int(parts[1])
    prize_idx = int(parts[2])
    prize = PRIZES[prize_idx]

    cursor.execute("INSERT INTO prizes (user_id, prize, awarded) VALUES (?, ?, 0)", (user_id, prize))
    conn.commit()

    cursor.execute("SELECT full_name FROM tickets WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    name = row[0] if row else str(user_id)

    await callback.message.edit_text(
        f"✅ Приз <b>{prize}</b> назначен пользователю <b>{name}</b>",
        parse_mode="HTML"
    )

    try:
        await bot.send_message(
            user_id,
            f"🎉 <b>Поздравляем!</b>\n\n"
            f"Вам назначен приз: <b>{prize}</b>",
            parse_mode="HTML"
        )
    except Exception:
        pass

    await callback.answer("Приз назначен!")


@dp.message(F.text == "🎲 Провести розыгрыш")
async def draw(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return

    cursor.execute("SELECT * FROM tickets WHERE status = 'approved' AND tickets > 0")
    users = cursor.fetchall()

    if not users:
        await message.answer("Нет участников для розыгрыша!")
        return

    import random
    # Строим пул билетов
    pool = []
    for u in users:
        pool.extend([u[0]] * u[3])

    winners = []
    pool_copy = pool[:]

    for prize in PRIZES:
        if not pool_copy:
            break
        winner_id = random.choice(pool_copy)
        winners.append((winner_id, prize))
        # Убираем все билеты победителя (один человек — один приз)
        pool_copy = [x for x in pool_copy if x != winner_id]

    text = "🎉 <b>РЕЗУЛЬТАТЫ РОЗЫГРЫША!</b> 🎉\n\n"
    for user_id, prize in winners:
        cursor.execute("SELECT full_name, username FROM tickets WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        name = row[0] if row else str(user_id)
        username = row[1] if row else ""
        text += f"🏆 <b>{name}</b> (@{username or '—'}) — {prize}\n"

        cursor.execute("INSERT INTO prizes (user_id, prize, awarded) VALUES (?, ?, 1)", (user_id, prize))

        try:
            await bot.send_message(
                user_id,
                f"🎉 <b>ПОЗДРАВЛЯЕМ!</b>\n\nВы выиграли: <b>{prize}</b>",
                parse_mode="HTML"
            )
        except Exception:
            pass

    conn.commit()
    await message.answer(text, parse_mode="HTML")

    # Публикация в канал
    try:
        await bot.send_message(CHANNEL_ID, text, parse_mode="HTML")
    except Exception as e:
        logging.error(f"Не удалось опубликовать в канал: {e}")


# ==================== MAIN ====================
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())