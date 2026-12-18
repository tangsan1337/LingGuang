# Copyright (c) 2020 Nekokatt
# Copyright (c) 2021-present davfsa
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
from __future__ import annotations

from xuanqiao import components


class TestActionRowComponent:
    def test_getitem_operator_with_index(self):
        mock_component = object()
        row = components.ActionRowComponent(type=1, id=5855932, components=[object(), mock_component, object()])

        assert row[1] is mock_component

    def test_getitem_operator_with_slice(self):
        mock_component_1 = object()
        mock_component_2 = object()
        row = components.ActionRowComponent(
            type=1, id=5855932, components=[object(), mock_component_1, object(), mock_component_2]
        )

        assert row[1:4:2] == [mock_component_1, mock_component_2]

    def test_iter_operator(self):
        mock_component_1 = object()
        mock_component_2 = object()
        row = components.ActionRowComponent(type=1, id=5855932, components=[mock_component_1, mock_component_2])

        assert list(row) == [mock_component_1, mock_component_2]

    def test_len_operator(self):
        row = components.ActionRowComponent(type=1, id=5855932, components=[object(), object()])

        assert len(row) == 2


class TestNewComponentModels:
    def test_component_type_values(self):
        assert components.ComponentType.COLLAPSIBLE == 24
        assert components.ComponentType.OVERFLOW_MENU == 25
        assert components.ComponentType.MENU_ACTION_ITEM == 26
        assert components.ComponentType.COLOR_PICKER == 28
        assert {
            components.ComponentType.COLLAPSIBLE,
            components.ComponentType.OVERFLOW_MENU,
            components.ComponentType.MENU_ACTION_ITEM,
        } <= components.COMPONENT_V2_TYPES
        assert components.ComponentType.COLOR_PICKER not in components.COMPONENT_V2_TYPES

    def test_menu_action_item_style_values(self):
        assert components.MenuActionItemStyle.DEFAULT == 1
        assert components.MenuActionItemStyle.DANGER == 2
        assert components.MenuActionItemStyle.LINK == 3

    def test_thumbnail_size_values(self):
        assert components.ThumbnailSize.LARGE_RESPONSIVE == 0
        assert components.ThumbnailSize.LARGE == 1
        assert components.ThumbnailSize.MEDIUM_RESPONSIVE == 2
        assert components.ThumbnailSize.MEDIUM == 3
        assert components.ThumbnailSize.SMALL == 4

    def test_collapsible_component(self):
        item = components.CollapsibleItem(
            label="Details",
            description="More info",
            is_expanded=True,
            components=[components.TextDisplayComponent(type=10, id=1, content="Hello")],
        )
        collapsible = components.CollapsibleComponent(type=24, id=2, items=[item])

        assert collapsible.items == [item]
        assert item.is_expanded is True

    def test_overflow_menu_component(self):
        item = components.MenuActionItemComponent(
            type=26,
            id=3,
            style=components.MenuActionItemStyle.DANGER,
            label="Ban",
            description=None,
            custom_id="ban",
            url=None,
            emoji=None,
            is_disabled=False,
        )
        group = components.OverflowMenuGroup(label="Moderation", components=[item])
        menu = components.OverflowMenuComponent(type=25, id=4, groups=[group])

        assert menu.groups == [group]
        assert group.components == [item]

    def test_color_picker_component(self):
        picker = components.ColorPickerComponent(type=28, id=5, custom_id="accent", value=0x5865F2)
        assert picker.value == 0x5865F2

        empty = components.ColorPickerComponent(type=28, id=5, custom_id="accent", value=None)
        assert empty.value is None
