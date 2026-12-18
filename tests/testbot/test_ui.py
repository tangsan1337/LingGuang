from __future__ import annotations

from typing import Any

import xuanqiao as xq
import pytest

ui = pytest.importorskip("testbot.ui")


def _flatten_buttons(payload: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        component
        for child in payload["components"]
        if child["type"] == xq.ComponentType.ACTION_ROW
        for component in child["components"]
        if component["type"] == xq.ComponentType.BUTTON
    ]


def test_showcase_contains_all_message_component_families() -> None:
    builders = ui.build_showcase()

    assert len(builders) == 2
    main, spoiler = (builder.build()[0] for builder in builders)

    assert main["type"] == xq.ComponentType.CONTAINER
    assert main["accent_color"] == 0x5865F2
    assert spoiler["type"] == xq.ComponentType.CONTAINER
    assert spoiler["spoiler"] is True
    assert spoiler["accent_color"] is None

    children = main["components"]
    types = [child["type"] for child in children]
    assert xq.ComponentType.TEXT_DISPLAY in types
    assert xq.ComponentType.SEPARATOR in types
    assert xq.ComponentType.SECTION in types
    assert xq.ComponentType.MEDIA_GALLERY in types
    assert xq.ComponentType.FILE in types

    buttons = _flatten_buttons(main)
    assert {button["style"] for button in buttons} == {
        xq.ButtonStyle.PRIMARY,
        xq.ButtonStyle.SECONDARY,
        xq.ButtonStyle.SUCCESS,
        xq.ButtonStyle.DANGER,
        xq.ButtonStyle.LINK,
    }
    assert any(button.get("emoji") for button in buttons)
    assert all(button.get("emoji", {}).get("name") != "None" for button in buttons)
    assert any(button.get("disabled") for button in buttons)
    assert any(button.get("url") for button in buttons)

    select_types = {
        component["type"]
        for child in children
        if child["type"] == xq.ComponentType.ACTION_ROW
        for component in child["components"]
        if component["type"] != xq.ComponentType.BUTTON
    }
    assert select_types == {
        xq.ComponentType.TEXT_SELECT_MENU,
        xq.ComponentType.USER_SELECT_MENU,
        xq.ComponentType.ROLE_SELECT_MENU,
        xq.ComponentType.MENTIONABLE_SELECT_MENU,
        xq.ComponentType.CHANNEL_SELECT_MENU,
    }
    assert any(
        component.get("disabled")
        for child in children
        if child["type"] == xq.ComponentType.ACTION_ROW
        for component in child["components"]
        if component["type"] != xq.ComponentType.BUTTON
    )

    accessories = [child["accessory"]["type"] for child in children if child["type"] == xq.ComponentType.SECTION]
    assert xq.ComponentType.BUTTON in accessories
    assert xq.ComponentType.THUMBNAIL in accessories
    assert any(child["accessory"].get("spoiler") for child in children if child["type"] == xq.ComponentType.SECTION)

    gallery = next(child for child in children if child["type"] == xq.ComponentType.MEDIA_GALLERY)
    assert len(gallery["items"]) == 2
    assert any(item.get("spoiler") for item in gallery["items"])

    file = next(child for child in children if child["type"] == xq.ComponentType.FILE)
    assert file["spoiler"] is True

    separators = [child for child in children if child["type"] == xq.ComponentType.SEPARATOR]
    assert any(separator.get("divider") for separator in separators)
    assert any(not separator.get("divider") for separator in separators)
    assert {separator.get("spacing") for separator in separators} == {xq.SpacingType.SMALL, xq.SpacingType.LARGE}


def test_showcase_adds_default_values_for_auto_populated_selects() -> None:
    main = ui.build_showcase(user_id=42, channel_id=43)[0].build()[0]

    select_menus = {
        component["custom_id"]: component
        for child in main["components"]
        if child["type"] == xq.ComponentType.ACTION_ROW
        for component in child["components"]
        if component["type"] != xq.ComponentType.BUTTON
    }

    assert select_menus[f"{ui.PREFIX}:select:user"]["default_values"] == [{"id": "42", "type": "user"}]
    assert select_menus[f"{ui.PREFIX}:select:channel"]["default_values"] == [{"id": "43", "type": "channel"}]


def _label_children(modal: xq.impl.InteractionModalBuilder) -> list[Any]:
    return [
        component.component for component in modal.components if isinstance(component, xq.impl.LabelComponentBuilder)
    ]


def test_text_select_modal_contains_text_inputs_and_selects() -> None:
    modal = ui.build_text_select_modal(user_id=7)

    assert modal.custom_id == ui.MODAL_TEXT_SELECT
    children = _label_children(modal)
    assert len(children) == 5
    assert [type(child) for child in children] == [
        xq.impl.TextInputBuilder,
        xq.impl.TextInputBuilder,
        xq.impl.TextSelectMenuBuilder,
        xq.impl.SelectMenuBuilder,
        xq.impl.SelectMenuBuilder,
    ]
    assert children[0].style == xq.TextInputStyle.SHORT
    assert children[1].style == xq.TextInputStyle.PARAGRAPH
    assert children[1].is_required is False
    assert len(children[2].options) == 3
    assert any(option.is_default for option in children[2].options)
    assert children[3].type == xq.ComponentType.USER_SELECT_MENU
    assert children[3].default_values[0].id == 7
    assert children[3].default_values[0].type is xq.SelectDefaultValueType.USER
    assert children[4].type == xq.ComponentType.ROLE_SELECT_MENU

    payloads = [component.build()[0] for component in modal.components]
    assert "label" not in payloads[0]["component"]
    assert "label" not in payloads[1]["component"]
    assert payloads[0]["label"] == "Short text input"
    assert payloads[1]["label"] == "Paragraph text input"


def test_file_radio_modal_contains_new_components() -> None:
    modal = ui.build_file_radio_modal(user_id=7, channel_id=8)

    assert modal.custom_id == ui.MODAL_FILE_RADIO
    assert isinstance(modal.components[0], xq.impl.TextDisplayComponentBuilder)
    assert modal.components[0].content.startswith("# File upload & radio")
    assert len(modal.components) == 5
    children = _label_children(modal)
    assert len(children) == 4
    assert [type(child) for child in children] == [
        xq.impl.SelectMenuBuilder,
        xq.impl.ChannelSelectMenuBuilder,
        xq.impl.FileUploadComponentBuilder,
        xq.impl.RadioGroupComponentBuilder,
    ]
    assert children[0].type == xq.ComponentType.MENTIONABLE_SELECT_MENU
    assert children[0].default_values[0].id == 7
    assert children[1].channel_types == [xq.ChannelType.GUILD_TEXT, xq.ChannelType.GUILD_VOICE]
    assert children[1].default_values[0].id == 8
    assert children[1].default_values[0].type is xq.SelectDefaultValueType.CHANNEL
    assert children[2].file_types == ["image", ".pdf"]
    assert len(children[3].options) == 3
    assert any(option.is_default for option in children[3].options)


def test_checks_modal_contains_checkbox_and_color_components() -> None:
    modal = ui.build_checks_modal()

    assert modal.custom_id == ui.MODAL_CHECKS
    children = _label_children(modal)
    assert len(children) == 3
    assert isinstance(children[0], xq.impl.CheckboxGroupComponentBuilder)
    assert isinstance(children[1], xq.impl.CheckboxComponentBuilder)
    assert isinstance(children[2], xq.impl.ColorPickerComponentBuilder)
    assert len(children[0].options) == 3
    assert children[0].max_values == 3
    assert children[2].custom_id == "accent_color"
    assert children[2].is_required is False
    assert children[2].default == 0x5865F2


def test_new_showcase_contains_overflow_menu_collapsible_and_thumbnail_sizes() -> None:
    builders = ui.build_new_showcase()

    assert len(builders) == 1
    payload, attachments = builders[0].build()

    assert payload["type"] == xq.ComponentType.CONTAINER
    children = payload["components"]
    types = [child["type"] for child in children]
    assert xq.ComponentType.COLLAPSIBLE in types
    assert xq.ComponentType.ACTION_ROW in types
    assert xq.ComponentType.SECTION in types
    assert any(child["type"] == xq.ComponentType.SEPARATOR for child in children)

    collapsible = next(child for child in children if child["type"] == xq.ComponentType.COLLAPSIBLE)
    assert len(collapsible["items"]) == 2
    expanded_item, collapsed_item = collapsible["items"]
    assert expanded_item["label"] == "Expanded collapsible item"
    assert expanded_item["expanded"] is True
    assert {child["type"] for child in expanded_item["components"]} >= {
        xq.ComponentType.TEXT_DISPLAY,
        xq.ComponentType.SEPARATOR,
        xq.ComponentType.SECTION,
    }
    assert collapsed_item["label"] == "Collapsed collapsible item"
    assert collapsed_item["expanded"] is False
    assert {child["type"] for child in collapsed_item["components"]} >= {
        xq.ComponentType.TEXT_DISPLAY,
        xq.ComponentType.MEDIA_GALLERY,
        xq.ComponentType.FILE,
    }

    overflow_menus = [
        component
        for child in children
        if child["type"] == xq.ComponentType.ACTION_ROW
        for component in child["components"]
        if component["type"] == xq.ComponentType.OVERFLOW_MENU
    ]
    overflow_menus.extend(
        child["accessory"]
        for child in children
        if child["type"] == xq.ComponentType.SECTION
        and child["accessory"]["type"] == xq.ComponentType.OVERFLOW_MENU
    )
    assert len(overflow_menus) == 2

    row_menu = overflow_menus[0]
    assert len(row_menu["groups"]) == 2
    assert row_menu["groups"][0]["label"] == "Moderation"
    assert "label" not in row_menu["groups"][1]
    items = [item for group in row_menu["groups"] for item in group["components"]]
    assert all(item["type"] == xq.ComponentType.MENU_ACTION_ITEM for item in items)
    assert {item["style"] for item in items} == {
        xq.MenuActionItemStyle.DEFAULT,
        xq.MenuActionItemStyle.DANGER,
        xq.MenuActionItemStyle.LINK,
    }
    assert any(item.get("disabled") for item in items)
    assert any(item.get("url") == "https://discord.com/developers/docs" for item in items)
    assert any(item.get("custom_id") == f"{ui.PREFIX}:menu:section:warn" for item in overflow_menus[1]["groups"][0]["components"])

    thumbnail_sizes = [
        child["accessory"].get("size")
        for child in children
        if child["type"] == xq.ComponentType.SECTION
        and child["accessory"]["type"] == xq.ComponentType.THUMBNAIL
    ]
    assert thumbnail_sizes == [xq.ThumbnailSize.MEDIUM, xq.ThumbnailSize.SMALL]
    assert len(attachments) >= 4


def test_legacy_modal_uses_action_row() -> None:
    modal = ui.build_legacy_modal()

    assert modal.custom_id == ui.MODAL_LEGACY
    assert len(modal.components) == 1
    assert isinstance(modal.components[0], xq.impl.ModalActionRowBuilder)
    assert modal.components[0].components[0].custom_id == "legacy"


class _User:
    id = 123


class _FakeComponentInteraction:
    def __init__(self, custom_id: str, values: list[str] | None = None) -> None:
        self.custom_id = custom_id
        self.values = values or []
        self.user = _User()
        self.channel_id = 999
        self.initial_response = None
        self.modal_response = None

    async def create_initial_response(self, response_type, **kwargs) -> None:
        self.initial_response = (response_type, kwargs)

    async def create_modal_response(self, title: str, custom_id: str, **kwargs) -> None:
        self.modal_response = (title, custom_id, kwargs)


@pytest.mark.asyncio
async def test_component_handler_ignores_unknown_custom_ids() -> None:
    interaction = _FakeComponentInteraction("other:button")
    assert not await ui.handle_component(interaction)


@pytest.mark.asyncio
async def test_component_handler_answers_buttons_and_selects() -> None:
    button = _FakeComponentInteraction(f"{ui.PREFIX}:button:primary")
    assert await ui.handle_component(button)
    response_type, kwargs = button.initial_response
    assert response_type == xq.ResponseType.MESSAGE_CREATE
    assert kwargs["flags"] == (xq.MessageFlag.EPHEMERAL | xq.MessageFlag.IS_COMPONENTS_V2)
    assert kwargs["components"]

    select = _FakeComponentInteraction(f"{ui.PREFIX}:select:user", ["42", "43"])
    assert await ui.handle_component(select)
    assert select.initial_response[0] == xq.ResponseType.MESSAGE_CREATE


@pytest.mark.asyncio
async def test_component_handler_answers_menu_action_items() -> None:
    interaction = _FakeComponentInteraction(f"{ui.PREFIX}:menu:row:warn")
    interaction.component_type = xq.ComponentType.MENU_ACTION_ITEM

    assert await ui.handle_component(interaction)

    response_type, kwargs = interaction.initial_response
    assert response_type == xq.ResponseType.MESSAGE_CREATE
    body = kwargs["components"][0].components[0].content
    assert "Menu action `row:warn`" in body
    assert "component_type=MENU_ACTION_ITEM" in body


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("custom_id", "expected_children"),
    [(ui.MODAL_TEXT_SELECT, 5), (ui.MODAL_FILE_RADIO, 5), (ui.MODAL_CHECKS, 3), (ui.MODAL_LEGACY, 1)],
)
async def test_component_handler_opens_modals(custom_id: str, expected_children: int) -> None:
    interaction = _FakeComponentInteraction(custom_id)

    assert await ui.handle_component(interaction)

    title, response_id, kwargs = interaction.modal_response
    assert title == ui._MODAL_TRIGGERS[custom_id][0]
    assert response_id == custom_id
    assert len(kwargs["components"]) == expected_children


class _FakeModalInteraction:
    def __init__(self, custom_id: str, components: list[Any]) -> None:
        self.custom_id = custom_id
        self.user = _User()
        self.components = components
        self.initial_response = None

    async def create_initial_response(self, response_type, **kwargs) -> None:
        self.initial_response = (response_type, kwargs)


def _input(custom_id: str, value: str) -> xq.TextInputComponent:
    return xq.TextInputComponent(type=xq.ComponentType.TEXT_INPUT, id=1, custom_id=custom_id, value=value)


def _label(component: Any) -> xq.LabelComponent:
    return xq.LabelComponent(type=xq.ComponentType.LABEL, id=1, label="Label", description=None, component=component)


@pytest.mark.asyncio
async def test_modal_handler_responds_with_components_v2() -> None:
    interaction = _FakeModalInteraction(
        ui.MODAL_TEXT_SELECT, [_label(_input("name", "Alice")), _label(_input("notes", "Hello from the modal"))]
    )

    assert await ui.handle_modal(interaction)

    response_type, kwargs = interaction.initial_response
    assert response_type == xq.ResponseType.MESSAGE_CREATE
    assert kwargs["flags"] == (xq.MessageFlag.EPHEMERAL | xq.MessageFlag.IS_COMPONENTS_V2)
    assert kwargs["components"]

    body = kwargs["components"][0].components[0].content
    assert "name" in body
    assert "Alice" in body
    assert "Hello from the modal" in body


@pytest.mark.asyncio
async def test_modal_handler_reads_all_modal_component_kinds() -> None:
    components = [
        _label(
            xq.SelectMenuComponent(
                type=xq.ComponentType.USER_SELECT_MENU,
                id=2,
                custom_id="users",
                placeholder=None,
                min_values=0,
                max_values=2,
                is_disabled=False,
                values=["42", "43"],
            )
        ),
        _label(xq.FileUploadComponent(type=xq.ComponentType.FILE_UPLOAD, id=3, custom_id="files", values=[111, 222])),
        _label(xq.RadioGroupComponent(type=xq.ComponentType.RADIO_GROUP, id=4, custom_id="class", value="wizard")),
        _label(
            xq.CheckboxGroupComponent(
                type=xq.ComponentType.CHECKBOX_GROUP, id=5, custom_id="days", values=["mon", "tue"]
            )
        ),
        _label(xq.CheckboxComponent(type=xq.ComponentType.CHECKBOX, id=6, custom_id="agree", value=True)),
        _label(
            xq.ColorPickerComponent(
                type=xq.ComponentType.COLOR_PICKER, id=8, custom_id="accent_color", value=0x5865F2
            )
        ),
        _label(
            xq.ColorPickerComponent(
                type=xq.ComponentType.COLOR_PICKER, id=9, custom_id="banner_color", value=None
            )
        ),
        xq.ActionRowComponent(type=xq.ComponentType.ACTION_ROW, id=7, components=[_input("legacy", "old")]),
    ]
    interaction = _FakeModalInteraction(ui.MODAL_FILE_RADIO, components)

    assert await ui.handle_modal(interaction)

    body = interaction.initial_response[1]["components"][0].components[0].content
    assert "users:** 42, 43" in body
    assert "files:** 111, 222" in body
    assert "class:** wizard" in body
    assert "days:** mon, tue" in body
    assert "agree:** true" in body
    assert "accent_color:** #5865F2 (5793266)" in body
    assert "banner_color:** —" in body
    assert "legacy:** old" in body


@pytest.mark.asyncio
async def test_modal_handler_ignores_other_modals() -> None:
    interaction = _FakeModalInteraction("other:modal", [])

    assert not await ui.handle_modal(interaction)
    assert interaction.initial_response is None
