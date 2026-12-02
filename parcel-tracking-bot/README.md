# Parcel Tracking Bot

Web ilova (React) + Telegram bot (Aiogram 3) — **bitta FastAPI backend va bitta baza**.
Mijoz posilka raqamini kiritadi, holatni ko'radi va holat o'zgarganda Telegram/web orqali xabar oladi.

## Arxitektura

```
 Mijoz (brauzer) ──HTTPS──► FastAPI (/api) ─┐
 Mijoz (Telegram, shaxsiy chat) ─┐          ├──► SQLAlchemy ──► SQLite / PostgreSQL
 Admin guruhi ───────────────────┼─► Aiogram 3 (long polling, shu jarayonda) ─┘
 Kuryer guruhi ──────────────────┘          └──► APScheduler (xabarlarni qayta yuborish, "qotib qolgan" ogohlantirish)
```

* Backend, bot va scheduler **bitta jarayonda** ishlaydi (`uvicorn app.main:app`) — shuning uchun Render/Railway'da **1 ta instansiya** yetarli.
* Holat o'zgarishi faqat `services/packages.py` orqali bajariladi (web ham, bot ham bir xil qoidalar bilan).
* Bildirishnoma: holat o'zgarganda har bir obunachi uchun `notifications` yozuvi yaratiladi → bot darhol yuboradi, yuborilmay qolsa scheduler 15 soniyada qayta urinadi. Web "Notifications" sahifasi shu yozuvlarni ko'rsatadi.

### Holatlar
`accepted → processing → in_transit → handed_to_courier → delivered`, qo'shimcha: `cancelled`, `problem`.

### Rollar va xavfsizlik
| Rol | Qanday tekshiriladi |
|---|---|
| Admin | Telegram ID **admin guruhi a'zosi** ekanligi (Telegram serveridan `getChatMember`) + callback aynan admin guruhidan kelishi |
| Kuryer | Kuryer guruhi a'zosi + `/register` qilgan + **posilkaga tayinlangan** kuryer bo'lishi (har callbackda bazadan tekshiriladi) |
| Mijoz (web) | Brauzerda saqlangan maxfiy token (`X-Client-Token`) |
| Mijoz (bot) | Telegram ID |

* Barcha kirishlar Pydantic bilan validatsiya qilinadi; holat o'tishlari `ALLOWED` jadvali bilan cheklangan; callback'lar `SELECT ... FOR UPDATE` bilan qulflanadi (PostgreSQL).
* Ommaviy qidiruvda qabul qiluvchi ismi maskalanadi, telefon qaytarilmaydi.
* Tokenlar faqat `.env`da. `.env` gitga kirmaydi.
* **Demo rejim** to'liq brauzerda ishlaydi (`frontend/src/lib/demo.js`), backend'ga hech narsa yozmaydi; demo raqamlar `DEMO-` bilan boshlanadi va backend bunday raqamlarni rad etadi.

## Telegram tayyorlash

1. `@BotFather` → `/newbot` → tokenni `BOT_TOKEN` ga yozing.
2. Ikkita guruh yarating: **Admin** va **Kuryerlar**. Botni ikkalasiga qo'shing.
3. Botga guruhda xabarlarni ko'rish huquqi bering: botni **admin** qiling yoki BotFather → `/setprivacy` → *Disable* (kuryer joylashuvini olish uchun kerak).
4. Guruh ID larini oling (masalan, guruhga `@RawDataBot` qo'shib yoki `getUpdates` orqali). Supergroup ID `-100...` bilan boshlanadi.
5. `.env` ga `ADMIN_GROUP_ID`, `COURIER_GROUP_ID` yozing.

## Lokal ishga tushirish

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # qiymatlarni to'ldiring
uvicorn app.main:app --reload --port 8000

# Frontend (boshqa terminal)
cd frontend
cp .env.example .env                                   # VITE_API_URL=http://localhost:8000
npm install
npm run dev                                            # http://localhost:5173
```

`BOT_TOKEN` bo'sh bo'lsa, faqat web API ishlaydi (bot o'chiq turadi).

## Ish jarayoni (Telegram)

**Admin guruhida**
```
/new Aziz Karimov | +998901234567 | Toshkent | Samarqand | Hujjatlar
```
Bot posilka kartochkasini tugmalar bilan chiqaradi: *Qayta ishlanmoqda*, *Yo'lda*, *Kuryer tayinlash / Qayta tayinlash*, *Muammo*, *Bekor qilish*. Boshqa buyruqlar: `/find RAQAM`, `/list`, `/couriers`.

**Kuryer guruhida**: kuryer avval `/register` yuboradi. Admin tayinlagach kuryerga kartochka keladi:
*Qabul qilish / Rad etish* → *Yetkazishni boshlash* → *Yetkazildi*. Yetkazish paytida **Live Location** yuborsa, mijoz web xaritada ko'radi. `/mine` — o'z posilkalari.

**Mijoz**: botga raqam yuboradi → holat + *Kuzatish* tugmasi. `/my`, `/lang`. Web bilan bog'lash: web → Sozlamalar → *Kod olish*, botga `/link KOD`.

Mijozga xabar boradi: qabul qilindi / qayta ishlanmoqda / yo'lda / kuryerga topshirildi / **kuryer yetkazishni boshladi** / yetkazildi / bekor / muammo.

## Deploy

### 1) Backend — Render (yoki Railway)
**Render:** repo'ni GitHub'ga yuklang → *New → Blueprint* → `render.yaml` ni tanlang (backend + PostgreSQL yaratiladi). Dashboard'da kiriting: `BOT_TOKEN`, `ADMIN_GROUP_ID`, `COURIER_GROUP_ID`, `WEB_ORIGINS` (Netlify manzilingiz). Tekshiruv: `https://<servis>.onrender.com/api/health`.

**Railway:** *New Project → Deploy from GitHub* → Root Directory: `backend` → PostgreSQL plugin qo'shing (`DATABASE_URL` avtomatik) → o'zgaruvchilarni kiriting. Start buyrug'i `Procfile` da.

> SQLite faqat lokal uchun. Render/Railway'da fayl tizimi vaqtinchalik, shuning uchun productionda **PostgreSQL** ishlating.
> Bot long polling ishlatadi: **faqat 1 ta instansiya** ishlashi kerak (ikkita bo'lsa, Telegram "Conflict" xatosini beradi). Render free tarifi uxlab qolishi mumkin — bot ham to'xtaydi; doimiy ishlashi uchun pullik tarif yoki Railway tavsiya etiladi.

### 2) Frontend — Netlify
*Add new site → Import from Git* → Base directory: `frontend` (build `npm run build`, publish `dist` — `netlify.toml` da bor) → Environment variable: `VITE_API_URL=https://<backend-manzili>` → Deploy. So'ng Netlify manzilini backend'dagi `WEB_ORIGINS` ga qo'shing (Netlify preview uchun `WEB_ORIGIN_REGEX`).

## Tuzilma
```
backend/app
  main.py  config.py  database.py  models.py  schemas.py  texts.py  scheduler.py
  api/       users, packages, analytics, notifications, support
  services/  packages.py (biznes-mantiq), serialize.py
  bot/       instance, runner, access, keyboards, render, notify
    handlers/ admin.py, courier.py, customer.py
frontend/src
  pages/ Dashboard TrackPackage LiveMap MyPackages Analytics Notifications QRScanner SmartSupport Settings
  components/ Layout Timeline PackageCard ui
  lib/ api.js demo.js i18n.js utils.js      context/AppContext.jsx
```
