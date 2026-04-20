from types import SimpleNamespace

import pytest
from mcp.server.transport_security import TransportSecurityMiddleware

import docbase_mcp.server as server
from docbase_mcp.commands import build_auth_status_command, build_delete_post_command, build_list_tags_command
from docbase_mcp.models import GetPostInput
from docbase_mcp.server import RuntimeOptions, configure_runtime, parse_runtime_options


def test_parse_runtime_options_defaults_to_stdio() -> None:
    options = parse_runtime_options([], {})

    assert options == RuntimeOptions(
        transport="stdio",
        host="127.0.0.1",
        port=8000,
        allowed_hosts=(),
        allowed_origins=(),
        disable_dns_rebinding_protection=False,
    )


def test_parse_runtime_options_reads_http_env_defaults() -> None:
    options = parse_runtime_options(
        [],
        {
            "DOCBASE_MCP_TRANSPORT": "streamable-http",
            "DOCBASE_MCP_HOST": "0.0.0.0",
            "DOCBASE_MCP_PORT": "9000",
            "DOCBASE_MCP_ALLOWED_HOSTS": "docbase-mcp:*,librechat-mcp:*",
            "DOCBASE_MCP_ALLOWED_ORIGINS": "http://librechat:3080",
        },
    )

    assert options == RuntimeOptions(
        transport="streamable-http",
        host="0.0.0.0",
        port=9000,
        allowed_hosts=("docbase-mcp:*", "librechat-mcp:*"),
        allowed_origins=("http://librechat:3080",),
        disable_dns_rebinding_protection=False,
    )


def test_configure_runtime_updates_server_settings() -> None:
    fake_server = SimpleNamespace(
        settings=SimpleNamespace(host="127.0.0.1", port=8000, transport_security=None)
    )

    configure_runtime(
        fake_server,
        RuntimeOptions(
            transport="streamable-http",
            host="0.0.0.0",
            port=9100,
            allowed_hosts=("docbase-mcp:*",),
            allowed_origins=(),
            disable_dns_rebinding_protection=False,
        ),
    )

    assert fake_server.settings.host == "0.0.0.0"
    assert fake_server.settings.port == 9100
    assert fake_server.settings.transport_security.enable_dns_rebinding_protection is True
    assert "docbase-mcp:*" in fake_server.settings.transport_security.allowed_hosts
    assert "localhost:*" in fake_server.settings.transport_security.allowed_hosts

    middleware = TransportSecurityMiddleware(fake_server.settings.transport_security)

    assert middleware._validate_host("docbase-mcp:8025")


def test_parse_runtime_options_can_disable_dns_rebinding_protection() -> None:
    options = parse_runtime_options(
        [],
        {
            "DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION": "true",
        },
    )

    assert options.disable_dns_rebinding_protection is True


@pytest.mark.asyncio
async def test_docbase_list_tags_uses_docbase_token_request_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}
    expected_result = object()

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return expected_result

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"DOCBASE_TOKEN": "header-token"})
        )
    )

    result = await server.docbase_list_tags(ctx=ctx)

    assert result is expected_result
    assert captured_runner_args["command"] == build_list_tags_command()
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "header-token"}


@pytest.mark.asyncio
async def test_docbase_list_tags_accepts_x_docbase_token_request_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return {"ok": True}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"x-docbase-token": "header-token"})
        )
    )

    await server.docbase_list_tags(ctx=ctx)

    assert captured_runner_args["command"] == build_list_tags_command()
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "header-token"}


@pytest.mark.asyncio
async def test_docbase_list_tags_prefers_docbase_token_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return {"ok": True}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(
                headers={
                    "DOCBASE_TOKEN": "preferred-token",
                    "x-docbase-token": "fallback-token",
                }
            )
        )
    )

    await server.docbase_list_tags(ctx=ctx)

    assert captured_runner_args["command"] == build_list_tags_command()
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "preferred-token"}


@pytest.mark.asyncio
async def test_docbase_delete_post_uses_output_runner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_output(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
            required_env_vars: tuple[str, ...] = ("DOCBASE_TEAM_DOMAIN", "DOCBASE_TOKEN"),
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            captured_runner_args["required_env_vars"] = required_env_vars
            return {"ok": True}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"DOCBASE_TOKEN": "header-token"})
        )
    )

    await server.docbase_delete_post(GetPostInput(post_id=42), ctx=ctx)

    assert captured_runner_args["command"] == build_delete_post_command(GetPostInput(post_id=42))
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "header-token"}
    assert captured_runner_args["required_env_vars"] == ("DOCBASE_TEAM_DOMAIN", "DOCBASE_TOKEN")


@pytest.mark.asyncio
async def test_docbase_auth_status_does_not_require_docbase_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
            required_env_vars: tuple[str, ...] = ("DOCBASE_TEAM_DOMAIN", "DOCBASE_TOKEN"),
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            captured_runner_args["required_env_vars"] = required_env_vars
            return {"auth_method": "token"}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"x-docbase-token": "header-token"})
        )
    )

    await server.docbase_auth_status(ctx=ctx)

    assert captured_runner_args["command"] == build_auth_status_command()
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "header-token"}
    assert captured_runner_args["required_env_vars"] == ()
