"""XuanQiao's command framework (Arc).

To get started, see the following links:

GitHub:
https://github.com/tangsan1337/XuanQiao
Documentation:
https://github.com/tangsan1337/XuanQiao/tree/main/docs/commands
"""
from __future__ import annotations

from xuanqiao.alluka import Client as Injector
from xuanqiao.alluka import OverridingContext as InjectorOverridingContext
from xuanqiao.alluka import inject
from xuanqiao.arc import abc
from xuanqiao.arc import command
from xuanqiao.arc import dev
from xuanqiao.arc import ext
from xuanqiao.arc import utils

from .abc import HookResult
from .abc import Option
from .abc import OptionType
from .abc import with_concurrency_limit
from .abc import with_hook
from .abc import with_post_hook
from .client import GatewayClient
from .client import GatewayClientBase
from .client import GatewayContext
from .client import GatewayPlugin
from .client import RESTClient
from .client import RESTClientBase
from .client import RESTContext
from .client import RESTPlugin
from .command import AttachmentParams
from .command import BoolParams
from .command import ChannelParams
from .command import ColorParams
from .command import ColourParams
from .command import EmojiParams
from .command import FloatParams
from .command import IntParams
from .command import MemberParams
from .command import MentionableParams
from .command import MessageCommand
from .command import RoleParams
from .command import SlashCommand
from .command import SlashGroup
from .command import SlashSubCommand
from .command import SlashSubGroup
from .command import StrParams
from .command import UserCommand
from .command import UserParams
from .command import message_command
from .command import slash_command
from .command import slash_subcommand
from .command import user_command
from .context import AutocompleteData
from .context import AutodeferMode
from .context import Context
from .context import InteractionResponse
from .errors import ArcError
from .errors import AutocompleteError
from .errors import BotMissingPermissionsError
from .errors import CommandInvokeError
from .errors import CommandPublishFailedError
from .errors import DMOnlyError
from .errors import ExtensionError
from .errors import ExtensionLoadError
from .errors import ExtensionUnloadError
from .errors import GlobalCommandPublishFailedError
from .errors import GuildCommandPublishFailedError
from .errors import GuildOnlyError
from .errors import HookAbortError
from .errors import InteractionResponseError
from .errors import InvokerMissingPermissionsError
from .errors import MaxConcurrencyReachedError
from .errors import NoResponseIssuedError
from .errors import NotOwnerError
from .errors import OptionConverterFailureError
from .errors import ResponseAlreadyIssuedError
from .errors import UnderCooldownError
from .events import ArcEvent
from .events import CommandErrorEvent
from .events import StartedEvent
from .events import StoppingEvent
from .extension import loader
from .extension import unloader
from .internal.about import __version__
from .locale import CommandLocaleRequest
from .locale import CustomLocaleRequest
from .locale import LocaleRequest
from .locale import LocaleRequestType
from .locale import LocaleResponse
from .locale import OptionLocaleRequest
from .plugin import GatewayPluginBase
from .plugin import PluginBase
from .plugin import RESTPluginBase
from .utils import bot_has_permissions
from .utils import channel_concurrency
from .utils import channel_limiter
from .utils import custom_concurrency
from .utils import custom_limiter
from .utils import dm_only
from .utils import global_concurrency
from .utils import global_limiter
from .utils import guild_concurrency
from .utils import guild_limiter
from .utils import guild_only
from .utils import has_permissions
from .utils import member_concurrency
from .utils import member_limiter
from .utils import owner_only
from .utils import user_concurrency
from .utils import user_limiter

__all__ = (
    "ArcError",
    "ArcEvent",
    "AttachmentParams",
    "AutocompleteData",
    "AutocompleteError",
    "AutodeferMode",
    "BoolParams",
    "BotMissingPermissionsError",
    "ChannelParams",
    "ColorParams",
    "ColourParams",
    "CommandErrorEvent",
    "CommandInvokeError",
    "CommandLocaleRequest",
    "CommandPublishFailedError",
    "Context",
    "CustomLocaleRequest",
    "DMOnlyError",
    "EmojiParams",
    "ExtensionError",
    "ExtensionLoadError",
    "ExtensionUnloadError",
    "FloatParams",
    "GatewayClient",
    "GatewayClientBase",
    "GatewayContext",
    "GatewayPlugin",
    "GatewayPluginBase",
    "GlobalCommandPublishFailedError",
    "GuildCommandPublishFailedError",
    "GuildOnlyError",
    "HookAbortError",
    "HookResult",
    "Injector",
    "InjectorOverridingContext",
    "IntParams",
    "InteractionResponse",
    "InteractionResponseError",
    "InvokerMissingPermissionsError",
    "LocaleRequest",
    "LocaleRequestType",
    "LocaleResponse",
    "MaxConcurrencyReachedError",
    "MemberParams",
    "MentionableParams",
    "MessageCommand",
    "NoResponseIssuedError",
    "NotOwnerError",
    "Option",
    "OptionConverterFailureError",
    "OptionLocaleRequest",
    "OptionType",
    "PluginBase",
    "RESTClient",
    "RESTClientBase",
    "RESTContext",
    "RESTPlugin",
    "RESTPluginBase",
    "ResponseAlreadyIssuedError",
    "RoleParams",
    "SlashCommand",
    "SlashGroup",
    "SlashSubCommand",
    "SlashSubGroup",
    "StartedEvent",
    "StoppingEvent",
    "StrParams",
    "UnderCooldownError",
    "UserCommand",
    "UserParams",
    "__version__",
    "abc",
    "bot_has_permissions",
    "channel_concurrency",
    "channel_limiter",
    "command",
    "custom_concurrency",
    "custom_limiter",
    "dev",
    "dm_only",
    "ext",
    "global_concurrency",
    "global_limiter",
    "guild_concurrency",
    "guild_limiter",
    "guild_only",
    "has_permissions",
    "inject",
    "loader",
    "member_concurrency",
    "member_limiter",
    "message_command",
    "owner_only",
    "slash_command",
    "slash_subcommand",
    "unloader",
    "user_command",
    "user_concurrency",
    "user_limiter",
    "utils",
    "with_concurrency_limit",
    "with_hook",
    "with_post_hook",
)

# MIT License
#
# Copyright (c) 2023-present hypergonial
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
