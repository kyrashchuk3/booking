# booking-core

Правила бронювання без бази, HTTP і сторонніх залежностей. Усе зовнішнє передається в конструктор:

```python
from booking_core import Actor, BookingService

service = BookingService(store=my_store, catalog=my_catalog)
booking = service.create(Actor("member", is_admin=False), "a101", start, end)
```

- `BookingStore`: де зберігаються бронювання. Має сам гарантувати, що `add_if_free` не створить накладку.
- `ResourceCatalog`: що відомо про ресурси.
- `now` і `new_id`: годинник і генератор ID, у тестах їх можна підмінити.

Контракт описано типами в `ports.py`. Пакет містить `py.typed`, тому mypy перевіряє реалізації.
