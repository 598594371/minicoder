from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from minicoder.config import (
    DeepSeekConfig,
)

from minicoder.model.types import (
    ModelResponse,
    ToolCall,
)


class ModelError(RuntimeError):
    """
    Recoverable failure while communicating with
    the language model API.
    """


class ModelClient(ABC):
    """
    Provider-independent model interface used by Agent.
    """

    @abstractmethod
    def complete(
        self,
        messages: List[Dict[str, Any]],
        tool_definitions: List[Dict[str, Any]],
    ) -> ModelResponse:
        raise NotImplementedError


class DeepSeekClient(ModelClient):
    """
    Minimal DeepSeek V4 Chat Completions client.

    Uses Python's standard library instead of an external SDK.
    """

    def __init__(
        self,
        config: Optional[DeepSeekConfig] = None,
    ) -> None:

        if config is None:
            config = (
                DeepSeekConfig.from_env()
            )

        self.config = config

        api_key = os.environ.get(
            config.api_key_env
        )

        if not api_key:
            raise ModelError(
                "Missing DeepSeek API key. "
                "Set the {} environment variable.".format(
                    config.api_key_env
                )
            )

        self._api_key = api_key

    def complete(
        self,
        messages: List[Dict[str, Any]],
        tool_definitions: List[Dict[str, Any]],
    ) -> ModelResponse:

        if not isinstance(
            messages,
            list,
        ) or not messages:
            raise ModelError(
                "messages must be a non-empty list."
            )

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "stream": False,
            "max_tokens": (
                self.config.max_tokens
            ),
        }

        if tool_definitions:

            payload["tools"] = (
                self._convert_tools(
                    tool_definitions
                )
            )

            payload[
                "tool_choice"
            ] = "auto"

        if self.config.thinking_enabled:

            payload["thinking"] = {
                "type": "enabled",
            }

            payload[
                "reasoning_effort"
            ] = (
                self.config.reasoning_effort
            )

        else:

            payload["thinking"] = {
                "type": "disabled",
            }

        data = self._post_json(
            payload
        )

        return self._parse_response(
            data
        )

    def _convert_tools(
        self,
        definitions: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Convert MiniCoder's generic tool definitions into
        DeepSeek/OpenAI-compatible function tool definitions.
        """

        tools: List[
            Dict[str, Any]
        ] = []

        for definition in definitions:

            if not isinstance(
                definition,
                dict,
            ):
                raise ModelError(
                    "Tool definition must be a dictionary."
                )

            name = definition.get(
                "name"
            )

            description = (
                definition.get(
                    "description",
                    "",
                )
            )

            parameters = (
                definition.get(
                    "parameters",
                    {
                        "type": "object",
                        "properties": {},
                    },
                )
            )

            if not isinstance(
                name,
                str,
            ) or not name:
                raise ModelError(
                    "Tool definition is missing "
                    "a valid name."
                )

            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": (
                            description
                        ),
                        "parameters": (
                            parameters
                        ),
                    },
                }
            )

        return tools

    def _post_json(
        self,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:

        endpoint = (
            self.config.base_url.rstrip("/")
            + "/chat/completions"
        )

        try:
            body = json.dumps(
                payload,
                ensure_ascii=False,
            ).encode(
                "utf-8"
            )

        except (
            TypeError,
            ValueError,
        ) as exc:
            raise ModelError(
                "Could not serialize DeepSeek request."
            ) from exc

        request = urllib.request.Request(
            endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": (
                    "Bearer {}".format(
                        self._api_key
                    )
                ),
                "Content-Type": (
                    "application/json"
                ),
                "Accept": (
                    "application/json"
                ),
                "User-Agent": (
                    "MiniCoder/0.1"
                ),
            },
        )

        try:

            with urllib.request.urlopen(
                request,
                timeout=(
                    self.config
                    .request_timeout_sec
                ),
            ) as response:

                raw_response = (
                    response.read()
                )

        except urllib.error.HTTPError as exc:

            try:
                error_body = (
                    exc.read()
                    .decode(
                        "utf-8",
                        errors="replace",
                    )
                )
            except OSError:
                error_body = ""

            raise ModelError(
                "DeepSeek API returned HTTP {}: {}".format(
                    exc.code,
                    error_body[:2000],
                )
            ) from exc

        except urllib.error.URLError as exc:

            raise ModelError(
                "Could not reach DeepSeek API: {}".format(
                    exc.reason
                )
            ) from exc

        except socket.timeout as exc:

            raise ModelError(
                "DeepSeek API request timed out."
            ) from exc

        except OSError as exc:

            raise ModelError(
                "DeepSeek API request failed: {}".format(
                    str(exc)
                )
            ) from exc

        try:
            data = json.loads(
                raw_response.decode(
                    "utf-8"
                )
            )

        except (
            UnicodeDecodeError,
            json.JSONDecodeError,
        ) as exc:
            raise ModelError(
                "DeepSeek API returned invalid JSON."
            ) from exc

        if not isinstance(
            data,
            dict,
        ):
            raise ModelError(
                "DeepSeek API returned an unexpected "
                "response type."
            )

        return data

    def _parse_response(
        self,
        data: Dict[str, Any],
    ) -> ModelResponse:

        choices = data.get(
            "choices"
        )

        if not isinstance(
            choices,
            list,
        ) or not choices:
            raise ModelError(
                "DeepSeek response contains no choices."
            )

        choice = choices[0]

        if not isinstance(
            choice,
            dict,
        ):
            raise ModelError(
                "DeepSeek response choice is invalid."
            )

        message = choice.get(
            "message"
        )

        if not isinstance(
            message,
            dict,
        ):
            raise ModelError(
                "DeepSeek response contains no "
                "valid assistant message."
            )

        content = message.get(
            "content"
        )

        if (
            content is not None
            and not isinstance(
                content,
                str,
            )
        ):
            content = str(
                content
            )

        raw_tool_calls = (
            message.get(
                "tool_calls"
            )
            or []
        )

        if not isinstance(
            raw_tool_calls,
            list,
        ):
            raise ModelError(
                "DeepSeek tool_calls field is invalid."
            )

        tool_calls: List[
            ToolCall
        ] = []

        for raw_call in raw_tool_calls:

            tool_call = (
                self._parse_tool_call(
                    raw_call
                )
            )

            tool_calls.append(
                tool_call
            )

        assistant_message: Dict[
            str,
            Any,
        ] = {
            "role": "assistant",
            "content": content,
        }

        if (
            "reasoning_content"
            in message
        ):
            assistant_message[
                "reasoning_content"
            ] = message.get(
                "reasoning_content"
            )

        if raw_tool_calls:
            assistant_message[
                "tool_calls"
            ] = raw_tool_calls

        finish_reason = choice.get(
            "finish_reason",
            "",
        )

        if not isinstance(
            finish_reason,
            str,
        ):
            finish_reason = str(
                finish_reason
            )

        usage = data.get(
            "usage"
        )

        if not isinstance(
            usage,
            dict,
        ):
            usage = {}

        return ModelResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
            assistant_message=(
                assistant_message
            ),
            usage=usage,
        )

    def _parse_tool_call(
        self,
        raw_call: Any,
    ) -> ToolCall:

        if not isinstance(
            raw_call,
            dict,
        ):
            raise ModelError(
                "DeepSeek returned an invalid tool call."
            )

        call_id = raw_call.get(
            "id"
        )

        if not isinstance(
            call_id,
            str,
        ) or not call_id:
            raise ModelError(
                "DeepSeek tool call is missing an id."
            )

        function = raw_call.get(
            "function"
        )

        if not isinstance(
            function,
            dict,
        ):
            raise ModelError(
                "DeepSeek tool call is missing "
                "function information."
            )

        name = function.get(
            "name"
        )

        if not isinstance(
            name,
            str,
        ) or not name:
            raise ModelError(
                "DeepSeek tool call is missing "
                "a function name."
            )

        raw_arguments = function.get(
            "arguments",
            "{}",
        )

        if not isinstance(
            raw_arguments,
            str,
        ):
            raw_arguments = str(
                raw_arguments
            )

        arguments: Dict[
            str,
            Any,
        ] = {}

        parse_error: Optional[
            str
        ] = None

        try:
            parsed_arguments = (
                json.loads(
                    raw_arguments
                )
            )

            if not isinstance(
                parsed_arguments,
                dict,
            ):
                parse_error = (
                    "Tool arguments must decode "
                    "to a JSON object."
                )
            else:
                arguments = (
                    parsed_arguments
                )

        except json.JSONDecodeError as exc:

            parse_error = (
                "Invalid JSON tool arguments: {}".format(
                    str(exc)
                )
            )

        return ToolCall(
            id=call_id,
            name=name,
            arguments=arguments,
            raw_arguments=raw_arguments,
            parse_error=parse_error,
        )