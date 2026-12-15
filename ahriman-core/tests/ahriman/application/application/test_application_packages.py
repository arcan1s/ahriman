import pytest

from pathlib import Path
from pytest_mock import MockerFixture
from unittest.mock import MagicMock

from ahriman.application.application.application_packages import ApplicationPackages
from ahriman.core.exceptions import UnknownPackageError
from ahriman.models.package import Package
from ahriman.models.package_description import PackageDescription
from ahriman.models.package_source import PackageSource
from ahriman.models.result import Result


def test_add_archive(application_packages: ApplicationPackages, package_ahriman: Package,
                     mocker: MockerFixture) -> None:
    """
    must add package from archive
    """
    is_file_mock = mocker.patch("pathlib.Path.is_file", return_value=True)
    copy_mock = mocker.patch("ahriman.application.application.application_packages.atomic_copy")

    application_packages._add_archive(package_ahriman.base)
    is_file_mock.assert_called_once_with()
    copy_mock.assert_called_once_with(
        Path(package_ahriman.base), application_packages.repository.paths.packages / package_ahriman.base)


def test_add_archive_missing(application_packages: ApplicationPackages, mocker: MockerFixture) -> None:
    """
    must raise UnknownPackageError on unknown path
    """
    mocker.patch("pathlib.Path.is_file", return_value=False)
    with pytest.raises(UnknownPackageError):
        application_packages._add_archive("package")


def test_add_aur(application_packages: ApplicationPackages, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must add package from AUR
    """
    mocker.patch("ahriman.models.package.Package.from_aur", return_value=package_ahriman)
    build_queue_mock = mocker.patch("ahriman.core.database.SQLite.build_queue_insert")
    status_client_mock = mocker.patch("ahriman.core.status.Client.set_unknown")

    application_packages._add_aur(package_ahriman.base, "packager")
    build_queue_mock.assert_called_once_with(package_ahriman)
    status_client_mock.assert_called_once_with(package_ahriman)


def test_add_directory(application_packages: ApplicationPackages, package_ahriman: Package,
                       mocker: MockerFixture) -> None:
    """
    must add packages from directory
    """
    is_dir_mock = mocker.patch("pathlib.Path.is_dir", return_value=True)
    filename = package_ahriman.packages[package_ahriman.base].filepath
    iterdir_mock = mocker.patch("pathlib.Path.iterdir", return_value=[filename])
    add_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages._add_archive")

    application_packages._add_directory(package_ahriman.base)
    is_dir_mock.assert_called_once_with()
    iterdir_mock.assert_called_once_with()
    add_mock.assert_called_once_with(str(filename))


def test_add_directory_missing(application_packages: ApplicationPackages, mocker: MockerFixture) -> None:
    """
    must raise UnknownPackageError on unknown directory path
    """
    mocker.patch("pathlib.Path.is_dir", return_value=False)
    with pytest.raises(UnknownPackageError):
        application_packages._add_directory("package")


def test_add_local(application_packages: ApplicationPackages, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must add package from local sources
    """
    mocker.patch("ahriman.models.package.Package.from_build", return_value=package_ahriman)
    is_dir_mock = mocker.patch("pathlib.Path.is_dir", return_value=True)
    init_mock = mocker.patch("ahriman.core.build_tools.sources.Sources.init")
    copytree_mock = mocker.patch("shutil.copytree")
    build_queue_mock = mocker.patch("ahriman.core.database.SQLite.build_queue_insert")

    application_packages._add_local(package_ahriman.base, "packager")
    is_dir_mock.assert_called_once_with()
    copytree_mock.assert_called_once_with(
        Path(package_ahriman.base),
        application_packages.repository.paths.cache_for(package_ahriman.base),
        dirs_exist_ok=True)
    init_mock.assert_called_once_with(application_packages.repository.paths.cache_for(package_ahriman.base))
    build_queue_mock.assert_called_once_with(package_ahriman)


def test_add_local_cache(application_packages: ApplicationPackages, package_ahriman: Package,
                         mocker: MockerFixture) -> None:
    """
    must add package from local source if there is cache
    """
    mocker.patch("ahriman.models.package.Package.from_build", return_value=package_ahriman)
    mocker.patch("pathlib.Path.is_file", autospec=True,
                 side_effect=lambda p: p.parent.is_relative_to(application_packages.repository.paths.cache))
    init_mock = mocker.patch("ahriman.core.build_tools.sources.Sources.init")
    copytree_mock = mocker.patch("shutil.copytree")
    build_queue_mock = mocker.patch("ahriman.core.database.SQLite.build_queue_insert")

    application_packages._add_local(package_ahriman.base, "packager")
    copytree_mock.assert_not_called()
    init_mock.assert_not_called()
    build_queue_mock.assert_called_once_with(package_ahriman)


def test_add_local_missing(application_packages: ApplicationPackages, mocker: MockerFixture) -> None:
    """
    must raise UnknownPackageError if package wasn't found
    """
    mocker.patch("pathlib.Path.is_dir", return_value=False)
    with pytest.raises(UnknownPackageError):
        application_packages._add_local("package", "packager")


def test_add_remote(application_packages: ApplicationPackages, package_description_ahriman: PackageDescription,
                    mocker: MockerFixture) -> None:
    """
    must add package from remote source
    """
    response_mock = MagicMock()
    response_mock.iter_content.return_value = ["chunk"]
    open_mock = mocker.patch("pathlib.Path.open")
    request_mock = mocker.patch("requests.get", return_value=response_mock)
    url = f"https://host/{package_description_ahriman.filename}"

    application_packages._add_remote(url)
    open_mock.assert_called_once_with("wb")
    request_mock.assert_called_once_with(url, stream=True, timeout=None)
    response_mock.raise_for_status.assert_called_once_with()


def test_add_remote_missing(application_packages: ApplicationPackages, mocker: MockerFixture) -> None:
    """
    must raise UnknownPackageError if remote package wasn't found
    """
    mocker.patch("requests.get", side_effect=Exception)
    with pytest.raises(UnknownPackageError):
        application_packages._add_remote("url")


def test_add_repository(application_packages: ApplicationPackages, package_ahriman: Package,
                        mocker: MockerFixture) -> None:
    """
    must add package from official repository
    """
    mocker.patch("ahriman.models.package.Package.from_official", return_value=package_ahriman)
    build_queue_mock = mocker.patch("ahriman.core.database.SQLite.build_queue_insert")
    status_client_mock = mocker.patch("ahriman.core.status.Client.set_unknown")

    application_packages._add_repository(package_ahriman.base, "packager")
    build_queue_mock.assert_called_once_with(package_ahriman)
    status_client_mock.assert_called_once_with(package_ahriman)


def test_add_add_archive(application_packages: ApplicationPackages, package_ahriman: Package,
                         mocker: MockerFixture) -> None:
    """
    must add package from archive via add function
    """
    add_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages._add_archive")

    application_packages.add([package_ahriman.base], PackageSource.ARCHIVE, "packager")
    add_mock.assert_called_once_with(package_ahriman.base, "packager")


def test_add_add_aur(application_packages: ApplicationPackages, package_ahriman: Package,
                     mocker: MockerFixture) -> None:
    """
    must add package from AUR via add function
    """
    add_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages._add_aur")

    application_packages.add([package_ahriman.base], PackageSource.AUR, "packager")
    add_mock.assert_called_once_with(package_ahriman.base, "packager")


def test_add_add_directory(application_packages: ApplicationPackages, package_ahriman: Package,
                           mocker: MockerFixture) -> None:
    """
    must add packages from directory via add function
    """
    add_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages._add_directory")

    application_packages.add([package_ahriman.base], PackageSource.DIRECTORY, "packager")
    add_mock.assert_called_once_with(package_ahriman.base, "packager")


def test_add_add_local(application_packages: ApplicationPackages, package_ahriman: Package,
                       mocker: MockerFixture) -> None:
    """
    must add package from local sources via add function
    """
    add_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages._add_local")

    application_packages.add([package_ahriman.base], PackageSource.LOCAL, "packager")
    add_mock.assert_called_once_with(package_ahriman.base, "packager")


def test_add_add_remote(application_packages: ApplicationPackages, package_description_ahriman: PackageDescription,
                        mocker: MockerFixture) -> None:
    """
    must add package from remote source via add function
    """
    add_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages._add_remote")
    url = f"https://host/{package_description_ahriman.filename}"

    application_packages.add([url], PackageSource.REMOTE, "packager")
    add_mock.assert_called_once_with(url, "packager")


def test_on_result(application_packages: ApplicationPackages) -> None:
    """
    must raise NotImplemented for missing finalize method
    """
    with pytest.raises(NotImplementedError):
        application_packages.on_result(Result())


def test_remove(application_packages: ApplicationPackages, mocker: MockerFixture) -> None:
    """
    must remove package
    """
    executor_mock = mocker.patch("ahriman.core.repository.executor.Executor.process_remove", return_value=Result())
    on_result_mock = mocker.patch("ahriman.application.application.application_packages.ApplicationPackages.on_result")

    application_packages.remove([])
    executor_mock.assert_called_once_with([])
    on_result_mock.assert_called_once_with(Result())
