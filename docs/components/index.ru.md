# Компоненты и модальные окна

XuanQiao (玄桥) реализует полный набор Components V2, описанный в документации Discord:
все 19 типов компонентов, компоненты сообщений, компоненты модальных окон и структуры
ответов на взаимодействия, которые используются, когда Discord возвращает приложению
отправленные пользователем значения.

Компоненты сообщений собираются билдерами из `xuanqiao.impl` и отправляются с флагом
`xq.MessageFlag.IS_COMPONENTS_V2`. Компоненты модальных окон передаются в
`ctx.respond_with_modal(...)` или `interaction.create_modal_response(...)`.

Соберите сообщения и модальные окна Components V2 прямо в браузере, посмотрите
живое превью Discord и скопируйте готовый payload — без установки, всё работает локально:

[Открыть Components Builder](https://tangsan1337.github.io/XuanQiao/components/components_builder.html){ .md-button .md-button--primary }

## Пример сообщения

```python
import xuanqiao as xq


def showcase() -> list[xq.api.ComponentBuilder]:
    image = xq.impl.MediaGalleryItemBuilder(
        media="https://cdn.discordapp.com/embed/avatars/0.png",
        description="XuanQiao",
    )

    section = (
        xq.impl.SectionComponentBuilder(
            components=[
                xq.impl.TextDisplayComponentBuilder(
                    content="## Section\nSections pair **text** with an accessory."
                )
            ],
            accessory=xq.impl.InteractiveButtonBuilder(
                style=xq.ButtonStyle.PRIMARY,
                custom_id="section:click",
                label="Click me",
            ),
        )
    )

    buttons = (
        xq.impl.MessageActionRowBuilder()
        .add_interactive_button(xq.ButtonStyle.PRIMARY, "primary", label="Primary", emoji="🚀")
        .add_interactive_button(xq.ButtonStyle.SECONDARY, "secondary", label="Secondary")
        .add_interactive_button(xq.ButtonStyle.SUCCESS, "success", label="Success", emoji="✅")
        .add_interactive_button(xq.ButtonStyle.DANGER, "danger", label="Danger")
        .add_link_button("https://discord.com/developers/docs", label="Docs")
    )

    select = (
        xq.impl.MessageActionRowBuilder()
        .add_channel_menu("channel", placeholder="Pick a channel", channel_types=[xq.ChannelType.GUILD_TEXT])
    )

    container = xq.impl.ContainerComponentBuilder(
        accent_color=xq.Color(0x5865F2),
        components=[
            xq.impl.TextDisplayComponentBuilder(content="# XuanQiao Components V2"),
            xq.impl.SeparatorComponentBuilder(divider=True, spacing=xq.SpacingType.SMALL),
            section,
            buttons,
            select,
            xq.impl.MediaGalleryComponentBuilder(items=[image]),
            xq.impl.SeparatorComponentBuilder(divider=False, spacing=xq.SpacingType.LARGE),
            xq.impl.TextDisplayComponentBuilder(content="||Spoiler text|| and `inline code`."),
        ],
    )

    return [container]


await ctx.respond(components=showcase(), flags=xq.MessageFlag.IS_COMPONENTS_V2)
```

## Пример модального окна

```python
import xuanqiao as xq


def feedback_modal() -> list[xq.api.ComponentBuilder]:
    return [
        xq.impl.TextDisplayComponentBuilder(content="Tell us what you think."),
        xq.impl.LabelComponentBuilder(
            label="Your name",
            description="1 to 80 characters.",
            component=xq.impl.TextInputBuilder(
                custom_id="name",
                label="Your name",  # stripped by the library inside a Label
                min_length=1,
                max_length=80,
            ),
        ),
        xq.impl.LabelComponentBuilder(
            label="Class",
            component=(
                xq.impl.RadioGroupComponentBuilder(custom_id="class")
                .add_option("Warrior", "warrior")
                .add_option("Rogue", "rogue")
                .add_option("Wizard", "wizard", description="Nerd", is_default=True)
            ),
        ),
        xq.impl.LabelComponentBuilder(
            label="Schedule",
            description="Pick one to three days.",
            component=(
                xq.impl.CheckboxGroupComponentBuilder(custom_id="days", min_values=1, max_values=3)
                .add_option("Monday", "mon")
                .add_option("Tuesday", "tue")
                .add_option("Wednesday", "wed", is_default=True)
            ),
        ),
        xq.impl.LabelComponentBuilder(
            label="Attachments",
            component=xq.impl.FileUploadComponentBuilder(
                custom_id="files", min_values=0, max_values=3, required=False, file_types=["image", ".pdf"]
            ),
        ),
    ]


await ctx.respond_with_modal("Feedback", "feedback_modal", components=feedback_modal())
```

Discord допускает не более **5 компонентов верхнего уровня** в модальном окне. Разбейте
большую форму на несколько модальных окон; каждому модальному окну нужен собственный
`custom_id`.

## Справочник компонентов

| Тип | Билдер | Доступен в |
|---|---|---|
| 1 Строка действий | `xq.impl.MessageActionRowBuilder`, `xq.impl.ModalActionRowBuilder` | Сообщение, модальное окно (устаревшее) |
| 2 Кнопка | `xq.impl.InteractiveButtonBuilder`, `LinkButtonBuilder`, `PremiumButtonBuilder` | Сообщение |
| 3 Строковое меню выбора | `xq.impl.TextSelectMenuBuilder` | Сообщение, модальное окно |
| 4 Текстовое поле | `xq.impl.TextInputBuilder` | Модальное окно |
| 5 Выбор пользователя | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.USER_SELECT_MENU, ...)` | Сообщение, модальное окно |
| 6 Выбор роли | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.ROLE_SELECT_MENU, ...)` | Сообщение, модальное окно |
| 7 Выбор упоминаемого | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.MENTIONABLE_SELECT_MENU, ...)` | Сообщение, модальное окно |
| 8 Выбор канала | `xq.impl.ChannelSelectMenuBuilder` | Сообщение, модальное окно |
| 9 Секция | `xq.impl.SectionComponentBuilder` | Сообщение |
| 10 Отображение текста | `xq.impl.TextDisplayComponentBuilder` | Сообщение, модальное окно |
| 11 Миниатюра | `xq.impl.ThumbnailComponentBuilder` | Сообщение (аксессуар секции) |
| 12 Галерея медиа | `xq.impl.MediaGalleryComponentBuilder` | Сообщение |
| 13 Файл | `xq.impl.FileComponentBuilder` | Сообщение |
| 14 Разделитель | `xq.impl.SeparatorComponentBuilder` | Сообщение |
| 17 Контейнер | `xq.impl.ContainerComponentBuilder` | Сообщение |
| 18 Метка | `xq.impl.LabelComponentBuilder` | Модальное окно |
| 19 Загрузка файла | `xq.impl.FileUploadComponentBuilder` | Модальное окно |
| 21 Группа радиокнопок | `xq.impl.RadioGroupComponentBuilder` | Модальное окно |
| 22 Группа флажков | `xq.impl.CheckboxGroupComponentBuilder` | Модальное окно |
| 23 Флажок | `xq.impl.CheckboxComponentBuilder` | Модальное окно |

### Кнопки

```python
row = xq.impl.MessageActionRowBuilder()
row.add_interactive_button(xq.ButtonStyle.PRIMARY, "click", label="Click", emoji="🚀")
row.add_link_button("https://example.com", label="Open")
row.add_premium_button(123456789012345678)  # requires a real SKU
```

Премиальная кнопка должна содержать только `sku_id`; у неё не может быть label, emoji,
`custom_id` или URL.

### Меню выбора

```python
text = (
    xq.impl.TextSelectMenuBuilder(custom_id="colour", placeholder="Pick a colour", min_values=1, max_values=2)
    .add_option("Red", "red", description="Warm")
    .add_option("Blue", "blue", is_default=True)
)

users = xq.impl.SelectMenuBuilder(
    type=xq.ComponentType.USER_SELECT_MENU,
    custom_id="users",
    default_values=[xq.SelectDefaultValue(id=123456789012345678, type=xq.SelectDefaultValueType.USER)],
)

row = xq.impl.MessageActionRowBuilder().add_component(users)
```

`required` и `default_values` также поддерживаются в модальных окнах. Discord не
разрешает отключённое меню выбора внутри модального окна.

### Разметка и содержимое

```python
container = xq.impl.ContainerComponentBuilder(
    accent_color=xq.Color(0x57F287),
    spoiler=False,
    components=[
        xq.impl.TextDisplayComponentBuilder(content="**Markdown** is supported."),
        xq.impl.SeparatorComponentBuilder(divider=True, spacing=xq.SpacingType.SMALL),
        xq.impl.SectionComponentBuilder(
            components=[xq.impl.TextDisplayComponentBuilder(content="A section.")],
            accessory=xq.impl.ThumbnailComponentBuilder(
                media="https://cdn.discordapp.com/embed/avatars/0.png",
                description="Thumbnail",
                spoiler=True,
            ),
        ),
        xq.impl.MediaGalleryComponentBuilder(
            items=[
                xq.impl.MediaGalleryItemBuilder(media="https://example.com/one.png", spoiler=False),
                xq.impl.MediaGalleryItemBuilder(media="https://example.com/two.png", description="Two"),
            ]
        ),
        xq.impl.FileComponentBuilder(file="attachment://report.pdf", spoiler=True),
    ],
)
```

## Полученные компоненты

Входящие компоненты сообщений десериализуются в
`xuanqiao.components.MessageComponentTypesT`/`TopLevelComponentTypesT` и доступны в
`event.message.components`. Данные, отправленные из модального окна, десериализуются в
`xuanqiao.components.ModalTopLevelComponentTypesT` и доступны в
`interaction.components`:

```python
for top_level in interaction.components:
    if isinstance(top_level, xq.LabelComponent):
        component = top_level.component
        if isinstance(component, xq.TextInputComponent):
            print(component.custom_id, component.value)
        elif isinstance(component, xq.SelectMenuComponent):
            print(component.custom_id, component.values)
        elif isinstance(component, xq.FileUploadComponent):
            print(component.custom_id, component.values)  # attachment IDs in resolved data
        elif isinstance(component, xq.RadioGroupComponent):
            print(component.custom_id, component.value)
        elif isinstance(component, xq.CheckboxGroupComponent):
            print(component.custom_id, component.values)
        elif isinstance(component, xq.CheckboxComponent):
            print(component.custom_id, component.value)
```

Компонент `TextDisplayComponent` верхнего уровня, полученный из модального окна, имеет
`content=None`: Discord возвращает только его `type` и `id`.

Значения загрузки файлов — это идентификаторы вложений; сами вложения находятся в
`interaction.resolved.attachments`.

## Лимиты и проверка

| Элемент | Лимит |
|---|---|
| Компоненты в сообщении | 40 |
| Кнопки и меню выбора в строке действий | 5, не более одного меню выбора в строке |
| Компоненты верхнего уровня в модальном окне | 5 |
| Текст метки | 45 символов |
| Описание метки | 100 символов |
| Длина текстового поля | 0–4000; `min_length <= max_length` |
| Содержимое отображения текста | 4000 символов |
| Опции меню выбора | 1–25 |
| Файлы загрузки | 0–10; `min_values <= max_values` |
| Опции группы радиокнопок | 2–10 |
| Опции группы флажков | 1–10 |
| Элементы галереи медиа | 1–10 |
| `default_values` меню выбора | не более 25 |

Билдеры не вызывают исключений при нарушении каждого лимита Discord; проверяйте
пользовательский контент перед отправкой. Встроенный
[Components Builder](https://tangsan1337.github.io/XuanQiao/components/components_builder.html) интерактивно проверяет эти лимиты и
генерирует как JSON payload, так и Python-код XuanQiao.

## Интерактивный билдер

[`docs/components/components_builder.html`](https://tangsan1337.github.io/XuanQiao/components/components_builder.html) — самодостаточная
страница (HTML + CSS + JavaScript, без сервера и внешних зависимостей). Откройте её
напрямую в браузере:

- переключение между payload **сообщения** и **модального окна**;
- добавление, редактирование, изменение порядка и удаление компонентов;
- копирование или скачивание JSON payload;
- копирование сгенерированного кода билдеров XuanQiao;
- проверка лимитов Discord перед отправкой.
