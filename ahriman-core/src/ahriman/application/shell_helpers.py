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
from ahriman.core.formatters import StringPrinter
from ahriman.core.repository import Explorer
from ahriman.core.utils import check_output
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
        configuration(Configuration): active repository configuration
        repository_id(RepositoryId): active repository identifier
    """

    def __init__(self, repository_id: RepositoryId, configuration: Configuration) -> None:
        """
        Args:
            repository_id(RepositoryId): active repository identifier
            configuration(Configuration): active repository configuration
        """
        self.repository_id = repository_id
        self.configuration = configuration
        self._application: Application | None = None

    @property
    def application(self) -> Application:
        """
        get the application for the active repository context with reporting disabled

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
            path(str | Path | None): path to resolve, None or an empty string uses the current directory

        Returns:
            Path: expanded absolute path
        """
        return Path(path or Path.cwd()).expanduser().resolve()

    @staticmethod
    def cat(path: str | Path) -> str:
        """
        read a UTF-8 text file, escaping invalid byte sequences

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
            path(str | Path | None, optional): destination directory, None uses the current directory
                (Default value = None)

        Returns:
            Path: new current working directory
        """
        destination = ShellHelpers._path(path)
        os.chdir(destination)
        return destination

    @staticmethod
    def find(path: str | Path | None = None, pattern: str = "*") -> list[Path]:
        """
        find descendants matching a pattern relative to the search root

        Args:
            path(str | Path | None, optional): search root, None uses the current directory (Default value = None)
            pattern(str, optional): relative path pattern (Default value = "*")

        Returns:
            list[Path]: matching descendants sorted by path
        """
        return sorted(ShellHelpers._path(path).rglob(pattern), key=str)

    @staticmethod
    def grep(pattern: str, path: str | Path, *, ignore_case: bool = False) -> list[str]:
        """
        return lines matching a regular expression in a UTF-8 text file

        Args:
            pattern(str): regular expression
            path(str | Path): file path
            ignore_case(bool, optional): ignore case (Default value = False)

        Returns:
            list[str]: matching lines without line endings
        """
        source = ShellHelpers._path(path)
        expression = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
        with source.open(encoding="utf8", errors="backslashreplace") as stream:
            return [line.rstrip("\n") for line in stream if expression.search(line)]

    @staticmethod
    def head(path: str | Path, limit: int = 20) -> str:
        """
        read the first lines of a UTF-8 text file, including their newline characters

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
        list immediate directory entries, including hidden entries

        Args:
            path(str | Path | None, optional): directory path, None uses the current directory (Default value = None)

        Returns:
            list[Path]: entries sorted by name
        """
        return sorted(ShellHelpers._path(path).iterdir(), key=lambda entry: entry.name)

    @staticmethod
    def sh(command: str) -> str:
        """
        run one command and return its standard output

        Args:
            command(str): command and arguments, parsed with shell quoting rules

        Returns:
            str: command standard output

        Raises:
            CalledProcessError: command exited with a non-zero status
        """
        return check_output(*shlex.split(command))

    @staticmethod
    def shell_help() -> None:
        """
        print the shell helper names with short examples
        """
        StringPrinter("Repository: packages(package_base), logs(package_base), dependencies(package_base), paths()")(
            verbose=False)
        StringPrinter("Events: events(package_base, limit), repositories(), use(repository, architecture)")(
            verbose=False)
        StringPrinter("Files: cd(path), ls(path), cat(path), head(path, limit), tail(path, limit)")(verbose=False)
        StringPrinter("Search and commands: grep(pattern, path), find(path, pattern), sh(command)")(verbose=False)

    @staticmethod
    def tail(path: str | Path, limit: int = 20) -> str:
        """
        read the last lines of a UTF-8 text file using bounded memory, including newline characters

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
        get recorded package dependency data

        Args:
            package_base(str): package base

        Returns:
            Dependencies: recorded dependency data
        """
        return self.application.reporter.package_dependencies_get(package_base)

    def events(self, package_base: str | None = None, limit: int = -1) -> list[Event]:
        """
        get recent events, newest first, optionally for one package base

        Args:
            package_base(str | None, optional): package base to filter by (Default value = None)
            limit(int, optional): maximum number of events to return, -1 means unlimited (Default value = -1)

        Returns:
            list[Event]: matching events, newest first
        """
        return list(reversed(self.application.reporter.event_get(None, package_base, limit=limit)))

    def logs(self, package_base: str, version: str | None = None) -> list[LogRecord]:
        """
        get stored package build logs

        Args:
            package_base(str): package base
            version(str | None, optional): restrict logs to a version (Default value = None)

        Returns:
            list[LogRecord]: matching log records in the order returned by the status client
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
            "shell_help",
            "tail",
        )
        return {name: getattr(self, name) for name in names}

    def packages(self, package_base: str | None = None) -> list[Package]:
        """
        list packages, optionally filtering by exact base

        Args:
            package_base(str | None, optional): exact package base (Default value = None)

        Returns:
            list[Package]: matching packages
        """
        records = self.application.reporter.package_get(package_base)
        return [package for package, _ in records]

    def paths(self) -> RepositoryPaths:
        """
        get configured paths for the active repository without loading the application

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
        switch shell helpers to a configured repository

        When called from the shell, also refresh the injected architecture, configuration and repository_id.

        Args:
            repository(str): repository name
            architecture(str): repository architecture

        Returns:
            RepositoryId: selected repository identifier

        Raises:
            ValueError: repository and architecture are not available
        """
        selected = RepositoryId(architecture, repository)
        if selected not in self.repositories():
            raise ValueError(f"Unknown repository: {selected}")

        path, _ = self.configuration.check_loaded()
        self.repository_id = selected
        self.configuration = Configuration.from_path(path, selected)
        self._application = None

        return selected
