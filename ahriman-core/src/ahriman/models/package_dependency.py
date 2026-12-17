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
from dataclasses import dataclass
from enum import StrEnum
from pyalpm import vercmp  # type: ignore[import-not-found]
from typing import Any, Self


class VersionBoundary(StrEnum):
    """
    dependency version boundary type

    Attributes:
        EQUAL_TO(VersionBoundary): version must be equals to value
        GREATER_THAN(VersionBoundary): version must be greater than value
        GREATER_THAN_OR_EQUAL_TO(VersionBoundary): version must be greater than or equals to value
        LESS_THAN(VersionBoundary): version must be less than value
        LESS_THAN_OR_EQUAL_TO(VersionBoundary): version must be less than or equals to value
    """

    EQUAL_TO = "="
    GREATER_THAN = ">"
    GREATER_THAN_OR_EQUAL_TO = ">="
    LESS_THAN = "<"
    LESS_THAN_OR_EQUAL_TO = "<="

    def __call__(self, left: str | None, right: str) -> bool:
        """
        convert instance of enum into binary operator

        Args:
            left(str | None): left operator value
            right(str): right operator value

        Returns:
            bool: ``True`` if values satisfy requirements and ``False`` otherwise
        """
        # special case, if version is not provided, then everything matches
        if left is None or right is None:
            return True

        result: int = vercmp(left, right)
        match self:
            case VersionBoundary.EQUAL_TO:
                return result == 0
            case VersionBoundary.GREATER_THAN:
                return result > 0
            case VersionBoundary.GREATER_THAN_OR_EQUAL_TO:
                return result >= 0
            case VersionBoundary.LESS_THAN:
                return result < 0
            case VersionBoundary.LESS_THAN_OR_EQUAL_TO:
                return result <= 0


@dataclass(frozen=True)
class PackageDependency:
    """
    package dependency holder with version

    Attributes:
        package_name(str): dependency package name
        version(str | None): dependency version if set
        version_boundary(VersionBoundary): dependency version comparison operator
    """

    package_name: str
    version: str | None = None
    version_boundary: VersionBoundary = VersionBoundary.EQUAL_TO

    @classmethod
    def parse(cls, source: str, version: str | None = None) -> Self:
        """
        parse package dependency from raw PKGBUILD value

        Args:
            source(str): pkgbuild value for the dependency
            version(str | None, optional): default version to be applied if none available from source string
                (Default value = Nonne)

        Returns:
            Self: parsed package dependency entry
        """
        source, *_ = source.partition(": ")
        for boundary in sorted(VersionBoundary, key=lambda value: (len(value), value), reverse=True):
            if boundary not in source:
                continue
            name, _, version = source.partition(boundary)
            return cls(name, version, boundary)

        # no version boundary found, use source as value
        return cls(source, version)

    def is_satisfied_by(self, provider: PackageDependency) -> bool:
        """
        check a package or virtual provide against this requirement

        Args:
            provider(PackageDependency): package or provided name with its declared version

        Returns:
            bool: whether the provider satisfies this requirement
        """
        # quick name check
        if self.package_name != provider.package_name:
            return False

        match self.version:
            case None:
                return True
            case required:
                return self.version_boundary(provider.version, required)

    def view(self) -> str:
        """
        serialize the dependency as an expression

        Returns:
            str: package dependency expression
        """
        if self.version is None:
            return self.package_name
        return f"{self.package_name}{self.version_boundary}{self.version}"

    def __lt__(self, other: Any) -> bool:
        """
        comparison operator for sorting

        Args:
            other(Any): other object to compare

        Returns:
            bool: ``True`` in case if this is less than other and ``False`` otherwise

        Raises:
            TypeError: if other is different from :class:`ahriman.models.package_dependency.PackageDependency` type
        """
        if not isinstance(other, PackageDependency):
            raise TypeError(f"'<' not supported between instances of '{type(self)}' and '{type(other)}'")

        return self.package_name < other.package_name
