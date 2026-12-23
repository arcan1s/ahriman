from ahriman.models.filesystem_package import FilesystemPackage
from ahriman.models.package_dependency import PackageDependency, VersionBoundary


def test_is_root_package() -> None:
    """
    must correctly identify root packages
    """
    package = FilesystemPackage(
        package_name="package",
        depends={PackageDependency("dependency", "2", VersionBoundary.GREATER_THAN_OR_EQUAL_TO)},
        opt_depends={PackageDependency("optional")},
    )
    dependency = FilesystemPackage(package_name="dependency", depends=set(), opt_depends=set())
    optional = FilesystemPackage(package_name="optional", depends=set(), opt_depends={PackageDependency("package")})
    packages = [package, dependency, optional]

    assert not package.is_root_package(packages, include_optional=True)
    assert not package.is_root_package(packages, include_optional=False)

    assert dependency.is_root_package(packages, include_optional=True)
    assert dependency.is_root_package(packages, include_optional=False)

    assert not optional.is_root_package(packages, include_optional=True)
    assert optional.is_root_package(packages, include_optional=False)


def test_is_root_package_circular() -> None:
    """
    must correctly identify root packages with circular dependencies
    """
    package1 = FilesystemPackage(package_name="package1", depends={PackageDependency("package2")}, opt_depends=set())
    package2 = FilesystemPackage(package_name="package2", depends={PackageDependency("package1")}, opt_depends=set())
    assert package1.is_root_package([package1, package2], include_optional=False)
    assert package2.is_root_package([package1, package2], include_optional=False)

    package1 = FilesystemPackage(package_name="package1", depends=set(), opt_depends={PackageDependency("package2")})
    package2 = FilesystemPackage(package_name="package2", depends=set(), opt_depends={PackageDependency("package1")})
    assert not package1.is_root_package([package1, package2], include_optional=True)
    assert package1.is_root_package([package1, package2], include_optional=False)
