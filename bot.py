import asyncio
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import secrets
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import FSInputFile, KeyboardButton, ReplyKeyboardMarkup
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)

bot = Bot(token=os.getenv("BOT_TOKEN"))
dp = Dispatcher()

HOTEL_PHOTO = "hotel.jpg"
HOTEL_INFO = (
    "🏨 <b>Готель «Баранчик»</b>\n\n"
    "📍 Локація: село Куземкова Долина\n"
    "🕒 Заселення з 14:00, виїзд до 12:00\n"
    "✨ Умови: Wi-Fi, парковка, сніданки, рецепція 24/7"
)

BOOKINGS_FILE = Path("bookings.json")

AVAILABLE_ROOMS = {
    "№101 • Стандарт (2 місц.) — 1 400 грн/доба": 1400,
    "№204 • Напівлюкс (2 місц.) — 2 100 грн/доба": 2100,
    "№305 • Сімейний (4 місц.) — 3 200 грн/доба": 3200,
}

AVAILABLE_DATES = [
    "10.12.2026",
    "12.12.2026",
    "15.12.2026",
    "18.12.2026",
]


def load_bookings() -> dict[str, list[str]]:
    if not BOOKINGS_FILE.exists():
        return {}
    try:
        with BOOKINGS_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_bookings(data: dict[str, list[str]]) -> None:
    with BOOKINGS_FILE.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


# тут короче треба повчити, бо йобнув з чату гепете щоб зробити .json для збереження бронювання тіпа, карочє я дибіл
BOOKINGS: dict[str, list[str]] = load_bookings()


class BookingStates(StatesGroup):
    choosing_room = State()
    choosing_date = State()


class FreeDatesStates(StatesGroup):
    choosing_date = State()


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Профіль"), KeyboardButton(text="Бронювання")],
            [KeyboardButton(text="Вільні дати")],
        ],
        resize_keyboard=True,
    )


def back_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Повернутись назад")],
        ],
        resize_keyboard=True,
    )


def rooms_menu() -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=room)] for room in AVAILABLE_ROOMS]
    rows.append([KeyboardButton(text="Повернутись назад")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def dates_menu() -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text=AVAILABLE_DATES[0]), KeyboardButton(text=AVAILABLE_DATES[1])],
        [KeyboardButton(text=AVAILABLE_DATES[2]), KeyboardButton(text=AVAILABLE_DATES[3])],
        [KeyboardButton(text="Повернутись назад")],
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


@dp.message(CommandStart())
async def start(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Вітаю! Обирай потрібний розділ у меню нижче:",
        reply_markup=main_menu(),
    )


@dp.message(F.text == "Профіль")
async def profile(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer_photo(
        photo=FSInputFile(HOTEL_PHOTO),
        caption=HOTEL_INFO,
        parse_mode="HTML",
        reply_markup=back_menu(),
    )


@dp.message(F.text == "Вільні дати")
async def free_dates_start(message: types.Message, state: FSMContext) -> None:
    await state.set_state(FreeDatesStates.choosing_date)
    await message.answer(
        "Обери дату, щоб подивитись вільні номери:",
        reply_markup=dates_menu(),
    )


@dp.message(FreeDatesStates.choosing_date, F.text == "Повернутись назад")
async def free_dates_back(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Головне меню:",
        reply_markup=main_menu(),
    )


@dp.message(FreeDatesStates.choosing_date)
async def show_free_rooms(message: types.Message, state: FSMContext) -> None:
    selected_date = message.text
    if selected_date not in AVAILABLE_DATES:
        await message.answer(
            "Будь ласка, обери дату кнопкою нижче:",
            reply_markup=dates_menu(),
        )
        return

    booked_rooms = BOOKINGS.get(selected_date, [])
    free_rooms = [room for room in AVAILABLE_ROOMS if room not in booked_rooms]

    await state.clear()

    if not free_rooms:
        await message.answer(
            f"📅 На <b>{selected_date}</b> вільних номерів немає — усі заброньовані.",
            parse_mode="HTML",
            reply_markup=main_menu(),
        )
        return

    rooms_text = "\n".join(f"• {room}" for room in free_rooms)
    await message.answer(
        f"📅 <b>Вільні номери на {selected_date}:</b>\n\n{rooms_text}",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


@dp.message(F.text == "Бронювання")
async def booking_start(message: types.Message, state: FSMContext) -> None:
    await state.set_state(BookingStates.choosing_room)
    await message.answer(
        "Крок 1 з 2. Обери вільний номер:",
        reply_markup=rooms_menu(),
    )


@dp.message(BookingStates.choosing_room, F.text == "Повернутись назад")
@dp.message(BookingStates.choosing_date, F.text == "Повернутись назад")
async def booking_cancel_back(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Бронювання скасовано. Головне меню:",
        reply_markup=main_menu(),
    )


@dp.message(F.text == "Повернутись назад")
async def go_back(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Головне меню:",
        reply_markup=main_menu(),
    )


@dp.message(BookingStates.choosing_room)
async def choose_room(message: types.Message, state: FSMContext) -> None:
    if message.text not in AVAILABLE_ROOMS:
        await message.answer(
            "Будь ласка, обери номер кнопкою зі списку нижче:",
            reply_markup=rooms_menu(),
        )
        return

    await state.update_data(room=message.text, price=AVAILABLE_ROOMS[message.text])
    await state.set_state(BookingStates.choosing_date)
    await message.answer(
        f"Обрано: <b>{message.text}</b>\n\nКрок 2 з 2. Обери дату заселення:",
        parse_mode="HTML",
        reply_markup=dates_menu(),
    )


@dp.message(BookingStates.choosing_date)
async def choose_date(message: types.Message, state: FSMContext) -> None:
    selected_date = message.text
    if selected_date not in AVAILABLE_DATES:
        await message.answer(
            "Будь ласка, обери дату заселення кнопкою нижче:",
            reply_markup=dates_menu(),
        )
        return

    data = await state.get_data()
    room = data.get("room", "Невідомий номер")
    price = data.get("price", 0)

    booked_on_date = BOOKINGS.setdefault(selected_date, [])
    if room in booked_on_date:
        await message.answer(
            f"На жаль, номер <b>{room}</b> на <b>{selected_date}</b> вже зайнятий. Обери іншу дату:",
            parse_mode="HTML",
            reply_markup=dates_menu(),
        )
        return

    booked_on_date.append(room)
    save_bookings(BOOKINGS)

    check_id = f"KUZEMKO-{secrets.token_hex(3).upper()}"
    created_at = datetime.now().strftime("%d.%m.%Y %H:%M")
    guest_name = message.from_user.full_name if message.from_user else "Гість"

    receipt = (
        "🧾 <b>ЧЕК БРОНЮВАННЯ</b>\n"
        "────────────────────\n"
        f"🆔 <b>ID бронювання:</b> <code>{check_id}</code>\n"
        f"📅 <b>Створено:</b> {created_at}\n"
        f"👤 <b>Гість:</b> {guest_name}\n"
        f"🛏 <b>Номер:</b> {room}\n"
        f"📆 <b>Дата заселення:</b> {selected_date}\n"
        f"💳 <b>Тариф:</b> {price} грн/доба\n"
        "────────────────────\n"
        "✅ Статус: Підтверджено"
    )

    await state.clear()
    await message.answer(
        receipt,
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


@dp.message()
async def echo(message: types.Message) -> None:
    if message.text:
        await message.answer(f"Не зрозумів тебе, ти написав {message.text}?")


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())