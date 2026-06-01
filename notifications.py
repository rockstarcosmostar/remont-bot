import re
from datetime import datetime, timedelta
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import requests

# ========== НАСТРОЙКИ ==========
BOT_TOKEN = "7954521689:AAEJLj4HePjebFCyiNQKHc3Ts1gsc80ygk4"
ADMIN_ID = 7400414367
GOOGLE_SHEET_NAME = "РемонтМастербот"
GOOGLE_CREDENTIALS_FILE = "credentials.json"

def get_sheet(sheet_name=None):
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name(GOOGLE_CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    if sheet_name:
        return client.open(GOOGLE_SHEET_NAME).worksheet(sheet_name)
    return client.open(GOOGLE_SHEET_NAME).sheet1

def send_telegram(chat_id, text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = {"chat_id": chat_id, "text": text}
    try:
        requests.post(url, data=data)
    except:
        pass

def main():
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")
    
    try:
        sheet = get_sheet()
        records = sheet.get_all_values()[1:]
        
        # Проверка заявок со статусом "Ожидание"
        for i, row in enumerate(records):
            if len(row) < 25:
                continue
            if row[13] == "Ожидание" and row[9]:
                try:
                    visit_time = datetime.strptime(row[9], "%d.%m.%Y %H:%M")
                    if now >= visit_time + timedelta(minutes=15) and now <= visit_time + timedelta(hours=1):
                        master_id = row[24]
                        # Найти Telegram ID мастера
                        masters_sheet = get_sheet("Мастера")
                        masters = masters_sheet.get_all_values()[1:]
                        for m in masters:
                            if m[0] == master_id and len(m) > 1:
                                msg = (
                                    f"🔔 ВРЕМЯ ВИЗИТА ПРОШЛО\n\n"
                                    f"🆔 ID: {row[0]}\n"
                                    f"👤 {row[3]} | 📱 {row[4]}\n"
                                    f"🔧 {row[6]} {row[7]}\n"
                                    f"📝 {row[8]}\n"
                                    f"📅 Визит был в: {row[9]}\n\n"
                                    f"Заявка в работе?\n\n"
                                    f"Используйте кнопки в главном меню для смены статуса."
                                )
                                send_telegram(m[1], msg)
                except:
                    pass
        
        # Итог дня в 22:00
        if current_time == "22:00":
            # Для каждого активного мастера
            masters_sheet = get_sheet("Мастера")
            masters = masters_sheet.get_all_values()[1:]
            
            for master in masters:
                if len(master) < 6 or master[5] != "Активен":
                    continue
                
                master_id = master[0]
                tg_id = master[1]
                
                day_income = 0
                day_cost = 0
                day_closed = 0
                
                for row in records:
                    if len(row) < 25 or str(row[24]) != master_id:
                        continue
                    if row[1][:10] == today and row[13] == "Закрыто":
                        day_closed += 1
                        day_income += float(row[10]) if row[10] else 0
                        day_cost += float(row[11]) if row[11] else 0
                
                profit = day_income - day_cost
                
                msg = (
                    f"🧾 ИТОГ ДНЯ | {now.strftime('%d.%m.%Y')}\n\n"
                    f"📝 Закрыто заявок: {day_closed}\n"
                    f"💰 Доход: {day_income:,.0f} руб.\n"
                    f"💸 Себестоимость: {day_cost:,.0f} руб.\n"
                    f"✨ Чистыми: {profit:,.0f} руб.\n\n"
                    f"👏 Хороший день!"
                )
                send_telegram(tg_id, msg)
        
        # Истечение гарантии (за 7 дней)
        for row in records:
            if len(row) < 16:
                continue
            if row[13] == "Закрыто" and row[15] and row[15] != "0":
                try:
                    warranty_days = int(row[15])
                    close_date = datetime.strptime(row[1][:10], "%Y-%m-%d")
                    warranty_end = close_date + timedelta(days=warranty_days)
                    days_left = (warranty_end - now).days
                    
                    if days_left == 7:
                        master_id = row[24]
                        masters_sheet = get_sheet("Мастера")
                        masters = masters_sheet.get_all_values()[1:]
                        for m in masters:
                            if m[0] == master_id:
                                msg = (
                                    f"🔔 ИСТЕКАЕТ ГАРАНТИЯ\n\n"
                                    f"🆔 {row[0]} | 👤 {row[3]}\n"
                                    f"🔧 {row[6]} {row[7]}\n"
                                    f"💰 {row[10]} руб.\n"
                                    f"📅 Гарантия до: {warranty_end.strftime('%d.%m.%Y')} (осталось 7 дней)"
                                )
                                send_telegram(m[1], msg)
                except:
                    pass
        
        # Напоминания
        reminders_sheet = get_sheet("Напоминания")
        reminders = reminders_sheet.get_all_values()[1:]
        for i, rem in enumerate(reminders):
            if len(rem) < 5:
                continue
            if rem[4] == "Активно" and rem[2]:
                try:
                    rem_time = datetime.strptime(rem[2], "%d.%m.%Y %H:%M")
                    if now >= rem_time and now <= rem_time + timedelta(minutes=5):
                        master_id = rem[1]
                        masters_sheet = get_sheet("Мастера")
                        masters = masters_sheet.get_all_values()[1:]
                        for m in masters:
                            if m[0] == master_id:
                                msg = (
                                    f"🔔 НАПОМИНАНИЕ\n\n"
                                    f"📅 {rem[2]}\n"
                                    f"📋 {rem[3]}"
                                )
                                send_telegram(m[1], msg)
                                reminders_sheet.update(f'E{i+2}', 'Отправлено')
                except:
                    pass
                
    except Exception as e:
        print(f"Notifications error: {e}")

if __name__ == "__main__":
    main()