# Bufet Order Bot

Telegram-бот для сповіщень про статуси замовлень мережі піцерій Bufet (Харків). Опитує API Bufet і надсилає повідомлення про зміни статусу замовлень.

## Можливості

- Сповіщення про нові замовлення (з фото та складом)
- Оновлення статусу: готується → готове → видано
- Сповіщення про скасування
- Адаптивна частота опитування (30с для активних, 3хв для неактивних)

## Деплой на Railway

### Через GitHub

1. Створи репозиторій і запуш код
2. Зайди на [railway.app](https://railway.app) → New Project → Deploy from GitHub repo
3. Обери репозиторій
4. Додай змінну `TG_BOT_TOKEN` у Settings → Variables
5. Railway автоматично знайде `Procfile` і запустить worker

### Через Railway CLI

```bash
npm install -g @railway/cli
railway login
cd bufet-bot
railway init
railway variables set TG_BOT_TOKEN=your_token_here
railway up
```

## Як отримати cookie

1. Відкрий https://bufet-stage.ffsua.com/ у Chrome або Safari на комп'ютері
2. Увійди зі свого номера телефону (отримаєш SMS)
3. Відкрий DevTools: `F12` (Windows/Linux) або `Cmd+Option+I` (Mac)
4. Перейди на вкладку **Application** → **Cookies** → `bufet-stage.ffsua.com`
5. Знайди `bufet_session` — скопіюй значення (починається з `eyJpdiI6...`)
6. Знайди `XSRF-TOKEN` — скопіюй значення
7. Надішли боту:
   ```
   /set_cookie bufet_session=ТВОЄ_ЗНАЧЕННЯ xsrf_token=ТВОЄ_ЗНАЧЕННЯ
   ```

**Увага:** не відкривай мобільний додаток Bufet одночасно з браузером — це може скинути сесію.

## Як користуватись

| Команда | Опис |
|---------|------|
| `/start` | Привітання |
| `/login` | Інструкція з підключення |
| `/set_cookie` | Надіслати cookie |
| `/update_cookie` | Оновити cookie |
| `/status` | Показати активні замовлення |
| `/stop` | Видалити мої дані |
| `/help` | Довідка |

## Troubleshooting

### Сесія закінчилась

Бот повідомить: «Твоя сесія Bufet закінчилась». Потрібно:

1. Заново увійти на https://bufet-stage.ffsua.com/
2. Скопіювати нові cookie
3. Надіслати `/update_cookie bufet_session=... xsrf_token=...`

Сесія живе ~83 дні і поновлюється автоматично при кожному запиті бота.

### Бот не відповідає

- Перевір, що worker запущений на Railway (Deployments → Logs)
- Перевір, що `TG_BOT_TOKEN` правильний

## Локальний запуск

```bash
cd bufet-bot
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Відредагуй .env — встав свій TG_BOT_TOKEN
python main.py
```

## Обмеження та відмова від відповідальності

- Бот **неофіційний** і не пов'язаний з мережею Bufet
- Використовує неофіційний API, який може змінитись без попередження
- Cookie передаються вручну — бот не має доступу до логіну/паролю
- Бот не зберігає та не передає персональні дані третім сторонам
- Використовуйте на власний ризик
