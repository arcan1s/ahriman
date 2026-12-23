import pytest

from ahriman.models.package_dependency import PackageDependency, VersionBoundary


def test_version_boundary() -> None:
    """
    must apply each version comparison operator
    """
    assert VersionBoundary.EQUAL_TO("2", "2")
    assert VersionBoundary.GREATER_THAN("3", "2")
    assert VersionBoundary.GREATER_THAN_OR_EQUAL_TO("2", "2")
    assert VersionBoundary.LESS_THAN("1", "2")
    assert VersionBoundary.LESS_THAN_OR_EQUAL_TO("2", "2")


def test_version_boundary_unknown() -> None:
    """
    must allow providers without declared versions
    """
    assert VersionBoundary.EQUAL_TO(None, "42")
    assert VersionBoundary.EQUAL_TO("42", None)


def test_parse() -> None:
    """
    must preserve version boundaries and epochs while removing optional descriptions
    """
    assert PackageDependency.parse("foo>=1:2.0-3: optional feature") == \
        PackageDependency("foo", "1:2.0-3", VersionBoundary.GREATER_THAN_OR_EQUAL_TO)


def test_parse_unversioned() -> None:
    """
    must parse dependencies without a version
    """
    assert PackageDependency.parse("foo: optional feature") == PackageDependency("foo")


def test_is_satisfied_by() -> None:
    """
    must accept matching versions and reject versions below the boundary
    """
    requirement = PackageDependency("foo", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO)
    assert requirement.is_satisfied_by(PackageDependency("foo", "2"))
    assert not requirement.is_satisfied_by(PackageDependency("foo", "1"))


def test_is_satisfied_by_unversioned() -> None:
    """
    must accept any version for an unconstrained dependency
    """
    assert PackageDependency("foo").is_satisfied_by(PackageDependency("foo", "1"))


def test_is_satisfied_by_different_name() -> None:
    """
    must reject a provider with a different name
    """
    assert not PackageDependency("foo").is_satisfied_by(PackageDependency("bar"))


def test_view() -> None:
    """
    must serialize dependencies as strings with optional version constraints
    """
    assert PackageDependency("foo").view() == "foo"
    assert PackageDependency("foo", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO).view() == "foo>=2"


def test_sort() -> None:
    """
    must sort by name and then expression
    """
    entries = [
        PackageDependency("z"),
        PackageDependency("foo", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO),
    ]
    assert [entry.view() for entry in sorted(entries)] == ["foo>=2", "z"]


def test_sort_invalid() -> None:
    """
    must reject comparison with objects of a different type
    """
    with pytest.raises(TypeError, match="not supported"):
        assert PackageDependency("foo") < "foo"
