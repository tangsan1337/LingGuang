from __future__ import annotations

import abc
import asyncio
import functools
import importlib
import inspect
import logging
import pathlib
import sys
import traceback
import typing as t
from contextlib import suppress

import xuanqiao
from xuanqiao import alluka
from xuanqiao.arc.abc.command import CallableCommandBase
from xuanqiao.arc.abc.command import _CommandSettings
from xuanqiao.arc.abc.plugin import PluginBase
from xuanqiao.arc.command.message import MessageCommand
from xuanqiao.arc.command.slash import SlashCommand
from xuanqiao.arc.command.slash import SlashGroup
from xuanqiao.arc.command.slash import SlashSubCommand
from xuanqiao.arc.command.slash import SlashSubGroup
from xuanqiao.arc.command.user import UserCommand
from xuanqiao.arc.context import AutodeferMode
from xuanqiao.arc.context import Context
from xuanqiao.arc.errors import ExtensionLoadError
from xuanqiao.arc.errors import ExtensionUnloadError
from xuanqiao.arc.internal import reload as reload_
from xuanqiao.arc.internal.sync import _sync_commands
from xuanqiao.arc.internal.types import AppT
from xuanqiao.arc.internal.types import BuilderT
from xuanqiao.arc.internal.types import CommandLocaleRequestT
from xuanqiao.arc.internal.types import CustomLocaleRequestT
from xuanqiao.arc.internal.types import ErrorHandlerCallbackT
from xuanqiao.arc.internal.types import HookT
from xuanqiao.arc.internal.types import InjectionHookT
from xuanqiao.arc.internal.types import LifeCycleHookT
from xuanqiao.arc.internal.types import OptionLocaleRequestT
from xuanqiao.arc.internal.types import PostHookT
from xuanqiao.arc.internal.types import ResponseBuilderT
from xuanqiao.arc.locale import CommandLocaleRequest
from xuanqiao.arc.locale import LocaleResponse
from xuanqiao.arc.locale import OptionLocaleRequest

if t.TYPE_CHECKING:
    import typing_extensions as te

    from xuanqiao.arc.abc.command import CommandBase
    from xuanqiao.arc.abc.concurrency_limiting import ConcurrencyLimiterProto
    from xuanqiao.arc.command import SlashCommandLike

__all__ = ("Client",)


T = t.TypeVar("T")
DefaultT = t.TypeVar("DefaultT")
P = t.ParamSpec("P")

logger = logging.getLogger(__name__)


class Client(t.Generic[AppT], abc.ABC):
    """The abstract base class for an `arc` client.
    See [`GatewayClientBase`][xuanqiao.arc.client.GatewayClientBase] and [`RESTClientBase`][xuanqiao.arc.client.RESTClientBase] for implementations.

    Parameters
    ----------
    app : AppT
        The application this client is for.
    default_enabled_guilds : t.Sequence[xuanqiao.Snowflake] | None
        The guilds that slash commands will be registered in by default
    autosync : bool
        Whether to automatically sync commands on startup
    autodefer : bool | AutodeferMode
        Whether to automatically defer commands that take longer than 2 seconds to respond
        This applies to all commands, and can be overridden on a per-command basis.
    default_permissions : xuanqiao.Permissions | xuanqiao.UndefinedType
        The default permissions for commands
        This applies to all commands, and can be overridden on a per-command basis.
    is_nsfw : bool
        Whether to mark commands as NSFW
        This applies to all commands, and can be overridden on a per-command basis.
    integration_types : t.Sequence[xuanqiao.ApplicationIntegrationType] | xuanqiao.UndefinedType
        The integration types that commands will support the installation of
        This applies to all commands, and can be overridden on a per-command basis.
    invocation_contexts : t.Sequence[xuanqiao.ApplicationContextType] | xuanqiao.UndefinedType
        The context types that commands can be invoked in
        This applies to all commands, and can be overridden on a per-command basis
    provided_locales : t.Sequence[xuanqiao.Locale] | None
        The locales that will be provided to the client by locale provider callbacks
    injector : alluka.Client | None
        If you already have an injector instance, you may pass it here.
        Otherwise, a new one will be created by default.
    """

    __slots__: t.Sequence[str] = (
        "_active_extension",
        "_app",
        "_application",
        "_autosync",
        "_cmd_settings",
        "_command_locale_provider",
        "_concurrency_limiter",
        "_custom_locale_provider",
        "_default_enabled_guilds",
        "_error_handler",
        "_extension_states",
        "_hooks",
        "_injection_hooks",
        "_injector",
        "_loaded_extensions",
        "_message_commands",
        "_option_locale_provider",
        "_owner_ids",
        "_plugins",
        "_post_hooks",
        "_provided_locales",
        "_shutdown_hooks",
        "_slash_commands",
        "_started",
        "_startup_hooks",
        "_tasks",
        "_user_commands",
    )

    def __init__(
        self,
        app: AppT,
        *,
        default_enabled_guilds: t.Sequence[xuanqiao.Snowflakeish | xuanqiao.PartialGuild]
        | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        autosync: bool = True,
        autodefer: bool | AutodeferMode = True,
        default_permissions: xuanqiao.Permissions | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        is_nsfw: bool = False,
        integration_types: t.Sequence[xuanqiao.ApplicationIntegrationType] = [
            xuanqiao.ApplicationIntegrationType.GUILD_INSTALL
        ],
        invocation_contexts: t.Sequence[xuanqiao.ApplicationContextType] = [
            xuanqiao.ApplicationContextType.GUILD,
            xuanqiao.ApplicationContextType.PRIVATE_CHANNEL,
            xuanqiao.ApplicationContextType.BOT_DM,
        ],
        provided_locales: t.Sequence[xuanqiao.Locale] | None = None,
        injector: alluka.abc.Client | None = None,
    ) -> None:
        self._app = app
        self._default_enabled_guilds = (
            tuple(xuanqiao.Snowflake(i) for i in default_enabled_guilds)
            if default_enabled_guilds is not xuanqiao.UNDEFINED
            else xuanqiao.UNDEFINED
        )
        self._autosync = autosync
        self._provided_locales: t.Sequence[xuanqiao.Locale] | None = provided_locales
        self._cmd_settings = _CommandSettings(
            autodefer=AutodeferMode(autodefer),
            default_permissions=default_permissions,
            invocation_contexts=invocation_contexts,
            integration_types=integration_types,
            is_nsfw=is_nsfw,
        )

        self._slash_commands: dict[str, SlashCommandLike[te.Self]] = {}
        self._message_commands: dict[str, MessageCommand[te.Self]] = {}
        self._user_commands: dict[str, UserCommand[te.Self]] = {}
        self._injector: alluka.abc.Client = injector or alluka.Client()
        self._plugins: dict[str, PluginBase[te.Self]] = {}
        self._loaded_extensions: list[str] = []
        self._extension_states: dict[str, reload_.ExtensionState] = {}
        self._active_extension: str | None = None
        self._hooks: list[HookT[te.Self]] = []
        self._post_hooks: list[PostHookT[te.Self]] = []
        self._injection_hooks: list[InjectionHookT[te.Self]] = []
        self._owner_ids: list[xuanqiao.Snowflake] = []
        self._tasks: set[asyncio.Task[t.Any]] = set()
        self._started: asyncio.Event = asyncio.Event()
        self._application: xuanqiao.Application | None = None
        self._error_handler: ErrorHandlerCallbackT[te.Self] | None = None
        self._concurrency_limiter: ConcurrencyLimiterProto[te.Self] | None = None
        self._startup_hooks: list[LifeCycleHookT[te.Self]] = []
        self._shutdown_hooks: list[LifeCycleHookT[te.Self]] = []
        self._command_locale_provider: CommandLocaleRequestT | None = None
        self._option_locale_provider: OptionLocaleRequestT | None = None
        self._custom_locale_provider: CustomLocaleRequestT | None = None

        self._injector.set_type_dependency(Client[t.Any], self)
        self._injector.set_type_dependency(Client, self)
        self._injector.set_type_dependency(type(self), self)

    @property
    @abc.abstractmethod
    def is_rest(self) -> bool:
        """Whether the app is a rest client or a gateway client.

        This controls the client response flow, if True, `Client.handle_command_interaction` and `Client.handle_autocomplete_interaction`
        will return interaction response builders to be sent back to Discord, otherwise they will return None.
        """

    @property
    def _commands(self) -> t.Mapping[xuanqiao.CommandType, t.Mapping[str, CommandBase[te.Self, t.Any]]]:
        """All top-level commands added to this client, categorized by command type.

        !!! note
            This does not include subcommands & subgroups due to implementation details, therefore
            you should use [`Client.walk_commands()`][xuanqiao.arc.abc.client.Client.walk_commands] instead.
        """
        return {
            xuanqiao.CommandType.SLASH: self._slash_commands,
            xuanqiao.CommandType.MESSAGE: self._message_commands,
            xuanqiao.CommandType.USER: self._user_commands,
        }

    @property
    def app(self) -> AppT:
        """The application this client is for."""
        return self._app

    @property
    def rest(self) -> xuanqiao.api.RESTClient:
        """The REST client of the underyling app."""
        return self.app.rest

    @property
    def application(self) -> xuanqiao.Application | None:
        """The application object for this client. This is fetched on startup."""
        return self._application

    @property
    def injector(self) -> alluka.abc.Client:
        """The injector for this client."""
        return self._injector

    @property
    def default_enabled_guilds(self) -> t.Sequence[xuanqiao.Snowflake] | xuanqiao.UndefinedType:
        """The guilds that slash commands will be registered in by default."""
        return self._default_enabled_guilds

    @property
    def plugins(self) -> t.Mapping[str, PluginBase[te.Self]]:
        """The plugins added to this client."""
        return self._plugins

    @property
    def hooks(self) -> t.MutableSequence[HookT[te.Self]]:
        """The pre-execution hooks for this client."""
        return self._hooks

    @property
    def post_hooks(self) -> t.MutableSequence[PostHookT[te.Self]]:
        """The post-execution hooks for this client."""
        return self._post_hooks

    @property
    def owner_ids(self) -> t.Sequence[xuanqiao.Snowflake]:
        """The IDs of the owners of this application."""
        return self._owner_ids

    @property
    def error_handler(self) -> ErrorHandlerCallbackT[te.Self] | None:
        """The error handler for this client."""
        return self._error_handler

    @property
    def concurrency_limiter(self) -> ConcurrencyLimiterProto[te.Self] | None:
        """The concurrency limiter for this client."""
        return self._concurrency_limiter

    @property
    def is_started(self) -> bool:
        """Whether the client has started up."""
        return self._started.is_set()

    def _add_command(self, command: CommandBase[te.Self, t.Any]) -> None:
        """Add a command to this client. Called by include hooks."""
        if isinstance(command, (SlashCommand, SlashGroup)):
            self._slash_commands[command.name] = command
        elif isinstance(command, MessageCommand):
            self._message_commands[command.name] = command
        elif isinstance(command, UserCommand):
            self._user_commands[command.name] = command

    def _remove_command(self, command: CommandBase[te.Self, t.Any]) -> None:
        """Remove a command from this client. Called by remove hooks."""
        if isinstance(command, (SlashCommand, SlashGroup)):
            self._slash_commands.pop(command.name, None)
        elif isinstance(command, MessageCommand):
            self._message_commands.pop(command.name, None)
        elif isinstance(command, UserCommand):
            self._user_commands.pop(command.name, None)

    def _active_extension_state(self) -> reload_.ExtensionState | None:
        """Return the state of the extension that is currently being loaded, if any."""
        if self._active_extension is None:
            return None

        return self._extension_states.get(self._active_extension)

    def _track_subscription(self, remover: t.Callable[[], None]) -> None:
        """Record how to remove a subscription made while an extension is loaded."""
        if (state := self._active_extension_state()) is not None:
            state.subscriptions.append(remover)

    def _rollback_extension(self, state: reload_.ExtensionState) -> None:
        """Undo everything recorded in an extension state."""
        for task in state.tasks:
            task.cancel()

        for plugin in reversed(state.plugins):
            with suppress(Exception):
                if self._plugins.get(plugin.name) is plugin:
                    plugin._client_remove_hook()

        for command in reversed(state.commands):
            with suppress(Exception):
                if command.plugin is None and self._commands[command.command_type].get(command.name) is command:
                    command._client_remove_hook(self)

        for remover in state.subscriptions:
            with suppress(Exception):
                remover()

        for type_, previous in state.dependencies.items():
            if previous is reload_.MISSING:
                with suppress(Exception):
                    self._injector.remove_type_dependency(type_)
                continue

            self._injector.set_type_dependency(type_, previous)

    def _purge_extension_modules(
        self,
        path: str,
        state: reload_.ExtensionState | None,
    ) -> None:
        """Remove an extension and its private helper modules from `sys.modules`."""
        names = {name for name in sys.modules if name == path or name.startswith(path + ".")}

        if state is not None:
            shared = {
                name for other, other_state in self._extension_states.items() if other != path for name in other_state.modules
            }
            names.update(state.modules - shared)

        for name in names:
            reload_.remove_bytecode(name)

        reload_.purge_modules(names)

    async def _on_startup(self) -> None:
        """Called when the client is starting up.
        Fetches application, syncs commands, calls user-defined startup.
        """
        self._application = await self.app.rest.fetch_application()

        owner_ids = [self._application.owner.id]

        if self._application.team is not None:
            owner_ids.extend(member for member in self._application.team.members)

        self._owner_ids = owner_ids

        logger.debug(f"Fetched application: '{self.application}'")

        if self._autosync:
            await _sync_commands(self)

        try:
            for hook in self._startup_hooks:
                try:
                    await hook(self)
                except Exception as e:
                    logger.error(f"Error in startup hook '{hook.__name__}': {e}")
                    traceback.print_exc()
        finally:
            self._started.set()

    async def _on_shutdown(self) -> None:
        """Called when the client is shutting down.
        Reserved for internal shutdown logic.
        """
        for hook in self._shutdown_hooks:
            try:
                await hook(self)
            except Exception as e:
                logger.error(f"Error in shutdown hook '{hook.__name__}': {e}")
                traceback.print_exc()

        for task in self._tasks:
            task.cancel()

    async def _on_error(self, ctx: Context[te.Self], exception: Exception) -> None:
        if self._error_handler is not None:
            try:
                return await self._error_handler(ctx, exception)
            except Exception as e:
                exception = e

        print(f"Unhandled error in command '{ctx.command.name}' callback: {exception}", file=sys.stderr)
        traceback.print_exception(type(exception), exception, exception.__traceback__, file=sys.stderr)
        with suppress(Exception):
            # Try to respond to make autodefer less jarring when a command fails.
            if ctx.is_valid:
                await ctx.respond("❌ Something went wrong. Please contact the bot developer.")

    async def _create_overriding_ctx_for_command(self, ctx: Context[te.Self]) -> alluka.OverridingContext:
        inj_ctx = alluka.OverridingContext.from_client(self.injector)

        for hook in self._injection_hooks:
            res = hook(ctx, inj_ctx)

            if inspect.isawaitable(res):
                await res
        return inj_ctx

    def _provide_command_locale(self, request: CommandLocaleRequest) -> LocaleResponse:
        """Provide a locale for a command."""
        if self._command_locale_provider is None:
            return LocaleResponse(name=request.command.name, description=getattr(request.command, "description", None))

        return self._command_locale_provider(request)

    def _provide_option_locale(self, request: OptionLocaleRequest) -> LocaleResponse:
        """Provide a locale for an option."""
        if self._option_locale_provider is None:
            return LocaleResponse(name=request.option.name, description=request.option.description)

        return self._option_locale_provider(request)

    def create_task(self, coro: t.Coroutine[t.Any, t.Any, T]) -> asyncio.Task[T]:
        """Create a task and add it to the client's internal task set.

        This can be used for "fire and forget" task creation.

        Parameters
        ----------
        coro : t.Coroutine[t.Any, t.Any, T]
            The coroutine to create a task for.

        Returns
        -------
        asyncio.Task[T]
            The created task.
        """
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

        if (state := self._active_extension_state()) is not None:
            state.tasks.add(task)

        return task

    async def wait_until_started(self) -> None:
        """Wait until the client has started up."""
        await self._started.wait()

    async def on_command_interaction(self, interaction: xuanqiao.CommandInteraction) -> ResponseBuilderT | None:
        """Should be called when a command interaction is sent by Discord.

        Parameters
        ----------
        interaction : xuanqiao.CommandInteraction
            The interaction that was created.

        Returns
        -------
        ResponseBuilderT | None
            The response builder to send back to Discord, if using a REST client.
        """
        command = None

        match interaction.command_type:
            case xuanqiao.CommandType.SLASH:
                command = self._slash_commands.get(interaction.command_name)
            case xuanqiao.CommandType.MESSAGE:
                command = self._message_commands.get(interaction.command_name)
            case xuanqiao.CommandType.USER:
                command = self._user_commands.get(interaction.command_name)
            case _:
                pass

        if command is None:
            logger.warning(f"Received interaction for unknown command '{interaction.command_name}'.")
            return None

        fut = await command.invoke(interaction)

        if fut is None:
            return None

        try:
            return await asyncio.wait_for(fut, timeout=3.0)
        except TimeoutError:
            logger.warning(
                f"Timed out waiting for response from command: '{interaction.command_name} ({interaction.command_type})'"
                f" Did you forget to respond?"
            )

    async def on_autocomplete_interaction(
        self, interaction: xuanqiao.AutocompleteInteraction
    ) -> xuanqiao.api.InteractionAutocompleteBuilder | None:
        """Should be called when an autocomplete interaction is sent by Discord.

        Parameters
        ----------
        interaction : xuanqiao.AutocompleteInteraction
            The interaction that was created.

        Returns
        -------
        xuanqiao.api.InteractionAutocompleteBuilder | None
            The autocomplete builder to send back to Discord, if using a REST client.
        """
        command = self._slash_commands.get(interaction.command_name)

        if command is None:
            logger.warning(f"Received autocomplete interaction for unknown command '{interaction.command_name}'.")
            return None

        return await command._on_autocomplete(interaction)

    @t.overload
    def find_command(
        self, command_type: t.Literal[xuanqiao.CommandType.USER], full_name: str
    ) -> UserCommand[te.Self] | None: ...

    @t.overload
    def find_command(
        self, command_type: t.Literal[xuanqiao.CommandType.MESSAGE], full_name: str
    ) -> MessageCommand[te.Self] | None: ...

    @t.overload
    def find_command(
        self, command_type: t.Literal[xuanqiao.CommandType.SLASH], full_name: str
    ) -> SlashCommand[te.Self] | SlashSubCommand[te.Self] | SlashGroup[te.Self] | SlashSubGroup[te.Self] | None: ...

    def find_command(self, command_type: xuanqiao.CommandType, full_name: str) -> t.Any | None:
        """Find a given command by it's fully qualified name.

        For instance, to locate a slash subcommand with the name `foo` in a group `bar`, you would pass `bar foo`.

        Parameters
        ----------
        command_type : xuanqiao.CommandType
            The type of command to search for.
        full_name : str
            The fully qualified name of the command.

        Returns
        -------
        t.Any | None
            The command if found, otherwise None.
        """
        if command_type is xuanqiao.CommandType.MESSAGE:
            return self._message_commands.get(full_name)
        if command_type is xuanqiao.CommandType.USER:
            return self._user_commands.get(full_name)

        if command_type is not xuanqiao.CommandType.SLASH:
            return None

        command_parts = full_name.split(" ")

        if len(command_parts) == 1:
            return self._slash_commands.get(command_parts[0])

        base_cmd = self._slash_commands.get(command_parts[0])

        if not isinstance(base_cmd, SlashGroup):
            return None

        subcmd = base_cmd.children.get(command_parts[1])

        if len(command_parts) == 2:
            return subcmd

        if not isinstance(subcmd, SlashSubGroup):
            return None

        return subcmd.children.get(command_parts[2])

    @t.overload
    def walk_commands(
        self, command_type: t.Literal[xuanqiao.CommandType.USER], *, callable_only: bool = False
    ) -> t.Iterator[UserCommand[te.Self]]: ...

    @t.overload
    def walk_commands(
        self, command_type: t.Literal[xuanqiao.CommandType.MESSAGE], *, callable_only: bool = False
    ) -> t.Iterator[MessageCommand[te.Self]]: ...

    @t.overload
    def walk_commands(
        self, command_type: t.Literal[xuanqiao.CommandType.SLASH], *, callable_only: t.Literal[False] = False
    ) -> t.Iterator[
        SlashCommand[te.Self] | SlashSubCommand[te.Self] | SlashGroup[te.Self] | SlashSubGroup[te.Self]
    ]: ...

    @t.overload
    def walk_commands(
        self, command_type: t.Literal[xuanqiao.CommandType.SLASH], *, callable_only: t.Literal[True]
    ) -> t.Iterator[SlashCommand[te.Self] | SlashSubCommand[te.Self]]: ...

    def walk_commands(
        self, command_type: xuanqiao.CommandType, *, callable_only: bool = False
    ) -> t.Iterator[t.Any]:
        """Iterate over all commands of a certain type added to this plugin.

        Parameters
        ----------
        command_type : xuanqiao.CommandType
            The type of commands to return.
        callable_only : bool
            Whether to only return commands that are directly callable.
            If True, command groups and subgroups will be skipped.
            This is only applicable to slash commands.

        Yields
        ------
        CommandT[te.Self]
            The next command that matches the given criteria.

        Example
        --------
        ```py
        for cmd in plugin.walk_commands(xuanqiao.CommandType.SLASH):
            print(cmd.name)
        ```

        !!! tip
            To iterate over all types of commands, you may use [`itertools.chain()`][itertools.chain]:

            ```py
            import itertools

            for cmd in itertools.chain(
                plugin.walk_commands(xuanqiao.CommandType.SLASH),
                plugin.walk_commands(xuanqiao.CommandType.MESSAGE),
                plugin.walk_commands(xuanqiao.CommandType.USER),
            ):
                print(cmd.name)
            ```
        """
        if xuanqiao.CommandType.SLASH is command_type:
            for command in self._slash_commands.values():
                if isinstance(command, SlashCommand):
                    yield command
                    continue

                if not callable_only:
                    yield command

                for sub in command.children.values():
                    if isinstance(sub, SlashSubCommand):
                        yield sub
                        continue

                    if not callable_only:
                        yield sub

                    for subsub in sub.children.values():
                        yield subsub

        elif xuanqiao.CommandType.MESSAGE is command_type:
            for command in self._message_commands.values():
                yield command

        elif xuanqiao.CommandType.USER is command_type:
            for command in self._user_commands.values():
                yield command

    @t.overload
    def include(
        self,
    ) -> t.Callable[[CallableCommandBase[te.Self, BuilderT]], CallableCommandBase[te.Self, BuilderT]]: ...

    @t.overload
    def include(self, command: CallableCommandBase[te.Self, BuilderT]) -> CallableCommandBase[te.Self, BuilderT]: ...

    def include(
        self, command: CallableCommandBase[te.Self, BuilderT] | None = None
    ) -> (
        CallableCommandBase[te.Self, BuilderT]
        | t.Callable[[CallableCommandBase[te.Self, BuilderT]], CallableCommandBase[te.Self, BuilderT]]
    ):
        """Decorator to add a command to this client.

        !!! note
            This should be the **last** (topmost) decorator on a command.

        Parameters
        ----------
        command : CommandBase[te.Self, BuilderT]
            The command to add.

        Raises
        ------
        RuntimeError
            If the command is already added to a plugin.

        Example
        --------
        ```py
        @client.include # Add the command to the client.
        @arc.slash_command("cmd", "A command.")
        async def cmd(ctx: arc.GatewayContext) -> None:
            ...
        ```
        """

        def decorator(command: CallableCommandBase[te.Self, BuilderT]) -> CallableCommandBase[te.Self, BuilderT]:
            if command.plugin is not None:
                raise RuntimeError(
                    f"Command '{command.name}' is already registered with plugin '{command.plugin.name}'."
                    f"\nYou should use '{type(self).__name__}.add_plugin()' to add the entire plugin to the client."
                )

            if existing := self._commands[command.command_type].get(command.name):
                logger.warning(
                    f"Shadowing already registered command '{command.name}'. Did you define multiple commands with the same name?"
                )
                existing._client_remove_hook(self)

            command._client_include_hook(self)

            if (state := self._active_extension_state()) is not None:
                state.commands.append(command)

            return command

        if command is not None:
            return decorator(command)

        return decorator

    def include_slash_group(
        self,
        name: str,
        description: str = "No description provided.",
        *,
        guilds: t.Sequence[xuanqiao.Snowflakeish | xuanqiao.PartialGuild] | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        autodefer: bool | AutodeferMode | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        invocation_contexts: t.Sequence[xuanqiao.ApplicationContextType] | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        integration_types: t.Sequence[xuanqiao.ApplicationIntegrationType] | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        default_permissions: xuanqiao.Permissions | xuanqiao.UndefinedType = xuanqiao.UNDEFINED,
        name_localizations: t.Mapping[xuanqiao.Locale, str] | None = None,
        description_localizations: t.Mapping[xuanqiao.Locale, str] | None = None,
        is_nsfw: bool = False,
    ) -> SlashGroup[te.Self]:
        """Add a new slash command group to this client.

        Parameters
        ----------
        name : str
            The name of the slash command group.
        description : str
            The description of the slash command group.
        guilds : t.Sequence[xuanqiao.Snowflake] | xuanqiao.UndefinedType
            The guilds to register the slash command group in
        autodefer : bool | AutodeferMode
            If True, all commands in this group will automatically defer if it is taking longer than 2 seconds to respond.
            This can be overridden on a per-subcommand basis.
        integration_types : t.Sequence[xuanqiao.ApplicationIntegrationType] | xuanqiao.UndefinedType
            The integration types this group supports the installation of
        invocation_contexts : t.Sequence[xuanqiao.ApplicationContextType] | xuanqiao.UndefinedType
            The context types this group can be invoked in
        default_permissions : xuanqiao.Permissions | xuanqiao.UndefinedType
            The default permissions for the slash command group
        name_localizations : dict[xuanqiao.Locale, str]
            The name of the slash command group in different locales
        description_localizations : dict[xuanqiao.Locale, str]
            The description of the slash command group in different locales
        is_nsfw : bool
            Whether the slash command group is only usable in NSFW channels

        Returns
        -------
        SlashGroup[te.Self]
            The slash command group that was created.

        !!! note
            Parameters left as `xuanqiao.UNDEFINED` will be inherited from the parent client.

        Example
        --------
        ```py
        group = client.include_slash_group("Group", "A group of commands.")

        @group.include
        @arc.slash_subcommand(name="Command", description="A command.")
        async def cmd(ctx: arc.GatewayContext) -> None:
            await ctx.respond("Hello!")
        ```
        """
        guild_ids = tuple(xuanqiao.Snowflake(i) for i in guilds) if guilds is not xuanqiao.UNDEFINED else xuanqiao.UNDEFINED

        group: SlashGroup[te.Self] = SlashGroup(
            name=name,
            description=description,
            guilds=guild_ids,
            autodefer=AutodeferMode(autodefer) if isinstance(autodefer, bool) else autodefer,
            invocation_contexts=invocation_contexts,
            integration_types=integration_types,
            default_permissions=default_permissions,
            name_localizations=name_localizations or {},
            description_localizations=description_localizations or {},
            is_nsfw=is_nsfw,
        )
        group._client_include_hook(self)

        if (state := self._active_extension_state()) is not None:
            state.commands.append(group)

        return group

    def add_plugin(self, plugin: PluginBase[te.Self]) -> te.Self:
        """Add a plugin to this client.

        Parameters
        ----------
        plugin : Plugin[te.Self]
            The plugin to add.

        Returns
        -------
        te.Self
            The client for chaining calls.
        """
        plugin._client_include_hook(self)

        if (state := self._active_extension_state()) is not None:
            state.plugins.append(plugin)

        return self

    def remove_plugin(self, plugin: str | PluginBase[te.Self]) -> te.Self:
        """Remove a plugin from this client.

        Parameters
        ----------
        plugin : str | Plugin[te.Self]
            The plugin or name of the plugin to remove.

        Raises
        ------
        ValueError
            If there is no plugin with the given name.

        Returns
        -------
        te.Self
            The client for chaining calls.
        """
        if isinstance(plugin, PluginBase):
            if plugin not in self.plugins.values():
                raise ValueError(f"Plugin '{plugin.name}' is not registered with this client.")
            plugin._client_remove_hook()
            return self

        pg = self.plugins.get(plugin)

        if pg is None:
            raise ValueError(f"Plugin '{plugin}' is not registered with this client.")

        pg._client_remove_hook()
        return self

    def set_concurrency_limit(self, limiter: ConcurrencyLimiterProto[te.Self]) -> te.Self:
        """Set the concurrency limiter for this client.

        Parameters
        ----------
        limiter : ConcurrencyLimiterProto[te.Self]
            The concurrency limiter to set.

        Returns
        -------
        te.Self
            The client for chaining calls.
        """
        self._concurrency_limiter = limiter
        return self

    @t.overload
    def add_hook(self, hook: HookT[te.Self]) -> te.Self: ...

    @t.overload
    def add_hook(self) -> t.Callable[[HookT[te.Self]], HookT[te.Self]]: ...

    def add_hook(self, hook: HookT[te.Self] | None = None) -> te.Self | t.Callable[[HookT[te.Self]], HookT[te.Self]]:
        """Add a pre-execution hook to this client.
        This hook will be executed before **every command** that is added to this client.

        Parameters
        ----------
        hook : HookT[te.Self]
            The hook to add.

        Returns
        -------
        te.Self
            The client for chaining calls.

        See Also
        --------
        - [`Client.add_post_hook`][xuanqiao.arc.client.Client.add_post_hook]
        """
        if hook is not None:
            self._hooks.append(hook)
            return self

        def decorator(hook: HookT[te.Self]) -> HookT[te.Self]:
            self._hooks.append(hook)
            return hook

        return decorator

    @t.overload
    def add_post_hook(self, hook: PostHookT[te.Self]) -> te.Self: ...

    @t.overload
    def add_post_hook(self) -> t.Callable[[PostHookT[te.Self]], PostHookT[te.Self]]: ...

    def add_post_hook(
        self, hook: PostHookT[te.Self] | None = None
    ) -> te.Self | t.Callable[[PostHookT[te.Self]], PostHookT[te.Self]]:
        """Add a post-execution hook to this client.
        This hook will be executed after **every command** that is added to this client.

        !!! warning
            Post-execution hooks will be called even if the command callback raises an exception.

        Parameters
        ----------
        hook : PostHookT[te.Self]
            The hook to add.

        Returns
        -------
        te.Self
            The client for chaining calls.

        See Also
        --------
        - [`Client.add_hook`][xuanqiao.arc.client.Client.add_hook]
        """
        if hook is not None:
            self._post_hooks.append(hook)
            return self

        def decorator(hook: PostHookT[te.Self]) -> PostHookT[te.Self]:
            self._post_hooks.append(hook)
            return hook

        return decorator

    @t.overload
    def add_injection_hook(self, hook: InjectionHookT[te.Self]) -> te.Self: ...

    @t.overload
    def add_injection_hook(self) -> t.Callable[[InjectionHookT[te.Self]], InjectionHookT[te.Self]]: ...

    def add_injection_hook(
        self, hook: InjectionHookT[te.Self] | None = None
    ) -> te.Self | t.Callable[[InjectionHookT[te.Self]], InjectionHookT[te.Self]]:
        """Add an injection hook to this client.
        This hook will be called when a command is called, and an OverridingContext is passed, allowing you to inject dependencies for the command call.

        Parameters
        ----------
        hook : InjectionHookT[te.Self]
            The hook to add.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        -------
        ```py
        @client.add_injection_hook
        async def inject(ctx: arc.GatewayContext, inj_ctx: arc.InjectorOverridingContext) -> None:
            foo: MyType = example_data[ctx.guild_id]
            inj_ctx.set_type_dependency(MyType, foo)
        ```

        See Also
        --------
        - [`Client.set_type_dependency`][xuanqiao.arc.client.Client.set_type_dependency]
        """
        if hook is not None:
            self._injection_hooks.append(hook)
            return self

        def decorator(hook: InjectionHookT[te.Self]) -> InjectionHookT[te.Self]:
            self._injection_hooks.append(hook)
            return hook

        return decorator

    def remove_injection_hook(self, hook: InjectionHookT[te.Self]) -> te.Self:
        """Remove an injection hook from this client.

        Parameters
        ----------
        hook : InjectionHookT[te.Self]
            The hook to remove.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Raises
        ------
        ValueError
            If the hook is not registered with this client.
        """
        self._injection_hooks.remove(hook)
        return self

    @t.overload
    def set_error_handler(self, handler: ErrorHandlerCallbackT[te.Self]) -> te.Self: ...

    @t.overload
    def set_error_handler(self) -> t.Callable[[ErrorHandlerCallbackT[te.Self]], te.Self]: ...

    def set_error_handler(
        self, handler: ErrorHandlerCallbackT[te.Self] | None = None
    ) -> te.Self | t.Callable[[ErrorHandlerCallbackT[te.Self]], te.Self]:
        """Decorator to set the error handler for this client.

        This will be called when a command callback raises an exception
        that is not handled by any other error handlers.

        Parameters
        ----------
        handler : ErrorHandlerCallbackT[te.Self]
            The error handler to set.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        @client.set_error_handler
        async def error_handler_func(ctx: arc.GatewayContext, exception: Exception) -> None:
            await ctx.respond(f"❌ Something went wrong: {exception}")
        ```

        !!! warning
            Errors that cannot be handled by the error handler should be re-raised.
            Otherwise tracebacks will not be printed to stderr.

        Or, as a function:

        ```py
        client.set_error_handler(error_handler_func)
        ```
        """

        def decorator(handler: ErrorHandlerCallbackT[te.Self]) -> te.Self:
            self._error_handler = handler
            return self

        if handler is not None:
            return decorator(handler)

        return decorator

    @t.overload
    def add_startup_hook(self, hook: LifeCycleHookT[te.Self]) -> te.Self: ...

    @t.overload
    def add_startup_hook(self) -> t.Callable[[LifeCycleHookT[te.Self]], te.Self]: ...

    def add_startup_hook(
        self, hook: LifeCycleHookT[te.Self] | None = None
    ) -> te.Self | t.Callable[[LifeCycleHookT[te.Self]], te.Self]:
        """Decorator to add a startup hook for this client.

        This will be called when the client starts up.

        Parameters
        ----------
        hook : LifeCycleHookT[te.Self]
            The startup hook to add.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        @client.add_startup_hook
        async def startup_hook(client: arc.GatewayClient) -> None:
            print("Client started up!")
        ```

        Or, as a function:

        ```py
        client.add_startup_hook(startup_hook)
        ```
        """

        def decorator(handler: LifeCycleHookT[te.Self]) -> te.Self:
            self._startup_hooks.append(handler)
            return self

        if hook is not None:
            return decorator(hook)

        return decorator

    @t.overload
    def add_shutdown_hook(self, hook: LifeCycleHookT[te.Self]) -> te.Self: ...

    @t.overload
    def add_shutdown_hook(self) -> t.Callable[[LifeCycleHookT[te.Self]], te.Self]: ...

    def add_shutdown_hook(
        self, hook: LifeCycleHookT[te.Self] | None = None
    ) -> te.Self | t.Callable[[LifeCycleHookT[te.Self]], te.Self]:
        """Decorator to add a shutdown hook for this client.

        This will be called when the client shuts down.

        Parameters
        ----------
        hook : LifeCycleHookT[te.Self]
            The shutdown hook to add.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        @client.add_shutdown_hook
        async def shutdown_hook(client: arc.GatewayClient) -> None:
            print("Client shut down!")
        ```

        Or, as a function:

        ```py
        client.add_shutdown_hook(shutdown_hook)
        ```
        """

        def decorator(handler: LifeCycleHookT[te.Self]) -> te.Self:
            self._shutdown_hooks.append(handler)
            return self

        if hook is not None:
            return decorator(hook)

        return decorator

    @t.overload
    def set_command_locale_provider(self, provider: CommandLocaleRequestT) -> te.Self: ...

    @t.overload
    def set_command_locale_provider(self) -> t.Callable[[CommandLocaleRequestT], te.Self]: ...

    def set_command_locale_provider(
        self, provider: CommandLocaleRequestT | None = None
    ) -> te.Self | t.Callable[[CommandLocaleRequestT], te.Self]:
        """Decorator to set the command locale provider for this client.

        This will be called for each command for each locale.

        Parameters
        ----------
        provider : CommandLocaleRequestT
            The command locale provider to set.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        @client.set_command_locale_provider
        def command_locale_provider(request: arc.CommandLocaleRequest) -> arc.LocaleResponse:
            ...
        ```

        Or, as a function:

        ```py
        client.set_command_locale_provider(command_locale_provider)
        ```
        """

        def decorator(provider: CommandLocaleRequestT) -> te.Self:
            self._command_locale_provider = provider
            return self

        if provider is not None:
            return decorator(provider)

        return decorator

    @t.overload
    def set_option_locale_provider(self, provider: OptionLocaleRequestT) -> te.Self: ...

    @t.overload
    def set_option_locale_provider(self) -> t.Callable[[OptionLocaleRequestT], te.Self]: ...

    def set_option_locale_provider(
        self, provider: OptionLocaleRequestT | None = None
    ) -> te.Self | t.Callable[[OptionLocaleRequestT], te.Self]:
        """Decorator to set the option locale provider for this client.

        This will be called for each option of each command for each locale.

        Parameters
        ----------
        provider : OptionLocaleRequestT
            The option locale provider to set.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        @client.set_option_locale_provider
        def option_locale_provider(request: arc.OptionLocaleRequest) -> arc.LocaleResponse:
            ...
        ```

        Or, as a function:

        ```py
        client.set_option_locale_provider(option_locale_provider)
        ```
        """

        def decorator(provider: OptionLocaleRequestT) -> te.Self:
            self._option_locale_provider = provider
            return self

        if provider is not None:
            return decorator(provider)

        return decorator

    @t.overload
    def set_custom_locale_provider(self, provider: CustomLocaleRequestT) -> te.Self: ...

    @t.overload
    def set_custom_locale_provider(self) -> t.Callable[[CustomLocaleRequestT], te.Self]: ...

    def set_custom_locale_provider(
        self, provider: CustomLocaleRequestT | None = None
    ) -> te.Self | t.Callable[[CustomLocaleRequestT], te.Self]:
        """Decorator to set the custom locale provider for this client.

        This will be called for each custom locale request performed via [`Context.loc()`][xuanqiao.arc.context.base.Context.loc].

        Parameters
        ----------
        provider : CustomLocaleRequestT
            The custom locale provider to set.

        Example
        --------
        ```py
        @client.set_custom_locale_provider
        def custom_locale_provider(request: arc.CustomLocaleRequest) -> str:
            ...
        ```

        Or, as a function:

        ```py
        client.set_custom_locale_provider(custom_locale_provider)
        ```
        """

        def decorator(provider: CustomLocaleRequestT) -> te.Self:
            self._custom_locale_provider = provider
            return self

        if provider is not None:
            return decorator(provider)

        return decorator

    def load_extension(self, path: str) -> te.Self:
        """Load a python module with path `path` as an extension.
        This will import the module, and call it's loader function.

        Parameters
        ----------
        path : str
            The path to the module to load.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Raises
        ------
        ValueError
            If the module does not have a loader.

        Example
        --------
        ```py
        client = arc.GatewayClient(...)
        client.load_extension("extension")

        # In extension.py

        plugin = arc.GatewayPlugin("test_plugin")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        ```

        See Also
        --------
        - [`@arc.loader`][xuanqiao.arc.extension.loader]
        - [`Client.load_extensions_from`][xuanqiao.arc.client.Client.load_extensions_from]
        - [`Client.unload_extension`][xuanqiao.arc.client.Client.unload_extension]
        - [`Client.reload_extension`][xuanqiao.arc.client.Client.reload_extension]
        """
        parents = path.split(".")
        name = parents.pop()

        pkg = ".".join(parents)

        if pkg:
            name = "." + name

        if path in self._loaded_extensions:
            raise ExtensionLoadError(f"Extension '{path}' is already loaded.")

        before = set(sys.modules)

        with reload_.track_imports() as imported:
            module = importlib.import_module(path, package=pkg)

            loader = getattr(module, "__arc_extension_loader__", None)

            if loader is None:
                raise ValueError(f"Module '{path}' does not have a loader.")

            state = reload_.ExtensionState()
            previous = self._active_extension
            self._extension_states[path] = state
            self._active_extension = path

            try:
                loader(self)
            except BaseException:
                self._active_extension = previous
                self._extension_states.pop(path, None)
                self._rollback_extension(state)
                reload_.purge_modules({name for name in sys.modules if name == path or name.startswith(path + ".")})
                raise

        self._active_extension = previous
        state.modules = (
            reload_.collect_extension_modules(before) | reload_.filter_project_modules(imported) | {path}
        )
        self._loaded_extensions.append(path)
        logger.info(f"Loaded extension: '{path}'")

        return self

    def load_extensions_from(self, dir_path: str | pathlib.Path, recursive: bool = False) -> te.Self:
        """Load all python modules in a directory as extensions.
        This will import the modules, and call their loader functions.

        Parameters
        ----------
        dir_path : str
            The path to the directory to load extensions from.
        recursive : bool
            Whether to load extensions from subdirectories

        Returns
        -------
        te.Self
            The client for chaining calls.

        Raises
        ------
        ExtensionLoadError
            If `dir_path` does not exist or is not a directory.
        ExtensionLoadError
            If a module does not have a loader defined.

        Example
        --------
        ```py
        client = arc.GatewayClient(...)
        client.load_extensions_from("extensions/foo")
        ```

        See Also
        --------
        - [`@arc.loader`][xuanqiao.arc.extension.loader]
        - [`Client.load_extension`][xuanqiao.arc.client.Client.load_extension]
        - [`Client.unload_extension`][xuanqiao.arc.client.Client.unload_extension]
        """
        if isinstance(dir_path, str):
            dir_path = pathlib.Path(dir_path)

        try:
            dir_path = dir_path.resolve().relative_to(pathlib.Path.cwd())
        except ValueError:
            raise ExtensionLoadError("dir_path must be relative to the current working directory.")

        if not dir_path.is_dir():
            raise ExtensionLoadError("dir_path must exist and be a directory.")

        globfunc = dir_path.rglob if recursive else dir_path.glob
        loaded = 0

        for file in globfunc(r"**/[!_]*.py"):
            module_path = ".".join(file.as_posix()[:-3].split("/"))
            self.load_extension(module_path)
            loaded += 1

        if loaded == 0:
            logger.warning(f"No extensions were found at '{dir_path}'.")

        return self

    def unload_extension(self, path: str) -> te.Self:
        """Unload a python module with path `path` as an extension.

        Parameters
        ----------
        path : str
            The path to the module to unload.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Raises
        ------
        ExtensionUnloadError
            If the module is not loaded, or if it has no unloader and no tracked state.

        See Also
        --------
        - [`Client.load_extension`][xuanqiao.arc.client.Client.load_extension]
        - [`Client.load_extensions_from`][xuanqiao.arc.client.Client.load_extensions_from]
        - [`Client.reload_extension`][xuanqiao.arc.client.Client.reload_extension]
        """
        parents = path.split(".")
        name = parents.pop()

        pkg = ".".join(parents)

        if pkg:
            name = "." + name

        if path not in self._loaded_extensions:
            raise ExtensionUnloadError(f"Extension '{path}' is not loaded.")

        module = sys.modules.get(path) or importlib.import_module(path, package=pkg)

        unloader = getattr(module, "__arc_extension_unloader__", None)
        state = self._extension_states.pop(path, None)

        if unloader is None and state is None:
            raise ExtensionUnloadError(f"Module '{path}' does not have an unloader.")

        try:
            if unloader is not None:
                unloader(self)
        finally:
            if state is not None:
                self._rollback_extension(state)

            self._loaded_extensions.remove(path)
            self._purge_extension_modules(path, state)

        logger.info(f"Unloaded extension: '{path}'")

        return self

    def _compile_extension_sources(self, path: str, state: reload_.ExtensionState | None) -> None:
        """Compile the source of an extension before it is unloaded."""
        module_names: set[str] = set(state.modules) if state is not None else set()
        module_names.add(path)

        for module_name in module_names:
            module = sys.modules.get(module_name)
            file = getattr(module, "__file__", None)

            if not file or not file.endswith(".py"):
                continue

            compile(pathlib.Path(file).read_bytes(), file, "exec")

    def reload_extension(self, path: str, *, modules: t.Iterable[str] = ()) -> te.Self:
        """Reload a python module with path `path` as an extension.

        The module is unloaded, purged from `sys.modules` together with its private
        helper modules, imported again and loaded. Everything the previous load
        registered (plugins, commands, listeners, type dependencies and tasks) is
        removed in the process.

        If the new source has a syntax error the old extension is left untouched, since
        the files are compiled before anything is unloaded.

        Parameters
        ----------
        path : str
            The path to the module to reload. If it is not loaded it is simply loaded.
        modules : t.Iterable[str]
            Additional modules to purge before importing, for example a helper module
            that is shared with another extension. Only modules belonging to this
            extension are taken into account, and modules still used by another loaded
            extension are kept.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        client.reload_extension("extensions.music")
        ```

        See Also
        --------
        - [`Client.reload_extensions`][xuanqiao.arc.client.Client.reload_extensions]
        - [`Client.load_extension`][xuanqiao.arc.client.Client.load_extension]
        - [`Client.unload_extension`][xuanqiao.arc.client.Client.unload_extension]
        """
        return self.reload_extensions([path], modules=modules)

    def reload_extensions(self, paths: t.Iterable[str], *, modules: t.Iterable[str] = ()) -> te.Self:
        """Reload several extensions in one pass.

        All extensions are unloaded before any of them is loaded again. A helper module
        shared by several extensions is therefore purged and imported once, and every
        extension ends up sharing the same new module object.

        Sources are compiled first: if any of them has a syntax error the method raises
        and no extension is unloaded, so the running code stays alive.

        Parameters
        ----------
        paths : t.Iterable[str]
            The modules to reload. Modules that are not loaded are simply loaded.
        modules : t.Iterable[str]
            Additional modules to purge, for example the helper that was just edited.
            Only modules belonging to the reloaded extensions are taken into account.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Raises
        ------
        SyntaxError
            If any source file of the reloaded extensions cannot be compiled.

        Example
        --------
        ```py
        client.reload_extensions(["extensions.music", "extensions.queue"])
        ```

        See Also
        --------
        - [`Client.reload_extension`][xuanqiao.arc.client.Client.reload_extension]
        """
        unique = list(dict.fromkeys(paths))
        reloadable: list[str] = []
        new: list[str] = []

        for path in unique:
            if path in self._loaded_extensions:
                self._compile_extension_sources(path, self._extension_states.get(path))
                reloadable.append(path)
            else:
                new.append(path)

        for path in new:
            self.load_extension(path)

        if not reloadable:
            return self

        owned = set(reloadable)
        live: set[str] = set()

        for path, state in self._extension_states.items():
            if path in reloadable:
                owned.update(state.modules)
            else:
                live.update(state.modules)

        # Modules used by an extension that is not reloading are left alone, so both
        # extensions keep sharing a single module object.
        extras = {
            module
            for module in modules
            if module not in live
            and module not in owned
            and any(module == path or module.startswith(path + ".") for path in reloadable)
        }

        for path in reloadable:
            self.unload_extension(path)

        for module in extras:
            reload_.remove_bytecode(module)

        reload_.purge_modules(extras)

        for path in reloadable:
            self.load_extension(path)

        return self


    def set_type_dependency(self, type_: type[T], instance: T) -> te.Self:
        """Set a type dependency for this client. This can then be injected into all arc callbacks.

        Parameters
        ----------
        type_ : type[T]
            The type of the dependency.
        instance : T
            The instance of the dependency.

        Returns
        -------
        te.Self
            The client for chaining calls.

        Example
        --------
        ```py
        class MyDependency:
            def __init__(self, value: str):
                self.value = value

        client.set_type_dependency(MyDependency, MyDependency("Hello!"))

        @client.include
        @arc.slash_command("cmd", "A command.")
        async def cmd(ctx: arc.GatewayContext, dep: MyDependency = arc.inject()) -> None:
            await ctx.respond(dep.value)
        ```

        See Also
        --------
        - [`Client.get_type_dependency`][xuanqiao.arc.client.Client.get_type_dependency]
            A method to get dependencies for the client.

        - [`Client.inject_dependencies`][xuanqiao.arc.client.Client.inject_dependencies]
            A decorator to inject dependencies into arbitrary functions.
        """
        if (state := self._active_extension_state()) is not None and type_ not in state.dependencies:
            state.dependencies[type_] = self._injector.get_type_dependency(type_, default=reload_.MISSING)

        self._injector.set_type_dependency(type_, instance)
        return self

    @t.overload
    def get_type_dependency(self, type_: type[T]) -> T: ...

    @t.overload
    def get_type_dependency(self, type_: type[T], *, default: DefaultT) -> T | DefaultT: ...

    def get_type_dependency(
        self, type_: type[T], *, default: DefaultT | xuanqiao.UndefinedType = xuanqiao.UNDEFINED
    ) -> T | DefaultT:
        """Get a type dependency for this client.

        Parameters
        ----------
        type_ : type[T]
            The type of the dependency.
        default : DefaultT
            The default value to return if the dependency does not exist.
            If not provided, this will raise an exception if the dependency does not exist.

        Returns
        -------
        T | DefaultT
            The instance of the dependency, if it exists, otherwise `default`.

        Raises
        ------
        KeyError
            If the dependency does not exist and `default` was not provided.
        """
        if default is xuanqiao.UNDEFINED:
            return self._injector.get_type_dependency(type_)
        return self._injector.get_type_dependency(type_, default=default)

    @t.overload
    def inject_dependencies(self, func: t.Callable[P, T]) -> t.Callable[P, T]: ...

    @t.overload
    def inject_dependencies(self) -> t.Callable[[t.Callable[P, T]], t.Callable[P, T]]: ...

    def inject_dependencies(
        self, func: t.Callable[P, T] | None = None
    ) -> t.Callable[P, T] | t.Callable[[t.Callable[P, T]], t.Callable[P, T]]:
        """Decorator to inject dependencies into the decorated function.

        !!! note
            Command callbacks are automatically injected with dependencies,
            thus this decorator is not needed for them.

        Example
        --------
        ```py
        class MyDependency:
            def __init__(self, value: str):
                self.value = value

        client.set_type_dependency(MyDependency, MyDependency("Hello!"))

        @client.inject_dependencies
        def my_func(dep: MyDependency = arc.inject()) -> None:
            print(dep.value)

        my_func() # Prints "Hello!"
        ```

        See Also
        --------
        - [`Client.set_type_dependency`][xuanqiao.arc.client.Client.set_type_dependency]
            A method to set dependencies for the client.
        """

        def decorator(func: t.Callable[P, T]) -> t.Callable[P, T]:
            if inspect.iscoroutinefunction(func):

                @functools.wraps(func)
                async def decorator_async(*args: P.args, **kwargs: P.kwargs) -> T:
                    return await self.injector.call_with_async_di(func, *args, **kwargs)

                return decorator_async  # pyright: ignore reportGeneralTypeIssues

            @functools.wraps(func)
            def decorator_inner(*args: P.args, **kwargs: P.kwargs) -> T:
                return self.injector.call_with_di(func, *args, **kwargs)

            return decorator_inner

        if func is not None:
            return decorator(func)

        return decorator

    async def resync_commands(self, *, guild: xuanqiao.Snowflakeish | None = None) -> None:
        """Synchronize the commands registered in this client with Discord.

        !!! warning
            Calling this is expensive, and should only be done when absolutely necessary.
            The client automatically syncs commands on startup, unless the `autosync` parameter
            is set to `False` when creating the client.

        Parameters
        ----------
        guild : xuanqiao.Snowflakeish | None
            If provided, every command is registered in this guild instead of globally.
            Guild commands update instantly, which is useful during development.

        Raises
        ------
        RuntimeError
            If `Client.application` is `None`.
            This usually only happens if `Client.resync_commands` is called before `Client.on_startup`.
        """
        await _sync_commands(self, force_guild=guild)

    async def purge_all_commands(self, guild: xuanqiao.SnowflakeishOr[xuanqiao.PartialGuild] | None = None) -> None:
        """Purge all commands registered on Discord. This can be used to clean up commands.

        !!! warning
            This will remove all commands registered on Discord, **including commands not registered by this client**.

        Parameters
        ----------
        guild : xuanqiao.SnowflakeishOr[xuanqiao.PartialGuild] | None
            The guild to purge commands from
            If a `guild` is not provided, this will purge global commands.



        Raises
        ------
        RuntimeError
            If `Client.application` is `None`.
            This usually only happens if `Client.purge_all_commands` is called before `Client.on_startup`.
        """
        if self.application is None:
            raise RuntimeError(f"Cannot purge commands before '{type(self).__name__}.application' is fetched.")

        if guild is not None:
            guild_id = xuanqiao.Snowflake(guild)
            await self.rest.set_application_commands(self.application, [], guild_id)
        else:
            await self.rest.set_application_commands(self.application, [])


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
