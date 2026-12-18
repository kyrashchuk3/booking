#!/bin/sh
# Однаковий старт на staging і prod. Трафік іде на нову версію лише після /health.
set -e

# 1. Структура: швидко, з таймаутом на блокування. Помилка зупиняє деплой.
python -m booking_app.migrate

# 2. Демонстраційні користувачі: лише там, де це ввімкнено.
if [ "$SEED_DEMO" = "1" ]; then
  python -m booking_app.seed
fi

# 3. Індекси: у фоні й без блокування, тому старт на них не чекає.
python -m booking_app.maintenance &

# 4. exec передає сигнал зупинки серверу, і він завершує поточні запити.
exec uvicorn booking_app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --no-access-log
