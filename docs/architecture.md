# Структура застосунку

> Підготував AI. Студент звіряє зі своїми spec.

## Модулі

```mermaid
flowchart TD
    main["main: збирання застосунку"] --> middleware["middleware: контекст і помилки"]
    middleware --> bookings["bookings: бронювання"]
    bookings --> resources["resources: ресурси"]
    bookings --> settings["settings: робочі години"]
    settings --> users
    resources --> users["users: користувачі та ролі"]
    users --> core["core: контекст, база, логер"]
    core --> library["booking-core: правила бронювання"]
```

Модуль може використовувати будь-який нижчий шар, але не вищий. Бібліотека `booking-core` не знає про жоден модуль застосунку.

## Рівні всередині модуля

| Рівень | Знає про | Не знає про |
| --- | --- | --- |
| `router` | HTTP, формат запиту й відповіді | SQL, репозиторії |
| `service` | Бізнес-операції та доступи | HTTP, SQL, транзакції |
| `repository` | SQL і транзакції | HTTP, права |

У `bookings` рівень `service` винесено в бібліотеку `packages/booking-core`. `main.py` передає їй дві реалізації: `SqlBookingStore` (база) і `resources.service` (каталог ресурсів).

Межі перевіряє import-linter на кожному коміті.

## Контекст запиту

`ProcessMiddleware` створює контекст із ID процесу та базою, `authenticate` додає ініціатора. Код читає їх через `current_context()`, тому довгих списків параметрів немає. Те саме middleware є єдиним глобальним обробником помилок.

## Дані

```mermaid
erDiagram
    USER ||--o{ BOOKING : "створює"
    RESOURCE ||--o{ BOOKING : "має"
    USER {
        string id PK
        string name
        enum role "member, admin"
    }
    RESOURCE {
        string id PK
        string name UK
        bool is_active
    }
    BOOKING {
        string id PK
        string resource_id FK
        string user_id FK
        datetime starts_at "UTC"
        datetime ends_at "UTC"
        enum status "active, cancelled"
        datetime created_at "UTC"
        string idempotency_key "унікальний для користувача"
    }
```

## Як змінюються дані

| Сценарій | Перевірки | Зміна |
| --- | --- | --- |
| Створити бронювання | Час правильний і не минув; ресурс активний; накладок немає | Новий рядок `BOOKING` зі статусом `active` |
| Повторити створення з тим самим ключем | Дані запиту ті самі | Нічого, повертається перше бронювання |
| Скасувати бронювання | Це власник або адміністратор | `status` стає `cancelled`, час звільняється |
| Вивести ресурс | Це адміністратор | `is_active` стає `false`, наявні бронювання лишаються |

Проміжок не включає кінець: 10:00–11:00 і 11:00–12:00 не перетинаються.

## Чого зараз немає

- **Входу з паролем.** Система довіряє заголовку `X-User-Id`, тому справжніх даних у ній бути не повинно.
