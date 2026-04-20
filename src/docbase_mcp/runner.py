from __future__ import annotations

import asyncio
import json
import os
import shutil
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from .errors import (
    DocBaseCommandFailedError,
    DocBaseCommandTimeoutError,
    DocBaseExecutableNotFoundError,
    DocBaseInvalidJsonError,
    MissingEnvironmentVariableError,
)
from .models import DocBaseCommandResult

SubprocessFactory = Callable[..., Awaitable[asyncio.subprocess.Process]]
RequiredEnvironmentVariables = Sequence[str]
_DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES = ("DOCBASE_TEAM_DOMAIN", "DOCBASE_TOKEN")


class DocBaseCliRunner:
    def __init__(
        self,
        *,
        executable_name: str = "docbase",
        timeout_seconds: float = 60.0,
        which: Callable[[str], str | None] = shutil.which,
        subprocess_factory: SubprocessFactory = asyncio.create_subprocess_exec,
    ) -> None:
        self._executable_name = executable_name
        self._timeout_seconds = timeout_seconds
        self._which = which
        self._subprocess_factory = subprocess_factory
        self._resolved_executable: str | None = None

    async def run_json(
        self,
        command: Sequence[str],
        *,
        env_overrides: Mapping[str, str] | None = None,
        required_env_vars: RequiredEnvironmentVariables = _DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES,
    ) -> DocBaseCommandResult:
        stdout, _ = await self._run_command(
            command,
            env_overrides=env_overrides,
            required_env_vars=required_env_vars,
        )

        try:
            payload: Any = json.loads(stdout)
        except json.JSONDecodeError as error:
            raise DocBaseInvalidJsonError(command=command, stdout=stdout) from error

        return DocBaseCommandResult(command=list(command), data=payload)

    async def run_output(
        self,
        command: Sequence[str],
        *,
        env_overrides: Mapping[str, str] | None = None,
        required_env_vars: RequiredEnvironmentVariables = _DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES,
    ) -> DocBaseCommandResult:
        stdout, stderr = await self._run_command(
            command,
            env_overrides=env_overrides,
            required_env_vars=required_env_vars,
        )
        output: str | None = None
        if stdout:
            output = stdout
        elif stderr:
            output = stderr
        return DocBaseCommandResult(command=list(command), data=output)

    async def _run_command(
        self,
        command: Sequence[str],
        *,
        env_overrides: Mapping[str, str] | None = None,
        required_env_vars: RequiredEnvironmentVariables = _DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES,
    ) -> tuple[str, str]:
        executable = self._resolve_executable()
        environment = self._build_environment(env_overrides, required_env_vars=required_env_vars)
        process = await self._subprocess_factory(
            executable,
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=environment,
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(),
                timeout=self._timeout_seconds,
            )
        except TimeoutError as error:
            process.kill()
            await process.wait()
            raise DocBaseCommandTimeoutError(command, self._timeout_seconds) from error

        stdout = stdout_bytes.decode("utf-8", errors="replace").strip()
        stderr = stderr_bytes.decode("utf-8", errors="replace").strip()

        if process.returncode != 0:
            raise DocBaseCommandFailedError(
                command=command,
                exit_code=process.returncode or -1,
                stdout=stdout,
                stderr=stderr,
            )

        return stdout, stderr

    def _resolve_executable(self) -> str:
        if self._resolved_executable is None:
            resolved = self._which(self._executable_name)
            if resolved is None:
                raise DocBaseExecutableNotFoundError()
            self._resolved_executable = resolved
        return self._resolved_executable

    def _build_environment(
        self,
        env_overrides: Mapping[str, str] | None = None,
        *,
        required_env_vars: RequiredEnvironmentVariables = _DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES,
    ) -> dict[str, str]:
        environment = os.environ.copy()
        if env_overrides:
            for variable_name, value in env_overrides.items():
                normalized_value = value.strip()
                if normalized_value:
                    environment[variable_name] = normalized_value

        for variable_name in required_env_vars:
            value = environment.get(variable_name)
            if value is None or not value.strip():
                raise MissingEnvironmentVariableError(variable_name)

        return environment
