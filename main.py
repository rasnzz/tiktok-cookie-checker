import os
import re
import shutil
import random
import sys
from pathlib import Path
from curl_cffi import requests

# === НАСТРОЙКИ ===
INPUT_DIR = "input"
OUTPUT_DIR = "output"
PROXIES_FILE = "proxies.txt"
ROTATE_EVERY_CHECK = True  # True = новый прокси на каждый запрос, False = только при ошибке
# =================

# Список актуальных User-Agent'ов
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
]

def get_random_ua():
    """Возвращает случайный User-Agent из списка"""
    return random.choice(USER_AGENTS)

def load_proxies(filepath):
    """Загружает список прокси из файла"""
    proxies = []
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '://' not in line:
                        line = 'http://' + line
                    proxies.append(line)
    return proxies

def get_random_proxy(proxies):
    """Возвращает случайный прокси или None"""
    return random.choice(proxies) if proxies else None

def load_cookies_netscape(filepath):
    """Парсит куки из Netscape файла в словарь"""
    cookies = {}
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            parts = line.strip().split('\t')
            if len(parts) >= 7:
                name, value = parts[5], parts[6]
                cookies[name] = value
    return cookies

def check_cookie(cookie_file, proxy=None):
    """Проверяет одну куку через указанный прокси (если есть)"""
    cookies = load_cookies_netscape(cookie_file)
    if not cookies:
        print(f"❌ {os.path.basename(cookie_file)}: пустые куки")
        return False, None

    proxies_dict = {"http": proxy, "https": proxy} if proxy else None

    session = requests.Session()
    session.cookies.update(cookies)
    if proxies_dict:
        session.proxies = proxies_dict

    headers = {
        'User-Agent': get_random_ua(),  # ← СЛУЧАЙНЫЙ UA ДЛЯ КАЖДОГО ЗАПРОСА
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Referer': 'https://www.tiktok.com/',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }

    try:
        resp = session.get('https://www.tiktok.com/',
                           impersonate='chrome120',
                           timeout=20)

        if resp.status_code != 200:
            return False, None

        text = resp.text
        # Ищем uniqueId (основной признак авторизации)
        match = re.search(r'"uniqueId":"([^"]+)"', text)
        if match:
            username = match.group(1)
            return True, username

        # Запасной вариант: проверяем наличие слов "Log out" или "Profile"
        if 'Log out' in text or 'Profile' in text:
            nick_match = re.search(r'"nickname":"([^"]+)"', text)
            if nick_match:
                return True, nick_match.group(1)
            return True, "unknown"

        return False, None

    except Exception as e:
        print(f"⚠️ {os.path.basename(cookie_file)}: ошибка - {str(e)[:50]}")
        return False, None

def main():
    input_path = Path(INPUT_DIR)
    output_path = Path(OUTPUT_DIR)
    output_path.mkdir(exist_ok=True)

    if not input_path.exists():
        print(f"❌ Создай папку '{INPUT_DIR}' и положи туда .txt файлы с куками")
        sys.exit(1)

    proxies = load_proxies(PROXIES_FILE)
    if not proxies:
        print("⚠️ Прокси не найдены. Работаем без прокси (возможны блокировки IP).")
    else:
        print(f"📋 Загружено прокси: {len(proxies)}")

    files = list(input_path.glob("*.txt"))
    if not files:
        print(f"❌ В папке '{INPUT_DIR}' нет .txt файлов")
        sys.exit(1)

    print(f"🔍 Файлов кук: {len(files)}\n")
    valid = 0
    invalid = 0

    for idx, f in enumerate(files, 1):
        print(f"[{idx}/{len(files)}] {f.name}")

        # Выбор прокси согласно настройке
        if ROTATE_EVERY_CHECK and proxies:
            proxy = get_random_proxy(proxies)
        else:
            proxy = get_random_proxy(proxies) if proxies else None

        proxy_str = proxy if proxy else "без прокси"
        print(f"   Прокси: {proxy_str}")

        ok, username = check_cookie(str(f), proxy)

        # Если первый прокси не сработал и есть другие — пробуем ещё раз с новым
        if not ok and len(proxies) > 1:
            new_proxy = get_random_proxy(proxies)
            print(f"   🔄 Повтор с другим прокси: {new_proxy}")
            ok, username = check_cookie(str(f), new_proxy)

        if ok:
            valid += 1
            dest = output_path / f.name
            shutil.copy2(f, dest)
            print(f"   ✅ ВАЛИД (@{username}) -> скопирован в {OUTPUT_DIR}/")
        else:
            invalid += 1
            print(f"   ❌ НЕВАЛИД")
        print()

    print(f"📊 ИТОГО: ✅ {valid} | ❌ {invalid}")
    print(f"✅ Валидные файлы сохранены в '{OUTPUT_DIR}'")

if __name__ == "__main__":
    main()