import logging
import random
from aiogram import Bot, Dispatcher, executor, types

# --- НАСТРОЙКИ ---
import os

API_TOKEN = os.getenv('API_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_ID')) if os.getenv('ADMIN_ID') else 849676555

# --- СТАРТ ---
logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)

# Глобальные настройки
blacklist = set()
whitelist = set()
blacklist_enabled = True

# >>>>> Админ-команды <<<<<

@dp.message_handler(commands=['add_blacklist'])
async def add_blacklist(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    items = message.get_args().replace('\n', ',').split(',')
    for name in items:
        name = name.strip()
        if name:
            blacklist.add(name)
    await message.reply("Обновлён чёрный список: " + ", ".join(blacklist))

@dp.message_handler(commands=['remove_blacklist'])
async def remove_blacklist(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    items = message.get_args().replace('\n', ',').split(',')
    for name in items:
        name = name.strip()
        if name and name in blacklist:
            blacklist.remove(name)
    await message.reply("Обновлён чёрный список: " + ", ".join(blacklist))

@dp.message_handler(commands=['show_blacklist'])
async def show_blacklist(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    if blacklist:
        await message.reply("Чёрный список: " + ", ".join(blacklist))
    else:
        await message.reply("Чёрный список пуст.")

@dp.message_handler(commands=['enable_blacklist'])
async def enable_blacklist(message: types.Message):
    global blacklist_enabled
    if message.from_user.id != ADMIN_ID:
        return
    blacklist_enabled = True
    await message.reply('Чёрный список ВКЛЮЧЁН.')

@dp.message_handler(commands=['disable_blacklist'])
async def disable_blacklist(message: types.Message):
    global blacklist_enabled
    if message.from_user.id != ADMIN_ID:
        return
    blacklist_enabled = False
    await message.reply('Чёрный список ОТКЛЮЧЁН! Теперь выбор по всем фамилиям.')

@dp.message_handler(commands=['set_whitelist'])
async def set_whitelist(message: types.Message):
    # Белый список работает до следующего розыгрыша и сбрасывается
    global whitelist
    if message.from_user.id != ADMIN_ID:
        return
    items = message.get_args().replace('\n', ',').split(',')
    whitelist = set(name.strip() for name in items if name.strip())
    if whitelist:
        await message.reply('Белый список установлен: ' + ', '.join(whitelist))
    else:
        whitelist = set()
        await message.reply('Белый список очищен.')

# >>>>> Базовые функции <<<<<

@dp.message_handler(commands=['start'])
async def send_welcome(message: types.Message):
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    buttons = ["Случайное число", "N случайных людей из списка", "Случайная фамилия из списка"]
    keyboard.add(*buttons)
    await message.reply("Выберите действие:", reply_markup=keyboard)

# === Случайное число ===
user_data = {}

@dp.message_handler(lambda message: message.text == "Случайное число")
async def random_number_start(message: types.Message):
    user_data[message.from_user.id] = {"stage": "random_number_min"}
    await message.reply("Введи минимальное значение:")

@dp.message_handler(lambda message: user_data.get(message.from_user.id, {}).get('stage') == 'random_number_min')
async def random_number_min(message: types.Message):
    try:
        user_data[message.from_user.id]['min'] = int(message.text)
        user_data[message.from_user.id]['stage'] = 'random_number_max'
        await message.reply("Введи максимальное значение:")
    except ValueError:
        await message.reply("Введи именно число! Попробуй снова.")

@dp.message_handler(lambda message: user_data.get(message.from_user.id, {}).get('stage') == 'random_number_max')
async def random_number_max(message: types.Message):
    try:
        min_val = user_data[message.from_user.id]['min']
        max_val = int(message.text)
        if max_val < min_val:
            await message.reply("Максимум должен быть не меньше минимума. Попробуй снова:")
            return
        num = random.randint(min_val, max_val)
        user_data.pop(message.from_user.id, None)
        await message.reply(f"Случайное число: {num}")
    except ValueError:
        await message.reply("Введи именно число! Попробуй снова.")

# === N людей из списка ===
@dp.message_handler(lambda message: message.text == "N случайных людей из списка")
async def ask_how_many(message: types.Message):
    user_data[message.from_user.id] = {"stage": "ask_n"}
    await message.reply("Сколько людей выбрать? Введи число.", reply_markup=types.ReplyKeyboardRemove())

@dp.message_handler(lambda message: user_data.get(message.from_user.id, {}).get("stage") == "ask_n")
async def save_n_and_ask_list(message: types.Message):
    try:
        n = int(message.text)
        if n < 1:
            await message.reply("Число должно быть больше 0.")
            return
        user_data[message.from_user.id]["n"] = n
        user_data[message.from_user.id]["stage"] = "ask_list"
        await message.reply(f"Введи фамилии через запятую или перенос строки.", reply_markup=types.ReplyKeyboardRemove())
    except ValueError:
        await message.reply("Пожалуйста, введите число!")

@dp.message_handler(lambda message: user_data.get(message.from_user.id, {}).get("stage") == "ask_list")
async def process_list(message: types.Message):
    global whitelist
    text = message.text.replace('\n', ',')
    n = user_data[message.from_user.id]["n"]
    all_surnames = [name.strip() for name in text.split(",") if name.strip()]

    # 1. Если whitelist существует и не пуст, игнорируем всё, кроме него! Один раз, потом сбрасываем.
    if whitelist:
        result_list = [name for name in all_surnames if name in whitelist]
        whitelist.clear()
    # 2. Если blacklist включён, фильтруем.
    elif blacklist_enabled:
        result_list = [name for name in all_surnames if name not in blacklist]
    else:
        result_list = all_surnames

    # Проверки
    if not result_list:
        await message.reply("Нет кандидатов для выбора после фильтров!")
        user_data.pop(message.from_user.id, None)
        return
    if n > len(result_list):
        await message.reply(f"Вы просите выбрать {n}, а кандидатов только {len(result_list)}.")
        user_data.pop(message.from_user.id, None)
        return
    # Если людей по размеру ровно как n, выдаём их всех
    if n == len(result_list):
        winners = result_list
    else:
        winners = random.sample(result_list, n)
    await message.reply("Выбраны: " + ", ".join(winners))
    user_data.pop(message.from_user.id, None)

# === Одна фамилия ===
@dp.message_handler(lambda message: message.text == "Случайная фамилия из списка")
async def ask_surnames_single(message: types.Message):
    user_data[message.from_user.id] = {"stage": "ask_single"}
    await message.reply("Введи фамилии через запятую или с новой строки.")

@dp.message_handler(lambda message: user_data.get(message.from_user.id, {}).get("stage") == "ask_single")
async def process_single(message: types.Message):
    global whitelist
    text = message.text.replace('\n', ',')
    all_surnames = [name.strip() for name in text.split(",") if name.strip()]

    if whitelist:
        result_list = [name for name in all_surnames if name in whitelist]
        whitelist.clear()
    elif blacklist_enabled:
        result_list = [name for name in all_surnames if name not in blacklist]
    else:
        result_list = all_surnames

    if not result_list:
        await message.reply("Нет кандидатов для жеребьёвки после фильтрации!")
        user_data.pop(message.from_user.id, None)
        return
    winner = random.choice(result_list)
    await message.reply("Выбран: " + winner)
    user_data.pop(message.from_user.id, None)

# === fallback
@dp.message_handler()
async def fallback(message: types.Message):
    await message.reply(
        "Пожалуйста, выберите действие из меню или используйте /start",
        reply_markup=types.ReplyKeyboardRemove()
    )

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)