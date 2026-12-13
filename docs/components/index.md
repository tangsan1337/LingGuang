# Components and modals

XuanQiao implements the complete Components V2 surface documented by Discord:
all 19 component types, message components, modal components and the
interaction-response structures used when Discord sends submitted values back to
your app.

Message components are built with `xuanqiao.impl` builders and sent with
`xq.MessageFlag.IS_COMPONENTS_V2`. Modal components are passed to
`ctx.respond_with_modal(...)` or `interaction.create_modal_response(...)`.

Build Components V2 messages and modals in the browser, watch the live Discord
preview and copy the generated payload — no installation, everything stays local:

[Open the Components Builder](components_builder.html){ .md-button .md-button--primary }

## Message example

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

## Modal example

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

Discord allows at most **5 top-level components** in a modal. Split a large form
across several modals; each modal needs its own `custom_id`.

## Component reference

| Type | Builder | Available in |
|---|---|---|
| 1 Action Row | `xq.impl.MessageActionRowBuilder`, `xq.impl.ModalActionRowBuilder` | Message, Modal (legacy) |
| 2 Button | `xq.impl.InteractiveButtonBuilder`, `LinkButtonBuilder`, `PremiumButtonBuilder` | Message |
| 3 String Select | `xq.impl.TextSelectMenuBuilder` | Message, Modal |
| 4 Text Input | `xq.impl.TextInputBuilder` | Modal |
| 5 User Select | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.USER_SELECT_MENU, ...)` | Message, Modal |
| 6 Role Select | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.ROLE_SELECT_MENU, ...)` | Message, Modal |
| 7 Mentionable Select | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.MENTIONABLE_SELECT_MENU, ...)` | Message, Modal |
| 8 Channel Select | `xq.impl.ChannelSelectMenuBuilder` | Message, Modal |
| 9 Section | `xq.impl.SectionComponentBuilder` | Message |
| 10 Text Display | `xq.impl.TextDisplayComponentBuilder` | Message, Modal |
| 11 Thumbnail | `xq.impl.ThumbnailComponentBuilder` | Message (Section accessory) |
| 12 Media Gallery | `xq.impl.MediaGalleryComponentBuilder` | Message |
| 13 File | `xq.impl.FileComponentBuilder` | Message |
| 14 Separator | `xq.impl.SeparatorComponentBuilder` | Message |
| 17 Container | `xq.impl.ContainerComponentBuilder` | Message |
| 18 Label | `xq.impl.LabelComponentBuilder` | Modal |
| 19 File Upload | `xq.impl.FileUploadComponentBuilder` | Modal |
| 21 Radio Group | `xq.impl.RadioGroupComponentBuilder` | Modal |
| 22 Checkbox Group | `xq.impl.CheckboxGroupComponentBuilder` | Modal |
| 23 Checkbox | `xq.impl.CheckboxComponentBuilder` | Modal |

### Buttons

```python
row = xq.impl.MessageActionRowBuilder()
row.add_interactive_button(xq.ButtonStyle.PRIMARY, "click", label="Click", emoji="🚀")
row.add_link_button("https://example.com", label="Open")
row.add_premium_button(123456789012345678)  # requires a real SKU
```

A premium button must contain only `sku_id`; it cannot have a label, emoji,
`custom_id` or URL.

### Select menus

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

`required` and `default_values` are also supported in modals. Discord does not
allow a disabled select inside a modal.

### Layout and content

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

## Received components

Incoming message components are deserialized to
`xuanqiao.components.MessageComponentTypesT`/`TopLevelComponentTypesT` and are
available on `event.message.components`. Modal submissions are deserialized to
`xuanqiao.components.ModalTopLevelComponentTypesT` and available on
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

A top-level `TextDisplayComponent` received from a modal has `content=None`:
Discord only returns its `type` and `id`.

File upload values are attachment IDs; the matching attachments are in
`interaction.resolved.attachments`.

## Limits and validation

| Item | Limit |
|---|---|
| Components in a message | 40 |
| Buttons/selects in an action row | 5, at most one select per row |
| Top-level components in a modal | 5 |
| Label text | 45 characters |
| Label description | 100 characters |
| Text input length | 0–4000; `min_length <= max_length` |
| Text display content | 4000 characters |
| Select options | 1–25 |
| File upload files | 0–10; `min_values <= max_values` |
| Radio group options | 2–10 |
| Checkbox group options | 1–10 |
| Media gallery items | 1–10 |
| Select `default_values` | max 25 |

Builders do not raise on every Discord-side limit; validate user-provided
content before sending. The bundled [Components Builder](components_builder.html)
checks these limits interactively and generates both JSON payloads and
XuanQiao Python code.

## Interactive builder

[`docs/components/components_builder.html`](components_builder.html) is a
self-contained page (HTML + CSS + JavaScript, no server, no external
dependencies). Open it directly in a browser:

- switch between **Message** and **Modal** payloads;
- add, edit, reorder and delete components;
- copy or download the JSON payload;
- copy generated XuanQiao builder code;
- validate Discord limits before sending.
