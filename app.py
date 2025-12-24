import os
import logging
import threading
import time
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Создаем Flask приложение
app = Flask(__name__)

# ВАШИ ДАННЫЕ
app.config['SECRET_KEY'] = 'suvtekin-secret-key-2024-muha-muhamed'
TELEGRAM_TOKEN = '8586126815:AAHAGyah7Oz-8mHzUcFvRcHV3Dsug3sPT4g'
TELEGRAM_ADMIN_ID = '6349730260'

# База данных
database_url = os.getenv('DATABASE_URL')
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cars.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Импортируем и инициализируем базу данных
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy(app)

# Модели базы данных
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    telegram_id = db.Column(db.String(50))
    role = db.Column(db.String(20), default='user')
    permissions = db.Column(db.Text, default='{}')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_permissions(self):
        return json.loads(self.permissions) if self.permissions else {}
    
    def set_permissions(self, perms):
        self.permissions = json.dumps(perms)
    
    def is_authenticated(self):
        return True
    
    def is_active(self):
        return True
    
    def is_anonymous(self):
        return False
    
    def get_id(self):
        return str(self.id)

class Car(db.Model):
    __tablename__ = 'cars'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    price_usd = db.Column(db.Float, nullable=False)
    price_category = db.Column(db.String(50))
    brand = db.Column(db.String(100))
    model = db.Column(db.String(100))
    year = db.Column(db.Integer)
    mileage_km = db.Column(db.Integer)
    fuel_type = db.Column(db.String(50))
    transmission = db.Column(db.String(50))
    color = db.Column(db.String(50))
    engine_capacity = db.Column(db.Float)
    photo_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    car_id = db.Column(db.Integer, db.ForeignKey('cars.id'))
    telegram_user_id = db.Column(db.String(50))
    telegram_username = db.Column(db.String(100))
    telegram_first_name = db.Column(db.String(100))
    telegram_last_name = db.Column(db.String(100))
    full_name = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    email = db.Column(db.String(100))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default='new')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    car = db.relationship('Car', backref='orders')

class PriceCategory(db.Model):
    __tablename__ = 'price_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    min_price_usd = db.Column(db.Float)
    max_price_usd = db.Column(db.Float)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Инициализация базы данных
def init_database():
    with app.app_context():
        db.create_all()
        
        # Создаем админа
        if not User.query.filter_by(username='muha').first():
            admin_user = User(
                username='muha',
                password=generate_password_hash('muhamed'),
                role='admin'
            )
            db.session.add(admin_user)
            logger.info("✅ Создан пользователь admin: muha")
        
        # Создаем ценовые категории
        categories = [
            ('0-3000$', 0, 3000),
            ('3000-6000$', 3000, 6000),
            ('6000-10000$', 6000, 10000),
            ('10000-20000$', 10000, 20000),
            ('20000+$', 20000, 1000000)
        ]
        
        for name, min_p, max_p in categories:
            if not PriceCategory.query.filter_by(name=name).first():
                category = PriceCategory(
                    name=name,
                    min_price_usd=min_p,
                    max_price_usd=max_p,
                    is_active=True
                )
                db.session.add(category)
        
        # Добавляем примеры автомобилей
        if Car.query.count() == 0:
            sample_cars = [
                {
                    'title': 'Toyota Camry 2020',
                    'description': 'Отличное состояние, полная комплектация',
                    'price_usd': 25000,
                    'price_category': '20000+$',
                    'brand': 'Toyota',
                    'model': 'Camry',
                    'year': 2020,
                    'mileage_km': 45000,
                    'fuel_type': 'Бензин',
                    'transmission': 'Автомат',
                    'color': 'Черный',
                    'engine_capacity': 2.5,
                    'photo_url': 'https://images.unsplash.com/photo-1621007947382-bb3c3994e3fb'
                },
                {
                    'title': 'Honda Civic 2018',
                    'description': 'Экономичный и надежный автомобиль',
                    'price_usd': 18000,
                    'price_category': '10000-20000$',
                    'brand': 'Honda',
                    'model': 'Civic',
                    'year': 2018,
                    'mileage_km': 60000,
                    'fuel_type': 'Бензин',
                    'transmission': 'Механика',
                    'color': 'Белый',
                    'engine_capacity': 1.8,
                    'photo_url': 'https://images.unsplash.com/photo-1593941707882-a5bba5338fe2'
                }
            ]
            
            for car_data in sample_cars:
                car = Car(**car_data)
                db.session.add(car)
        
        db.session.commit()
        logger.info("✅ База данных инициализирована")

# Инициализируем базу данных
init_database()

# НАСТРОЙКА Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Кастомная ModelView для админки
class SecureModelView(ModelView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

# Роуты ВНЕ админки
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin.index'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Успешный вход!', 'success')
            return redirect(url_for('admin.index'))
        else:
            flash('Неверное имя пользователя или пароль', 'danger')
    
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Вход - Suvtekin Auto</title>
        <style>
            body { font-family: Arial; background: #f5f5f5; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
            .login-container { background: white; padding: 40px; border-radius: 10px; box-shadow: 0 5px 20px rgba(0,0,0,0.1); width: 100%; max-width: 400px; }
            h2 { color: #333; text-align: center; margin-bottom: 10px; }
            p { color: #666; text-align: center; margin-bottom: 30px; }
            .form-group { margin-bottom: 20px; }
            label { display: block; margin-bottom: 5px; color: #555; }
            input { width: 100%; padding: 12px; border: 1px solid #ddd; border-radius: 5px; box-sizing: border-box; }
            button { background: #007bff; color: white; border: none; padding: 12px 20px; border-radius: 5px; width: 100%; cursor: pointer; font-size: 16px; }
            button:hover { background: #0056b3; }
            .alert { padding: 10px; border-radius: 5px; margin-bottom: 20px; }
            .alert-success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
            .alert-danger { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
            .demo-creds { background: #e9ecef; padding: 10px; border-radius: 5px; margin-top: 20px; font-size: 14px; }
        </style>
    </head>
    <body>
        <div class="login-container">
            <h2>🚗 Suvtekin Auto</h2>
            <p>Панель управления автосалоном</p>
            
            {% with messages = get_flashed_messages(with_categories=true) %}
              {% if messages %}
                {% for category, message in messages %}
                  <div class="alert alert-{{ category }}">{{ message }}</div>
                {% endfor %}
              {% endif %}
            {% endwith %}
            
            <form method="POST">
                <div class="form-group">
                    <label for="username">Логин</label>
                    <input type="text" id="username" name="username" value="muha" required>
                </div>
                
                <div class="form-group">
                    <label for="password">Пароль</label>
                    <input type="password" id="password" name="password" value="muhamed" required>
                </div>
                
                <button type="submit">Войти в систему</button>
            </form>
            
            <div class="demo-creds">
                <strong>Тестовые данные:</strong><br>
                Логин: <strong>muha</strong><br>
                Пароль: <strong>muhamed</strong>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы', 'success')
    return redirect(url_for('login'))

# Telegram бот - ПРОСТОЙ РАБОЧИЙ ВАРИАНТ
def telegram_bot():
    """Простой Telegram бот"""
    try:
        from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
        from telegram.ext import Updater, CommandHandler, CallbackQueryHandler, MessageHandler, Filters, CallbackContext
        
        logger.info("🤖 Пытаюсь запустить Telegram бота...")
        
        # Создаем updater
        updater = Updater(TELEGRAM_TOKEN, use_context=True)
        dispatcher = updater.dispatcher
        
        # Команда /start
        def start(update: Update, context: CallbackContext):
            user = update.effective_user
            update.message.reply_text(
                f"🚗 Привет, {user.first_name}!\n\n"
                f"Добро пожаловать в автосалон Suvtekin!\n\n"
                f"Команды:\n"
                f"/start - Начало\n"
                f"/help - Помощь\n"
                f"/cars - Автомобили\n"
                f"/order - Заказать"
            )
        
        # Команда /help
        def help_command(update: Update, context: CallbackContext):
            update.message.reply_text(
                "📋 Помощь:\n\n"
                "/cars - Показать автомобили\n"
                "/order - Сделать заказ\n\n"
                "Цены в долларах ($)\n"
                "Пробег в километрах (км)"
            )
        
        # Команда /cars
        def show_cars(update: Update, context: CallbackContext):
            with app.app_context():
                cars = Car.query.filter_by(is_active=True).limit(3).all()
                
                if not cars:
                    update.message.reply_text("🚗 Автомобили не найдены")
                    return
                
                for car in cars:
                    message = (
                        f"🚗 {car.title}\n"
                        f"💰 ${car.price_usd:,.0f}\n"
                        f"📏 {car.mileage_km:,} км\n"
                        f"🏭 {car.brand}\n"
                        f"📅 {car.year} год"
                    )
                    
                    keyboard = [[InlineKeyboardButton("📞 Заказать", callback_data=f"order_{car.id}")]]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    update.message.reply_text(message, reply_markup=reply_markup)
        
        # Обработчик кнопок
        def button_callback(update: Update, context: CallbackContext):
            query = update.callback_query
            query.answer()
            
            data = query.data
            
            if data.startswith('order_'):
                car_id = int(data.split('_')[1])
                
                with app.app_context():
                    car = Car.query.get(car_id)
                    if car:
                        context.user_data['ordering_car'] = car_id
                        query.message.reply_text(
                            f"Заказ: {car.title}\n"
                            f"Цена: ${car.price_usd:,.0f}\n\n"
                            f"Введите ваше ФИО:"
                        )
        
        # Обработчик сообщений
        def handle_message(update: Update, context: CallbackContext):
            user_data = context.user_data
            
            if 'ordering_car' in user_data and 'order_step' not in user_data:
                user_data['full_name'] = update.message.text
                user_data['order_step'] = 'phone'
                update.message.reply_text("Теперь введите ваш телефон:")
            
            elif user_data.get('order_step') == 'phone':
                user_data['phone'] = update.message.text
                
                with app.app_context():
                    car = Car.query.get(user_data['ordering_car'])
                    if car:
                        order = Order(
                            car_id=car.id,
                            telegram_user_id=str(update.effective_user.id),
                            telegram_username=update.effective_user.username,
                            telegram_first_name=update.effective_user.first_name,
                            telegram_last_name=update.effective_user.last_name,
                            full_name=user_data['full_name'],
                            phone=user_data['phone'],
                            status='new',
                            created_at=datetime.utcnow()
                        )
                        
                        db.session.add(order)
                        db.session.commit()
                        
                        user_data.clear()
                        
                        update.message.reply_text(
                            "✅ Заявка отправлена!\n"
                            "Менеджер свяжется с вами."
                        )
                        
                        # Уведомление админу
                        try:
                            updater.bot.send_message(
                                chat_id=TELEGRAM_ADMIN_ID,
                                text=f"📥 Новый заказ!\nАвто: {car.title}\nКлиент: {user_data['full_name']}\nТел: {user_data['phone']}"
                            )
                        except Exception as e:
                            logger.error(f"Ошибка уведомления: {e}")
        
        # Регистрация команд
        dispatcher.add_handler(CommandHandler("start", start))
        dispatcher.add_handler(CommandHandler("help", help_command))
        dispatcher.add_handler(CommandHandler("cars", show_cars))
        dispatcher.add_handler(CallbackQueryHandler(button_callback))
        dispatcher.add_handler(MessageHandler(Filters.text & ~Filters.command, handle_message))
        
        # Запуск бота
        logger.info("✅ Telegram бот запускается...")
        updater.start_polling()
        logger.info("✅ Telegram бот запущен!")
        
        # Держим бота активным
        updater.idle()
        
    except Exception as e:
        logger.error(f"❌ Ошибка Telegram бота: {e}")
        logger.error("Пробуем перезапустить через 30 секунд...")
        time.sleep(30)
        telegram_bot()

# Запуск бота в отдельном потоке
def start_bot():
    """Запуск бота в отдельном потоке"""
    try:
        bot_thread = threading.Thread(target=telegram_bot, daemon=True)
        bot_thread.start()
        logger.info("🤖 Telegram бот запущен в фоне")
    except Exception as e:
        logger.error(f"❌ Не удалось запустить бот: {e}")

# Создаем админку ПОСЛЕ определения моделей
admin = Admin(app, name='Suvtekin Auto', template_mode='bootstrap3')

# Добавляем вьюшки в админку
class CarAdmin(SecureModelView):
    column_list = ['id', 'title', 'price_usd', 'mileage_km', 'brand', 'year', 'is_active']
    form_columns = ['title', 'description', 'price_usd', 'mileage_km', 'brand', 'model', 'year']

class OrderAdmin(SecureModelView):
    column_list = ['id', 'car', 'full_name', 'phone', 'status', 'created_at']

class UserAdmin(SecureModelView):
    column_list = ['id', 'username', 'role', 'created_at']

class PriceCategoryAdmin(SecureModelView):
    column_list = ['id', 'name', 'min_price_usd', 'max_price_usd', 'is_active']

# Регистрируем вьюшки
admin.add_view(CarAdmin(Car, db.session, name='Автомобили'))
admin.add_view(OrderAdmin(Order, db.session, name='Заказы'))
admin.add_view(UserAdmin(User, db.session, name='Пользователи'))
admin.add_view(PriceCategoryAdmin(PriceCategory, db.session, name='Категории цен'))

# Запускаем бота
start_bot()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    logger.info(f"🚀 Запуск Suvtekin Auto на порту {port}")
    logger.info(f"🌐 Сайт: http://localhost:{port}")
    logger.info(f"🔗 Админка: http://localhost:{port}/admin")
    logger.info(f"🔑 Логин: muha, Пароль: muhamed")
    app.run(host='0.0.0.0', port=port, debug=False)
