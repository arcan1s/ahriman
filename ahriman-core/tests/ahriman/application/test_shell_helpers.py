import inspect
import pytest

from pathlib import Path
from pytest_mock import MockerFixture

from ahriman.application.shell_helpers import ShellHelpers
from ahriman.models.build_status import BuildStatus
from ahriman.models.package import Package
from ahriman.models.repository_id import RepositoryId


def test_application(shell_helpers: ShellHelpers) -> None:
    """
    must load application if it is empty
    """
    assert shell_helpers.application
    shell_helpers._application = None
    assert shell_helpers.application


def test_path(tmp_path: Path, mocker: MockerFixture) -> None:
    """
    must resolve relative paths against the working directory
    """
    mocker.patch("os.getcwd", return_value=str(tmp_path))

    assert ShellHelpers._path(Path("child") / ".." / "file") == tmp_path / "file"
    assert ShellHelpers._path(None) == tmp_path
    assert ShellHelpers._path("") == tmp_path
    assert ShellHelpers._path("~/file") == (Path.home() / "file").resolve()


def test_cat(tmp_path: Path) -> None:
    """
    must read text
    """
    path = tmp_path / "text"
    path.write_bytes(b"hello\n\xff")
    assert ShellHelpers.cat(path) == "hello\n\\xff"


def test_cd(tmp_path: Path, mocker: MockerFixture) -> None:
    """
    must request a directory change and return its absolute path
    """
    mocker.patch("os.getcwd", return_value=str(tmp_path))
    chdir_mock = mocker.patch("os.chdir")
    destination = tmp_path / "child"

    assert ShellHelpers.cd("child") == destination
    chdir_mock.assert_called_once_with(destination)

    chdir_mock.reset_mock()
    assert ShellHelpers.cd() == tmp_path
    chdir_mock.assert_called_once_with(tmp_path)


def test_find(tmp_path: Path, mocker: MockerFixture) -> None:
    """
    must recursively find matching descendants in sorted order
    """
    mocker.patch("os.getcwd", return_value=str(tmp_path))
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "b.log").touch()
    (tmp_path / "a.log").touch()
    (tmp_path / "skip.txt").touch()

    assert ShellHelpers.find(pattern="*.log") == [tmp_path / "a.log", nested / "b.log"]
    assert ShellHelpers.find(tmp_path, "missing") == []


def test_grep(tmp_path: Path) -> None:
    """
    must return matching lines
    """
    path = tmp_path / "text"
    path.write_text("error one\nERROR two\nskip\nerror three", encoding="utf8")

    assert ShellHelpers.grep("^error", path) == ["error one", "error three"]
    assert ShellHelpers.grep("^error", path, ignore_case=True) == ["error one", "ERROR two", "error three"]


def test_head(tmp_path: Path) -> None:
    """
    must return the requested first lines
    """
    path = tmp_path / "text"
    path.write_text("first\nsecond\nlast", encoding="utf8")

    assert ShellHelpers.head(path, limit=2) == "first\nsecond\n"
    assert ShellHelpers.head(path) == "first\nsecond\nlast"
    assert ShellHelpers.head(path, limit=0) == ""


def test_head_negative(tmp_path: Path) -> None:
    """
    must reject negative line counts
    """
    with pytest.raises(ValueError):
        ShellHelpers.head(tmp_path / "missing", limit=-1)


def test_ls(tmp_path: Path, mocker: MockerFixture) -> None:
    """
    must list files in directory
    """
    mocker.patch("os.getcwd", return_value=str(tmp_path))
    (tmp_path / "z").mkdir()
    (tmp_path / "z" / "nested").touch()
    (tmp_path / "a").touch()
    (tmp_path / ".hidden").touch()

    assert ShellHelpers.ls() == [tmp_path / ".hidden", tmp_path / "a", tmp_path / "z"]


def test_sh(mocker: MockerFixture) -> None:
    """
    mus return command output
    """
    command_mock = mocker.patch("ahriman.application.shell_helpers.check_output", return_value="output")
    assert ShellHelpers.sh(["command", "two words", "argument"]) == "output"
    command_mock.assert_called_once_with("command", "two words", "argument")


def test_sh_string(mocker: MockerFixture) -> None:
    """
    must parse quoted arguments and return command output
    """
    command_mock = mocker.patch("ahriman.application.shell_helpers.check_output", return_value="output")
    assert ShellHelpers.sh("command \"two words\" argument") == "output"
    command_mock.assert_called_once_with("command", "two words", "argument")


def test_tail(tmp_path: Path) -> None:
    """
    must return the requested last lines
    """
    path = tmp_path / "text"
    path.write_text("first\nsecond\nlast", encoding="utf8")
    assert ShellHelpers.tail(path, limit=2) == "second\nlast"
    assert ShellHelpers.tail(path) == "first\nsecond\nlast"


def test_tail_empty(tmp_path: Path) -> None:
    """
    must return no lines for a zero limit without opening the file
    """
    assert ShellHelpers.tail(tmp_path / "missing", limit=0) == ""


def test_tail_negative(tmp_path: Path) -> None:
    """
    must reject negative tail line counts
    """
    with pytest.raises(ValueError):
        ShellHelpers.tail(tmp_path / "missing", limit=-1)


def test_dependencies(shell_helpers: ShellHelpers, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must retrieve recorded dependencies for the exact package base
    """
    dependencies_mock = mocker.patch("ahriman.core.status.local_client.LocalClient.package_dependencies_get")
    shell_helpers.dependencies(package_ahriman.base)
    dependencies_mock.assert_called_once_with(package_ahriman.base)


def test_events(shell_helpers: ShellHelpers, mocker: MockerFixture) -> None:
    """
    must return all events newest first by default
    """
    events_mock = mocker.patch("ahriman.core.status.local_client.LocalClient.event_get")
    shell_helpers.events()
    events_mock.assert_called_once_with(None, None, limit=-1)


def test_events_filtered(shell_helpers: ShellHelpers, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must forward package filters and explicit event limits
    """
    events_mock = mocker.patch("ahriman.core.status.local_client.LocalClient.event_get")
    shell_helpers.events(package_ahriman.base, 0)
    events_mock.assert_called_once_with(None, package_ahriman.base, limit=0)


def test_logs(shell_helpers: ShellHelpers, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must retrieve logs for all versions by default
    """
    logs_mock = mocker.patch("ahriman.core.status.local_client.LocalClient.package_logs_get")
    shell_helpers.logs(package_ahriman.base, package_ahriman.version)
    logs_mock.assert_called_once_with(package_ahriman.base, package_ahriman.version)


def test_namespace(shell_helpers: ShellHelpers) -> None:
    """
    must return all functions available in helpers class
    """
    expected = dict(
        inspect.getmembers(shell_helpers, lambda member: inspect.ismethod(member) or inspect.isfunction(member))
    )
    for method in ("__init__", "_path", "namespace", "use"):
        del expected[method]
    assert shell_helpers.namespace() == expected


def test_packages(shell_helpers: ShellHelpers, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must extract packages from status records
    """
    packages_mock = mocker.patch("ahriman.core.status.local_client.LocalClient.package_get",
                                 return_value=[(package_ahriman, BuildStatus())])
    assert shell_helpers.packages() == [package_ahriman]
    packages_mock.assert_called_once_with(None)


def test_packages_filtered(shell_helpers: ShellHelpers, package_ahriman: Package, mocker: MockerFixture) -> None:
    """
    must forward package base filters
    """
    packages_mock = mocker.patch("ahriman.core.status.local_client.LocalClient.package_get")
    shell_helpers.packages(package_ahriman.base)
    packages_mock.assert_called_once_with(package_ahriman.base)


def test_packages_status_filtered(shell_helpers: ShellHelpers, package_ahriman: Package,
                                  mocker: MockerFixture) -> None:
    """
    must apply status filtering
    """
    mocker.patch("ahriman.core.status.local_client.LocalClient.package_get",
                 return_value=[(package_ahriman, BuildStatus())])

    assert shell_helpers.packages(package_ahriman.base, "success") == []


def test_paths(shell_helpers: ShellHelpers) -> None:
    """
    must read repository paths from configuration
    """
    assert shell_helpers.paths() == shell_helpers.configuration.repository_paths


def test_repositories(shell_helpers: ShellHelpers, mocker: MockerFixture) -> None:
    """
    must discover repositories using the active configuration
    """
    repositories_mock = mocker.patch("ahriman.core.repository.Explorer.repositories_extract")
    shell_helpers.repositories()
    repositories_mock.assert_called_once_with(shell_helpers.configuration)


def test_use(shell_helpers: ShellHelpers, mocker: MockerFixture) -> None:
    """
    must reload configuration and invalidate the application on repository switches
    """
    selected = RepositoryId("i686", "other")
    path, _ = shell_helpers.configuration.check_loaded()
    configuration_mock = mocker.patch("ahriman.core.configuration.Configuration.from_path")

    assert shell_helpers.use("other", "i686") == selected
    assert shell_helpers.repository_id == selected
    assert shell_helpers.configuration is configuration_mock.return_value
    assert shell_helpers._application is None
    configuration_mock.assert_called_once_with(path, selected)
