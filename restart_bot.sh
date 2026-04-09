#!/bin/bash

# === Упрощённый перезапуск бота Math Mind Master ===

BOT_DIR="/home/dmitrii2386/math_mind_master_bot"
BOT_TOKEN="8420525938:AAFAwwjTdVyLyVRH4UhfGUsDQYyvo2uWCHM"

# Переход в директорию бота
cd "$BOT_DIR" || {
    echo "❌ Ошибка: Директория $BOT_DIR не найдена!"
    exit 1
}

echo "🔄 Перезапуск Math Mind Master Bot..."
echo "📁 Директория: $(pwd)"

# 1. Остановка всех процессов бота
echo "1. Остановка старых процессов..."
pkill -f "python.*math_mind_master_bot" 2>/dev/null
pkill -f "python.*bot_runner" 2>/dev/null
sleep 2

# 2. Очистка кеша Python
echo "2. Очистка кеша Python..."
find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null

# 3. Очистка старых логов (оставляем только последние 100 строк)
echo "3. Очистка логов..."
if [ -f "bot.log" ]; then
    tail -100 bot.log > bot.log.tmp
    mv bot.log.tmp bot.log
fi

# 4. Очистка вебхука Telegram
echo "4. Очистка вебхука..."
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/deleteWebhook?drop_pending_updates=true" > /dev/null
echo "   Вебхук очищен"

# 5. Активация виртуального окружения
echo "5. Активация окружения..."
if [ -d "bot_env" ]; then
    source bot_env/bin/activate
    echo "   Активировано bot_env"
elif [ -d "venv" ]; then
    source venv/bin/activate
    echo "   Активировано venv"
elif [ -d "myenv" ]; then
    source myenv/bin/activate
    echo "   Активировано myenv"
else
    echo "   ⚠️ Виртуальное окружение не найдено, используем системный Python"
fi

# 6. Запуск бота
echo "6. Запуск бота..."
nohup python3 math_mind_master_bot.py > bot.log 2>&1 &

BOT_PID=$!
sleep 3

# 7. Проверка запуска
echo "7. Проверка статуса..."
if ps -p $BOT_PID > /dev/null 2>&1 || pgrep -f "python.*math_mind_master_bot" > /dev/null; then
    ACTUAL_PID=$(pgrep -f "python.*math_mind_master_bot" | head -1)
    echo "✅ Бот успешно запущен!"
    echo "   PID: $ACTUAL_PID"
    echo "   Логи: tail -f $BOT_DIR/bot.log"
    echo ""
    echo "=== Готово! ==="
else
    echo "❌ Ошибка запуска бота!"
    echo ""
    echo "Последние строки лога:"
    echo "-------------------"
    tail -20 bot.log 2>/dev/null || echo "Лог пуст или не создан"
    echo "-------------------"
    exit 1
fi