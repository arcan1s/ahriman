import json
from dataclasses import replace
from unittest.mock import MagicMock

from ahriman.models.aur_package import AURPackage
from ahriman.models.package_dependency import PackageDependency, VersionBoundary
from ahriman.models.package_description import PackageDescription


def test_filepath(package_description_ahriman: PackageDescription) -> None:
    """
    must generate correct filepath if set
    """
    assert package_description_ahriman.filepath is not None
    assert package_description_ahriman.filepath.name == package_description_ahriman.filename


def test_filepath_empty(package_description_ahriman: PackageDescription) -> None:
    """
    must return None for missing filename
    """
    package_description_ahriman.filename = None
    assert package_description_ahriman.filepath is None


def test_from_aur(package_description_ahriman: PackageDescription, aur_package_ahriman: AURPackage) -> None:
    """
    must construct package description from AUR descriptor
    """
    actual = PackageDescription.from_aur(aur_package_ahriman)
    # missing attributes
    actual.architecture = package_description_ahriman.architecture
    actual.archive_size = package_description_ahriman.archive_size
    actual.build_date = package_description_ahriman.build_date
    actual.filename = package_description_ahriman.filename
    actual.installed_size = package_description_ahriman.installed_size
    assert actual == package_description_ahriman
    constrained = PackageDescription.from_aur(replace(aur_package_ahriman, depends=["a>=1"]))
    assert constrained.depends == [PackageDependency("a", "1", VersionBoundary.GREATER_THAN_OR_EQUAL_TO)]


def test_from_json(package_description_ahriman: PackageDescription) -> None:
    """
    must construct description from json object
    """
    assert PackageDescription.from_json(package_description_ahriman.view()) == package_description_ahriman


def test_from_json_constraints() -> None:
    """
    must preserve version constraints and remove optional descriptions
    """
    assert PackageDescription.from_json({
        "depends": ["a=1"],
        "make_depends": ["b>=3"],
        "opt_depends": ["c: a description"],
        "check_depends": ["d<4"],
        "provides": ["e=5"],
    }) == PackageDescription(
        depends=[PackageDependency("a", "1")],
        make_depends=[PackageDependency("b", "3", VersionBoundary.GREATER_THAN_OR_EQUAL_TO)],
        opt_depends=[PackageDependency("c")],
        check_depends=[PackageDependency("d", "4", VersionBoundary.LESS_THAN)],
        provides=[PackageDependency("e", "5")],
    )


def test_from_json_with_unknown_fields(package_description_ahriman: PackageDescription) -> None:
    """
    must construct description from json object containing unknown fields
    """
    dump = package_description_ahriman.view()
    dump.update(unknown_field="value")
    assert PackageDescription.from_json(dump) == package_description_ahriman


def test_from_package(package_description_ahriman: PackageDescription,
                      pyalpm_package_description_ahriman: MagicMock) -> None:
    """
    must construct description from package object
    """
    package_description = PackageDescription.from_package(pyalpm_package_description_ahriman,
                                                          package_description_ahriman.filepath)
    assert package_description_ahriman == package_description


def test_view_constraints() -> None:
    """
    must serialize every dependency field as strings and round-trip JSON
    """
    dump = {name: ["foo>=1:2.0-3", "bar"] for name in (
        "depends", "make_depends", "opt_depends", "check_depends", "provides",
    )}
    description = PackageDescription.from_json(dump)
    view = json.loads(json.dumps(description.view()))
    assert all(view[name] == entries for name, entries in dump.items())
    assert PackageDescription.from_json(view) == description
