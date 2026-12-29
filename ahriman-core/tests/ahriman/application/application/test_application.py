from pathlib import Path
from pytest_mock import MockerFixture
from typing import Any
from unittest.mock import MagicMock, call as MockCall

from ahriman.application.application import Application
from ahriman.core.tree import Tree
from ahriman.models.build_plan import BuildPlan, BuildPlanReason
from ahriman.models.package import Package
from ahriman.models.package_dependency import PackageDependency, VersionBoundary
from ahriman.models.package_description import PackageDescription
from ahriman.models.result import Result


def test_known_packages(application: Application, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must return not empty list of known packages
    """
    mocker.patch("ahriman.core.repository.repository.Repository.packages", return_value=[package_ahriman])
    packages = application._known_packages()
    assert len(packages) > 1
    assert PackageDependency(package_ahriman.base, package_ahriman.version) in packages


def test_on_result(application: Application, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must call on_result trigger function
    """
    mocker.patch("ahriman.core.repository.Repository.packages", return_value=[package_ahriman])
    triggers_mock = mocker.patch("ahriman.core.triggers.TriggerLoader.on_result")

    application.on_result(Result())
    triggers_mock.assert_called_once_with(Result(), [package_ahriman])


def test_on_start(application: Application, mocker: MockerFixture) -> None:
    """
    must call on_start trigger function
    """
    triggers_mock = mocker.patch("ahriman.core.triggers.TriggerLoader.on_start")

    application.on_start()
    triggers_mock.assert_called_once_with()


def test_on_stop(application: Application, mocker: MockerFixture) -> None:
    """
    must call on_stop trigger function
    """
    triggers_mock = mocker.patch("ahriman.core.triggers.TriggerLoader.on_stop")

    application.on_stop()
    triggers_mock.assert_called_once_with()


def test_print_updates(application: Application, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must print updates
    """
    mocker.patch("ahriman.core.repository.repository.Repository.packages", return_value=[package_ahriman])
    print_mock = mocker.patch("ahriman.core.formatters.Printer.print")

    application.print_updates(BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE), log_fn=print)
    print_mock.assert_called_once_with(verbose=True, log_fn=print, separator=": ")


def test_with_dependencies(application: Application, package_ahriman: Package, package_python_schedule: Package,
                           mocker: MockerFixture) -> None:
    """
    must append list of missing dependencies
    """
    def package(package_base: str) -> MagicMock:
        mock = MagicMock()
        mock.base = package_base
        mock.depends_build = []
        mock.packages_full = [PackageDependency(package_base)]
        return mock

    def get_package(name: str | Path, *_args: Any, **_kwargs: Any) -> Package:
        name = name if isinstance(name, str) else name.name
        return packages[name]

    package_python_schedule.packages = {
        package_python_schedule.base: package_python_schedule.packages[package_python_schedule.base]
    }
    package_ahriman.packages[package_ahriman.base].depends = [
        PackageDependency("devtools"),
        PackageDependency("python"),
        PackageDependency(package_python_schedule.base),
    ]
    package_ahriman.packages[package_ahriman.base].make_depends = [
        PackageDependency("python-build"),
        PackageDependency("python-installer"),
    ]

    packages = {
        package_ahriman.base: package_ahriman,
        package_python_schedule.base: package_python_schedule,
        "python": package("python"),
        "python-installer": package("python-installer"),
    }

    mocker.patch("pathlib.Path.is_file", autospec=True, side_effect=lambda p: p.parent.name == "python")
    package_aur_mock = mocker.patch("ahriman.models.package.Package.from_aur", side_effect=get_package)
    package_local_mock = mocker.patch("ahriman.models.package.Package.from_build", side_effect=get_package)
    packages_mock = mocker.patch("ahriman.application.application.Application._known_packages", return_value={
        PackageDependency("devtools"),
        PackageDependency("python-build"),
        PackageDependency("python-pytest"),
    })
    status_client_mock = mocker.patch("ahriman.core.status.Client.set_unknown")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    result = application.with_dependencies(plan, process_dependencies=True)
    assert {package.base: package for package in result} == packages
    assert result.item(package_ahriman.base).requester is None
    assert result.item(package_python_schedule.base).requester == package_ahriman.base
    package_aur_mock.assert_has_calls([
        MockCall(package_python_schedule.base, package_ahriman.packager, include_provides=True),
        MockCall("python-installer", package_ahriman.packager, include_provides=True),
    ], any_order=True)
    package_local_mock.assert_has_calls([
        MockCall(application.repository.paths.cache_for("python"), "x86_64", package_ahriman.packager),
    ], any_order=True)
    packages_mock.assert_called_once_with()

    status_client_mock.assert_has_calls([
        MockCall(package_python_schedule),
        MockCall(packages["python"]),
        MockCall(packages["python-installer"]),
    ], any_order=True)


def test_with_dependencies_split(application: Application, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must preserve resolved subpackages during dependency resolution
    """
    def package(package_base: str, package_name: str, dependencies: list[PackageDependency]) -> Package:
        return Package(
            base=package_base,
            version="1-1",
            remote=package_ahriman.remote,
            packages={package_name: PackageDescription(depends=dependencies)},
        )

    packages = {
        "ahriman-core": package("ahriman", "ahriman-core", [PackageDependency("python-tree-sitter-bash")]),
        "ahriman-web": package("ahriman", "ahriman-web", [PackageDependency("ahriman-core")]),
        "python-tree-sitter-bash": package("python-tree-sitter-bash", "python-tree-sitter-bash", []),
    }
    mocker.patch("ahriman.application.application.Application._known_packages", return_value=set())
    mocker.patch("pathlib.Path.is_file", return_value=False)
    mocker.patch("ahriman.models.package.Package.from_aur", side_effect=lambda name, *args, **kwargs: packages[name])
    mocker.patch("ahriman.core.status.Client.set_unknown")

    plan = BuildPlan().update([
        package("ahriman", "ahriman", [PackageDependency("ahriman-core"), PackageDependency("ahriman-web")])
    ], BuildPlanReason.MANUAL_REQUEST)
    result = application.with_dependencies(plan, process_dependencies=True)
    assert [[item.base for item in level] for level in Tree.resolve(result)] == [
        ["python-tree-sitter-bash"], ["ahriman"],
    ]

    plan_item = result.item("ahriman")
    assert plan_item.package.packages.keys() == {"ahriman", "ahriman-core", "ahriman-web"}
    assert plan_item.reason == BuildPlanReason.MANUAL_REQUEST
    assert plan_item.requester is None


def test_with_dependencies_exception(application: Application, package_ahriman: Package,
                                     package_python_schedule: Package, mocker: MockerFixture) -> None:
    """
    must skip packages if exception occurs
    """
    def package(package_base: str) -> MagicMock:
        mock = MagicMock()
        mock.base = package_base
        mock.depends_build = []
        mock.packages_full = [PackageDependency(package_base)]
        return mock

    package_python_schedule.packages = {
        package_python_schedule.base: package_python_schedule.packages[package_python_schedule.base]
    }
    package_ahriman.packages[package_ahriman.base].depends = [
        PackageDependency("devtools"),
        PackageDependency(package_python_schedule.base),
    ]
    package_ahriman.packages[package_ahriman.base].make_depends = [
        PackageDependency("python-build"),
        PackageDependency("python-installer"),
    ]
    package_python_installer = package("python-installer")

    packages = {
        package_ahriman.base: package_ahriman,
        package_python_schedule.base: package_python_schedule,
        "python": package("python"),
        "python-installer": package_python_installer,
    }

    mocker.patch("pathlib.Path.is_file", autospec=True, side_effect=lambda p: p.parent.name == "python")
    mocker.patch("ahriman.models.package.Package.from_aur", side_effect=lambda name, *args, **kwargs: packages[name])
    local = mocker.patch("ahriman.models.package.Package.from_build", side_effect=Exception)
    mocker.patch("ahriman.application.application.Application._known_packages",
                 return_value={
                     PackageDependency("devtools"),
                     PackageDependency("python-build"),
                     PackageDependency("python-pytest"),
                 })
    mocker.patch("ahriman.core.status.Client.set_unknown")
    failed_mock = mocker.patch("ahriman.core.status.Client.set_failed")

    plan = BuildPlan().update([package_ahriman, package_python_installer], BuildPlanReason.REGULAR_UPDATE)
    application.with_dependencies(plan, process_dependencies=True)
    assert plan.packages == [package_python_installer]
    failed_mock.assert_called_once_with(package_ahriman.base)
    local.assert_called_once_with(application.repository.paths.cache_for("python"),
                                  "x86_64", package_python_schedule.packager)


def test_with_dependencies_skip(application: Application, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must skip processing of dependencies
    """
    packages_mock = mocker.patch("ahriman.application.application.Application._known_packages")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    assert application.with_dependencies(plan, process_dependencies=False).packages == [package_ahriman]
    packages_mock.assert_not_called()

    assert not application.with_dependencies(BuildPlan(), process_dependencies=True)
    packages_mock.assert_not_called()


def test_with_dependencies_source_version_remote_incompatible(application: Application, package_ahriman: Package,
                                                              mocker: MockerFixture) -> None:
    """
    must mark the dependency as missing when the remote version is incompatible
    """
    package_ahriman.packages = {
        package_ahriman.base: PackageDescription(depends=[
            PackageDependency("virtual", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
        ]),
    }
    provider = Package(base="provider", version="9", remote=package_ahriman.remote, packages={
                       "provider": PackageDescription(provides=[PackageDependency("virtual", "1")])})
    mocker.patch("ahriman.application.application.Application._known_packages",
                 return_value={PackageDependency("virtual", "1")})
    mocker.patch("pathlib.Path.is_file", return_value=False)
    mocker.patch("ahriman.models.package.Package.from_aur", return_value=provider)
    failed_mock = mocker.patch("ahriman.core.status.Client.set_failed")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    assert not application.with_dependencies(plan, process_dependencies=True)
    failed_mock.assert_called_once_with(package_ahriman.base)


def test_with_dependencies_known_version(application: Application, package_ahriman: Package,
                                         mocker: MockerFixture) -> None:
    """
    must skip fetching dependencies satisfied by known versions
    """
    package_ahriman.packages = {
        package_ahriman.base: PackageDescription(depends=[
            PackageDependency("virtual", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
        ]),
    }
    mocker.patch("ahriman.application.application.Application._known_packages",
                 return_value={PackageDependency("virtual", "3")})
    remote_mock = mocker.patch("ahriman.models.package.Package.from_aur")
    local_mock = mocker.patch("ahriman.models.package.Package.from_build")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    assert application.with_dependencies(plan, process_dependencies=True).packages == [package_ahriman]
    remote_mock.assert_not_called()
    local_mock.assert_not_called()


def test_with_dependencies_cached_version(application: Application, package_ahriman: Package,
                                          package_python_schedule: Package, mocker: MockerFixture) -> None:
    """
    must append a compatible cached provider
    """
    package_ahriman.packages = {
        package_ahriman.base: PackageDescription(depends=[
            PackageDependency("virtual", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
        ]),
    }
    package_python_schedule.packages = {
        package_python_schedule.base: PackageDescription(provides=[PackageDependency("virtual", "3")]),
    }
    mocker.patch("ahriman.application.application.Application._known_packages", return_value=set())
    mocker.patch("pathlib.Path.is_file", return_value=True)
    local_mock = mocker.patch("ahriman.models.package.Package.from_build", return_value=package_python_schedule)
    mocker.patch("ahriman.core.status.Client.set_unknown")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    result = application.with_dependencies(plan, process_dependencies=True)
    assert result.packages == [package_ahriman, package_python_schedule]
    local_mock.assert_called_once_with(application.repository.paths.cache_for("virtual"),
                                       "x86_64", package_ahriman.packager)


def test_with_dependencies_cached_version_incompatible(application: Application, package_ahriman: Package,
                                                       package_python_schedule: Package, mocker: MockerFixture) -> None:
    """
    must reject an incompatible cached virtual version even if the package version is newer
    """
    package_ahriman.packages = {
        package_ahriman.base: PackageDescription(depends=[
            PackageDependency("virtual", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
        ]),
    }
    package_python_schedule.version = "9"
    package_python_schedule.packages = {
        package_python_schedule.base: PackageDescription(provides=[PackageDependency("virtual", "1")]),
    }
    mocker.patch("ahriman.application.application.Application._known_packages", return_value=set())
    mocker.patch("pathlib.Path.is_file", return_value=True)
    mocker.patch("ahriman.models.package.Package.from_build", return_value=package_python_schedule)
    failed_mock = mocker.patch("ahriman.core.status.Client.set_failed")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    assert not application.with_dependencies(plan, process_dependencies=True)
    failed_mock.assert_called_once_with(package_ahriman.base)


def test_with_dependencies_transitive_version(application: Application, package_ahriman: Package,
                                              package_python_schedule: Package, package_tpacpi_bat_git: Package,
                                              mocker: MockerFixture) -> None:
    """
    must fetch a transitive dependency when its known version is too old
    """
    package_ahriman.packages = {
        package_ahriman.base: PackageDescription(depends=[
            PackageDependency("virtual", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
        ]),
    }
    package_python_schedule.packages = {
        package_python_schedule.base: PackageDescription(
            provides=[PackageDependency("virtual", "3")],
            make_depends=[
                PackageDependency(package_tpacpi_bat_git.base, "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
            ],
        ),
    }
    package_tpacpi_bat_git.version = "2"
    package_tpacpi_bat_git.packages = {package_tpacpi_bat_git.base: PackageDescription()}
    packages = {"virtual": package_python_schedule, package_tpacpi_bat_git.base: package_tpacpi_bat_git}
    mocker.patch("ahriman.application.application.Application._known_packages",
                 return_value={PackageDependency(package_tpacpi_bat_git.base, "1")})
    mocker.patch("pathlib.Path.is_file", return_value=False)
    mocker.patch("ahriman.models.package.Package.from_aur", side_effect=lambda name, *args, **kwargs: packages[name])
    mocker.patch("ahriman.core.status.Client.set_unknown")

    plan = BuildPlan().update([package_ahriman], BuildPlanReason.REGULAR_UPDATE)
    result = application.with_dependencies(plan, process_dependencies=True)
    assert result.packages == [package_ahriman, package_python_schedule, package_tpacpi_bat_git]


def test_with_dependencies_selected_provider(application: Application, package_ahriman: Package,
                                             package_python_schedule: Package, mocker: MockerFixture) -> None:
    """
    must use a compatible selected provider without requiring an AUR lookup
    """
    package_ahriman.packages = {
        package_ahriman.base: PackageDescription(depends=[
            PackageDependency("virtual", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
        ]),
    }
    package_python_schedule.packages = {
        package_python_schedule.base: PackageDescription(provides=[PackageDependency("virtual", "3")]),
    }
    mocker.patch("ahriman.application.application.Application._known_packages", return_value=set())
    mocker.patch("pathlib.Path.is_file", return_value=False)
    remote_mock = mocker.patch("ahriman.models.package.Package.from_aur", return_value=package_python_schedule)

    plan = BuildPlan().update([package_ahriman, package_python_schedule], BuildPlanReason.REGULAR_UPDATE)
    result = application.with_dependencies(plan, process_dependencies=True)
    assert result.packages == [package_ahriman, package_python_schedule]
    remote_mock.assert_not_called()
