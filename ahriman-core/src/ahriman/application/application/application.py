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
from collections.abc import Callable

from ahriman.application.application.application_packages import ApplicationPackages
from ahriman.application.application.application_repository import ApplicationRepository
from ahriman.core.exceptions import UnknownPackageError
from ahriman.core.formatters import UpdatePrinter
from ahriman.models.build_plan import BuildPlan, BuildPlanReason
from ahriman.models.package import Package
from ahriman.models.package_dependency import PackageDependency
from ahriman.models.result import Result


class Application(ApplicationPackages, ApplicationRepository):
    """
    base application class

    Examples:
        This class groups :class:`ahriman.core.repository.repository.Repository` methods into specific method which
        process all supposed actions caused by underlying action. E.g.::

            >>> from ahriman.core.configuration import Configuration
            >>> from ahriman.models.package_source import PackageSource
            >>> from ahriman.models.repository_id import RepositoryId
            >>>
            >>> configuration = Configuration()
            >>> application = Application(RepositoryId("x86_64", "x86_64"), configuration, report=True)
            >>> # add packages to build queue
            >>> application.add(["ahriman"], PackageSource.AUR)
            >>>
            >>> # check for updates
            >>> updates = application.updates([], aur=True, local=True, manual=True, vcs=True, check_files=False)
            >>> # updates for specified packages
            >>> application.update(updates)

        In case if specific actions or their order are required, the direct access to
        :class:`ahriman.core.repository.repository.Repository` must be used instead.
    """

    def _known_packages(self) -> set[PackageDependency]:
        """
        load packages from repository and pacman repositories

        Returns:
            set[PackageDependency]: known packages and provides with their declared versions
        """
        known_packages: set[PackageDependency] = set()
        # local set
        # this action is not really needed in case if ``alpm.use_ahriman_cache`` set to yes, because pacman
        # will eventually contain all the local packages
        for base in self.repository.packages():
            known_packages.update(base.packages_full)
        # known pacman databases
        known_packages.update(self.repository.pacman.packages())
        return known_packages

    def on_result(self, result: Result) -> None:
        """
        generate report and sync to remote server

        Args:
            result(Result): build result
        """
        packages = self.repository.packages()
        self.repository.triggers.on_result(result, packages)

    def on_start(self) -> None:
        """
        run triggers on start of the application
        """
        self.repository.triggers.on_start()

    def on_stop(self) -> None:
        """
        run triggers on stop of the application. Note, however, that in most cases this method should not be called
        directly as it will be called after on_start action
        """
        self.repository.triggers.on_stop()

    def print_updates(self, plan: BuildPlan, log_fn: Callable[[str], None], *, bump_pkgrel: bool = True) -> None:
        """
        print packages and their reasons, grouped by dependency step

        Args:
            plan(BuildPlan): packages and selection reasons to be printed
            log_fn(Callable[[str], None]): logger function to log updates
            bump_pkgrel(bool, optional): whether duplicate releases are expected to increment
        """
        local_versions = {package.base: package.version for package in self.repository.packages()}
        UpdatePrinter(plan, local_versions, bump_pkgrel=bump_pkgrel)(verbose=True, log_fn=log_fn)

    def with_dependencies(self, plan: BuildPlan, *, process_dependencies: bool) -> BuildPlan:
        """
        add missing dependencies to a build plan and record which packages require them

        Args:
            plan(BuildPlan): selected packages and their reasons
            process_dependencies(bool): if set to ``False``, dependencies will not be processed

        Returns:
            BuildPlan: selected packages and their dependencies

        Examples:
            In the most cases, in order to avoid build failure, it is required to add missing packages, which can be
            done by calling::

                >>> application = ...
                >>> plan = application.with_dependencies(plan, process_dependencies=True)
                >>> application.update(plan)
        """
        if not process_dependencies or not plan:
            return plan

        def missing_dependencies(sources: list[Package]) -> dict[PackageDependency, str | None]:
            # append list of known packages with packages which are in current sources
            satisfied_packages = known_packages | {
                single
                for source in sources
                for single in source.packages_full
            }

            return {
                dependency: source.packager
                for source in sources
                for dependency in source.depends_build
                if not any(dependency.is_satisfied_by(provider) for provider in satisfied_packages)
            }

        def new_packages(root: Package) -> dict[str, Package]:
            portion = {root.base: root}
            while missing := missing_dependencies(list(portion.values())):
                for dependency, packager in missing.items():
                    if ((source_dir := self.repository.paths.cache_for(dependency.package_name)) / "PKGBUILD").is_file():
                        # there is local cache, load package from it
                        leaf = Package.from_build(source_dir, self.repository.repository_id.architecture, packager)
                    else:
                        leaf = Package.from_aur(dependency.package_name, packager, include_provides=True)
                    if not any(dependency.is_satisfied_by(provider) for provider in leaf.packages_full):
                        raise UnknownPackageError(dependency.view())

                    # for split packages we need to load all available subpackages here
                    if (existing := portion.get(leaf.base)) is not None:
                        leaf.packages.update(existing.packages)

                    portion[leaf.base] = leaf
                    # register package in the database
                    self.reporter.set_unknown(leaf)

            return portion

        known_packages = self._known_packages()
        for package in plan:
            with self.in_package_context(package.base, package.version):  # use the same context for the logger
                try:
                    packages = new_packages(package)
                except Exception:
                    self.logger.exception("could not process dependencies of %s, skip the package", package.base)
                    plan.remove(package.base)
                    self.reporter.set_failed(package.base)
                    continue

            # update existing package
            plan.add(packages.pop(package.base))
            # append dependencies
            plan.update(packages.values(), BuildPlanReason.REQUIRED_BY, package.base)

        return plan
