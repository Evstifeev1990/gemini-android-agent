import os
import subprocess
import httpx
from dotenv import load_dotenv

# 1. Загрузка переменных окружения из файла .env
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Валидация ключей перед стартом
if not all([GEMINI_API_KEY, SUPABASE_URL, SUPABASE_KEY]):
    print("❌ Ошибка: Проверь файл .env. Отсутствуют необходимые ключи!")
    exit(1)


# 2. Функция анализа изображения (Gemini Vision)
def analyze_image_with_gemini(image_path):
    print("👁️  Gemini анализирует вещь...")
    
    # Эндпоинт для актуальной модели Gemini 2.5 Flash
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    # Читаем картинку и переводим в байты (имитируем отправку файла)
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Файл картинки не найден по пути: {image_path}")
        
    with open(image_path, "rb") as f:
        image_bytes = f.read()
        
    import base64
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    
    # Промпт для строгого структурированного ответа (JSON-like string)
    prompt = (
        "Проанализируй эту вещь на фото. Верни строго валидный Python-словарь "
        "(или JSON объект) со следующими ключами: "
        "'category' (например: верх, низ, обувь, аксессуар), "
        "'sub_category' (например: рубашка, футболка, джинсы, кроссовки), "
        "'color' (основной цвет вещи), "
        "'style_tags' (список из 3-4 тегов стиля, например ['кэжуал', 'летний', 'пляжный']). "
        "Не пиши никакого лишнего текста, только структуру."
    )
    
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": image_b64
                    }
                }
            ]
        }]
    }
