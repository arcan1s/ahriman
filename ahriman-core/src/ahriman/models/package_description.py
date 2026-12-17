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
from dataclasses import dataclass, field
from pathlib import Path
from pyalpm import Package  # type: ignore[import-not-found]
from typing import Any, Self

from ahriman.core.utils import dataclass_view
from ahriman.models.aur_package import AURPackage
from ahriman.models.package_dependency import PackageDependency


@dataclass(kw_only=True)
class PackageDescription:
    """
    package specific properties

    Attributes:
        architecture(str | None): package architecture
        archive_size(int | None): package archive size
        build_date(int | None): package build date
        check_depends(list[PackageDependency]): package dependencies list used for check functions
        depends(list[PackageDependency]): package dependencies list
        opt_depends(list[PackageDependency]): optional package dependencies list
        make_depends(list[PackageDependency]): package dependencies list used for building
        description(str | None): package description
        filename(str | None): package archive name
        groups(list[str]): package groups
        installed_size(int | None): package installed size
        licenses(list[str]): package licenses list
        provides(list[PackageDependency]): list of provided packages
        url(str | None): package url

    Examples:
        Unlike the :class:`ahriman.models.package.Package` class, this implementation only holds properties.
        The recommended way to deal with it is to read data based on the source type - either JSON or
        :class:`pyalpm.Package` instance::

            >>> description = PackageDescription.from_json(dump)
            >>>
            >>> from pathlib import Path
            >>> from ahriman.core.alpm.pacman import Pacman
            >>> from ahriman.core.configuration import Configuration
            >>> from ahriman.models.pacman_synchronization import PacmanSynchronization
            >>> from ahriman.models.repository_id import RepositoryId
            >>>
            >>> configuration = Configuration()
            >>> pacman = Pacman(RepositoryId("x86_64", "aur"), configuration,
            >>>                 refresh_database=PacmanSynchronization.DISABLED)
            >>> pyalpm_description = next(package for package in pacman.package("pacman"))
            >>> description = PackageDescription.from_package(
            >>>     pyalpm_description, Path("/var/cache/pacman/pkg/pacman-6.0.1-4-x86_64.pkg.tar.zst"))
    """

    architecture: str | None = None
    archive_size: int | None = None
    build_date: int | None = None
    depends: list[PackageDependency] = field(default_factory=list)
    make_depends: list[PackageDependency] = field(default_factory=list)
    opt_depends: list[PackageDependency] = field(default_factory=list)
    check_depends: list[PackageDependency] = field(default_factory=list)
    description: str | None = None
    filename: str | None = None
    groups: list[str] = field(default_factory=list)
    installed_size: int | None = None
    licenses: list[str] = field(default_factory=list)
    provides: list[PackageDependency] = field(default_factory=list)
    url: str | None = None

    @property
    def filepath(self) -> Path | None:
        """
        wrapper for filename, convert it to Path object

        Returns:
            Path | None: path object for current filename
        """
        return Path(self.filename) if self.filename is not None else None

    @classmethod
    def from_aur(cls, package: AURPackage) -> Self:
        """
        construct properties from AUR package model

        Args:
            package(AURPackage): AUR package model

        Returns:
            Self: package properties based on source AUR package
        """
        return cls(
            build_date=int(package.last_modified.timestamp()),
            depends=[PackageDependency.parse(entry) for entry in package.depends],
            make_depends=[PackageDependency.parse(entry) for entry in package.make_depends],
            opt_depends=[PackageDependency.parse(entry) for entry in package.opt_depends],
            check_depends=[PackageDependency.parse(entry) for entry in package.check_depends],
            description=package.description,
            licenses=package.license,
            provides=[PackageDependency.parse(entry, package.version) for entry in package.provides],
            url=package.url,
        )

    @classmethod
    def from_json(cls, dump: dict[str, Any]) -> Self:
        """
        construct package properties from JSON dump

        Args:
            dump(dict[str, Any]): JSON dump body

        Returns:
            Self: package properties
        """
        return cls(
            architecture=dump.get("architecture"),
            archive_size=dump.get("archive_size"),
            build_date=dump.get("build_date"),
            depends=[PackageDependency.parse(entry) for entry in dump.get("depends", [])],
            make_depends=[PackageDependency.parse(entry) for entry in dump.get("make_depends", [])],
            opt_depends=[PackageDependency.parse(entry) for entry in dump.get("opt_depends", [])],
            check_depends=[PackageDependency.parse(entry) for entry in dump.get("check_depends", [])],
            description=dump.get("description"),
            filename=dump.get("filename"),
            groups=dump.get("groups", []),
            installed_size=dump.get("installed_size"),
            licenses=dump.get("licenses", []),
            provides=[PackageDependency.parse(entry) for entry in dump.get("provides", [])],
            url=dump.get("url"),
        )

    @classmethod
    def from_package(cls, package: Package, path: Path) -> Self:
        """
        construct class from alpm package class

        Args:
            package(Package): alpm generated object
            path(Path): path to package archive

        Returns:
            Self: package properties based on tarball
        """
        return cls(
            architecture=package.arch,
            archive_size=package.size,
            build_date=package.builddate,
            depends=[PackageDependency.parse(entry) for entry in package.depends],
            make_depends=[PackageDependency.parse(entry) for entry in package.makedepends],
            opt_depends=[PackageDependency.parse(entry) for entry in package.optdepends],
            check_depends=[PackageDependency.parse(entry) for entry in package.checkdepends],
            description=package.desc,
            filename=path.name,
            groups=package.groups,
            installed_size=package.isize,
            licenses=package.licenses,
            provides=[PackageDependency.parse(entry, package.version) for entry in package.provides],
            url=package.url,
        )

    def view(self) -> dict[str, Any]:
        """
        generate JSON package view

        Returns:
            dict[str, Any]: json-friendly dictionary
        """
        return dataclass_view(self)
