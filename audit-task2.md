
# Мій аудит: завдання 2

## Логи одного запиту за ID бізнес-процесу

Запит:

```text
curl.exe -s -H "X-User-Id: member" -H "X-Process-Id: audit-0001" http://127.0.0.1:8000/bookings/mine
Select-String "audit-0001" server.log
```

Вивід:

```text
server.log:13: INFO process=audit-0001 запит GET /bookings/mine
server.log:14: INFO process=audit-0001 sql SELECT users.id, users.name, users.role FROM users WHERE users.id = ...
server.log:16: INFO process=audit-0001 users.get: транзакцію завершено
server.log:17: INFO process=audit-0001 users.get: знайдено
server.log:18: INFO process=audit-0001 sql SELECT bookings.id, bookings.resource_id, bookings.user_id, ...
server.log:20: INFO process=audit-0001 bookings.list_for_user: транзакцію завершено
server.log:21: INFO process=audit-0001 bookings.list_for_user: рядків 2
server.log:22: INFO process=audit-0001 sql SELECT resources.id, resources.name, resources.is_active FROM resources ...
server.log:24: INFO process=audit-0001 resources.get_many: транзакцію завершено
server.log:25: INFO process=audit-0001 resources.get_many: рядків 1
server.log:27: INFO process=audit-0001 відповідь 200 за 64.2 мс, база 19.4 мс, запитів 3
```

Що я тут бачу:
Я тут бачу як системп обробляє запит GET /bookings/mine, система отримала запит на перегляд бронювання користувача , знаходить в табці юсер користувача , потів отримує бронювання в таблиці букінг знаходить кабінети в ресурсах усі операції гуд завершились 
## Перевірка критеріїв зі spec-task2.md

- КП-1: я спробував забронювати на час який вже зайнятий .Програма видала помилку 409 .
- КП-2: тут я спробував підтвердити заявку від імені студента.програма дала код 403
- КП-3: я зупинив контейнер бази даних і виконав запит на отримання списку кабінетів .Прога видала код 503
- КП-4: двічі відправив однаковий запит на бронювання з ключем `test-key-01` в обох випадках система повернули одинаковий айді бронювання
- КП-5: коли я двічі використав ключ але змінив час бронювання програма повернула 409
- КП-6: 201 ключ можна використовувати знову

## Розбіжності, які я знайшов сам

1. не збігаєьться немає місткості та характеристики аудиторій
2. у мене немає запиту для повторного відкриття кабінету
3. база даних не доступна у тех завданні також доступно спробувати знов
