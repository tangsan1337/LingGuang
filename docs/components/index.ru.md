# Компоненты и модальные окна

XuanQiao (玄桥) реализует полный набор Components V2, описанный в документации Discord:
все 23 типа компонентов, компоненты сообщений, компоненты модальных окон и структуры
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

    overflow = xq.impl.OverflowMenuComponentBuilder(
        groups=[
            xq.impl.OverflowMenuGroupBuilder(
                label="Additional actions",
                components=[
                    xq.impl.InteractiveMenuActionItemBuilder(
                        style=xq.MenuActionItemStyle.DEFAULT,
                        custom_id="action:kick",
                        label="Kick",
                        description="Remove from the server",
                    ),
                    xq.impl.InteractiveMenuActionItemBuilder(
                        style=xq.MenuActionItemStyle.DANGER,
                        custom_id="action:ban",
                        label="Ban",
                        description="Irreversible action",
                    ),
                ],
            ),
            xq.impl.OverflowMenuGroupBuilder(
                components=[
                    xq.impl.LinkMenuActionItemBuilder(
                        label="Docs",
                        url="https://discord.com/developers/docs",
                    ),
                ],
            ),
        ]
    )

    buttons = (
        xq.impl.MessageActionRowBuilder()
        .add_interactive_button(xq.ButtonStyle.PRIMARY, "primary", label="Primary", emoji="🚀")
        .add_interactive_button(xq.ButtonStyle.SECONDARY, "secondary", label="Secondary")
        .add_interactive_button(xq.ButtonStyle.SUCCESS, "success", label="Success", emoji="✅")
        .add_interactive_button(xq.ButtonStyle.DANGER, "danger", label="Danger")
        .add_component(overflow)
    )

    select = (
        xq.impl.MessageActionRowBuilder()
        .add_channel_menu("channel", placeholder="Pick a channel", channel_types=[xq.ChannelType.GUILD_TEXT])
    )

    collapsible = xq.impl.CollapsibleComponentBuilder(
        items=[
            xq.impl.CollapsibleItemBuilder(
                label="Release notes",
                description="Expand to read what changed",
                expanded=True,
                components=[
                    xq.impl.TextDisplayComponentBuilder(
                        content="Added **Overflow Menus** and **Collapsibles**."
                    ),
                ],
            ),
        ]
    )

    container = xq.impl.ContainerComponentBuilder(
        accent_color=xq.Color(0x5865F2),
        components=[
            xq.impl.TextDisplayComponentBuilder(content="# XuanQiao Components V2"),
            xq.impl.SeparatorComponentBuilder(divider=True, spacing=xq.SpacingType.SMALL),
            section,
            buttons,
            select,
            collapsible,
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
            label="Accent color",
            description="Pick a color for your profile card.",
            component=xq.impl.ColorPickerComponentBuilder(
                custom_id="accent_color",
                required=True,
                default=0x5865F2,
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
| 24 Сворачиваемая группа | `xq.impl.CollapsibleComponentBuilder`, `xq.impl.CollapsibleItemBuilder` | Сообщение (верхний уровень или контейнер) |
| 25 Меню «ещё» | `xq.impl.OverflowMenuComponentBuilder`, `xq.impl.OverflowMenuGroupBuilder` | Сообщение (строка действий или аксессуар секции) |
| 26 Пункт меню | `xq.impl.InteractiveMenuActionItemBuilder`, `xq.impl.LinkMenuActionItemBuilder` | Группа меню «ещё» |
| 28 Выбор цвета | `xq.impl.ColorPickerComponentBuilder` | Модальное окно (внутри метки) |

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
                size=xq.ThumbnailSize.LARGE,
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

### Меню «ещё» (Overflow Menu)

Меню «ещё» — это кнопка «⋯», открывающая до 8 сгруппированных пунктов действий
(1–8 групп). Его можно разместить в строке действий вместе с кнопками (до пяти
элементов суммарно) или как аксессуар секции; требуется `IS_COMPONENTS_V2`.
Нажатие на обычный пункт отправляет взаимодействие компонента с
`component_type=MENU_ACTION_ITEM`; пункты-ссылки открывают URL и не отправляют
взаимодействие.

```python
menu = xq.impl.OverflowMenuComponentBuilder(
    groups=[
        xq.impl.OverflowMenuGroupBuilder(
            label="Moderation",
            components=[
                xq.impl.InteractiveMenuActionItemBuilder(
                    style=xq.MenuActionItemStyle.DEFAULT,
                    custom_id="warn",
                    label="Warn",
                    description="Send a warning",
                ),
                xq.impl.InteractiveMenuActionItemBuilder(
                    style=xq.MenuActionItemStyle.DANGER,
                    custom_id="ban",
                    label="Ban",
                ),
            ],
        ),
        xq.impl.OverflowMenuGroupBuilder(
            components=[
                xq.impl.LinkMenuActionItemBuilder(label="Docs", url="https://discord.com/developers/docs"),
            ],
        ),
    ]
)

row = xq.impl.MessageActionRowBuilder().add_component(menu)
```

Также можно собирать меню пошагово через
`OverflowMenuComponentBuilder.add_group(...)` и
`OverflowMenuGroupBuilder.add_interactive_item(...)` /
`add_link_item(...)`.

### Сворачиваемые группы (Collapsible)

Collapsible группирует компоненты в 1–10 элементов, которые пользователи могут
раскрывать и сворачивать на клиенте. Раскрытие не отправляет взаимодействие
приложению. Его можно разместить на верхнем уровне или внутри контейнера, но не
внутри другого Collapsible; требуется `IS_COMPONENTS_V2`. Collapsible и
компоненты внутри его элементов учитываются в лимите 40 компонентов сообщения, а
сами элементы — нет.

```python
collapsible = xq.impl.CollapsibleComponentBuilder(
    items=[
        xq.impl.CollapsibleItemBuilder(
            label="Release notes",
            description="Expand to read what changed",
            expanded=True,
            components=[
                xq.impl.TextDisplayComponentBuilder(content="Added **Collapsibles**."),
            ],
        ),
    ]
)
```

### Выбор цвета (Color Picker)

Color Picker — это поле модального окна, которое должно находиться внутри метки
(Label). Discord возвращает выбранный цвет целым числом RGB от `0x000000` до
`0xFFFFFF`; прозрачность не поддерживается.

```python
label = xq.impl.LabelComponentBuilder(
    label="Accent color",
    component=xq.impl.ColorPickerComponentBuilder(
        custom_id="accent_color",
        required=False,
        default=0x5865F2,
    ),
)
```

### Размеры миниатюр

Миниатюры принимают `size=xq.ThumbnailSize.<VALUE>` (или целое число `0`–`4`):
`LARGE_RESPONSIVE` (по умолчанию), `LARGE`, `MEDIUM_RESPONSIVE`, `MEDIUM` и
`SMALL`.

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
        elif isinstance(component, xq.ColorPickerComponent):
            print(component.custom_id, component.value)  # RGB integer or None
```

Сообщения также могут содержать `CollapsibleComponent` (с `CollapsibleItem`) и
`OverflowMenuComponent` (с `OverflowMenuGroup` и `MenuActionItemComponent`);
`ThumbnailComponent.size` заполняется из payload (по умолчанию
`ThumbnailSize.LARGE_RESPONSIVE`).

Компонент `TextDisplayComponent` верхнего уровня, полученный из модального окна, имеет
`content=None`: Discord возвращает только его `type` и `id`.

Значения загрузки файлов — это идентификаторы вложений; сами вложения находятся в
`interaction.resolved.attachments`.

## Лимиты и проверка

| Элемент | Лимит |
|---|---|
| Компоненты в сообщении | 40 |
| Кнопки/меню «ещё»/меню выбора в строке действий | До 5 кнопок и/или меню «ещё» либо одно меню выбора отдельно |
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
| Группы меню «ещё» | 1–8; заголовок группы 1–80 символов |
| Пункты меню «ещё» | не более 8 во всех группах (1–8 на группу); label 1–80, описание 1–100, `custom_id` 1–100, URL до 512 символов |
| Collapsible / его элементы | 1–10 элементов; label и описание элемента 1–100 символов |
| Выбор цвета | целое RGB `0x000000`–`0xFFFFFF`, без прозрачности |
| Размер миниатюры | `0`–`4` (`ThumbnailSize`) |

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
