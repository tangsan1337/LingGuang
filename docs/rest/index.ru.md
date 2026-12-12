# REST

XuanQiao (玄桥) реализует Discord HTTP API v10. Запросы учитывают лимиты запросов,
повторяются при временных сбоях и десериализуются в те же модели, которые возвращает шлюз.

REST-клиент бота доступен как `bot.rest`:

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN")
me = await bot.rest.fetch_my_user()
```

В Arc используйте `client.app.rest` (клиент шлюза проксирует `client.cache`, а не `rest`):

```python
from xuanqiao import arc

client = arc.GatewayClient(bot)
me = await client.app.rest.fetch_my_user()
```

Интерфейс — [`xuanqiao.api.rest.RESTClient`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/); реализация по
умолчанию — [`xuanqiao.impl.rest.RESTClientImpl`](https://tangsan1337.github.io/XuanQiao/reference/impl/rest/).

## Аутентификация по токену

`GatewayBot` и `RESTBot` принимают либо токен бота, либо `TokenStrategy`:

```python
import xuanqiao
from xuanqiao.impl.rest import ClientCredentialsStrategy

strategy = ClientCredentialsStrategy(
    client_id=123456789012345678,
    client_secret="...",
    scopes=["applications.commands.update"],
)
bot = xuanqiao.RESTBot(strategy)
```

Стратегия отвечает за получение токена, его обновление до истечения срока действия и
инвалидацию после `401`. Для собственных сценариев реализуйте
[`xuanqiao.api.rest.TokenStrategy`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/).

## Пагинация

Эндпоинты, которые могут возвращать много объектов, возвращают
[`LazyIterator`](https://tangsan1337.github.io/XuanQiao/reference/iterators/) вместо корутины. Ничего не загружается, пока вы
не начнёте итерацию, а дополнительные страницы запрашиваются по мере необходимости:

```python
async for message in bot.rest.fetch_messages(channel):
    print(message.content)

# Chain transformations, then collect everything into a list:
authors = await (
    bot.rest.fetch_messages(channel)
    .map(lambda message: message.author)
    .filter(lambda author: not author.is_bot)
    .limit(100)
    .collect()
)
```

`fetch_pins`, `fetch_reactions_for_emoji` и `fetch_my_guilds` работают так же. Итераторы
одноразовые; чтобы начать заново, вызовите метод ещё раз.

## Ошибки

Каждый ответ с кодом, отличным от 2xx, вызывает подкласс
[`xuanqiao.errors.HTTPResponseError`](https://tangsan1337.github.io/XuanQiao/reference/errors/) с полями `url`, `status`,
`headers`, `raw_body`, `message` и `code` из Discord:

| Статус | Исключение |
| --- | --- |
| `400` | `BadRequestError` |
| `401` | `UnauthorizedError` |
| `403` | `ForbiddenError` |
| `404` | `NotFoundError` |
| `5xx` | `InternalServerError` |

Ответы с ожиданием лимита запросов дольше `max_rate_limit` вызывают
`RateLimitTooLongError` ещё до ожидания. См. [Лимиты запросов](../rate-limits/index.md).

```python
import xuanqiao

try:
    await bot.rest.fetch_channel(123)
except xuanqiao.NotFoundError:
    ...
```

## Повторы

`max_retries` (по умолчанию `3`, максимум `5`) определяет, сколько раз запрос повторяется
после ошибки соединения или ответа `500`, `502`, `503` или `504`. Повторы используют
HTTP-настройки клиента и увеличивают задержку между попытками; запросы с лимитами
обрабатываются отдельно менеджером бакетов.

```python
bot = xuanqiao.GatewayBot("TOKEN", max_retries=5, max_rate_limit=60.0)
```

## Вложения

Исходящие файлы описываются через [`xuanqiao.files`](https://tangsan1337.github.io/XuanQiao/reference/files/):

```python
import xuanqiao

await bot.rest.create_message(
    channel,
    "Report attached",
    attachment=xuanqiao.File("report.csv"),
)
```

`File` читает с диска, `URL` скачивает веб-ресурс, а `Bytes` оборачивает буфер в памяти.
Все они реализуют `Resource`, поэтому их можно передавать везде, где метод REST ожидает
вложение.

## Настройки

Поведение HTTP настраивается через
[`xuanqiao.impl.config.HTTPSettings`](https://tangsan1337.github.io/XuanQiao/reference/impl/config/) и
[`xuanqiao.impl.config.ProxySettings`](https://tangsan1337.github.io/XuanQiao/reference/impl/config/):

```python
import xuanqiao
from xuanqiao.impl import config

bot = xuanqiao.GatewayBot(
    "TOKEN",
    http_settings=config.HTTPSettings(timeouts=config.HTTPTimeoutSettings(total=30.0)),
    proxy_settings=config.ProxySettings(url="http://127.0.0.1:8080"),
)
```
