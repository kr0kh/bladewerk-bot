import asyncio
import sqlite3
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

TOKEN = "8954079593:AAFlVlmxR49t-oiVNKkXUKX1GeQZRm6kAIU"
ADMIN_ID = 679231861  # сюда вставь свой Telegram ID

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- База данных ---
def init_db():
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            master TEXT,
            service TEXT,
            date TEXT,
            time TEXT,
            reminded INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def is_time_taken(master: str, date: str, time: str) -> bool:
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM bookings WHERE master = ? AND date = ? AND time = ?",
        (master, date, time)
    )
    result = cursor.fetchone()
    conn.close()
    return result is not None

def save_booking(user_id: int, username: str, master: str, service: str, date: str, time: str):
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO bookings (user_id, username, master, service, date, time) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, username, master, service, date, time)
    )
    conn.commit()
    conn.close()

def get_user_booking(user_id: int):
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT master, service, date, time, id FROM bookings WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,)
    )
    result = cursor.fetchone()
    conn.close()
    return result

def cancel_booking(booking_id: int):
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    conn.commit()
    conn.close()

def get_all_bookings():
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username, master, service, date, time FROM bookings ORDER BY date, time"
    )
    result = cursor.fetchall()
    conn.close()
    return result

def get_unreminded_bookings():
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    now = datetime.now()
    soon = now + timedelta(hours=1)
    cursor.execute("""
        SELECT id, user_id, master, service, date, time
        FROM bookings
        WHERE reminded = 0
        AND date = ? AND time = ?
    """, (soon.strftime("%d.%m.%Y"), soon.strftime("%H:%M")))
    result = cursor.fetchall()
    conn.close()
    return result

def mark_reminded(booking_id: int):
    conn = sqlite3.connect("bookings.db")
    cursor = conn.cursor()
    cursor.execute("UPDATE bookings SET reminded = 1 WHERE id = ?", (booking_id,))
    conn.commit()
    conn.close()

# --- Состояния ---
class Booking(StatesGroup):
    choosing_master = State()
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()

# --- Данные ---
MASTERS = ["👤 Алексей", "👤 Дмитрий"]
SERVICES = ["💈 Стрижка — 1500 ₽", "🪒 Борода — 1000 ₽", "💈 Стрижка + борода — 2200 ₽"]
TIMES = ["10:00", "11:00", "13:00", "14:00", "16:00", "18:00"]

# --- Клавиатуры ---
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✂️ Записаться")],
        [KeyboardButton(text="📋 Услуги и цены")],
        [KeyboardButton(text="📍 Адрес и контакты")],
        [KeyboardButton(text="📌 Моя запись")],
    ],
    resize_keyboard=True
)

masters_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=m)] for m in MASTERS
    ] + [[KeyboardButton(text="🔙 Назад")]],
    resize_keyboard=True
)

services_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=s)] for s in SERVICES
    ] + [[KeyboardButton(text="🔙 Назад")]],
    resize_keyboard=True
)

def build_date_menu() -> ReplyKeyboardMarkup:
    today = datetime.now()
    dates = []
    for i in range(7):
        day = today + timedelta(days=i)
        dates.append(day.strftime("%d.%m.%Y"))
    rows = [[KeyboardButton(text=d)] for d in dates]
    rows.append([KeyboardButton(text="🔙 Назад")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def build_time_menu(master: str, date: str) -> ReplyKeyboardMarkup:
    available = [t for t in TIMES if not is_time_taken(master, date, t)]
    if not available:
        return None
    rows = []
    for i in range(0, len(available), 2):
        rows.append([KeyboardButton(text=t) for t in available[i:i+2]])
    rows.append([KeyboardButton(text="🔙 Назад")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

# --- Хэндлеры ---
@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Добро пожаловать в BLADEWERK Barbershop! ✂️\n\n"
        "Выберите действие:",
        reply_markup=main_menu
    )

@dp.message(F.text == "📋 Услуги и цены")
async def show_services(message: Message):
    await message.answer(
        "📋 Наши услуги:\n\n"
        "💈 Стрижка — 1500 ₽\n"
        "🪒 Борода — 1000 ₽\n"
        "💈 Стрижка + борода — 2200 ₽",
        reply_markup=main_menu
    )

@dp.message(F.text == "✂️ Записаться")
async def booking_start(message: Message, state: FSMContext):
    await state.set_state(Booking.choosing_master)
    await message.answer("Выберите мастера:", reply_markup=masters_menu)

@dp.message(Booking.choosing_master, F.text.in_(MASTERS))
async def master_chosen(message: Message, state: FSMContext):
    await state.update_data(master=message.text)
    await state.set_state(Booking.choosing_service)
    await message.answer(
        f"Мастер {message.text} выбран.\n\nВыберите услугу:",
        reply_markup=services_menu
    )

@dp.message(Booking.choosing_service, F.text.in_(SERVICES))
async def service_chosen(message: Message, state: FSMContext):
    await state.update_data(service=message.text)
    await state.set_state(Booking.choosing_date)
    await message.answer(
        "Выберите дату:",
        reply_markup=build_date_menu()
    )

@dp.message(Booking.choosing_date)
async def date_chosen(message: Message, state: FSMContext):
    try:
        datetime.strptime(message.text, "%d.%m.%Y")
    except ValueError:
        await message.answer("Выберите дату из списка.")
        return

    data = await state.get_data()
    await state.update_data(date=message.text)
    await state.set_state(Booking.choosing_time)

    time_menu = build_time_menu(data["master"], message.text)
    if not time_menu:
        await state.clear()
        await message.answer(
            f"У мастера {data['master']} нет свободного времени на {message.text} 😔",
            reply_markup=main_menu
        )
        return

    await message.answer("Выберите удобное время:", reply_markup=time_menu)

@dp.message(Booking.choosing_time, F.text.in_(TIMES))
async def time_chosen(message: Message, state: FSMContext):
    data = await state.get_data()
    master = data["master"]
    date = data["date"]
    time = message.text

    if is_time_taken(master, date, time):
        time_menu = build_time_menu(master, date)
        await message.answer("Это время уже занято. Выберите другое:", reply_markup=time_menu)
        return

    username = message.from_user.username or message.from_user.full_name
    save_booking(message.from_user.id, username, master, data["service"], date, time)
    await state.clear()

    await message.answer(
        f"✅ Запись подтверждена!\n\n"
        f"👤 Мастер: {master}\n"
        f"✂️ Услуга: {data['service']}\n"
        f"📅 Дата: {date}\n"
        f"🕐 Время: {time}\n\n"
        f"Ждём вас в BLADEWERK!",
        reply_markup=main_menu
    )

    await bot.send_message(
        ADMIN_ID,
        f"🔔 Новая запись!\n\n"
        f"👤 Клиент: @{username}\n"
        f"💈 Мастер: {master}\n"
        f"✂️ Услуга: {data['service']}\n"
        f"📅 Дата: {date}\n"
        f"🕐 Время: {time}"
    )

# --- Моя запись ---
@dp.message(F.text == "📌 Моя запись")
async def my_booking(message: Message):
    booking = get_user_booking(message.from_user.id)
    if not booking:
        await message.answer("У вас нет активных записей.", reply_markup=main_menu)
        return

    master, service, date, time, booking_id = booking
    cancel_menu = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=f"❌ Отменить запись")],
            [KeyboardButton(text="🔙 Назад")],
        ],
        resize_keyboard=True
    )
    await message.answer(
        f"📌 Ваша запись:\n\n"
        f"👤 Мастер: {master}\n"
        f"✂️ Услуга: {service}\n"
        f"📅 Дата: {date}\n"
        f"🕐 Время: {time}",
        reply_markup=cancel_menu
    )

@dp.message(F.text == "❌ Отменить запись")
async def cancel_my_booking(message: Message):
    booking = get_user_booking(message.from_user.id)
    if not booking:
        await message.answer("Нет записи для отмены.", reply_markup=main_menu)
        return

    master, service, date, time, booking_id = booking
    cancel_booking(booking_id)

    await message.answer("Запись отменена.", reply_markup=main_menu)

    await bot.send_message(
        ADMIN_ID,
        f"❌ Запись отменена!\n\n"
        f"👤 Клиент: @{message.from_user.username or message.from_user.full_name}\n"
        f"💈 Мастер: {master}\n"
        f"✂️ Услуга: {service}\n"
        f"📅 Дата: {date}\n"
        f"🕐 Время: {time}"
    )

# --- Панель администратора ---
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("Нет доступа.")
        return

    bookings = get_all_bookings()
    if not bookings:
        await message.answer("Записей нет.")
        return

    text = "📋 Все записи:\n\n"
    for b in bookings:
        bid, username, master, service, date, time = b
        text += f"#{bid} @{username}\n{master} — {service}\n📅 {date} 🕐 {time}\n\n"

    await message.answer(text)

# --- Напоминания ---
async def send_reminders():
    while True:
        bookings = get_unreminded_bookings()
        for b in bookings:
            bid, user_id, master, service, date, time = b
            try:
                await bot.send_message(
                    user_id,
                    f"⏰ Напоминание!\n\n"
                    f"Через час ваша запись в BLADEWERK:\n"
                    f"👤 Мастер: {master}\n"
                    f"✂️ Услуга: {service}\n"
                    f"🕐 Время: {time}"
                )
                mark_reminded(bid)
            except Exception:
                pass
        await asyncio.sleep(60)

@dp.message(F.text == "🔙 Назад")
async def back(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Главное меню:", reply_markup=main_menu)

# --- Запуск ---
async def main():
    init_db()
    asyncio.create_task(send_reminders())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())