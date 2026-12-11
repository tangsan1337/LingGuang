from __future__ import annotations

import typing as t

import xuanqiao
from xuanqiao.arc.abc.option import ConverterOption
from xuanqiao.arc.abc.option import OptionType

if t.TYPE_CHECKING:
    from xuanqiao.arc.abc.option import CommandOptionBase
    from xuanqiao.arc.internal.types import ClientT


OPTIONTYPE_TO_TYPE: dict[OptionType, type[t.Any]] = {
    OptionType.STRING: str,
    OptionType.INTEGER: int,
    OptionType.BOOLEAN: bool,
    OptionType.USER: xuanqiao.PartialUser,
    OptionType.CHANNEL: xuanqiao.PartialChannel,
    OptionType.ROLE: xuanqiao.Role,
    OptionType.MENTIONABLE: xuanqiao.Unique,
    OptionType.FLOAT: float,
    OptionType.ATTACHMENT: xuanqiao.Attachment,
    OptionType.COLOR: xuanqiao.Color,
    OptionType.MEMBER: xuanqiao.Member,
    OptionType.EMOJI: xuanqiao.Emoji,
}
"""Used for runtime type checking in Context.get_option, not much else at the moment."""


def resolve_snowflake_value(
    value: xuanqiao.Snowflake, opt_type: xuanqiao.OptionType | int, resolved: xuanqiao.ResolvedOptionData
) -> t.Any:
    """Resolve a snowflake value into a resolved option.

    Parameters
    ----------
    value : xuanqiao.Snowflake
        The snowflake value to resolve.
    opt_type : xuanqiao.OptionType | int
        The type of the option.
    resolved : xuanqiao.ResolvedOptionData
        The resolved option data of the interaction.

    Returns
    -------
    Any
        The resolved snowflake value.

    Raises
    ------
    ValueError
        If the option type is not a valid option type.
    """
    match opt_type:
        case xuanqiao.OptionType.USER:
            out = resolved.members.get(value) or resolved.users[value]
        case xuanqiao.OptionType.ATTACHMENT:
            out = resolved.attachments[value]
        case xuanqiao.OptionType.CHANNEL:
            out = resolved.channels[value]
        case xuanqiao.OptionType.ROLE:
            out = resolved.roles[value]
        case xuanqiao.OptionType.MENTIONABLE:
            out = resolved.members.get(value) or resolved.users.get(value) or resolved.roles[value]
        case _:
            raise ValueError(f"Unexpected option type '{opt_type}.'")

    return out


def resolve_options(
    local_options: t.MutableMapping[str, CommandOptionBase[ClientT, t.Any, t.Any]],
    incoming_options: t.Sequence[xuanqiao.CommandInteractionOption],
    resolved: xuanqiao.ResolvedOptionData | None,
) -> dict[str, t.Any]:
    """Resolve the options into kwargs for the callback.

    Parameters
    ----------
    local_options : t.MutableMapping[str, Option[t.Any, t.Any]]
        The options of the locally stored command.
    incoming_options : t.Sequence[xuanqiao.CommandInteractionOption]
        The options of the interaction.
    resolved : xuanqiao.ResolvedOptionData
        The resolved option data of the interaction.

    Returns
    -------
    dict[str, Any]
        The resolved options as kwargs, ready to be passed to the callback.
    """
    option_kwargs: dict[str, t.Any] = {}

    for opt in local_options.values():
        inter_opt = next((o for o in incoming_options if o.name == opt.name), None)

        if inter_opt is None:
            continue

        if isinstance(inter_opt.value, xuanqiao.Snowflake) and resolved:
            option_kwargs[opt.arg_name] = resolve_snowflake_value(inter_opt.value, inter_opt.type, resolved)

        elif isinstance(inter_opt.value, xuanqiao.Snowflake):
            raise ValueError(f"Missing resolved option data for '{inter_opt.name}'.")
        else:
            option_kwargs[opt.arg_name] = inter_opt.value

        if isinstance(opt, ConverterOption):
            option_kwargs[opt.arg_name] = opt._convert_value(option_kwargs[opt.arg_name])  # pyright: ignore

    return option_kwargs
