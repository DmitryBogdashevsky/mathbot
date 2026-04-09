import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import random
from datetime import datetime

from timer_manager import TimerManager

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)


class MathTelegramBot:
    def __init__(self, token):
        self.token = token
        self.user_sessions = {}  # Хранилище сессий пользователей
        self.user_stats = {}  # Статистика пользователей
        self.timer_manager = TimerManager()

    def get_user_session(self, user_id):
        """Получить или создать сессию пользователя"""
        if user_id not in self.user_sessions:
            self.user_sessions[user_id] = {
                'lives': 3,
                'score': 0,
                'current_problem': '',
                'correct_answer': 0,
                'waiting_for_answer': False,
                'message_id': None,
                'total_answered': 0,
                'correct_answers': 0
            }
        return self.user_sessions[user_id]

    def get_user_stats(self, user_id):
        """Получить или создать статистику пользователя"""
        if user_id not in self.user_stats:
            self.user_stats[user_id] = {
                'games_played': 0,
                'total_answered': 0,
                'correct_answers': 0
            }
        return self.user_stats[user_id]

    def generate_problem(self):
        """Генерация математической задачи"""
        problem_type = random.choice(['addition', 'subtraction', 'multiplication', 'division'])

        if problem_type == 'addition':
            a = random.randint(10, 999)
            b = random.randint(10, 999)
            problem = f"{a} + {b} = ?"
            answer = a + b

        elif problem_type == 'subtraction':
            a = random.randint(100, 999)
            b = random.randint(10, a - 1)
            problem = f"{a} - {b} = ?"
            answer = a - b

        elif problem_type == 'multiplication':
            a = random.randint(10, 99)
            b = random.randint(2, 9)
            problem = f"{a} × {b} = ?"
            answer = a * b

        elif problem_type == 'division':
            b = random.randint(2, 9)
            a = b * random.randint(2, 99)
            problem = f"{a} ÷ {b} = ?"
            answer = a // b

        return problem, answer

    def create_keyboard(self):
        """Создание клавиатуры с кнопками"""
        keyboard = [
            [InlineKeyboardButton("🎮 Начать игру", callback_data="start_game")],
            [InlineKeyboardButton("📊 Правила", callback_data="show_rules")],
            [InlineKeyboardButton("🏆 Мой счет", callback_data="show_score")]
        ]
        return InlineKeyboardMarkup(keyboard)

    def create_game_keyboard(self):
        """Клавиатура во время игры"""
        keyboard = [
            [InlineKeyboardButton("⏭️ Пропустить", callback_data="skip")],
            [InlineKeyboardButton("🛑 Закончить игру", callback_data="end_game")]
        ]
        return InlineKeyboardMarkup(keyboard)

    async def timer_update_callback(self, user_id: int, message_id: int, context: ContextTypes.DEFAULT_TYPE,
                                    seconds_left: int, progress_bar: str):
        """Callback для обновления прогресс-бара"""
        session = self.get_user_session(user_id)

        problem_text = (
            f"🧮 Решите пример:\n\n"
            f"➤ {session['current_problem']}\n\n"
            f"❤️ Жизни: {session['lives']} | 🏆 Очки: {session['score']}\n"
            f"{progress_bar}"
        )

        try:
            await context.bot.edit_message_text(
                chat_id=user_id,
                message_id=message_id,
                text=problem_text,
                reply_markup=self.create_game_keyboard()
            )
        except Exception as e:
            if "Message is not modified" not in str(e):
                logging.error(f"Ошибка обновления таймера: {e}")

    async def timer_timeout_callback(self, user_id: int, message_id: int, context: ContextTypes.DEFAULT_TYPE):
        """Callback при истечении времени"""
        session = self.get_user_session(user_id)
        if session['waiting_for_answer']:
            session['waiting_for_answer'] = False
            session['lives'] -= 1
            session['total_answered'] += 1

            timeout_text = (
                f"⏰ Время вышло!\n"
                f"🧮 Пример: {session['current_problem']}\n"
                f"✅ Правильный ответ: {session['correct_answer']}\n\n"
                f"💔 -1 жизнь | Осталось: {session['lives']} ❤️"
            )

            try:
                if session['lives'] <= 0:
                    await self.game_over_context(context, user_id, message_id, session)
                else:
                    # Убираем кнопки полностью при истечении времени
                    await context.bot.edit_message_text(
                        chat_id=user_id,
                        message_id=message_id,
                        text=timeout_text,
                        reply_markup=None  # Убираем все кнопки
                    )

                    # Отправляем новое сообщение с активными кнопками для следующего раунда
                    await context.bot.send_message(
                        chat_id=user_id,
                        text="➡️ Переходите к следующему вопросу:",
                        reply_markup=InlineKeyboardMarkup([[
                            InlineKeyboardButton("➡️ Следующий вопрос", callback_data="next_round")
                        ]])
                    )
            except Exception as e:
                logging.error(f"Ошибка при завершении таймера: {e}")

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        user_id = update.effective_user.id
        session = self.get_user_session(user_id)

        welcome_text = (
            "🎯 Добро пожаловать в Математический тренажер!\n\n"
            "Тренируйте математические навыки в увлекательной игровой форме!"
        )

        await update.message.reply_text(
            welcome_text,
            reply_markup=self.create_keyboard()
        )

    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик нажатий на кнопки"""
        query = update.callback_query
        await query.answer()

        user_id = query.from_user.id
        session = self.get_user_session(user_id)

        # Игнорируем нажатия на отключенные кнопки
        if query.data == "disabled_button":
            return

        if query.data == "start_game":
            await self.start_game(query, context)
        elif query.data == "show_rules":
            await self.show_rules(query)
        elif query.data == "show_score":
            await self.show_score(query, user_id)
        elif query.data == "skip":
            await self.skip_question(query, context, session)
        elif query.data == "end_game":
            await self.end_game(query, context, session)
        elif query.data == "next_round":
            await self.next_round(query, context)

    async def show_rules(self, query):
        """Показать правила игры"""
        rules_text = (
            "📋 Правила игры:\n\n"
            "❤️ У вас 3 жизни\n"
            "⏰ На каждый пример дается 10 секунд\n"
            "🏆 За правильный ответ: +1 очко\n"
            "💔 За ошибку: -1 жизнь\n"
            "⏭️ Можно пропустить вопрос\n"
            "🎮 Игра до 3 ошибок\n\n"
            "Готовы начать?"
        )

        await query.edit_message_text(
            rules_text,
            reply_markup=self.create_keyboard()
        )

    async def show_score(self, query, user_id):
        """Показать текущий счет и статистику"""
        stats = self.get_user_stats(user_id)
        session = self.get_user_session(user_id)

        # Рассчитываем процент правильных ответов
        if stats['total_answered'] > 0:
            accuracy = (stats['correct_answers'] / stats['total_answered']) * 100
        else:
            accuracy = 0

        score_text = (
            f"📊 Ваша статистика:\n\n"
            f"🎮 Сыграно игр: {stats['games_played']}\n"
            f"✅ Правильных ответов: {stats['correct_answers']}\n"
            f"📝 Всего ответов: {stats['total_answered']}\n"
            f"🎯 Точность: {accuracy:.1f}%\n\n"
            f"❤️ Текущие жизни: {session['lives']}\n"
            f"🏆 Текущие очки: {session['score']}"
        )

        await query.edit_message_text(
            score_text,
            reply_markup=self.create_keyboard()
        )

    async def start_game(self, query, context: ContextTypes.DEFAULT_TYPE):
        """Начать новую игру"""
        user_id = query.from_user.id
        session = self.get_user_session(user_id)
        stats = self.get_user_stats(user_id)

        # Обновляем статистику
        stats['games_played'] += 1

        # Сброс сессии
        session.update({
            'lives': 3,
            'score': 0,
            'waiting_for_answer': False,
            'message_id': query.message.message_id,
            'total_answered': 0,
            'correct_answers': 0
        })

        # Останавливаем предыдущий таймер
        await self.timer_manager.stop_timer(user_id)

        start_text = (
            "🎮 Начинаем новую игру!\n\n"
            f"❤️ Жизни: {session['lives']} | 🏆 Очки: {session['score']}\n"
            "Готовы к первому примеру?"
        )

        await query.edit_message_text(
            start_text,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Начать первый раунд", callback_data="next_round")
            ]])
        )

    async def next_round(self, query, context: ContextTypes.DEFAULT_TYPE):
        """Следующий раунд игры"""
        user_id = query.from_user.id
        session = self.get_user_session(user_id)

        if session['lives'] <= 0:
            await self.game_over(query, session)
            return

        # Генерация нового примера
        problem, answer = self.generate_problem()
        session.update({
            'current_problem': problem,
            'correct_answer': answer,
            'waiting_for_answer': True,
            'message_id': query.message.message_id
        })

        problem_text = (
            f"🧮 Решите пример:\n\n"
            f"➤ {problem}\n\n"
            f"❤️ Жизни: {session['lives']} | 🏆 Очки: {session['score']}\n"
            f"{self.timer_manager.create_progress_bar(10)}"
        )

        await query.edit_message_text(
            problem_text,
            reply_markup=self.create_game_keyboard()
        )

        # Запуск таймера
        await self.timer_manager.start_timer(
            user_id=user_id,
            duration=10,
            update_callback=lambda seconds_left, progress_bar: self.timer_update_callback(
                user_id, query.message.message_id, context, seconds_left, progress_bar
            ),
            timeout_callback=lambda: self.timer_timeout_callback(
                user_id, query.message.message_id, context
            )
        )

    async def handle_answer(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик текстовых ответов"""
        user_id = update.effective_user.id
        session = self.get_user_session(user_id)
        stats = self.get_user_stats(user_id)

        # Если время вышло и пользователь отвечает поздно - игнорируем ответ
        if not session['waiting_for_answer']:
            # Не отправляем сообщение, просто игнорируем
            return

        # Останавливаем таймер
        await self.timer_manager.stop_timer(user_id)
        session['waiting_for_answer'] = False
        session['total_answered'] += 1
        stats['total_answered'] += 1

        try:
            user_answer = int(update.message.text)
            correct_answer = session['correct_answer']

            if user_answer == correct_answer:
                session['score'] += 1
                session['correct_answers'] += 1
                stats['correct_answers'] += 1
                result_text = (
                    f"✅ Правильно! +1 очко 🎉\n\n"
                    f"❤️ Жизни: {session['lives']} | 🏆 Очки: {session['score']}"
                )
            else:
                session['lives'] -= 1
                result_text = (
                    f"❌ Неправильно!\n"
                    f"🧮 Пример: {session['current_problem']}\n"
                    f"✅ Правильный ответ: {correct_answer}\n\n"
                    f"💔 -1 жизнь | Осталось: {session['lives']} ❤️"
                )
        except ValueError:
            session['lives'] -= 1
            result_text = (
                f"❌ Неверный формат!\n"
                f"🧮 Пример: {session['current_problem']}\n"
                f"✅ Правильный ответ: {session['correct_answer']}\n\n"
                f"💔 -1 жизнь | Осталось: {session['lives']} ❤️"
            )

        # Убираем кнопки у предыдущего сообщения с вопросом
        try:
            if session.get('message_id'):
                await context.bot.edit_message_reply_markup(
                    chat_id=user_id,
                    message_id=session['message_id'],
                    reply_markup=None
                )
        except Exception as e:
            logging.error(f"Ошибка при удалении кнопок: {e}")

        # Отправляем результат в новом сообщении с активными кнопками
        await update.message.reply_text(
            result_text,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("➡️ Следующий вопрос", callback_data="next_round")
            ]])
        )

        # Останавливаем игру если жизни закончились
        if session['lives'] <= 0:
            await self.game_over_message(update, session)

    async def skip_question(self, query, context: ContextTypes.DEFAULT_TYPE, session):
        """Пропустить вопрос"""
        # Останавливаем таймер перед обработкой пропуска
        await self.timer_manager.stop_timer(query.from_user.id)

        # Проверяем, что мы все еще в состоянии ожидания ответа
        if not session['waiting_for_answer']:
            return

        session['waiting_for_answer'] = False
        session['total_answered'] += 1

        skip_text = (
            f"⏭️ Вопрос пропущен!\n"
            f"🧮 Пример: {session['current_problem']}\n"
            f"✅ Правильный ответ: {session['correct_answer']}\n\n"
            f"❤️ Жизни: {session['lives']} | 🏆 Очки: {session['score']}"
        )

        # Обновляем сообщение с результатом пропуска
        await query.edit_message_text(
            skip_text,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("➡️ Следующий вопрос", callback_data="next_round")
            ]])
        )

    async def end_game(self, query, context: ContextTypes.DEFAULT_TYPE, session):
        """Закончить игру досрочно"""
        await self.timer_manager.stop_timer(query.from_user.id)
        session['waiting_for_answer'] = False

        await self.game_over(query, session)

    async def game_over(self, query, session):
        """Завершение игры через callback"""
        game_over_text = (
            f"🎮 Игра окончена!\n\n"
            f"🏆 Ваш результат: {session['score']} очков\n\n"
        )

        if session['score'] >= 20:
            game_over_text += "🎉 Отличный результат! Вы математический гений!"
        elif session['score'] >= 10:
            game_over_text += "👍 Хороший результат!"
        elif session['score'] >= 5:
            game_over_text += "😊 Неплохо!"
        else:
            game_over_text += "💪 Продолжайте тренироваться!"

        await query.edit_message_text(
            game_over_text,
            reply_markup=self.create_keyboard()
        )

    async def game_over_message(self, update: Update, session):
        """Завершение игры через сообщение"""
        game_over_text = (
            f"🎮 Игра окончена!\n\n"
            f"🏆 Ваш результат: {session['score']} очков\n\n"
        )

        if session['score'] >= 20:
            game_over_text += "🎉 Отличный результат! Вы математический гений!"
        elif session['score'] >= 10:
            game_over_text += "👍 Хороший результат!"
        elif session['score'] >= 5:
            game_over_text += "😊 Неплохо!"
        else:
            game_over_text += "💪 Продолжайте тренироваться!"

        await update.message.reply_text(
            game_over_text,
            reply_markup=self.create_keyboard()
        )

    async def game_over_context(self, context: ContextTypes.DEFAULT_TYPE, user_id: int, message_id: int, session):
        """Завершение игры через context"""
        game_over_text = (
            f"🎮 Игра окончена!\n\n"
            f"🏆 Ваш результат: {session['score']} очков\n\n"
        )

        if session['score'] >= 20:
            game_over_text += "🎉 Отличный результат! Вы математический гений!"
        elif session['score'] >= 10:
            game_over_text += "👍 Хороший результат!"
        elif session['score'] >= 5:
            game_over_text += "😊 Неплохо!"
        else:
            game_over_text += "💪 Продолжайте тренироваться!"

        await context.bot.edit_message_text(
            chat_id=user_id,
            message_id=message_id,
            text=game_over_text,
            reply_markup=self.create_keyboard()
        )

    def run(self):
        """Запуск бота"""
        application = Application.builder().token(self.token).build()
    
        # Передаем application в TimerManager
        self.timer_manager.set_application(application)

        # Добавление обработчиков
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CallbackQueryHandler(self.button_handler))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_answer))

        # Запуск бота
        print("Бот запущен...")
        application.run_polling()


# Запуск бота
if __name__ == "__main__":
    import os
    import sys
    
    BOT_TOKEN = "8420525938:AAFAwwjTdVyLyVRH4UhfGUsDQYyvo2uWCHM"
    
    # Автоматическая очистка вебхука при запуске
    try:
        import requests
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteWebhook"
        response = requests.post(url, data={'drop_pending_updates': True})
        print("Webhook cleared:", response.json().get('ok', False))
    except Exception as e:
        print(f"Warning: Could not clear webhook - {e}")
    
    # Запуск бота
    bot = MathTelegramBot(BOT_TOKEN)
    print("Math Mind Master Bot started...")
    bot.run()
