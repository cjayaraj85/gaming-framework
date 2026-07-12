"""Decorator helpers for keeping agent tool metadata in sync with functions."""

from __future__ import annotations

import inspect
import types
from collections.abc import Callable
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints

from .actions import Action, ActionRegistry

tools: dict[str, dict[str, Any]] = {}
tools_by_tag: dict[str, list[str]] = {}

_SKIPPED_PARAMETERS = {"action_context", "action_agent"}


def register_tool(
    tool_name: str | None = None,
    description: str | None = None,
    parameters_override: dict[str, Any] | None = None,
    terminal: bool = False,
    tags: list[str] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register a function as an agent tool.

    The decorated function remains directly callable. Tool metadata is derived
    from the function name, docstring, signature, and type hints unless explicit
    overrides are provided.
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        metadata = get_tool_metadata(
            func=func,
            tool_name=tool_name,
            description=description,
            parameters_override=parameters_override,
            terminal=terminal,
            tags=tags,
        )
        registered_tool_name = metadata["tool_name"]
        tools[registered_tool_name] = metadata

        for tag in metadata["tags"]:
            names = tools_by_tag.setdefault(tag, [])
            if registered_tool_name not in names:
                names.append(registered_tool_name)

        setattr(func, "__game_tool_metadata__", metadata)
        return func

    return decorator


def get_tool_metadata(
    func: Callable[..., Any],
    tool_name: str | None = None,
    description: str | None = None,
    parameters_override: dict[str, Any] | None = None,
    terminal: bool = False,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Extract metadata from a function for tool registration."""

    resolved_name = tool_name or func.__name__
    resolved_description = description or (
        inspect.getdoc(func) if func.__doc__ else "No description provided."
    )
    parameters = parameters_override or _build_parameters_schema(func)

    return {
        "tool_name": resolved_name,
        "description": resolved_description,
        "parameters": parameters,
        "function": func,
        "terminal": terminal,
        "tags": list(tags or []),
    }


def action_from_metadata(metadata: dict[str, Any]) -> Action:
    """Convert decorator metadata to an executable Action."""

    return Action(
        name=metadata["tool_name"],
        function=metadata["function"],
        description=metadata["description"],
        parameters=metadata["parameters"],
        terminal=metadata["terminal"],
    )


def action_from_function(func: Callable[..., Any]) -> Action:
    """Convert a decorated function to an executable Action."""

    metadata = getattr(func, "__game_tool_metadata__", None)
    if metadata is None:
        metadata = get_tool_metadata(func)
    return action_from_metadata(metadata)


def get_registered_action(tool_name: str) -> Action | None:
    """Return one registered tool as an Action."""

    metadata = tools.get(tool_name)
    if metadata is None:
        return None
    return action_from_metadata(metadata)


def build_action_registry(tags: list[str] | None = None) -> ActionRegistry:
    """Build an ActionRegistry from decorated tools.

    When tags are provided, tools matching any supplied tag are included.
    Without tags, all decorated tools are included.
    """

    if tags is None:
        selected_names = list(tools)
    else:
        selected_names = []
        for tag in tags:
            for tool_name in tools_by_tag.get(tag, []):
                if tool_name not in selected_names:
                    selected_names.append(tool_name)

    return ActionRegistry(action_from_metadata(tools[name]) for name in selected_names)


def clear_registered_tools() -> None:
    """Clear the global decorator registry.

    This is mainly useful for tests and isolated examples.
    """

    tools.clear()
    tools_by_tag.clear()


def get_json_type(annotation: Any) -> str:
    """Map a Python type annotation to a JSON Schema scalar type."""

    origin = get_origin(annotation)
    args = get_args(annotation)

    if annotation in {str, inspect.Parameter.empty, Any}:
        return "string"
    if annotation is bool:
        return "boolean"
    if annotation is int:
        return "integer"
    if annotation is float:
        return "number"
    if annotation in {dict, object} or origin is dict:
        return "object"
    if annotation in {list, tuple, set} or origin in {list, tuple, set}:
        return "array"
    if origin is Literal:
        literal_types = {type(value) for value in args}
        if len(literal_types) == 1:
            return get_json_type(next(iter(literal_types)))
        return "string"
    union_type = getattr(types, "UnionType", None)
    if origin is Union or (union_type is not None and origin is union_type):
        non_none_args = [arg for arg in args if arg is not type(None)]
        if len(non_none_args) == 1:
            return get_json_type(non_none_args[0])
    return "string"


def _build_parameters_schema(func: Callable[..., Any]) -> dict[str, Any]:
    signature = inspect.signature(func)
    type_hints = get_type_hints(func)
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    for param_name, parameter in signature.parameters.items():
        if param_name in _SKIPPED_PARAMETERS:
            continue

        annotation = type_hints.get(param_name, str)
        param_schema = _schema_for_annotation(annotation)
        if parameter.default is not inspect.Parameter.empty:
            param_schema["default"] = parameter.default

        schema["properties"][param_name] = param_schema
        if parameter.default is inspect.Parameter.empty:
            schema["required"].append(param_name)

    return schema


def _schema_for_annotation(annotation: Any) -> dict[str, Any]:
    json_type = get_json_type(annotation)
    schema: dict[str, Any] = {"type": json_type}

    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin is Literal:
        schema["enum"] = list(args)
    elif json_type == "array":
        item_type = args[0] if args else str
        schema["items"] = {"type": get_json_type(item_type)}

    return schema
