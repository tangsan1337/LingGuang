# 组件与模态框

XuanQiao (玄桥) 实现了 Discord 文档中完整的 Components V2 接口：全部 23 种组件类型、
消息组件、模态框组件，以及 Discord 将用户提交的值回传给应用时使用的交互响应结构。

消息组件由 `xuanqiao.impl` 构建器创建，并通过 `xq.MessageFlag.IS_COMPONENTS_V2`
发送。模态框组件传给 `ctx.respond_with_modal(...)` 或
`interaction.create_modal_response(...)`。

直接在浏览器中构建 Components V2 消息与模态框，查看 Discord 实时预览并复制生成的
payload——无需安装，全部在本地运行：

[打开 Components Builder](https://tangsan1337.github.io/XuanQiao/components/components_builder.html){ .md-button .md-button--primary }

## 消息示例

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

## 模态框示例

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

Discord 允许模态框中最多有 **5 个顶层组件**。请将大型表单拆分到多个模态框；每个模态框
都需要自己的 `custom_id`。

## 组件参考

| 类型 | 构建器 | 可用位置 |
|---|---|---|
| 1 操作行 | `xq.impl.MessageActionRowBuilder`, `xq.impl.ModalActionRowBuilder` | 消息、模态框（旧版） |
| 2 按钮 | `xq.impl.InteractiveButtonBuilder`, `LinkButtonBuilder`, `PremiumButtonBuilder` | 消息 |
| 3 字符串选择 | `xq.impl.TextSelectMenuBuilder` | 消息、模态框 |
| 4 文本输入 | `xq.impl.TextInputBuilder` | 模态框 |
| 5 用户选择 | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.USER_SELECT_MENU, ...)` | 消息、模态框 |
| 6 角色选择 | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.ROLE_SELECT_MENU, ...)` | 消息、模态框 |
| 7 可提及对象选择 | `xq.impl.SelectMenuBuilder(type=xq.ComponentType.MENTIONABLE_SELECT_MENU, ...)` | 消息、模态框 |
| 8 频道选择 | `xq.impl.ChannelSelectMenuBuilder` | 消息、模态框 |
| 9 分区 | `xq.impl.SectionComponentBuilder` | 消息 |
| 10 文本显示 | `xq.impl.TextDisplayComponentBuilder` | 消息、模态框 |
| 11 缩略图 | `xq.impl.ThumbnailComponentBuilder` | 消息（分区配件） |
| 12 媒体画廊 | `xq.impl.MediaGalleryComponentBuilder` | 消息 |
| 13 文件 | `xq.impl.FileComponentBuilder` | 消息 |
| 14 分隔符 | `xq.impl.SeparatorComponentBuilder` | 消息 |
| 17 容器 | `xq.impl.ContainerComponentBuilder` | 消息 |
| 18 标签 | `xq.impl.LabelComponentBuilder` | 模态框 |
| 19 文件上传 | `xq.impl.FileUploadComponentBuilder` | 模态框 |
| 21 单选组 | `xq.impl.RadioGroupComponentBuilder` | 模态框 |
| 22 复选框组 | `xq.impl.CheckboxGroupComponentBuilder` | 模态框 |
| 23 复选框 | `xq.impl.CheckboxComponentBuilder` | 模态框 |
| 24 可折叠组件 | `xq.impl.CollapsibleComponentBuilder`, `xq.impl.CollapsibleItemBuilder` | 消息（顶层或容器中） |
| 25 溢出菜单 | `xq.impl.OverflowMenuComponentBuilder`, `xq.impl.OverflowMenuGroupBuilder` | 消息（操作行或分区配件） |
| 26 菜单操作项 | `xq.impl.InteractiveMenuActionItemBuilder`, `xq.impl.LinkMenuActionItemBuilder` | 溢出菜单分组中 |
| 28 颜色选择器 | `xq.impl.ColorPickerComponentBuilder` | 模态框（标签内） |

### 按钮

```python
row = xq.impl.MessageActionRowBuilder()
row.add_interactive_button(xq.ButtonStyle.PRIMARY, "click", label="Click", emoji="🚀")
row.add_link_button("https://example.com", label="Open")
row.add_premium_button(123456789012345678)  # requires a real SKU
```

高级按钮只能包含 `sku_id`；不能带有 label、emoji、`custom_id` 或 URL。

### 选择菜单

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

`required` 和 `default_values` 在模态框中同样受支持。Discord 不允许在模态框中使用
已禁用的选择菜单。

### 布局与内容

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

### 溢出菜单（Overflow Menu）

溢出菜单是一个显示为 “⋯” 的按钮，点击后打开最多 8 个分组的菜单操作项
（1–8 个分组）。它可以放在操作行中与按钮并列（合计最多 5 个），也可以作为分区
配件，并需要 `IS_COMPONENTS_V2`。点击非链接操作项会发送
`component_type=MENU_ACTION_ITEM` 的组件交互；链接操作项打开 URL 且不发送交互。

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

也可以通过 `OverflowMenuComponentBuilder.add_group(...)` 以及
`OverflowMenuGroupBuilder.add_interactive_item(...)` / `add_link_item(...)`
逐步构建。

### 可折叠组件（Collapsible）

Collapsible 将组件分组成 1–10 个项目，用户可在客户端展开或折叠。展开不会向应用
发送交互。它可以放在顶层或容器内，但不能嵌套在另一个 Collapsible 中，并需要
`IS_COMPONENTS_V2`。Collapsible 及其项目内的组件计入消息 40 个组件上限，项目本身
不计入。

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

### 颜色选择器（Color Picker）

颜色选择器是模态框输入组件，必须放在 Label 内。Discord 以 `0x000000` 到
`0xFFFFFF` 的 RGB 整数返回所选颜色；不支持透明度。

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

### 缩略图尺寸

缩略图接受 `size=xq.ThumbnailSize.<VALUE>`（或整数 `0`–`4`）：
`LARGE_RESPONSIVE`（默认）、`LARGE`、`MEDIUM_RESPONSIVE`、`MEDIUM` 和 `SMALL`。

## 接收组件

收到的消息组件会被反序列化为
`xuanqiao.components.MessageComponentTypesT`/`TopLevelComponentTypesT`，并可在
`event.message.components` 中获取。模态框提交的内容会被反序列化为
`xuanqiao.components.ModalTopLevelComponentTypesT`，并可在 `interaction.components`
中获取：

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

消息中还可能包含 `CollapsibleComponent`（含 `CollapsibleItem`）和
`OverflowMenuComponent`（含 `OverflowMenuGroup` 和
`MenuActionItemComponent`）；`ThumbnailComponent.size` 会从 payload 填充
（默认为 `ThumbnailSize.LARGE_RESPONSIVE`）。

从模态框收到的顶层 `TextDisplayComponent` 的 `content=None`：Discord 只返回它的
`type` 和 `id`。

文件上传的值是附件 ID；对应的附件位于 `interaction.resolved.attachments`。

## 限制与校验

| 项目 | 限制 |
|---|---|
| 消息中的组件 | 40 |
| 操作行中的按钮/溢出菜单/选择菜单 | 最多 5 个按钮和/或溢出菜单，或单独一个选择菜单 |
| 模态框中的顶层组件 | 5 |
| 标签文本 | 45 个字符 |
| 标签描述 | 100 个字符 |
| 文本输入长度 | 0–4000；`min_length <= max_length` |
| 文本显示内容 | 4000 个字符 |
| 选择菜单选项 | 1–25 |
| 文件上传文件 | 0–10；`min_values <= max_values` |
| 单选组选项 | 2–10 |
| 复选框组选项 | 1–10 |
| 媒体画廊项目 | 1–10 |
| 选择菜单 `default_values` | 最多 25 |
| 溢出菜单分组 | 1–8；分组标题 1–80 个字符 |
| 溢出菜单操作项 | 所有分组合计最多 8 个（每组 1–8 个）；label 1–80、描述 1–100、`custom_id` 1–100、URL 最多 512 个字符 |
| Collapsible / 项目 | 1–10 个项目；项目 label 和描述各 1–100 个字符 |
| 颜色选择器 | RGB 整数 `0x000000`–`0xFFFFFF`，不支持透明度 |
| 缩略图尺寸 | `0`–`4`（`ThumbnailSize`） |

构建器不会对 Discord 的每一项限制都抛出异常；发送前请自行校验用户提供的内容。内置的
[Components Builder](https://tangsan1337.github.io/XuanQiao/components/components_builder.html) 会交互式检查这些限制，并同时生成 JSON
payload 与 XuanQiao Python 代码。

## 交互式构建器

[`docs/components/components_builder.html`](https://tangsan1337.github.io/XuanQiao/components/components_builder.html) 是一个自包含页面
（HTML + CSS + JavaScript，无需服务器，也没有外部依赖）。直接在浏览器中打开即可：

- 在**消息**与**模态框** payload 之间切换；
- 添加、编辑、重新排序和删除组件；
- 复制或下载 JSON payload；
- 复制生成的 XuanQiao 构建器代码；
- 在发送前校验 Discord 的限制。
