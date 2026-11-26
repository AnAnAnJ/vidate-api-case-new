import uuid
import random
import secrets
import string
from pathlib import Path


FIRST_NAMES = [
    "Ava",
    "Mia",
    "Emma",
    "Lily",
    "Ella",
    "Sofia",
    "Grace",
    "Chloe",
    "Nora",
    "Ruby",
    "Olivia",
    "Emily",
]

LAST_NAMES = [
    "Miller",
    "Wilson",
    "Taylor",
    "Clark",
    "Walker",
    "Young",
    "Hall",
    "Allen",
    "Scott",
    "Green",
    "Baker",
    "Adams",
]

INTRO_PHRASES = [
    "Choosing joy and sunshine every day",
    "Here to laugh, grow, and enjoy the little things",
    "Smiling often and keeping life bright",
    "Good vibes, kind heart, happy days",
    "Finding magic in simple moments",
    "Living with curiosity, warmth, and a happy heart",
    "Bright mood, open mind, grateful soul",
    "Making today feel light, kind, and fun",
    "Happy energy and a heart full of sunshine",
    "Laughing more, worrying less, enjoying life",
]

MOTIVATIONAL_QUOTES = [
    "The future depends on what you do today. - Mahatma Gandhi",
    "Believe you can and you're halfway there. - Theodore Roosevelt",
    "Dream big and dare to fail. - Norman Vaughan",
    "Act as if what you do makes a difference. It does. - William James",
    "It always seems impossible until it's done. - Nelson Mandela",
    "With the new day comes new strength. - Eleanor Roosevelt",
    "Keep going. Everything you need will come to you. - Unknown",
    "Turn your wounds into wisdom. - Oprah Winfrey",
    "What you get by achieving your goals is growth. - Zig Ziglar",
    "Start where you are. Use what you have. Do what you can. - Arthur Ashe",
    "Do what you can, with what you have, where you are. - Theodore Roosevelt",
    "Success is the sum of small efforts repeated daily. - Robert Collier",
]


def client_uuid() -> str:
    return str(uuid.uuid4()).upper()


def web_client_uuid() -> str:
    """保留 Web 设备前缀，持久记录后缀以避免跨批次重复。"""
    directory = Path(__file__).resolve().parents[1] / ".pytest_cache" / "web_client_ids"
    directory.mkdir(parents=True, exist_ok=True)
    for _ in range(100):
        suffix = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(5))
        try:
            with (directory / suffix).open("x"):
                pass
        except FileExistsError:
            continue
        return "89ebbe1daac8f186a20de6f1c5e1a946" + suffix
    raise RuntimeError("无法生成未使用的 Web 设备后缀")


def nickname(max_length: int = 20) -> str:
    value = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
    return value[:max_length]


def height() -> str:
    return str(random.randint(140, 200))


def intro(max_length: int = 150) -> str:
    value = f"{random.choice(INTRO_PHRASES)}."
    return value[:max_length]


def message_text(length: int = 100) -> str:
    quotes = [quote for quote in MOTIVATIONAL_QUOTES if len(quote) <= length]
    if quotes:
        return random.choice(quotes)
    return random.choice(MOTIVATIONAL_QUOTES)[:length]
