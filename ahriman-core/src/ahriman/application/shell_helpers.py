#
# Copyright (c) 2021-2026 ahriman team.
#
# This file is part of ahriman
# (see https://github.com/arcan1s/ahriman).
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.
#
import os
import re
import shlex

from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ahriman.application.application import Application
from ahriman.core.configuration import Configuration
from ahriman.core.repository import Explorer
from ahriman.core.utils import check_output
from ahriman.models.build_status import BuildStatusEnum
from ahriman.models.dependencies import Dependencies
from ahriman.models.event import Event
from ahriman.models.log_record import LogRecord
from ahriman.models.package import Package
from ahriman.models.repository_id import RepositoryId
from ahriman.models.repository_paths import RepositoryPaths


class ShellHelpers:
    """
    helper functions exposed by the interactive Python shell

    Attributes:
        configuration(Configuration): configuration instance
        repository_id(RepositoryId): repository unique identifier
    """

    def __init__(self, repository_id: RepositoryId, configuration: Configuration) -> None:
        """
        Args:
            repository_id(RepositoryId): repository unique identifier
            configuration(Configuration): configuration instance
        """
        self.repository_id = repository_id
        self.configuration = configuration
        self._application: Application | None = None

    @property
    def application(self) -> Application:
        """
        application instance for the  current active configuration

        Returns:
            Application: application for the active repository
        """
        if self._application is None:
            self._application = Application(self.repository_id, self.configuration, report=False)
        return self._application

    @staticmethod
    def _path(path: str | Path | None) -> Path:
        """
        resolve a shell helper path against the current directory

        Args:
            path(str | Path | None): path to resolve, ``None`` or empty string will be read as current working directory

        Returns:
            Path: expanded absolute path
        """
        return Path(path or Path.cwd()).expanduser().resolve()

    @staticmethod
    def cat(path: str | Path) -> str:
        """
        read file

        Args:
            path(str | Path): file path

        Returns:
            str: file contents
        """
        return ShellHelpers._path(path).read_text(encoding="utf8", errors="backslashreplace")

    @staticmethod
    def cd(path: str | Path | None = None) -> Path:
        """
        change the current working directory

        Args:
            path(str | Path | None, optional): destination directory (Default value = None)

        Returns:
            Path: new working directory
        """
        destination = ShellHelpers._path(path)
        os.chdir(destination)
        return destination

    @staticmethod
    def find(path: str | Path | None = None, pattern: str = "*") -> list[Path]:
        """
        find all entries matching a pattern relative to the search root

        Args:
            path(str | Path | None, optional): search root (Default value = None)
            pattern(str, optional): path pattern to look up (Default value = "*")

        Returns:
            list[Path]: matching descendants sorted by path
        """
        return sorted(ShellHelpers._path(path).rglob(pattern), key=str)

    @staticmethod
    def grep(pattern: str, path: str | Path, *, ignore_case: bool = False) -> list[str]:
        """
        return lines matching a regular expression

        Args:
            pattern(str): regular expression
            path(str | Path): file path
            ignore_case(bool, optional): ignore case (Default value = False)

        Returns:
            list[str]: matching lines
        """
        source = ShellHelpers._path(path)
        expression = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
        with source.open(encoding="utf8", errors="backslashreplace") as stream:
            return [line.rstrip("\n") for line in stream if expression.search(line)]

    @staticmethod
    def head(path: str | Path, limit: int = 20) -> str:
        """
        read the first lines of a file

        Args:
            path(str | Path): file path
            limit(int, optional): line count (Default value = 20)

        Returns:
            str: selected lines

        Raises:
            ValueError: line count is negative
        """
        if limit < 0:
            raise ValueError("line count must not be negative")
        with ShellHelpers._path(path).open(encoding="utf8", errors="backslashreplace") as stream:
            return "".join(stream.readline() for _ in range(limit))

    @staticmethod
    def ls(path: str | Path | None = None) -> list[Path]:
        """
        list directory entries, including hidden entries

        Args:
            path(str | Path | None, optional): directory path (Default value = None)

        Returns:
            list[Path]: entries sorted by name
        """
        return sorted(ShellHelpers._path(path).iterdir(), key=lambda entry: entry.name)

    @staticmethod
    def sh(command: str | list[str]) -> str:
        """
        run one command and return its standard output

        Args:
            command(str | list[str]): command and arguments, parsed with shell quoting rules

        Returns:
            str: command standard output
        """
        if isinstance(command, str):
            command = shlex.split(command)
        return check_output(*command)

    @staticmethod
    def tail(path: str | Path, limit: int = 20) -> str:
        """
        read the last lines of a text file

        Args:
            path(str | Path): file path
            limit(int, optional): line count (Default value = 20)

        Returns:
            str: selected lines

        Raises:
            ValueError: line count is negative
        """
        if limit < 0:
            raise ValueError("line count must not be negative")
        if limit == 0:
            return ""
        with ShellHelpers._path(path).open(encoding="utf8", errors="backslashreplace") as stream:
            return "".join(deque(stream, maxlen=limit))

    def dependencies(self, package_base: str) -> Dependencies:
        """
        get package dependencies

        Args:
            package_base(str): package base to retrieve

        Returns:
            Dependencies: package implicit dependencies if available
        """
        return self.application.reporter.package_dependencies_get(package_base)

    def events(self, package_base: str | None = None, limit: int = -1) -> list[Event]:
        """
        retrieve list of events

        Args:
            package_base(str): package base to retrieve
            limit(int, optional): limit records to the specified count, -1 means unlimited (Default value = -1)

        Returns:
            list[Event]: list of audit log events
        """
        return list(reversed(self.application.reporter.event_get(None, package_base, limit=limit)))

    def logs(self, package_base: str, version: str | None = None) -> list[LogRecord]:
        """
        get package logs

        Args:
            package_base(str): package base
            version(str | None, optional): package version to search (Default value = None)

        Returns:
            list[LogRecord]: package logs
        """
        return self.application.reporter.package_logs_get(package_base, version)

    def namespace(self) -> dict[str, Callable[..., Any]]:
        """
        get helper names for shell injection

        Returns:
            dict[str, Callable[..., Any]]: helper namespace
        """
        names = (
            "cat",
            "cd",
            "dependencies",
            "events",
            "find",
            "grep",
            "head",
            "logs",
            "ls",
            "packages",
            "paths",
            "repositories",
            "sh",
            "tail",
        )
        return {name: getattr(self, name) for name in names}

    def packages(self, package_base: str | None = None, status: BuildStatusEnum | str | None = None) -> list[Package]:
        """
        get packages

        Args:
            package_base(str | None): package base to get (Default value = None)
            status(BuildStatusEnum | str | None, optional): build status to filter by (Default value = None)

        Returns:
            list[Package]: list of current package descriptors
        """
        status = status and BuildStatusEnum(status)
        return [
            package
            for package, build_status in self.application.reporter.package_get(package_base)
            if status is None or build_status.status == status
        ]

    def paths(self) -> RepositoryPaths:
        """
        get configured paths for the active repository

        Returns:
            RepositoryPaths: repository paths constructed from the current configuration
        """
        return self.configuration.repository_paths

    def repositories(self) -> list[RepositoryId]:
        """
        list available repository and architecture identifiers in stable order

        Returns:
            list[RepositoryId]: available repository identifiers
        """
        return Explorer.repositories_extract(self.configuration)

    def use(self, repository: str, architecture: str) -> RepositoryId:
        """
        switch shell helpers to a configured repository. This method can construct repository even if repository
        identifier is not available

        Args:
            repository(str): repository name
            architecture(str): repository architecture

        Returns:
            RepositoryId: selected repository identifier
        """
        selected = RepositoryId(architecture, repository)

        path, _ = self.configuration.check_loaded()
        self.repository_id = selected
        self.configuration = Configuration.from_path(path, selected)
        self._application = None

        return selected
