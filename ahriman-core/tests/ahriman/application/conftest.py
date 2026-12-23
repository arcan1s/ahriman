import argparse
import pytest

from pytest_mock import MockerFixture

from ahriman.application.application import Application
from ahriman.application.help_formatter import _HelpFormatter
from ahriman.application.lock import Lock
from ahriman.application.shell_helpers import ShellHelpers
from ahriman.core.configuration import Configuration
from ahriman.core.database import SQLite
from ahriman.core.repository import Repository


@pytest.fixture
def application(configuration: Configuration, repository: Repository, database: SQLite,
                mocker: MockerFixture) -> Application:
    """
    fixture for application

    Args:
        configuration(Configuration): configuration fixture
        database(SQLite): database fixture
        repository(Repository): repository fixture
        mocker(MockerFixture): mocker object

    Returns:
        Application: application test instance
    """
    mocker.patch("ahriman.core.database.SQLite.load", return_value=database)
    mocker.patch("ahriman.core.repository.Repository.load", return_value=repository)
    _, repository_id = configuration.check_loaded()
    return Application(repository_id, configuration, report=False)


@pytest.fixture
def formatter() -> _HelpFormatter:
    """
    fixture for help message formatter

    Returns:
        _HelpFormatter: help message formatter test instance
    """
    return _HelpFormatter("ahriman")


@pytest.fixture
def lock(args: argparse.Namespace, configuration: Configuration) -> Lock:
    """
    fixture for file lock

    Args:
        args(argparse.Namespace): command line arguments fixture
        configuration(Configuration): configuration fixture

    Returns:
        Lock: file lock test instance
    """
    _, repository_id = configuration.check_loaded()
    return Lock(args, repository_id, configuration)


@pytest.fixture
def shell_helpers(configuration: Configuration, application: Application) -> ShellHelpers:
    """
    shell helpers fixture

    Args:
        configuration(Configuration): configuration fixture
        application(Application): application fixture

    Returns:
        ShellHelpers: helpers for the configured repository
    """
    _, repository_id = configuration.check_loaded()
    helpers = ShellHelpers(repository_id, configuration)
    helpers._application = application
    return helpers
