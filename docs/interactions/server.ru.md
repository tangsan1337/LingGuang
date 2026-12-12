# Сервер взаимодействий

Приложения на основе REST получают взаимодействия как HTTPS-запросы `POST` от Discord, а
не через шлюз. XuanQiao (玄桥) поставляет реализацию на базе `aiohttp`, которая проверяет
каждый запрос и передаёт его типизированным слушателям.

Установите extra-пакет сервера для проверки подписи Ed25519:

```bash
pip install "xuanqiao[server]"
```

## Запуск REST-бота

```python
import xuanqiao

bot = xuanqiao.RESTBot("TOKEN")
bot.run()
```

`RESTBot` расширяет
[`xuanqiao.api.interaction_server.InteractionServer`](https://tangsan1337.github.io/XuanQiao/reference/api/interaction_server/):
он предоставляет `start`, `run`, `join`, `close`, `on_interaction`, `get_listener` и
`set_listener`. Реализация по умолчанию —
[`xuanqiao.impl.interaction_server.InteractionServer`](https://tangsan1337.github.io/XuanQiao/reference/impl/interaction_server/).

`run()` запускает сервер, блокируется до его закрытия, а затем останавливает его. Для
большего контроля используйте корутинную форму:

```python
import asyncio

import xuanqiao


async def main() -> None:
    bot = xuanqiao.RESTBot("TOKEN")
    await bot.start(host="0.0.0.0", port=8080)
    await bot.join()


asyncio.run(main())
```

`start` принимает обычные параметры сервера `aiohttp`: `host` (один хост или
последовательность), `port`, `backlog`, `reuse_address`, `reuse_port`, существующий
`socket`, `ssl_context` для HTTPS и `shutdown_timeout` для корректной остановки. `host`,
`port` и `path` необязательны; передайте `path`, чтобы вместо этого слушать Unix-сокет.

## Проверка запросов

Discord подписывает каждый запрос. Сервер проверяет заголовки `X-Signature-Ed25519` и
`X-Signature-Timestamp` по открытому ключу приложения и отвечает `401`, если подпись
недействительна.

Открытый ключ передаётся боту в hex-виде или, если он опущен, загружается из Discord по
REST при запуске:

```python
bot = xuanqiao.RESTBot("TOKEN", public_key="a1b2c3...")
```

Загрузка выполняется лениво при старте сервера, поэтому токен бота должен быть
действителен и иметь доступ к приложению. Передавайте ключ явно при работе за прокси или
когда токен обновляется через `TokenStrategy`.

## Слушатели

Слушатели регистрируются для каждого типа взаимодействия. Слушатель получает разобранное
взаимодействие и возвращает билдер ответа:

```python
import xuanqiao

bot = xuanqiao.RESTBot("TOKEN")


async def on_command(interaction: xuanqiao.CommandInteraction) -> xuanqiao.api.InteractionMessageBuilder:
    return interaction.build_response().set_content("pong")


bot.set_listener(xuanqiao.CommandInteraction, on_command, replace=True)
```

Сервер передаёт `CommandInteraction`, `AutocompleteInteraction`, `ComponentInteraction` и
`ModalInteraction`. Взаимодействие без зарегистрированного слушателя подтверждается кодом
`501`; неизвестный тип взаимодействия игнорируется. Если слушатель возвращает `None`,
сервер отвечает `204`.

В Arc вы не регистрируете слушателей самостоятельно: `arc.RESTClient(bot)` устанавливает
собственные слушатели для команд и автодополнения, а затем маршрутизирует их через
фреймворк команд. См. [Команды](../commands/index.md).

## Развёртывание

Discord требует публичный HTTPS-эндпоинт, поэтому запускайте сервер за обратным прокси
(nginx, Caddy, Cloudflare Tunnel) или передайте `ssl_context` напрямую:

```python
import ssl

context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
context.load_cert_chain("fullchain.pem", "privkey.pem")
await bot.start(host="0.0.0.0", port=8443, ssl_context=context)
```

Прокси должен передавать тело запроса без изменений и сохранять оба заголовка подписи.
Эндпоинт взаимодействий всегда `/`; настройте путь прокси соответствующим образом.

Укажите эндпоинт в Discord Developer Portal в разделе **Interactions Endpoint URL**.
Discord проверяет его, отправляя `PING`, на который сервер отвечает автоматически.

## Работоспособность и остановка

Сервер хранит внутреннее событие закрытия. `await bot.close()` перестаёт принимать
соединения, ждёт до `shutdown_timeout` текущие запросы и выполняет callback-и остановки
бота. `await bot.join()` ждёт, пока это произойдёт, а `bot.is_alive` сообщает текущее
состояние, что удобно для оркестраторов.
