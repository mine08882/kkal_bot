import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

TOKEN = "8316818879:AAHy5lVAG_OyXONZp6ZtrVbmE2Y2Z12SBPE"
CHANNEL_USERNAME = "@SILA_PLUSS"  # Укажи свой канал

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# --- Состояния ---
class UserData(StatesGroup):
    gender = State()
    age = State()
    height = State()
    weight = State()
    activity = State()


# --- Главное меню ---
def main_menu():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🏁 Рассчитать Ккал")]],
        resize_keyboard=True
    )
    return keyboard


# --- Кнопки выбора пола ---
def gender_keyboard():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Мужчина"), KeyboardButton(text="Женщина")]
        ],
        resize_keyboard=True
    )
    return keyboard


# --- Кнопки выбора активности ---
def activity_keyboard():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Низкий"), KeyboardButton(text="Средний"), KeyboardButton(text="Высокий")]
        ],
        resize_keyboard=True
    )
    return keyboard


# --- Проверка подписки ---
async def check_subscription(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        print(f"⚠️ Ошибка проверки подписки: {e}")
        return False


# --- Команда /start ---
@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "Привет! 👋\n\n"
        "Я помогу рассчитать твои калории, процент жира и нормы питания 💪\n"
        "Нажми кнопку ниже, чтобы начать 👇",
        reply_markup=main_menu()
    )


# --- Начало расчёта ---
@dp.message(lambda msg: msg.text == "🏁 Рассчитать Ккал")
async def start_calculation(message: types.Message, state: FSMContext):
    await message.answer("Выбери свой пол:", reply_markup=gender_keyboard())
    await state.set_state(UserData.gender)


# --- Пол ---
@dp.message(UserData.gender)
async def process_gender(message: types.Message, state: FSMContext):
    gender = message.text.strip().lower()
    if gender not in ["мужчина", "женщина"]:
        await message.answer("Пожалуйста, выбери: Мужчина или Женщина.")
        return
    await state.update_data(gender=gender)
    await message.answer("Введите ваш возраст (например: 18):")
    await state.set_state(UserData.age)


# --- Возраст ---
@dp.message(UserData.age)
async def process_age(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Введите возраст числом, например: 18")
        return
    await state.update_data(age=int(message.text))
    await message.answer("Введите ваш рост в см (например: 180):")
    await state.set_state(UserData.height)


# --- Рост ---
@dp.message(UserData.height)
async def process_height(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Введите рост числом, например: 180")
        return
    await state.update_data(height=int(message.text))
    await message.answer("Введите ваш вес в кг (например: 75):")
    await state.set_state(UserData.weight)


# --- Вес ---
@dp.message(UserData.weight)
async def process_weight(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Введите вес числом, например: 75")
        return
    await state.update_data(weight=int(message.text))
    await message.answer("Выбери уровень активности:", reply_markup=activity_keyboard())
    await state.set_state(UserData.activity)


# --- Активность ---
@dp.message(UserData.activity)
async def process_activity(message: types.Message, state: FSMContext):
    activity_text = message.text.lower()
    activity_levels = {"низкий": 1.2, "средний": 1.55, "высокий": 1.9}
    if activity_text not in activity_levels:
        await message.answer("Выберите: Низкий, Средний или Высокий уровень активности.")
        return

    await state.update_data(activity=activity_levels[activity_text])
    data = await state.get_data()

    # Проверяем подписку
    is_subscribed = await check_subscription(message.from_user.id)
    if not is_subscribed:
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Перейти на канал", url=f"https://t.me/{CHANNEL_USERNAME.strip('@')}")],
            [InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")]
        ])
        await message.answer(
            f"Чтобы получить расчёт, подпишись на канал {CHANNEL_USERNAME} и нажми «Проверить подписку».",
            reply_markup=markup
        )
        await state.update_data(pending_data=data)
        return

    await show_result(message, data, state)


# --- Проверка подписки кнопкой ---
@dp.callback_query(lambda c: c.data == "check_sub")
async def check_sub_callback(callback_query: types.CallbackQuery, state: FSMContext):
    user_id = callback_query.from_user.id
    data = await state.get_data()
    is_subscribed = await check_subscription(user_id)
    if not is_subscribed:
        await callback_query.answer("❌ Подписка не найдена. Подпишись и попробуй снова.", show_alert=True)
        return

    if "pending_data" in data:
        await show_result(callback_query.message, data["pending_data"], state)
    else:
        await callback_query.message.answer("Данных для расчёта не найдено. Начни заново /start.")
    await callback_query.answer()


# --- Показ результата ---
async def show_result(message: types.Message, data, state: FSMContext):
    gender = data["gender"]
    age = data["age"]
    height = data["height"]
    weight = data["weight"]
    activity = data["activity"]

    # Рассчёт калорий
    if gender == "мужчина":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    maintenance = round(bmr * activity)
    gain = round(maintenance * 1.15)
    loss = round(maintenance * 0.85)

    fat_percent = round((1.2 * (weight / (height / 100) ** 2)) + (0.23 * age) - 16.2 if gender == "мужчина"
                        else (1.2 * (weight / (height / 100) ** 2)) + (0.23 * age) - 5.4, 1)

    # Имитация "обработки данных"
    await message.answer("⏳ Считаю твой калораж...")
    await asyncio.sleep(1.5)
    await message.answer("📊 Анализирую данные...")
    await asyncio.sleep(1.5)
    await message.answer("✅ Готово! Вот твои результаты 👇")

    result = (
        f"📋 <b>Твои данные:</b>\n"
        f"Пол: {gender.capitalize()}\n"
        f"Возраст: {age}\n"
        f"Рост: {height} см\n"
        f"Вес: {weight} кг\n\n"
        f"🔥 <b>Результаты:</b>\n"
        f"Поддержание: {maintenance} ккал\n"
        f"Набор массы: {gain} ккал\n"
        f"Сушка: {loss} ккал\n"
        f"💪 Процент жира: ~{fat_percent}%"
    )

    await message.answer(result, parse_mode="HTML", reply_markup=main_menu())
    await state.clear()


# --- Запуск бота ---
if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    dp.run_polling(bot)
