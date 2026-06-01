import os
import re
import json
import random
import smtplib
import requests
from email.mime.text import MIMEText
from datetime import datetime, timedelta
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler, CallbackQueryHandler

# ========== НАСТРОЙКИ ==========
BOT_TOKEN = "7954521689:AAEJLj4HePjebFCyiNQKHc3Ts1gsc80ygk4"
ADMIN_ID = 7400414367
GOOGLE_SHEET_NAME = "РемонтМастербот"
IMGBB_API_KEY = "78e740d21d5292cfa1c4a8af755e932f"
YANDEX_EMAIL = "remont.crm.bot@yandex.ru"
YANDEX_PASSWORD = "numqdubdwpzkjcze"

# Состояния
(
    MAIN, REG_EMAIL, REG_CODE, REG_NAME, REG_PHONE,
    N_CLIENT, N_PHONE, N_ADDRESS, N_TECH, N_BRAND, N_PROBLEM, N_DATE, N_TIME,
    DR_CLIENT, DR_PHONE, DR_ADDRESS, DR_TECH, DR_BRAND, DR_PROBLEM, DR_PREPAY, DR_AGREED, DR_CLOSE_DATE, DR_DESC, DR_PHOTOS,
    R_CLIENT, R_PHONE, R_ADDRESS, R_TECH, R_BRAND, R_PROBLEM, R_DATE, R_DESC,
    D_CLIENT, D_PHONE, D_ADDRESS, D_TECH, D_BRAND, D_PROBLEM, D_DATE, D_INCOME, D_COST, D_DESC,
    CLOSE_ID, CLOSE_INCOME, CLOSE_COST, CLOSE_WORK, CLOSE_CONTRACT, CLOSE_WARRANTY, CLOSE_RECEIPT,
    SEARCH_QUERY, SEARCH_ID,
    REPORT_START, REPORT_END,
    REMINDER_TEXT, REMINDER_DATE, REMINDER_TIME,
    FEEDBACK_TEXT,
    ADD_MASTER_NAME, ADD_MASTER_PHONE, ADD_MASTER_ID,
    BROADCAST_TEXT,
    EDIT_FIELD
) = range(65)

# Временные данные
user_data = {}

# ========== GOOGLE SHEETS ==========
def get_sheet(sheet_name=None):
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
    client = gspread.authorize(creds)
    if sheet_name:
        return client.open(GOOGLE_SHEET_NAME).worksheet(sheet_name)
    return client.open(GOOGLE_SHEET_NAME).sheet1

def get_master_by_tg(tg_id):
    try:
        sheet = get_sheet("Мастера")
        records = sheet.get_all_values()[1:]
        for row in records:
            if len(row) > 1 and row[1] == str(tg_id):
                return row
    except:
        pass
    return None

def is_admin(tg_id):
    return tg_id == ADMIN_ID

# ========== ЗАГРУЗКА ФОТО ==========
def upload_photo(file_path):
    try:
        with open(file_path, 'rb') as f:
            resp = requests.post(
                'https://api.imgbb.com/1/upload',
                params={'key': IMGBB_API_KEY},
                files={'image': f}
            )
        if resp.status_code == 200:
            return resp.json()['data']['url']
    except:
        pass
    return ""

# ========== ОТПРАВКА EMAIL ==========
def send_email_code(to_email, code):
    try:
        msg = MIMEText(f"Здравствуйте!\n\nВаш код для регистрации в CRM для мастеров: {code}\n\nВведите этот код в боте.\nКод действителен 10 минут.\n\nС уважением,\nЕвгений")
        msg['Subject'] = 'Код регистрации CRM'
        msg['From'] = YANDEX_EMAIL
        msg['To'] = to_email

        server = smtplib.SMTP_SSL('smtp.yandex.ru', 465)
        server.login(YANDEX_EMAIL, YANDEX_PASSWORD)
        server.sendmail(YANDEX_EMAIL, to_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

# ========== КЛАВИАТУРЫ ==========
def master_keyboard():
    kb = [
        ["📝 Новая заявка", "✅ Закрыть заявку (Отчёт)"],
        ["🏠 Длительный ремонт (ДР)", "📋 В работе"],
        ["⏳ Ожидание", "🔍 Диагностика"],
        ["❌ Отказ"],
        ["📊 Отчёт", "📊 График доходов"],
        ["🔎 Поиск по ID", "🔍 Поиск клиента"],
        ["📋 Последние 10", "ℹ️ Помощь"],
        ["📝 Напоминание", "💬 Пожелания/Заметки"],
        ["👤 Мой профиль"]
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def admin_keyboard():
    kb = [
        ["📝 Новая заявка", "✅ Закрыть заявку (Отчёт)"],
        ["🏠 Длительный ремонт (ДР)", "📋 В работе"],
        ["⏳ Ожидание", "🔍 Диагностика"],
        ["❌ Отказ"],
        ["📊 Отчёт", "📊 График доходов"],
        ["🔎 Поиск по ID", "🔍 Поиск клиента"],
        ["📋 Последние 10", "ℹ️ Помощь"],
        ["📝 Напоминание", "💬 Пожелания/Заметки"],
        ["👤 Мой профиль", "👑 Админ-панель"]
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def get_keyboard(tg_id):
    if is_admin(tg_id):
        return admin_keyboard()
    return master_keyboard()

# ========== ПРОВЕРКА ДОСТУПА ==========
def check_access(tg_id):
    if is_admin(tg_id):
        return True
    master = get_master_by_tg(tg_id)
    if master and len(master) > 5 and master[5] == "Активен":
        return True
    return False

# ========== СТАРТ ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tg_id = update.effective_user.id
    
    if is_admin(tg_id):
        await update.message.reply_text(
            "👋 Привет!\n\nМеня зовут Евгений, я создал эту CRM-систему для мастеров по всей России.\n\nЭто пробная версия.\n\nЧТО УМЕЕТ БОТ:\n\n• Создавать заявки\n• Закрывать заявки\n• Переносить в ДР (длительный ремонт)\n• Поиск по заявкам (по ID, имени, телефону, адресу)\n\n• Бот будет вам напоминать о начале и завершении ДР (длительный ремонт)\n\n• Также полностью статистика вас как мастера\n\nЖелаю вам приятного пользования!\n\nПобольше денег и заявок! 💰🔧\n\nС уважением,\nЕвгений\n\n👑 У вас также доступна Админ-панель для управления мастерами.",
            reply_markup=admin_keyboard()
        )
        return MAIN
    
    master = get_master_by_tg(tg_id)
    if master and len(master) > 5:
        if master[5] == "Заблокирован":
            await update.message.reply_text("🚫 Ваш аккаунт заблокирован.\n\nОбратитесь к администратору.")
            return ConversationHandler.END
        elif master[5] == "Активен":
            await update.message.reply_text(
                "👋 Привет!\n\nМеня зовут Евгений, я создал эту CRM-систему для мастеров по всей России.\n\nЭто пробная версия.\n\nЧТО УМЕЕТ БОТ:\n\n• Создавать заявки\n• Закрывать заявки\n• Переносить в ДР (длительный ремонт)\n• Поиск по заявкам (по ID, имени, телефону, адресу)\n\n• Бот будет вам напоминать о начале и завершении ДР (длительный ремонт)\n\n• Также полностью статистика вас как мастера\n\nЖелаю вам приятного пользования!\n\nПобольше денег и заявок! 💰🔧\n\nС уважением,\nЕвгений",
                reply_markup=master_keyboard()
            )
            return MAIN
    
    # Не зарегистрирован
    await update.message.reply_text(
        "👋 Добро пожаловать!\n\nДля регистрации введите ваш email:"
    )
    return REG_EMAIL

# ========== РЕГИСТРАЦИЯ ==========
async def reg_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    email = update.message.text.strip()
    if '@' not in email or '.' not in email:
        await update.message.reply_text("❌ Неверный формат email.\n\nВведите корректный email:")
        return REG_EMAIL
    
    code = str(random.randint(1000, 9999))
    context.user_data['reg_email'] = email
    context.user_data['reg_code'] = code
    context.user_data['reg_attempts'] = 0
    
    # Сохраняем код в таблицу
    try:
        sheet = get_sheet("Коды")
        sheet.append_row([datetime.now().strftime("%Y-%m-%d %H:%M"), email, code, 
                         (datetime.now() + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M")])
    except:
        pass
    
    if send_email_code(email, code):
        await update.message.reply_text(f"📧 На почту {email} отправлен 4-значный код.\n\nВведите код из письма:")
    else:
        await update.message.reply_text("❌ Ошибка отправки кода. Попробуйте позже или обратитесь к администратору.")
        return ConversationHandler.END
    
    return REG_CODE

async def reg_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_code = update.message.text.strip()
    context.user_data['reg_attempts'] = context.user_data.get('reg_attempts', 0) + 1
    
    if context.user_data['reg_attempts'] > 3:
        await update.message.reply_text("❌ Слишком много попыток.\n\nНапишите /start, чтобы попробовать снова.")
        return ConversationHandler.END
    
    if user_code == context.user_data.get('reg_code'):
        await update.message.reply_text("✅ Email подтверждён!\n\n👤 Введите ваше имя (минимум 2 буквы):")
        return REG_NAME
    else:
        await update.message.reply_text(f"❌ Неверный код. Попытка {context.user_data['reg_attempts']}/3.\n\nВведите код ещё раз:")
        return REG_CODE

async def reg_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    
    # Проверка имени
    if len(name) < 2 or name.isdigit() or all(c in '!@#$%^&*()_+-=[]{}|;:,.<>?/`~' for c in name):
        await update.message.reply_text("❌ Пожалуйста, введите настоящее имя (минимум 2 буквы).")
        return REG_NAME
    
    context.user_data['reg_name'] = name
    await update.message.reply_text("📱 Введите ваш телефон (начиная с +7, 8 или 9, минимум 10 цифр):")
    return REG_PHONE

async def reg_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    
    # Очистка от пробелов и тире
    clean_phone = re.sub(r'[\s\-\(\)]', '', phone)
    
    # Проверка
    if not re.match(r'^(\+7|8|9)\d{9,}$', clean_phone):
        await update.message.reply_text("❌ Неверный формат номера.\n\nНомер должен начинаться на +7, 8 или 9 и содержать минимум 10 цифр.\n\nНапример: +79161234567\n\n📱 Введите ваш телефон:")
        return REG_PHONE
    
    tg_id = update.effective_user.id
    email = context.user_data.get('reg_email')
    name = context.user_data.get('reg_name')
    
    try:
        sheet = get_sheet("Мастера")
        records = sheet.get_all_values()
        new_id = len(records)  # Следующий ID
        
        sheet.append_row([new_id, str(tg_id), name, phone, email, "Активен", "", "", ""])
        
        await update.message.reply_text(
            "✅ Регистрация завершена!\n\n"
            "👋 Привет!\n\n"
            "Меня зовут Евгений, я создал эту CRM-систему для мастеров по всей России.\n\n"
            "Это пробная версия.\n\n"
            "ЧТО УМЕЕТ БОТ:\n\n"
            "• Создавать заявки\n"
            "• Закрывать заявки\n"
            "• Переносить в ДР (длительный ремонт)\n"
            "• Поиск по заявкам (по ID, имени, телефону, адресу)\n\n"
            "• Бот будет вам напоминать о начале и завершении ДР (длительный ремонт)\n\n"
            "• Также полностью статистика вас как мастера\n\n"
            "Желаю вам приятного пользования!\n\n"
            "Побольше денег и заявок! 💰🔧\n\n"
            "С уважением,\nЕвгений",
            reply_markup=master_keyboard()
        )
        return MAIN
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при регистрации. Обратитесь к администратору.")
        return ConversationHandler.END

# ========== ГЛАВНОЕ МЕНЮ ==========
async def handle_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tg_id = update.effective_user.id
    if not check_access(tg_id):
        await update.message.reply_text("❌ У вас нет доступа. Напишите /start для регистрации.")
        return ConversationHandler.END
    
    text = update.message.text.strip()
    
    if text == "📝 Новая заявка":
        context.user_data.clear()
        context.user_data['order_type'] = 'Новая'
        context.user_data['photos'] = []
        await update.message.reply_text("👤 Введите имя клиента:")
        return N_CLIENT
    
    elif text == "✅ Закрыть заявку (Отчёт)":
        await update.message.reply_text("🆔 Введите ID заявки для закрытия:")
        return CLOSE_ID
    
    elif text == "🏠 Длительный ремонт (ДР)":
        context.user_data.clear()
        context.user_data['order_type'] = 'ДР'
        context.user_data['photos'] = []
        await update.message.reply_text("👤 Введите имя клиента:")
        return DR_CLIENT
    
    elif text == "📋 В работе":
        await show_in_work(update, tg_id)
        return MAIN
    
    elif text == "⏳ Ожидание":
        await show_pending(update, tg_id)
        return MAIN
    
    elif text == "🔍 Диагностика":
        context.user_data.clear()
        context.user_data['order_type'] = 'Диагностика'
        context.user_data['photos'] = []
        await update.message.reply_text("👤 Введите имя клиента:")
        return D_CLIENT
    
    elif text == "❌ Отказ":
        context.user_data.clear()
        context.user_data['order_type'] = 'Отказ'
        context.user_data['photos'] = []
        await update.message.reply_text("👤 Введите имя клиента:")
        return R_CLIENT
    
    elif text == "📊 Отчёт":
        await update.message.reply_text("📅 Выберите начальную дату (ДД.ММ.ГГГГ):")
        return REPORT_START
    
    elif text == "📊 График доходов":
        await show_income_chart(update, tg_id)
        return MAIN
    
    elif text == "🔎 Поиск по ID":
        await update.message.reply_text("🆔 Введите ID заявки:")
        return SEARCH_ID
    
    elif text == "🔍 Поиск клиента":
        await update.message.reply_text("🔍 Введите имя, телефон или адрес:")
        return SEARCH_QUERY
    
    elif text == "📋 Последние 10":
        await show_last_10(update, tg_id)
        return MAIN
    
    elif text == "ℹ️ Помощь":
        await update.message.reply_text(
            "ℹ️ ПОМОЩЬ\n\n"
            "📝 Новая заявка — создать заявку на ремонт\n"
            "✅ Закрыть заявку — закрыть и получить шаблон\n"
            "🏠 ДР — длительный ремонт\n"
            "📋 В работе — активные заявки\n"
            "⏳ Ожидание — неподтверждённые заявки\n"
            "❌ Отказ — клиент отказался\n"
            "🔍 Диагностика — оплачена диагностика\n"
            "📊 Отчёт — статистика за период\n"
            "🔎 Поиск по ID — найти заявку по номеру\n"
            "🔍 Поиск клиента — найти по имени/телефону/адресу\n"
            "/id — узнать свой Telegram ID",
            reply_markup=get_keyboard(tg_id)
        )
        return MAIN
    
    elif text == "📝 Напоминание":
        await update.message.reply_text("📋 Что нужно напомнить?")
        return REMINDER_TEXT
    
    elif text == "💬 Пожелания/Заметки":
        await update.message.reply_text("💬 Напишите ваше сообщение для администратора:")
        return FEEDBACK_TEXT
    
    elif text == "👤 Мой профиль":
        await show_profile(update, tg_id)
        return MAIN
    
    elif text == "👑 Админ-панель" and is_admin(tg_id):
        await show_admin_panel(update)
        return MAIN
    
    else:
        await update.message.reply_text("Используйте кнопки меню.", reply_markup=get_keyboard(tg_id))
        return MAIN

# ========== НОВАЯ ЗАЯВКА ==========
async def n_client(update, context):
    context.user_data['client'] = update.message.text.strip()
    # Проверка повторного клиента
    tg_id = update.effective_user.id
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        found = []
        for row in records:
            if len(row) > 24 and str(row[24]) == str(get_master_id(tg_id)):
                if row[4].lower() == context.user_data['client'].lower() or row[3].lower() == context.user_data['client'].lower():
                    found.append(row)
        if found:
            msg = "🔔 Этот клиент уже был у вас!\n\nПредыдущие заявки:\n\n"
            for row in found[-3:]:
                msg += f"🆔 {row[0]} | 📅 {row[1][:10]} | 🔧 {row[6]} | 💰 {row[10]} руб.\n"
            await update.message.reply_text(msg)
    except:
        pass
    
    await update.message.reply_text("📱 Введите телефон клиента:")
    return N_PHONE

async def n_phone(update, context):
    context.user_data['phone'] = update.message.text.strip()
    await update.message.reply_text("📍 Введите адрес клиента:")
    return N_ADDRESS

async def n_address(update, context):
    context.user_data['address'] = update.message.text.strip()
    await update.message.reply_text("🔧 Введите тип техники:")
    return N_TECH

async def n_tech(update, context):
    context.user_data['tech'] = update.message.text.strip()
    await update.message.reply_text("🏷 Введите марку техники:")
    return N_BRAND

async def n_brand(update, context):
    context.user_data['brand'] = update.message.text.strip()
    await update.message.reply_text("📝 Опишите проблему:")
    return N_PROBLEM

async def n_problem(update, context):
    context.user_data['problem'] = update.message.text.strip()
    await update.message.reply_text(
        "📅 Выберите дату визита:\n\n"
        "Введите дату в формате ДД.ММ.ГГГГ\n"
        "Например: 07.06.2026"
    )
    return N_DATE

async def n_date(update, context):
    context.user_data['visit_date'] = update.message.text.strip()
    await update.message.reply_text(
        "⏰ Введите время визита (ЧЧ:ММ):\n"
        "Например: 14:00"
    )
    return N_TIME

async def n_time(update, context):
    context.user_data['visit_time'] = update.message.text.strip()
    
    tg_id = update.effective_user.id
    master_id = get_master_id(tg_id)
    
    try:
        sheet = get_sheet()
        row = [
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            context.user_data['order_type'],
            context.user_data['client'],
            context.user_data['phone'],
            context.user_data['address'],
            context.user_data['tech'],
            context.user_data['brand'],
            context.user_data['problem'],
            f"{context.user_data['visit_date']} {context.user_data['visit_time']}",
            0, 0, 0,
            "Ожидание",
            "Не заполнено", 0, "Не заполнено",
            "Не заполнено",
            "", "", "", "",
            "",
            "Не заполнено",
            master_id
        ]
        sheet.append_row(row)
        
        await update.message.reply_text(
            f"✅ Заявка создана!\n\n"
            f"📌 Статус: Ожидание\n"
            f"👤 {context.user_data['client']}\n"
            f"📱 {context.user_data['phone']}\n"
            f"📍 {context.user_data['address']}\n"
            f"🔧 {context.user_data['tech']} | 🏷 {context.user_data['brand']}\n"
            f"📝 {context.user_data['problem']}\n"
            f"📅 Визит: {context.user_data['visit_date']} в {context.user_data['visit_time']}\n\n"
            f"🔔 Бот напомнит о заявке после времени визита.",
            reply_markup=get_keyboard(tg_id)
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

# ========== ЗАКРЫТИЕ ЗАЯВКИ ==========
async def close_id(update, context):
    context.user_data['close_id'] = update.message.text.strip()
    await update.message.reply_text("💰 Введите общую сумму (доход):")
    return CLOSE_INCOME

async def close_income(update, context):
    try:
        context.user_data['close_income'] = float(update.message.text.strip())
    except:
        context.user_data['close_income'] = 0
    await update.message.reply_text("💸 Введите себестоимость:")
    return CLOSE_COST

async def close_cost(update, context):
    try:
        context.user_data['close_cost'] = float(update.message.text.strip())
    except:
        context.user_data['close_cost'] = 0
    await update.message.reply_text("🔧 Опишите, что сделано:")
    return CLOSE_WORK

async def close_work(update, context):
    context.user_data['close_work'] = update.message.text.strip()
    await update.message.reply_text("📄 Договор заключён? (Да/Нет):")
    return CLOSE_CONTRACT

async def close_contract(update, context):
    t = update.message.text.strip().lower()
    context.user_data['close_contract'] = "Да" if t in ["да", "yes"] else "Нет"
    await update.message.reply_text("🔒 Гарантия (дней, 0 если нет):")
    return CLOSE_WARRANTY

async def close_warranty(update, context):
    try:
        context.user_data['close_warranty'] = int(update.message.text.strip())
    except:
        context.user_data['close_warranty'] = 0
    await update.message.reply_text("🧾 Чек выдан? (Да/Нет):")
    return CLOSE_RECEIPT

async def close_receipt(update, context):
    tg_id = update.effective_user.id
    t = update.message.text.strip().lower()
    receipt = "Да" if t in ["да", "yes"] else "Нет"
    
    income = context.user_data.get('close_income', 0)
    cost = context.user_data.get('close_cost', 0)
    profit = income - cost
    work = context.user_data.get('close_work', 'Не заполнено')
    contract = context.user_data.get('close_contract', 'Нет')
    warranty = context.user_data.get('close_warranty', 0)
    close_id = context.user_data.get('close_id', '')
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()
        
        for i, row in enumerate(records):
            if row[0] == close_id:
                row_num = i + 1
                sheet.update(f'K{row_num}', income)
                sheet.update(f'L{row_num}', cost)
                sheet.update(f'M{row_num}', profit)
                sheet.update(f'N{row_num}', 'Закрыто')
                sheet.update(f'O{row_num}', contract)
                sheet.update(f'P{row_num}', warranty)
                sheet.update(f'Q{row_num}', receipt)
                sheet.update(f'R{row_num}', work)
                
                msg = (
                    f"✅ ЗАЯВКА ЗАКРЫТА\n\n"
                    f"💰 Общая сумма: {income:,.0f} руб.\n"
                    f"💸 Себестоимость: {cost:,.0f} руб.\n"
                    f"✨ Чистыми: {profit:,.0f} руб.\n\n"
                    f"🔧 Что сделано:\n{work}\n\n"
                    f"📄 Договор: {contract}\n"
                    f"🔒 Гарантия: {warranty} дн.\n"
                    f"🧾 Чек: {receipt}\n\n"
                    f"📅 Дата закрытия: {datetime.now().strftime('%d.%m.%Y')}"
                )
                
                await update.message.reply_text(msg, reply_markup=get_keyboard(tg_id))
                return MAIN
        
        await update.message.reply_text("❌ Заявка с таким ID не найдена.", reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

# ========== ПОКАЗАТЬ В РАБОТЕ ==========
async def show_in_work(update, tg_id):
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        master_id = get_master_id(tg_id)
        
        works = []
        for row in records:
            if len(row) > 24 and str(row[24]) == master_id:
                if row[13] in ['В работе', 'ДР']:
                    works.append(row)
        
        if not works:
            await update.message.reply_text("📋 Нет заявок в работе.", reply_markup=get_keyboard(tg_id))
            return
        
        msg = f"📋 В РАБОТЕ ({len(works)}):\n\n"
        keyboard = []
        for row in works:
            msg += f"🆔 {row[0]} | 👤 {row[3]} | 🔧 {row[6]} | {row[13]}\n"
            keyboard.append([InlineKeyboardButton(f"🆔 {row[0]} - {row[3]}", callback_data=f"view_{row[0]}")])
        msg += "\nНажмите на ID для подробностей."
        
        await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))

# ========== ПОКАЗАТЬ ОЖИДАНИЕ ==========
async def show_pending(update, tg_id):
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        master_id = get_master_id(tg_id)
        
        pending = []
        for row in records:
            if len(row) > 24 and str(row[24]) == master_id:
                if row[13] == 'Ожидание':
                    pending.append(row)
        
        if not pending:
            await update.message.reply_text("⏳ Нет заявок в ожидании.", reply_markup=get_keyboard(tg_id))
            return
        
        msg = f"⏳ В ОЖИДАНИИ ({len(pending)}):\n\n"
        keyboard = []
        for row in pending:
            msg += f"🆔 {row[0]} | 👤 {row[3]} | 📅 {row[9]} | 🔧 {row[6]}\n"
            keyboard.append([InlineKeyboardButton(f"🆔 {row[0]} - {row[3]}", callback_data=f"view_{row[0]}")])
        msg += "\nНажмите на ID для подробностей."
        
        await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))

# ========== ПОСЛЕДНИЕ 10 ==========
async def show_last_10(update, tg_id):
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        master_id = get_master_id(tg_id)
        
        mine = [r for r in records if len(r) > 24 and str(r[24]) == master_id]
        last = mine[-10:] if len(mine) > 10 else mine
        
        if not last:
            await update.message.reply_text("📋 Нет заявок.", reply_markup=get_keyboard(tg_id))
            return
        
        msg = "📋 ПОСЛЕДНИЕ ЗАЯВКИ:\n\n"
        keyboard = []
        for row in reversed(last):
            msg += f"🆔 {row[0]} | 📅 {row[1][:10]} | 👤 {row[3]} | {row[13]}\n"
            keyboard.append([InlineKeyboardButton(f"🆔 {row[0]} - {row[3]}", callback_data=f"view_{row[0]}")])
        
        await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))

# ========== ПРОСМОТР ЗАЯВКИ ПО ID ==========
async def view_order_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    order_id = query.data.replace("view_", "")
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()
        
        for row in records:
            if row[0] == order_id:
                photos = [row[i] for i in range(18, 22) if i < len(row) and row[i]]
                
                msg = (
                    f"🆔 ЗАЯВКА #{row[0]}\n\n"
                    f"📅 Создана: {row[1]}\n"
                    f"📌 Тип: {row[2]} | Статус: {row[13]}\n\n"
                    f"👤 Клиент: {row[3]}\n"
                    f"📱 Телефон: {row[4]}\n"
                    f"📍 Адрес: {row[5]}\n\n"
                    f"🔧 Техника: {row[6]} | 🏷 Марка: {row[7]}\n"
                    f"📝 Проблема: {row[8]}\n"
                    f"📅 Визит: {row[9]}\n\n"
                    f"💰 Доход: {row[10]} руб.\n"
                    f"💸 Себестоимость: {row[11]} руб.\n"
                    f"✨ Прибыль: {row[12]} руб.\n\n"
                    f"📄 Договор: {row[14]}\n"
                    f"🔒 Гарантия: {row[15]} дн.\n"
                    f"🧾 Чек: {row[16]}\n\n"
                    f"📋 Описание: {row[17] if len(row) > 17 else 'Не заполнено'}\n"
                    f"⚠️ Заметки: {row[23] if len(row) > 23 else 'Нет'}\n\n"
                    f"📸 Фото: {len(photos)} шт."
                )
                
                keyboard = [
                    [InlineKeyboardButton("📞 Позвонить", url=f"tel:{row[4]}")],
                    [InlineKeyboardButton("🗺️ Маршрут", callback_data=f"map_{order_id}")],
                    [InlineKeyboardButton("✏️ Редактировать", callback_data=f"edit_{order_id}")],
                    [InlineKeyboardButton("✅ В работу", callback_data=f"status_work_{order_id}"),
                     InlineKeyboardButton("❌ Отказ", callback_data=f"status_refuse_{order_id}")],
                    [InlineKeyboardButton("🔍 Диагностика", callback_data=f"status_diag_{order_id}"),
                     InlineKeyboardButton("🏠 В ДР", callback_data=f"status_dr_{order_id}")],
                    [InlineKeyboardButton("🔙 Закрыть", callback_data="close_msg")]
                ]
                
                await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
                return
        
        await query.edit_message_text("❌ Заявка не найдена.")
    except Exception as e:
        await query.edit_message_text(f"❌ Ошибка: {e}")

# ========== БЫСТРАЯ СМЕНА СТАТУСА ==========
async def change_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    parts = data.split("_")
    
    if len(parts) < 3:
        return
    
    new_status_map = {
        "work": "В работе",
        "refuse": "Отказ",
        "diag": "Диагностика",
        "dr": "ДР"
    }
    
    action = parts[1]
    order_id = parts[2]
    
    if action not in new_status_map:
        return
    
    new_status = new_status_map[action]
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()
        
        for i, row in enumerate(records):
            if row[0] == order_id:
                row_num = i + 1
                sheet.update(f'N{row_num}', new_status)
                await query.edit_message_text(f"✅ Статус заявки #{order_id} изменён на «{new_status}».")
                return
        
        await query.edit_message_text("❌ Заявка не найдена.")
    except Exception as e:
        await query.edit_message_text(f"❌ Ошибка: {e}")

# ========== КАРТЫ ==========
async def show_map(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    order_id = query.data.replace("map_", "")
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()
        
        for row in records:
            if row[0] == order_id:
                address = row[5] if len(row) > 5 else ""
                encoded = requests.utils.quote(address)
                
                keyboard = [
                    [InlineKeyboardButton("🚗 Яндекс.Карты", url=f"https://yandex.ru/maps/?text={encoded}")],
                    [InlineKeyboardButton("🚗 2ГИС", url=f"https://2gis.ru/search/{encoded}")],
                    [InlineKeyboardButton("🚗 Google Maps", url=f"https://maps.google.com/?q={encoded}")],
                    [InlineKeyboardButton("🚗 Apple Maps", url=f"https://maps.apple.com/?q={encoded}")],
                    [InlineKeyboardButton("🔙 Назад", callback_data=f"view_{order_id}")]
                ]
                
                await query.edit_message_text(
                    f"🗺️ МАРШРУТ\n\n📍 {address}\n\nВыберите приложение:",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
                return
        
        await query.edit_message_text("❌ Заявка не найдена.")
    except Exception as e:
        await query.edit_message_text(f"❌ Ошибка: {e}")

# ========== ЗАКРЫТЬ СООБЩЕНИЕ ==========
async def close_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    try:
        await query.delete_message()
    except:
        pass

# ========== ПОИСК ==========
async def search_by_id(update, context):
    tg_id = update.effective_user.id
    order_id = update.message.text.strip()
    master_id = get_master_id(tg_id)
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()
        
        for row in records:
            if row[0] == order_id and str(row[24]) == master_id:
                photos = [row[i] for i in range(18, 22) if i < len(row) and row[i]]
                
                msg = (
                    f"🆔 ЗАЯВКА #{row[0]}\n\n"
                    f"📅 Создана: {row[1]}\n"
                    f"📌 Тип: {row[2]} | Статус: {row[13]}\n\n"
                    f"👤 Клиент: {row[3]}\n"
                    f"📱 Телефон: {row[4]}\n"
                    f"📍 Адрес: {row[5]}\n\n"
                    f"🔧 Техника: {row[6]} | 🏷 Марка: {row[7]}\n"
                    f"📝 Проблема: {row[8]}\n"
                    f"📅 Визит: {row[9]}\n\n"
                    f"💰 Доход: {row[10]} руб.\n"
                    f"💸 Себестоимость: {row[11]} руб.\n"
                    f"✨ Прибыль: {row[12]} руб.\n\n"
                    f"📄 Договор: {row[14]}\n"
                    f"🔒 Гарантия: {row[15]} дн.\n"
                    f"🧾 Чек: {row[16]}\n\n"
                    f"📋 Описание: {row[17] if len(row) > 17 else 'Не заполнено'}\n"
                    f"📸 Фото: {len(photos)} шт."
                )
                
                await update.message.reply_text(msg, reply_markup=get_keyboard(tg_id))
                return MAIN
        
        await update.message.reply_text("❌ Заявка не найдена.", reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

async def search_client(update, context):
    tg_id = update.effective_user.id
    query = update.message.text.strip().lower()
    master_id = get_master_id(tg_id)
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        
        results = []
        for row in records:
            if len(row) > 24 and str(row[24]) == master_id:
                if (query in row[3].lower()) or (query in row[4].lower()) or (query in row[5].lower()):
                    results.append(row)
        
        if not results:
            await update.message.reply_text("🔍 Ничего не найдено.", reply_markup=get_keyboard(tg_id))
            return MAIN
        
        msg = f"🔍 Найдено: {len(results)}\n\n"
        for row in results[:10]:
            msg += f"🆔 {row[0]} | 📅 {row[1][:10]} | 👤 {row[3]} | {row[13]}\n"
        
        await update.message.reply_text(msg, reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

# ========== ОТЧЁТ ==========
async def report_start(update, context):
    context.user_data['report_start'] = update.message.text.strip()
    await update.message.reply_text("📅 Введите конечную дату (ДД.ММ.ГГГГ):")
    return REPORT_END

async def report_end(update, context):
    tg_id = update.effective_user.id
    start_date = context.user_data.get('report_start', '')
    end_date = update.message.text.strip()
    master_id = get_master_id(tg_id)
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        
        total = 0
        closed = 0
        diagnostics = 0
        refusals = 0
        dr_count = 0
        total_income = 0
        total_cost = 0
        closed_income = 0
        closed_count = 0
        
        for row in records:
            if len(row) < 25 or str(row[24]) != master_id:
                continue
            
            try:
                row_date = row[1][:10]
                if row_date < start_date or row_date > end_date:
                    continue
            except:
                continue
            
            total += 1
            income = float(row[10]) if row[10] else 0
            cost = float(row[11]) if row[11] else 0
            total_income += income
            total_cost += cost
            
            rtype = row[2]
            status = row[13]
            
            if rtype == 'Диагностика' or status == 'Диагностика':
                diagnostics += 1
            elif rtype == 'Отказ' or status == 'Отказ':
                refusals += 1
            elif status == 'ДР':
                dr_count += 1
            elif status == 'Закрыто':
                closed += 1
                closed_income += income
                closed_count += 1
            elif status == 'В работе':
                closed += 1
        
        if total == 0:
            await update.message.reply_text(f"📭 Нет заявок за период {start_date} — {end_date}.", reply_markup=get_keyboard(tg_id))
            return MAIN
        
        profit = total_income - total_cost
        refusal_pct = (refusals / total * 100) if total > 0 else 0
        avg_clean = (profit / closed_count) if closed_count > 0 else 0
        avg_total = (closed_income / closed_count) if closed_count > 0 else 0
        
        msg = (
            f"📊 ОТЧЁТ | {start_date} — {end_date}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📝 Всего заявок: {total}\n"
            f"💰 Закрыто в деньги: {closed}\n"
            f"🔍 Диагностик: {diagnostics}\n"
            f"❌ Отказов: {refusals} ({refusal_pct:.1f}%)\n"
            f"🏠 В ДР: {dr_count}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"💰 Общая сумма: {total_income:,.0f} руб.\n"
            f"💸 Себестоимость: {total_cost:,.0f} руб.\n"
            f"✨ Чистая прибыль: {profit:,.0f} руб.\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📈 Средний чек (чистыми): {avg_clean:,.0f} руб.\n"
            f"📈 Средний чек (общими): {avg_total:,.0f} руб."
        )
        
        await update.message.reply_text(msg, reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

# ========== ГРАФИК ДОХОДОВ ==========
async def show_income_chart(update, tg_id):
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        master_id = get_master_id(tg_id)
        
        months = {}
        for row in records:
            if len(row) < 25 or str(row[24]) != master_id:
                continue
            try:
                month_key = row[1][:7]
                income = float(row[10]) if row[10] else 0
                if month_key in months:
                    months[month_key]['income'] += income
                    months[month_key]['count'] += 1
                else:
                    months[month_key] = {'income': income, 'count': 1}
            except:
                continue
        
        if not months:
            await update.message.reply_text("📭 Нет данных.", reply_markup=get_keyboard(tg_id))
            return
        
        msg = "📊 ДОХОДЫ ПО МЕСЯЦАМ | 2026\n\n"
        max_income = max(m['income'] for m in months.values())
        
        for month in sorted(months.keys()):
            data = months[month]
            bars = int(data['income'] / max_income * 10)
            bar_str = "█" * bars + "░" * (10 - bars)
            msg += f"{month}: {bar_str} {data['income']:,.0f} руб. ({data['count']} заявок)\n"
        
        await update.message.reply_text(msg, reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))

# ========== НАПОМИНАНИЕ ==========
async def reminder_text(update, context):
    context.user_data['reminder_text'] = update.message.text.strip()
    await update.message.reply_text("📅 Введите дату (ДД.ММ.ГГГГ):")
    return REMINDER_DATE

async def reminder_date(update, context):
    context.user_data['reminder_date'] = update.message.text.strip()
    await update.message.reply_text("⏰ Введите время (ЧЧ:ММ):")
    return REMINDER_TIME

async def reminder_time(update, context):
    tg_id = update.effective_user.id
    master_id = get_master_id(tg_id)
    reminder_time = f"{context.user_data['reminder_date']} {update.message.text.strip()}"
    
    try:
        sheet = get_sheet("Напоминания")
        sheet.append_row([
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            master_id,
            reminder_time,
            context.user_data['reminder_text'],
            "Активно"
        ])
        
        await update.message.reply_text(
            f"✅ Напоминание сохранено!\n\n"
            f"📅 {reminder_time}\n"
            f"📋 {context.user_data['reminder_text']}",
            reply_markup=get_keyboard(tg_id)
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

# ========== ОБРАТНАЯ СВЯЗЬ ==========
async def feedback_text(update, context):
    tg_id = update.effective_user.id
    text = update.message.text.strip()
    master = get_master_by_tg(tg_id)
    master_name = master[2] if master else "Неизвестный"
    
    try:
        # Сохраняем в таблицу
        sheet = get_sheet("Сообщения")
        master_id = get_master_id(tg_id)
        sheet.append_row([
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            master_id,
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            text,
            "",
            "Новое"
        ])
        
        # Отправляем админу
        await context.bot.send_message(
            ADMIN_ID,
            f"💬 СООБЩЕНИЕ ОТ МАСТЕРА\n\n"
            f"👤 {master_name} (ID: {master_id})\n"
            f"📅 {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
            f"📝 {text}"
        )
        
        await update.message.reply_text("✅ Сообщение отправлено администратору!\n\nСпасибо за обратную связь! 🙏", reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))
    
    return MAIN

# ========== ПРОФИЛЬ ==========
async def show_profile(update, tg_id):
    master = get_master_by_tg(tg_id)
    if not master:
        await update.message.reply_text("❌ Профиль не найден.")
        return
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        master_id = get_master_id(tg_id)
        
        total = 0
        closed = 0
        for row in records:
            if len(row) > 24 and str(row[24]) == master_id:
                total += 1
                if row[13] == 'Закрыто':
                    closed += 1
        
        msg = (
            f"👤 МОЙ ПРОФИЛЬ\n\n"
            f"🆔 ID мастера: {master[0]}\n"
            f"👤 Имя: {master[2]}\n"
            f"📱 Телефон: {master[3]}\n"
            f"📧 Email: {master[4]}\n"
            f"📌 Статус: {master[5]}\n\n"
            f"📝 Всего заявок: {total}\n"
            f"✅ Закрыто: {closed}"
        )
        
        await update.message.reply_text(msg, reply_markup=get_keyboard(tg_id))
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=get_keyboard(tg_id))

# ========== АДМИН-ПАНЕЛЬ ==========
async def show_admin_panel(update):
    kb = [
        [InlineKeyboardButton("👥 Список мастеров", callback_data="admin_list")],
        [InlineKeyboardButton("➕ Добавить мастера", callback_data="admin_add")],
        [InlineKeyboardButton("❌ Заблокировать", callback_data="admin_block")],
        [InlineKeyboardButton("✅ Разблокировать", callback_data="admin_unblock")],
        [InlineKeyboardButton("📢 Рассылка мастерам", callback_data="admin_broadcast")],
        [InlineKeyboardButton("📊 Отчёт по мастерам", callback_data="admin_report")],
        [InlineKeyboardButton("🔙 Закрыть", callback_data="close_msg")]
    ]
    await update.message.reply_text("👑 АДМИН-ПАНЕЛЬ\n\nВыберите действие:", reply_markup=InlineKeyboardMarkup(kb))

# ========== АДМИН: СПИСОК МАСТЕРОВ ==========
async def admin_list(update, context):
    query = update.callback_query
    await query.answer()
    
    try:
        sheet = get_sheet("Мастера")
        records = sheet.get_all_values()[1:]
        
        msg = f"👥 МАСТЕРА ({len(records)}):\n\n"
        for row in records:
            if len(row) > 5:
                emoji = "✅" if row[5] == "Активен" else "❌"
                msg += f"🆔 {row[0]} | {row[2]} | {emoji} {row[5]}\n"
        
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 Назад", callback_data="admin_back")]
        ]))
    except Exception as e:
        await query.edit_message_text(f"❌ Ошибка: {e}")

# ========== АДМИН: ДОБАВИТЬ МАСТЕРА ==========
async def admin_add_start(update, context):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("👤 Введите имя мастера:")
    return ADD_MASTER_NAME

async def admin_add_name(update, context):
    context.user_data['add_name'] = update.message.text.strip()
    await update.message.reply_text("📱 Введите телефон мастера:")
    return ADD_MASTER_PHONE

async def admin_add_phone(update, context):
    context.user_data['add_phone'] = update.message.text.strip()
    await update.message.reply_text("🆔 Введите Telegram ID мастера:")
    return ADD_MASTER_ID

async def admin_add_id(update, context):
    tg_id = update.message.text.strip()
    
    try:
        sheet = get_sheet("Мастера")
        records = sheet.get_all_values()
        new_id = len(records)
        
        sheet.append_row([
            new_id,
            tg_id,
            context.user_data['add_name'],
            context.user_data['add_phone'],
            "",
            "Активен",
            "", "", ""
        ])
        
        await update.message.reply_text(
            f"✅ Мастер добавлен!\n\n"
            f"🆔 ID: {new_id}\n"
            f"👤 {context.user_data['add_name']}\n"
            f"📱 {context.user_data['add_phone']}\n"
            f"📌 Статус: Активен",
            reply_markup=admin_keyboard()
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}", reply_markup=admin_keyboard())
    
    return MAIN

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def get_master_id(tg_id):
    if is_admin(tg_id):
        return "1"
    master = get_master_by_tg(tg_id)
    return master[0] if master else "0"

# ========== КОМАНДА /id ==========
async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tg_id = update.effective_user.id
    await update.message.reply_text(f"🆔 Ваш Telegram ID: {tg_id}\n\nЭтот номер нужен администратору для ручной регистрации.")

# ========== ЗАПУСК ==========
def main():
    app = Application.builder().token(BOT_TOKEN).build()
    
    # /start
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", cmd_id))
    
    # Главное меню и регистрация
    conv = ConversationHandler(
        entry_points=[
            MessageHandler(filters.TEXT & ~filters.COMMAND, handle_main),
            CallbackQueryHandler(view_order_callback, pattern="^view_"),
            CallbackQueryHandler(change_status, pattern="^status_"),
            CallbackQueryHandler(show_map, pattern="^map_"),
            CallbackQueryHandler(close_msg, pattern="^close_msg"),
            CallbackQueryHandler(admin_list, pattern="^admin_list$"),
            CallbackQueryHandler(admin_add_start, pattern="^admin_add$"),
        ],
        states={
            MAIN: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_main),
                CallbackQueryHandler(view_order_callback, pattern="^view_"),
                CallbackQueryHandler(change_status, pattern="^status_"),
                CallbackQueryHandler(show_map, pattern="^map_"),
                CallbackQueryHandler(close_msg, pattern="^close_msg"),
                CallbackQueryHandler(admin_list, pattern="^admin_list$"),
                CallbackQueryHandler(admin_add_start, pattern="^admin_add$"),
            ],
            REG_EMAIL: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_email)],
            REG_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_code)],
            REG_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_name)],
            REG_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_phone)],
            # Новая заявка
            N_CLIENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_client)],
            N_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_phone)],
            N_ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_address)],
            N_TECH: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_tech)],
            N_BRAND: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_brand)],
            N_PROBLEM: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_problem)],
            N_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_date)],
            N_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, n_time)],
            # Закрытие
            CLOSE_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_id)],
            CLOSE_INCOME: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_income)],
            CLOSE_COST: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_cost)],
            CLOSE_WORK: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_work)],
            CLOSE_CONTRACT: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_contract)],
            CLOSE_WARRANTY: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_warranty)],
            CLOSE_RECEIPT: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_receipt)],
            # Поиск
            SEARCH_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, search_by_id)],
            SEARCH_QUERY: [MessageHandler(filters.TEXT & ~filters.COMMAND, search_client)],
            # Отчёт
            REPORT_START: [MessageHandler(filters.TEXT & ~filters.COMMAND, report_start)],
            REPORT_END: [MessageHandler(filters.TEXT & ~filters.COMMAND, report_end)],
            # Напоминание
            REMINDER_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, reminder_text)],
            REMINDER_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, reminder_date)],
            REMINDER_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, reminder_time)],
            # Обратная связь
            FEEDBACK_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, feedback_text)],
            # Админ
            ADD_MASTER_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_add_name)],
            ADD_MASTER_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_add_phone)],
            ADD_MASTER_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_add_id)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    
    app.add_handler(conv)
    
    print("🤖 Бот запущен!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()