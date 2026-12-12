# Документация XuanQiao

XuanQiao (玄桥) — строго типизированный асинхронный фреймворк для Discord на Python.

- [Архитектура](architecture/overview.md) — как связаны ядро, система команд и голосовая
  подсистема.
- [Справочник API](api/index.md) — публичные точки входа.
- [Справочник API: модули](https://tangsan1337.github.io/XuanQiao/reference/api/rest/) — сгенерированный справочник по каждому
  публичному модулю, собранный из докстрингов.
- [Компоненты и модальные окна](components/index.md) — все билдеры Components V2,
  примеры сообщений и модальных окон, лимиты и автономный визуальный билдер.
- [REST](rest/index.md) — HTTP-клиент, авторизация, пагинация, ошибки, повторы и файлы.
- [Кэш](cache/index.md) — компоненты, настройки, представления и инвалидация кэша.
- [Лимиты запросов](rate-limits/index.md) — бакеты, обработка `429` и политика повторов.
- [Сервер взаимодействий](interactions/server.md) — приложения на REST, подписи и
  развёртывание.
- [Шлюз](gateway/index.md) — жизненный цикл шлюза, интенты, шардинг и события.
- [Голосовой шлюз](gateway/voice.md) — голосовой WebSocket v8, heartbeat и сигнализация DAVE.
- [Команды](commands/index.md) — слэш-команды, команды сообщений и пользователей, опции,
  хуки, плагины.
- [Голос](voice/index.md) — UDP/RTP, шифрование, аудиодвижок и DAVE.
- [Разработка](development/setup.md) — локальная установка, тестирование, проверка типов и
  CLI, включая [горячую перезагрузку](development/hot-reload.md).
- [Совместимость](compatibility/index.md) — покрытие Discord API и известные пробелы.
- [Контакты](contact.md) — автор, мейнтейнер и каналы поддержки.

Актуальная матрица возможностей находится в
[`API_COVERAGE.md`](https://github.com/tangsan1337/XuanQiao/blob/master/API_COVERAGE.md).

## Автор и мейнтейнер

**XuanQiao (玄桥)** создан и поддерживается **TangSan**.

- **Автор и мейнтейнер:** TangSan
- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

Полная политика поддержки и безопасности — в разделе [Контакты](contact.md).
