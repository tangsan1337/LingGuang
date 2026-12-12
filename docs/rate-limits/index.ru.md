# Лимиты запросов

XuanQiao (玄桥) реализует бакетные лимиты запросов Discord: запросы группируются в
бакеты по маршруту и главному параметру (канал, гильдия, вебхук, взаимодействие), а клиент
ждёт локально вместо получения ответов `429`.

## Как это работает

REST-клиент запрашивает у [`RESTBucketManager`](https://tangsan1337.github.io/XuanQiao/reference/impl/buckets/) бакет,
которому принадлежит маршрут, и ждёт его перед отправкой запроса. Состояние бакета берётся из
заголовков `X-RateLimit-*` Discord:

- `X-RateLimit-Bucket` — хэш бакета, который идентифицирует лимит;
- `X-RateLimit-Limit` — число запросов, разрешённых в текущем окне;
- `X-RateLimit-Remaining` — сколько запросов осталось в окне;
- `X-RateLimit-Reset-After` — секунды до сброса окна.

Неизвестные маршруты обрабатываются консервативно, пока Discord не сообщит клиенту их
настоящий бакет. Устаревшие бакеты собираются сборщиком мусора в фоне.

## Ответы `429`

Когда Discord всё же возвращает `429`, клиент читает `retry_after` и ждёт:

- глобальные лимиты приостанавливают весь клиент и логируются как ошибки;
- лимиты маршрута приостанавливают только этот бакет;
- ответ без `retry_after` (обычно блокировка Cloudflare) немедленно вызывает
  `HTTPResponseError`.

Если запрошенное ожидание дольше настроенного лимита, ожидание не выполняется, а вместо
него вызывается `RateLimitTooLongError`:

```python
import xuanqiao

try:
    await bot.rest.create_message(channel, "hello")
except xuanqiao.RateLimitTooLongError as exc:
    print(exc.retry_after, exc.route, exc.is_global)
```

## Настройка

| Опция | По умолчанию | Где |
| --- | --- | --- |
| `max_rate_limit` | `300.0` | `GatewayBot`, `RESTBot`, `RESTClientImpl` |
| `max_retries` | `3` | Повторы при ошибках соединения и `5xx` (максимум `5`) |

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN", max_rate_limit=60.0, max_retries=5)
```

Снижайте `max_rate_limit`, когда предпочитаете ошибку долгой задержке, например в
веб-запросе, который должен отвечать быстро. Повышение позволяет клиенту пережидать более
длинные лимиты Discord.

## Повторы и лимиты запросов

Лимиты запросов — это кооперативный троттлинг: клиент знает, сколько ждать, и ждёт перед
отправкой. Повторы происходят после сбоя:

- ответы `500`, `502`, `503` и `504`;
- ошибки соединения и таймауты.

Повторы ограничены `max_retries`, увеличивают задержку между попытками и никогда не
обходят лимиты запросов. Ответы `429` не считаются повторами; ими управляет менеджер
бакетов, а запрос повторно отправляется после ожидания.

## Переиспользуемые ограничители

[`xuanqiao.impl.rate_limits`](https://tangsan1337.github.io/XuanQiao/reference/impl/rate_limits/) содержит примитивы,
используемые REST-клиентом и лимитами параллелизма команд Arc:

| Класс | Поведение |
| --- | --- |
| `BurstRateLimiter` | Разрешает всплеск, затем ждёт пополнения токенов. |
| `WindowedBurstRateLimiter` | Версия на основе сброса, используется бакетами REST. |
| `ManualRateLimiter` | Троттлится и разблокируется вручную, для внешних лимитов. |
| `ExponentialBackOff` | Итератор, выдающий растущие задержки, с `reset()`. |

Они полезны, когда вы вызываете сторонний API в том же цикле событий и хотите
использовать общее поведение back-off:

```python
from xuanqiao.impl.rate_limits import WindowedBurstRateLimiter

limiter = WindowedBurstRateLimiter("my-api", period=1.0, max_rate=10)
await limiter.acquire()
await call_my_api()
```

О конвейере запросов см. [`xuanqiao.api.rest.TokenStrategy`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/) и
[REST](../rest/index.md).
