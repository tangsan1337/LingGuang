# Настройка для разработки

## Требования

- Python 3.11–3.15
- libopus (опционально, для аудиотестов)
- libdave или davey (опционально, для интеграционных тестов DAVE)
- ffmpeg (опционально, для `FFmpegSource`)

## Установка

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -U pip
.venv/Scripts/python -m pip install -e ".[voice,dev]" pytest pytest-asyncio pytest-timeout pytest-cov pyright ruff
```

В Linux/macOS используйте `.venv/bin/python`.

Дополнение `dev` устанавливает `watchfiles` для горячей перезагрузки. Запускайте CLI
через `python -m xuanqiao`; см. [Интерфейс командной строки](cli.md).

## Документация

```bash
.venv/Scripts/python -m pip install -e ".[docs]"
.venv/Scripts/mkdocs build --strict
.venv/Scripts/mkdocs serve
```

Флаг `--strict` превращает битые внутренние ссылки, неизвестные страницы и отсутствующие
пункты навигации в ошибки. `tests/test_docs.py` проверяет те же ссылки без сборки сайта.

Справочник API в `docs/reference/` записывается скриптом `tools/gen_ref_pages.py` из хука
`on_pre_build` в `tools/docs_hooks.py` (сгенерированные файлы добавлены в `.gitignore` и
перезаписываются только при изменении модуля); список модулей берётся из
`tools/ref_pages.py` и обновляется автоматически при добавлении публичного модуля.
`mkdocs-literate-nav` превращает сгенерированный `SUMMARY.md` в раздел навигации, а
`mkdocstrings` отрисовывает докстринги. `tools/docs_hooks.py` лишь подавляет предупреждения
перекрёстных ссылок из унаследованных докстрингов.

Сайт собирается на трёх языках с помощью `mkdocs-static-i18n`: английский в `/`, русский в
`/ru/` и упрощённый китайский в `/zh/`. Перевод — это файл рядом с английской страницей с
суффиксом локали: `rest/index.md` превращается в `rest/index.ru.md` и `rest/index.zh.md`.
Блоки кода и адреса ссылок не переводятся — `tests/test_docs.py` падает, если перевод
изменил их. Справочник API существует только на английском, потому что собирается из
докстрингов, поэтому в локализованной навигации стоит ссылка на английский справочник.

## Проверки

```bash
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests examples
.venv/Scripts/ruff format --check xuanqiao tests examples
.venv/Scripts/pyright
.venv/Scripts/python -m slotscheck xuanqiao  # optional
```

Проект ориентирован на режим Pyright `strict`. Новые публичные API требуют полных
аннотаций и докстрингов.

## Локальный интеграционный бот

Репозиторий не отслеживает интеграционного бота. Если вы держите его локально в
`testbot/`, он игнорируется git и позволяет прогнать фреймворк сквозным образом:
слэш-команды Arc, события шлюза, кэш и голосовую подсистему. Его токен читается из
`testbot/.env`.

```bash
cp testbot/.env.example testbot/.env    # then set DISCORD_TOKEN
python -m pip install -r testbot/requirements.txt
python testbot/bot.py
```

## Структура проекта

```
xuanqiao/          core
xuanqiao/arc/      command framework
xuanqiao/alluka/   vendored DI
xuanqiao/voice/    voice subsystem
testbot/            local-only integration bot (gitignored)
examples/           runnable examples
tests/              unit tests
tools/              one-off migration scripts
docs/               documentation
```

## Добавление эндпоинта Discord

1. Сверьте эндпоинт и payload с официальной документацией Discord API.
2. Добавьте маршрут в `xuanqiao/internal/routes.py`.
3. Добавьте абстрактный метод и документацию в `xuanqiao/api/rest.py`.
4. Реализуйте его в `xuanqiao/impl/rest.py`.
5. Добавьте или обновите модели и десериализатор в entity-factory.
6. Добавьте тесты на построение payload и десериализацию.
7. Обновите `API_COVERAGE.md`, указав статус исходников и тестов.

## Добавление события

1. Добавьте неизменяемый класс события в соответствующий `xuanqiao/events/*.py`.
2. Добавьте `deserialize_*` в `impl/event_factory.py` (и абстрактный интерфейс, если он
   входит в публичный API фабрики).
3. Добавьте обработчик `on_*` в `impl/event_manager.py` с правильным компонентом кэша и
   фильтром интентов.
4. Экспортируйте класс из `xuanqiao/events/__init__.py` (и из пакета верхнего уровня).
5. Добавьте тесты и обновите матрицу покрытия.

## Скрипт миграции

`tools/bootstrap_rename.py` документирует механическое переименование Hikari/Arc →
XuanQiao. Он не входит в рантайм и не требует повторного запуска.

## Мейнтейнер проекта

**XuanQiao (玄桥)** создан и поддерживается **TangSan**.

- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

Поддержка и сообщения об уязвимостях — в разделе [Контакты](../contact.md).
