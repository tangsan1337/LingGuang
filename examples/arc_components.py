# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Buttons, select menus and modals.

Run with ``python examples/arc_components.py`` after setting ``BOT_TOKEN``.
Use ``/panel`` for the buttons and select menu, and ``/feedback`` for a modal.
"""

from __future__ import annotations

import os

import xuanqiao as xq
from xuanqiao import arc

bot = xq.GatewayBot(token=os.environ["BOT_TOKEN"], intents=xq.Intents.GUILDS)
client = arc.GatewayClient(bot)


class PanelState:
    """Mutable state shared by the panel command and its components."""

    def __init__(self) -> None:
        self.clicks = 0


_state = PanelState()


def _panel_rows() -> list[xq.impl.MessageActionRowBuilder]:
    """Build the button row and the select menu row."""
    buttons = (
        xq.impl.MessageActionRowBuilder()
        .add_interactive_button(xq.ButtonStyle.PRIMARY, "click", label="Click me")
        .add_interactive_button(xq.ButtonStyle.SECONDARY, "reset", label="Reset")
        .add_link_button("https://github.com/tangsan1337/XuanQiao", label="Repository")
    )

    menu = xq.impl.TextSelectMenuBuilder(custom_id="colour", placeholder="Pick a colour")
    menu.add_option("Red", "red", description="Warm and loud")
    menu.add_option("Blue", "blue", description="Cool and calm")
    menu.add_option("Green", "green", description="Fresh and quiet")

    return [buttons, xq.impl.MessageActionRowBuilder().add_component(menu)]


@client.include
@arc.slash_command("panel", "Show interactive components.")
async def panel(ctx: arc.GatewayContext) -> None:
    """Send a message with buttons and a select menu."""
    await ctx.respond(f"Clicks: **{_state.clicks}**", components=_panel_rows())


@client.include
@arc.slash_command("feedback", "Open a feedback modal.")
async def feedback(ctx: arc.GatewayContext) -> None:
    """Respond with a modal containing a paragraph text input."""
    row = xq.impl.ModalActionRowBuilder().add_text_input(
        "feedback", "Your feedback", style=xq.TextInputStyle.PARAGRAPH, max_length=1000
    )
    await ctx.respond_with_modal("Feedback", "feedback_modal", components=[row])


@bot.listen()
async def on_component(event: xq.ComponentInteractionCreateEvent) -> None:
    """Handle button presses and select menu choices."""
    interaction = event.interaction

    if interaction.custom_id == "click":
        _state.clicks += 1
    elif interaction.custom_id == "reset":
        _state.clicks = 0
    elif interaction.custom_id == "colour":
        await interaction.create_initial_response(
            xq.ResponseType.MESSAGE_CREATE,
            f"You picked **{', '.join(interaction.values)}**.",
            flags=xq.MessageFlag.EPHEMERAL,
        )
        return
    else:
        return

    await interaction.create_initial_response(
        xq.ResponseType.MESSAGE_UPDATE, content=f"Clicks: **{_state.clicks}**", components=_panel_rows()
    )


@bot.listen()
async def on_modal(event: xq.ModalInteractionCreateEvent) -> None:
    """Read the text input from the feedback modal."""
    interaction = event.interaction
    if interaction.custom_id != "feedback_modal":
        return

    text = ""
    for row in interaction.components:
        for component in row.components:
            text = component.value

    await interaction.create_initial_response(
        xq.ResponseType.MESSAGE_CREATE, f"Thanks for the feedback:\n> {text}", flags=xq.MessageFlag.EPHEMERAL
    )


bot.run()
