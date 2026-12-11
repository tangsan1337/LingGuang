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
"""A sane Python framework for writing modern Discord bots.

To get started, you will want to initialize an instance of [`xuanqiao.impl.gateway_bot.GatewayBot`][]
for writing a gateway based bot, [`xuanqiao.impl.rest_bot.RESTBot`][] for a REST based bot,
or [`xuanqiao.impl.rest.RESTApp`][] if you only need to use the REST API.
"""

from __future__ import annotations

from xuanqiao import api
from xuanqiao import application_identity
from xuanqiao import applications
from xuanqiao import events
from xuanqiao import files
from xuanqiao import impl
from xuanqiao import interactions
from xuanqiao import snowflakes
from xuanqiao import undefined
from xuanqiao._about import __author__
from xuanqiao._about import __ci__
from xuanqiao._about import __copyright__
from xuanqiao._about import __coverage__
from xuanqiao._about import __discord_invite__
from xuanqiao._about import __docs__
from xuanqiao._about import __email__
from xuanqiao._about import __git_sha1__
from xuanqiao._about import __issue_tracker__
from xuanqiao._about import __license__
from xuanqiao._about import __maintainer__
from xuanqiao._about import __telegram__
from xuanqiao._about import __url__
from xuanqiao._about import __version__
from xuanqiao.application_identity import *
from xuanqiao.applications import ActivityInstance
from xuanqiao.applications import ActivityLocation
from xuanqiao.applications import ActivityLocationKind
from xuanqiao.applications import Application
from xuanqiao.applications import ApplicationContextType
from xuanqiao.applications import ApplicationEventWebhookStatus
from xuanqiao.applications import ApplicationEventWebhookType
from xuanqiao.applications import ApplicationFlags
from xuanqiao.applications import ApplicationIntegrationType
from xuanqiao.applications import ApplicationRoleConnectionMetadataRecord
from xuanqiao.applications import ApplicationRoleConnectionMetadataRecordType
from xuanqiao.applications import AuthorizationApplication
from xuanqiao.applications import AuthorizationInformation
from xuanqiao.applications import ConnectionVisibility
from xuanqiao.applications import OAuth2AuthorizationToken
from xuanqiao.applications import OAuth2ImplicitToken
from xuanqiao.applications import OAuth2Scope
from xuanqiao.applications import OwnApplicationRoleConnection
from xuanqiao.applications import OwnConnection
from xuanqiao.applications import OwnGuild
from xuanqiao.applications import PartialOAuth2Token
from xuanqiao.applications import Team
from xuanqiao.applications import TeamMember
from xuanqiao.applications import TeamMembershipState
from xuanqiao.applications import TokenType
from xuanqiao.audit_logs import *
from xuanqiao.auto_mod import *
from xuanqiao.capabilities import *
from xuanqiao.channels import *
from xuanqiao.colors import *
from xuanqiao.colours import *
from xuanqiao.commands import *
from xuanqiao.components import *
from xuanqiao.embeds import *
from xuanqiao.emojis import *
from xuanqiao.errors import *
from xuanqiao.events.base_events import Event
from xuanqiao.events.base_events import ExceptionEvent
from xuanqiao.events.channel_events import *
from xuanqiao.events.guild_events import *
from xuanqiao.events.interaction_events import *
from xuanqiao.events.lifetime_events import *
from xuanqiao.events.member_events import *
from xuanqiao.events.message_events import *
from xuanqiao.events.monetization_events import *
from xuanqiao.events.poll_events import *
from xuanqiao.events.reaction_events import *
from xuanqiao.events.role_events import *
from xuanqiao.events.scheduled_events import *
from xuanqiao.events.shard_events import *
from xuanqiao.events.typing_events import *
from xuanqiao.events.user_events import *
from xuanqiao.events.voice_events import *
from xuanqiao.files import URL
from xuanqiao.files import Bytes
from xuanqiao.files import File
from xuanqiao.files import LazyByteIteratorish
from xuanqiao.files import Pathish
from xuanqiao.files import Rawish
from xuanqiao.files import Resourceish
from xuanqiao.guilds import *
from xuanqiao.impl import ClientCredentialsStrategy
from xuanqiao.impl import GatewayBot
from xuanqiao.impl import RESTApp
from xuanqiao.impl import RESTBot
from xuanqiao.intents import *
from xuanqiao.interactions.base_interactions import *
from xuanqiao.interactions.command_interactions import *
from xuanqiao.interactions.component_interactions import *
from xuanqiao.interactions.modal_interactions import *
from xuanqiao.invites import *
from xuanqiao.iterators import *
from xuanqiao.locales import *
from xuanqiao.messages import *
from xuanqiao.monetization import *
from xuanqiao.permissions import *
from xuanqiao.polls import *
from xuanqiao.presences import *
from xuanqiao.scheduled_events import *
from xuanqiao.sessions import *
from xuanqiao.snowflakes import SearchableSnowflakeish
from xuanqiao.snowflakes import SearchableSnowflakeishOr
from xuanqiao.snowflakes import Snowflake
from xuanqiao.snowflakes import Snowflakeish
from xuanqiao.snowflakes import SnowflakeishOr
from xuanqiao.snowflakes import SnowflakeishSequence
from xuanqiao.snowflakes import Unique
from xuanqiao.soundboard import *
from xuanqiao.stage_instances import *
from xuanqiao.stickers import *
from xuanqiao.templates import *
from xuanqiao.traits import *
from xuanqiao.undefined import UNDEFINED
from xuanqiao.undefined import UndefinedNoneOr
from xuanqiao.undefined import UndefinedOr
from xuanqiao.undefined import UndefinedType
from xuanqiao.users import *
from xuanqiao.voices import *
from xuanqiao.webhooks import *
