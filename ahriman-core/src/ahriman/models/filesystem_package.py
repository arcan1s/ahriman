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
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ahriman.models.package_dependency import PackageDependency


@dataclass(frozen=True, kw_only=True)
class FilesystemPackage:
    """
    class representing a simplified model for the package installed to filesystem

    Attributes:
        package_name(str): package name
        depends(set[PackageDependency]): list of package dependencies
        directories(list[Path]): list of directories this package contains
        files(list[Path]): list of files this package contains
        opt_depends(set[PackageDependency]): list of package optional dependencies
    """

    package_name: str
    depends: set[PackageDependency]
    opt_depends: set[PackageDependency]
    directories: list[Path] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)

    def depends_on(self, provider: PackageDependency, *, include_optional: bool) -> bool:
        """
        check if the package depends on the specified provider

        Args:
            provider(PackageDependency): dependency provider
            include_optional(bool): include optional dependencies in the check

        Returns:
            bool: ``True`` if the provider satisfies a dependency
        """
        dependencies = self.depends | self.opt_depends if include_optional else self.depends
        return any(dependency.is_satisfied_by(provider) for dependency in dependencies)

    def is_root_package(self, packages: Iterable[FilesystemPackage], *, include_optional: bool) -> bool:
        """
        check if the package is the one of the root packages. This method checks if there are any packages which are
        dependency of the package and - to avoid circular dependencies - does not depend on the package. In addition,
        if ``include_optional`` is set to ``True``, then it will also check optional dependencies of the package

        Args:
            packages(Iterable[FilesystemPackage]): list of packages in which we need to search
            include_optional(bool): include optional dependencies to check

        Returns:
            bool: ``True`` if this package has no dependencies among the supplied packages, ignoring packages
            that have a required dependency on this package
        """
        self_provider = PackageDependency(self.package_name)
        return not any(
            package
            for package in packages
            if self.depends_on(PackageDependency(package.package_name), include_optional=include_optional)
            and not package.depends_on(self_provider, include_optional=False)
        )
