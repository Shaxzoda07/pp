"""Ko'p tilli matnlar (uz / en / ru): holat nomlari, bildirishnomalar, bot va yordam javoblari."""
import re

LANGS = ("uz", "en", "ru")


def norm_lang(lang: str | None) -> str:
    return lang if lang in LANGS else "uz"


STATUS_LABELS = {
    "accepted": {"uz": "Qabul qilindi", "en": "Accepted", "ru": "Принято"},
    "processing": {"uz": "Qayta ishlanmoqda", "en": "Processing", "ru": "Обрабатывается"},
    "in_transit": {"uz": "Yo'lda", "en": "In transit", "ru": "В пути"},
    "handed_to_courier": {"uz": "Kuryerga topshirildi", "en": "Handed to courier", "ru": "Передано курьеру"},
    "delivered": {"uz": "Yetkazildi", "en": "Delivered", "ru": "Доставлено"},
    "cancelled": {"uz": "Bekor qilindi", "en": "Cancelled", "ru": "Отменено"},
    "problem": {"uz": "Muammo bor", "en": "Problem", "ru": "Проблема"},
}
STATUS_EMOJI = {
    "accepted": "📥", "processing": "⚙️", "in_transit": "🚚",
    "handed_to_courier": "🧑‍✈️", "delivered": "✅", "cancelled": "❌", "problem": "⚠️",
}


def status_label(status: str, lang: str) -> str:
    return STATUS_LABELS.get(status, {}).get(norm_lang(lang), status)


INFO_TEXTS = {
    "delivery_started": {
        "uz": "Kuryer yetkazishni boshladi",
        "en": "The courier has started delivery",
        "ru": "Курьер начал доставку",
    },
}


def build_notification(lang: str, number: str, status: str, kind: str, note: str) -> tuple[str, str]:
    """Bildirishnoma sarlavhasi va matnini qaytaradi."""
    lang = norm_lang(lang)
    emoji = STATUS_EMOJI.get(status, "📦")
    if kind == "info" and note in INFO_TEXTS:
        return f"{emoji} {number}", INFO_TEXTS[note][lang]
    title = f"{emoji} {number}: {status_label(status, lang)}"
    return title, "" if note in INFO_TEXTS else note


BOT = {
    "welcome": {
        "uz": "Salom! 📦 Posilka raqamini yuboring - holatini ko'rsataman va o'zgarganda xabar beraman.\n\n/my - mening posilkalarim\n/link KOD - web ilova bilan bog'lash\n/lang - tilni almashtirish",
        "en": "Hi! 📦 Send me a tracking number and I'll show its status and notify you about changes.\n\n/my - my packages\n/link CODE - link with the web app\n/lang - change language",
        "ru": "Привет! 📦 Отправьте номер посылки - покажу статус и сообщу об изменениях.\n\n/my - мои посылки\n/link КОД - привязать веб-приложение\n/lang - сменить язык",
    },
    "not_found": {"uz": "Bunday raqamli posilka topilmadi.", "en": "No package found with this number.", "ru": "Посылка с таким номером не найдена."},
    "bad_number": {"uz": "Posilka raqami noto'g'ri formatda.", "en": "The tracking number format is invalid.", "ru": "Неверный формат номера посылки."},
    "subscribe": {"uz": "🔔 Kuzatish", "en": "🔔 Follow", "ru": "🔔 Следить"},
    "unsubscribe": {"uz": "🔕 Kuzatishni to'xtatish", "en": "🔕 Unfollow", "ru": "🔕 Не следить"},
    "subscribed": {"uz": "Kuzatuv yoqildi. Holat o'zgarganda xabar olasiz.", "en": "Following. You'll get a message on every change.", "ru": "Слежение включено. Вы получите сообщение при изменении."},
    "unsubscribed": {"uz": "Kuzatuv o'chirildi.", "en": "Unfollowed.", "ru": "Слежение отключено."},
    "no_packages": {"uz": "Hozircha kuzatilayotgan posilka yo'q.", "en": "You are not following any packages yet.", "ru": "Вы пока не следите за посылками."},
    "my_title": {"uz": "Sizning posilkalaringiz:", "en": "Your packages:", "ru": "Ваши посылки:"},
    "link_usage": {"uz": "Web ilovadagi Settings bo'limidan kod oling va yuboring: /link KOD", "en": "Get a code in the web app's Settings and send: /link CODE", "ru": "Получите код в Настройках веб-приложения и отправьте: /link КОД"},
    "link_ok": {"uz": "✅ Telegram web ilova bilan bog'landi.", "en": "✅ Telegram is now linked with the web app.", "ru": "✅ Telegram привязан к веб-приложению."},
    "link_fail": {"uz": "Kod noto'g'ri yoki muddati tugagan.", "en": "The code is invalid or expired.", "ru": "Код неверный или истёк."},
    "choose_lang": {"uz": "Tilni tanlang:", "en": "Choose a language:", "ru": "Выберите язык:"},
    "lang_set": {"uz": "Til o'zgartirildi.", "en": "Language updated.", "ru": "Язык изменён."},
    "status": {"uz": "Holat", "en": "Status", "ru": "Статус"},
    "route": {"uz": "Yo'nalish", "en": "Route", "ru": "Маршрут"},
    "history": {"uz": "Tarix", "en": "History", "ru": "История"},
}


def bot_text(key: str, lang: str | None) -> str:
    return BOT[key][norm_lang(lang)]


# ---- Smart Support: qoidalarga asoslangan FAQ (tashqi AI kerak emas) ----
FAQ = [
    {
        "keys": ["kuzat", "qayerda", "holat", "track", "where", "status", "где", "статус", "отслеж"],
        "answer": {
            "uz": "Posilka holatini bilish uchun Track Package bo'limiga raqamni kiriting yoki QR Scanner'dan foydalaning. Telegram botga raqamni yuborsangiz ham bo'ladi.",
            "en": "Enter the number in Track Package or use the QR Scanner. You can also send the number to our Telegram bot.",
            "ru": "Введите номер в разделе Track Package или используйте QR-сканер. Номер можно отправить и в Telegram-бот.",
        },
    },
    {
        "keys": ["muddat", "qancha vaqt", "qachon", "how long", "when", "eta", "срок", "когда", "сколько"],
        "answer": {
            "uz": "Yetkazish muddati yo'nalishga bog'liq. Aniq holatni posilka raqami bo'yicha ko'ring - kuryerga topshirilganda xabar olasiz.",
            "en": "Delivery time depends on the route. Check the exact status by tracking number - you'll be notified when it is handed to a courier.",
            "ru": "Срок зависит от маршрута. Проверьте точный статус по номеру - вы получите уведомление, когда посылка попадёт к курьеру.",
        },
    },
    {
        "keys": ["bekor", "cancel", "отмен"],
        "answer": {
            "uz": "Posilkani bekor qilish uchun murojaat yarating - operator ko'rib chiqadi. Kuryerga topshirilgan posilkani bekor qilish qiyinroq.",
            "en": "To cancel a package, create a support ticket and an operator will review it. Cancelling after courier handover is harder.",
            "ru": "Чтобы отменить посылку, создайте обращение - оператор рассмотрит его. После передачи курьеру отмена сложнее.",
        },
    },
    {
        "keys": ["muammo", "yo'qol", "shikast", "problem", "lost", "damage", "проблем", "потер", "поврежд"],
        "answer": {
            "uz": "Afsuski, muammo yuz bergan bo'lsa, murojaat yarating va posilka raqamini yozing. Operator tez orada bog'lanadi.",
            "en": "If something went wrong, create a ticket with the tracking number. An operator will contact you soon.",
            "ru": "Если что-то пошло не так, создайте обращение с номером посылки. Оператор скоро свяжется с вами.",
        },
    },
    {
        "keys": ["xabar", "bildirish", "notif", "telegram", "уведомл", "сообщен"],
        "answer": {
            "uz": "Telegram xabarlarini olish uchun Settings > Telegram'ni ulash bo'limidan kod oling va botga /link KOD yuboring.",
            "en": "To get Telegram notifications, get a code in Settings > Link Telegram and send /link CODE to the bot.",
            "ru": "Чтобы получать уведомления в Telegram, получите код в Настройки > Привязать Telegram и отправьте боту /link КОД.",
        },
    },
    {
        "keys": ["kuryer", "courier", "курьер"],
        "answer": {
            "uz": "Kuryer tayinlanganda holat \"Kuryerga topshirildi\" ga o'zgaradi, yetkazish boshlanganda alohida xabar olasiz.",
            "en": "When a courier accepts, the status becomes \"Handed to courier\" and you get another message when delivery starts.",
            "ru": "Когда курьер принимает посылку, статус становится «Передано курьеру», а при старте доставки придёт отдельное сообщение.",
        },
    },
]

FALLBACK = {
    "uz": "Savolingizga aniq javob topa olmadim. Murojaat yarating - operator yordam beradi.",
    "en": "I couldn't find an exact answer. Create a ticket and an operator will help.",
    "ru": "Точного ответа не нашлось. Создайте обращение - оператор поможет.",
}


def faq_answer(message: str, lang: str) -> str | None:
    text = message.lower()
    best, score = None, 0
    for item in FAQ:
        hits = sum(1 for k in item["keys"] if re.search(re.escape(k), text))
        if hits > score:
            best, score = item, hits
    return best["answer"][norm_lang(lang)] if best else None
