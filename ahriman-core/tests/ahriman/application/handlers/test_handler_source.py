import argparse

from pathlib import Path
from pytest_mock import MockerFixture

from ahriman.application.handlers.source import Source
from ahriman.core.configuration import Configuration
from ahriman.models.action import Action


def _default_args(args: argparse.Namespace) -> argparse.Namespace:
    """
    default arguments for these test cases

    Args:
        args(argparse.Namespace): command line arguments fixture

    Returns:
        argparse.Namespace: generated arguments for these test cases
    """
    args.package = "package"
    return args


def test_run_add(args: argparse.Namespace, configuration: Configuration, mocker: MockerFixture) -> None:
    """
    must copy supplied files into the package cache
    """
    source = Path("archive.tar.gz")
    args = _default_args(args)
    args.action = Action.UPDATE
    args.source = [source]
    ensure_mock = mocker.patch("ahriman.models.repository_paths.RepositoryPaths.ensure_exists")
    copy_mock = mocker.patch("ahriman.application.handlers.source.atomic_copy")

    _, repository_id = configuration.check_loaded()
    Source.run(args, repository_id, configuration, report=False)
    ensure_mock.assert_called_once_with(configuration.repository_paths.cache_for(args.package))
    copy_mock.assert_called_once_with(source, configuration.repository_paths.cache_for(args.package) / source)


def test_run_list(args: argparse.Namespace, configuration: Configuration, mocker: MockerFixture) -> None:
    """
    must list visible package cache entries
    """
    args = _default_args(args)
    args.action = Action.LIST
    mocker.patch("pathlib.Path.is_dir", autospec=True, return_value=True)
    mocker.patch("pathlib.Path.iterdir", autospec=True,
                 return_value=[Path("z-archive.tar.gz"), Path(".git"), Path("a-archive.tar.gz")])
    printer_mock = mocker.patch("ahriman.application.handlers.source.StringPrinter")

    _, repository_id = configuration.check_loaded()
    Source.run(args, repository_id, configuration, report=False)
    assert [call.args[0] for call in printer_mock.call_args_list] == ["a-archive.tar.gz", "z-archive.tar.gz"]
    printer_mock.return_value.assert_has_calls([mocker.call(verbose=False), mocker.call(verbose=False)])


def test_run_remove(args: argparse.Namespace, configuration: Configuration, mocker: MockerFixture) -> None:
    """
    must remove the whole package cache
    """
    args = _default_args(args)
    args.action = Action.REMOVE
    remove_mock = mocker.patch("shutil.rmtree")

    _, repository_id = configuration.check_loaded()
    Source.run(args, repository_id, configuration, report=False)
    remove_mock.assert_called_once_with(configuration.repository_paths.cache_for(args.package), ignore_errors=True)
