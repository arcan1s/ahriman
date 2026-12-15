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
import argparse
import shutil

from pathlib import Path

from ahriman.application.handlers.handler import Handler, SubParserAction
from ahriman.core.configuration import Configuration
from ahriman.core.formatters import StringPrinter
from ahriman.core.utils import atomic_copy
from ahriman.models.action import Action
from ahriman.models.repository_id import RepositoryId


class Source(Handler):
    """
    package source files handler
    """

    ALLOW_MULTI_ARCHITECTURE_RUN = False  # system-wide action

    @classmethod
    def run(cls, args: argparse.Namespace, repository_id: RepositoryId, configuration: Configuration, *,
            report: bool) -> None:
        """
        callback for command line

        Args:
            args(argparse.Namespace): command line args
            repository_id(RepositoryId): repository unique identifier
            configuration(Configuration): configuration instance
            report(bool): force enable or disable reporting
        """
        paths = configuration.repository_paths
        cache = paths.cache_for(args.package)

        match args.action:
            case Action.UPDATE:
                paths.ensure_exists(cache)
                for source in args.source:
                    atomic_copy(source, cache / source.name)
            case Action.LIST if cache.is_dir():
                for source in sorted(filter(lambda path: not path.name.startswith("."), cache.iterdir())):
                    StringPrinter(source.name)(verbose=False)
            case Action.REMOVE:
                shutil.rmtree(cache, ignore_errors=True)

    @staticmethod
    def _set_source_add_parser(root: SubParserAction) -> argparse.ArgumentParser:
        """
        add parser for package source addition subcommand

        Args:
            root(SubParserAction): subparsers for the commands

        Returns:
            argparse.ArgumentParser: created argument parser
        """
        parser = root.add_parser("package-source-add", help="import package source files",
                                 description="import package source files locally")
        parser.add_argument("package", help="package base")
        parser.add_argument("source", help="local files to import", type=Path, nargs="+")
        parser.set_defaults(action=Action.UPDATE, architecture="", lock=None, report=False, repository="")
        return parser

    @staticmethod
    def _set_source_list_parser(root: SubParserAction) -> argparse.ArgumentParser:
        """
        add parser for package source list subcommand

        Args:
            root(SubParserAction): subparsers for the commands

        Returns:
            argparse.ArgumentParser: created argument parser
        """
        parser = root.add_parser("package-source-list", help="list package source cache entries")
        parser.add_argument("package", help="package base")
        parser.set_defaults(action=Action.LIST, architecture="", lock=None, report=False, repository="")
        return parser

    @staticmethod
    def _set_source_remove_parser(root: SubParserAction) -> argparse.ArgumentParser:
        """
        add parser for package source removal subcommand

        Args:
            root(SubParserAction): subparsers for the commands

        Returns:
            argparse.ArgumentParser: created argument parser
        """
        parser = root.add_parser("package-source-remove", help="remove package source cache")
        parser.add_argument("package", help="package base")
        parser.set_defaults(action=Action.REMOVE, architecture="", lock=None, report=False, repository="")
        return parser

    arguments = [
        _set_source_add_parser,
        _set_source_list_parser,
        _set_source_remove_parser,
    ]
