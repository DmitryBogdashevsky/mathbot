import logging
from telegram.ext import Application, ContextTypes

class TimerManager:
    """Менеджер таймеров на основе JobQueue Telegram"""
    
    def __init__(self, application: Application = None):
        self.application = application
        self.user_jobs = {}  # {user_id: job}
        self.logger = logging.getLogger(__name__)
    
    def set_application(self, application: Application):
        """Установка приложения после инициализации"""
        self.application = application
    
    def create_progress_bar(self, seconds_left: int, total_seconds: int = 10) -> str:
        """Создание визуального прогресс-бара"""
        progress = seconds_left / total_seconds
        filled_blocks = int(progress * 10)
        empty_blocks = 10 - filled_blocks
        
        if seconds_left > 6:
            bar_color = "🟩"
        elif seconds_left > 3:
            bar_color = "🟨"
        else:
            bar_color = "🟥"
        
        return f"⏰ Таймер: [{bar_color * filled_blocks}{'⬜' * empty_blocks}] {seconds_left}с"
    
    async def start_timer(self, user_id: int, duration: int, 
                         update_callback, timeout_callback, context: ContextTypes.DEFAULT_TYPE):
        """Запуск таймера через JobQueue"""
        if not self.application:
            self.logger.error("Application не установлен")
            return
        
        # Отменяем старый таймер
        await self.stop_timer(user_id)
        
        # Сохраняем счетчик секунд
        context.user_data['timer_seconds_left'] = duration
        context.user_data['timer_update_callback'] = update_callback
        context.user_data['timer_timeout_callback'] = timeout_callback
        
        # Создаем задачу для обновления каждую секунду
        job = self.application.job_queue.run_repeating(
            self._timer_tick,
            interval=1.0,
            first=0,
            data={
                'user_id': user_id,
                'duration': duration,
                'update_callback': update_callback,
                'timeout_callback': timeout_callback
            }
        )
        
        self.user_jobs[user_id] = job
        self.logger.info(f"Таймер запущен для user {user_id} на {duration}с")
    
    async def _timer_tick(self, context: ContextTypes.DEFAULT_TYPE):
        """Тик таймера (вызывается каждую секунду)"""
        job_data = context.job.data
        user_id = job_data['user_id']
        
        # Получаем оставшееся время
        if 'seconds_left' not in context.job:
            context.job.seconds_left = job_data['duration']
        
        seconds_left = context.job.seconds_left
        
        if seconds_left <= 0:
            # Время вышло
            await job_data['timeout_callback']()
            await self.stop_timer(user_id)
        else:
            # Обновляем прогресс-бар
            progress_bar = self.create_progress_bar(seconds_left, job_data['duration'])
            await job_data['update_callback'](seconds_left, progress_bar)
            context.job.seconds_left = seconds_left - 1
    
    async def stop_timer(self, user_id: int):
        """Остановка таймера"""
        if user_id in self.user_jobs:
            job = self.user_jobs[user_id]
            job.schedule_removal()
            del self.user_jobs[user_id]
            self.logger.info(f"Таймер остановлен для user {user_id}")
            return True
        return False
