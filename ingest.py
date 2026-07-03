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
    
    headers = {"Content-Type": "application/json"}
    
    response = httpx.post(url, json=payload, headers=headers, timeout=30.0)
    
    if response.status_code != 200:
        print("❌ Ошибка Gemini Vision:", response.text)
        raise Exception("Google отклонил запрос к Vision")
        
    # Парсим текстовый ответ от модели
    result_text = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    
    # Очищаем от возможных markdown-оберток ```json ... ```
    if result_text.startswith("```"):
        result_text = result_text.split("```")[1]
        if result_text.startswith("json"):
            result_text = result_text[4:]
            
    import ast
    try:
        analysis_result = ast.literal_eval(result_text.strip())
        return analysis_result
    except Exception:
        import json
        return json.loads(result_text.strip())


# 3. Функция генерации вектора смыслов (Gemini Embedding)
def get_text_embedding(text):
    print("🧠 Создаю вектор смыслов через Gemini API (gemini-embedding-2)...")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent?key={GEMINI_API_KEY}"
    
    payload = {
        "model": "models/gemini-embedding-2",
        "content": {"parts": [{"text": text}]}
    }
    
    headers = {"Content-Type": "application/json"}
    
    response = httpx.post(url, json=payload, headers=headers, timeout=20.0)
    
    if response.status_code != 200:
        print("❌ Ошибка Gemini Embedding:", response.text)
        raise Exception("Google отклонил запрос эмбеддинга")
        
    return response.json()["embedding"]["values"]


# 4. Сохранение в Supabase через системный curl (решение проблем с SSL в Termux)
def save_to_supabase(data, embedding):
    print("☁️  Сохраняю данные в облако Supabase (через системный curl)...")
    
    # Объединяем теги и описание для текстового представления вектора
    style_tags_str = ", ".join(data['style_tags'])
    description_for_vector = f"{data['color']} {data['sub_category']}, стиль: {style_tags_str}"
    
    # Формируем тело JSON для Supabase базы данных
    import json
    payload_dict = {
        "category": data["category"],
        "sub_category": data["sub_category"],
        "color": data["color"],
        "style_tags": data["style_tags"],
        "embedding": embedding  # Массив float чисел (вектор)
    }
    
    payload_json = json.dumps(payload_dict)
    
    # Формируем команду curl в виде списка (безопасно для subprocess)
    curl_command = [
        "curl", "-i", "-X", "POST",
        f"{SUPABASE_URL}/rest/v1/wardrobe",
        "-H", f"Authorization: Bearer {SUPABASE_KEY}",
        "-H", f"apikey: {SUPABASE_KEY}",
        "-H", "Content-Type: application/json",
        "-H", "Prefer: return=minimal",
        "-d", payload_json
    ]
    
    # Выполняем curl на уровне системы Android/Termux
    result = subprocess.run(curl_command, capture_output=True, text=True)
    
    if "HTTP/1.1 2" not in result.stdout and "HTTP/2 2" not in result.stdout:
        print("❌ Ошибка сохранения в Supabase!")
        print("Флаг вывода:", result.stdout)
        print("Лог ошибок:", result.stderr)
        raise Exception("Supabase отклонил запрос сохранения")
        
    print("✅ Вещь успешно оцифрована и добавлена в твой облачный гардероб через curl!")


# 5. Главный управляющий конвейер (Pipeline)
def main():
    # Путь к тестовой картинке (измени имя файла на свое реальное, если нужно)
    image_file = "shirt.jpg" 
    
    try:
        # Шаг 1: Анализ фото
        analysis = analyze_image_with_gemini(image_file)
        print(f"📋 Результат анализа: {analysis}")
        
        # Шаг 2: Создание текста для векторизации
        style_tags_str = ", ".join(analysis['style_tags'])
        text_to_embed = f"{analysis['color']} {analysis['sub_category']}, стиль: {style_tags_str}"
        
        # Шаг 3: Получение эмбеддинга
        vector = get_text_embedding(text_to_embed)
        
        # Шаг 4: Запись в базу
        save_to_supabase(analysis, vector)
        
    except Exception as e:
        print(f"\n💥 Критическая ошибка конвейера: {e}")

if __name__ == "__main__":
    main()
