from ahriman.core.configuration.shell_template import ShellTemplate


def test_shell_template_braceidpattern() -> None:
    """
    must match colons in braces
    """
    assert ShellTemplate("$k:value").get_identifiers() == ["k"]
    assert ShellTemplate("${k:value}").get_identifiers() == ["k:value"]


def test_remove_back() -> None:
    """
    must remove substring from the back
    """
    assert ShellTemplate("${k%removeme}").shell_substitute({"k": "please removeme"}) == "please "
    assert ShellTemplate("${k%removeme*}").shell_substitute({"k": "please removeme removeme"}) == "please removeme "
    assert ShellTemplate("${k%removem?}").shell_substitute({"k": "please removeme removeme"}) == "please removeme "

    assert ShellTemplate("${k%%removeme}").shell_substitute({"k": "please removeme removeme"}) == "please removeme "
    assert ShellTemplate("${k%%removeme*}").shell_substitute({"k": "please removeme removeme"}) == "please "
    assert ShellTemplate("${k%%removem?}").shell_substitute({"k": "please removeme removeme"}) == "please removeme "

    assert ShellTemplate("${k%removeme}").shell_substitute({}) == "${k%removeme}"
    assert ShellTemplate("${k%%removeme}").shell_substitute({}) == "${k%%removeme}"

    assert ShellTemplate("${k%r3m0v3m3}").shell_substitute({"k": "please removeme"}) == "please removeme"
    assert ShellTemplate("${k%%r3m0v3m3}").shell_substitute({"k": "please removeme"}) == "please removeme"


def test_remove_front() -> None:
    """
    must remove substring from the front
    """
    assert ShellTemplate("${k#removeme}").shell_substitute({"k": "removeme please"}) == " please"
    assert ShellTemplate("${k#*removeme}").shell_substitute({"k": "removeme removeme please"}) == " removeme please"
    assert ShellTemplate("${k#removem?}").shell_substitute({"k": "removeme removeme please"}) == " removeme please"

    assert ShellTemplate("${k##removeme}").shell_substitute({"k": "removeme removeme please"}) == " removeme please"
    assert ShellTemplate("${k##*removeme}").shell_substitute({"k": "removeme removeme please"}) == " please"
    assert ShellTemplate("${k##removem?}").shell_substitute({"k": "removeme removeme please"}) == " removeme please"

    assert ShellTemplate("${k#removeme}").shell_substitute({}) == "${k#removeme}"
    assert ShellTemplate("${k##removeme}").shell_substitute({}) == "${k##removeme}"

    assert ShellTemplate("${k#r3m0v3m3}").shell_substitute({"k": "removeme please"}) == "removeme please"
    assert ShellTemplate("${k##r3m0v3m3}").shell_substitute({"k": "removeme please"}) == "removeme please"


def test_replace() -> None:
    """
    must perform regular replacement
    """
    assert ShellTemplate("${k/in/out}").shell_substitute({"k": "in replace in"}) == "out replace in"
    assert ShellTemplate("${k/in*/out}").shell_substitute({"k": "in replace in"}) == "out"
    assert ShellTemplate("${k/*in/out}").shell_substitute({"k": "in replace in replace"}) == "out replace"
    assert ShellTemplate("${k/i?/out}").shell_substitute({"k": "in replace in"}) == "out replace in"

    assert ShellTemplate("${k//in/out}").shell_substitute({"k": "in replace in"}) == "out replace out"
    assert ShellTemplate("${k//in*/out}").shell_substitute({"k": "in replace in"}) == "out"
    assert ShellTemplate("${k//*in/out}").shell_substitute({"k": "in replace in replace"}) == "out replace"
    assert ShellTemplate("${k//i?/out}").shell_substitute({"k": "in replace in replace"}) == "out replace out replace"

    assert ShellTemplate("${k/in/out}").shell_substitute({}) == "${k/in/out}"
    assert ShellTemplate("${k//in/out}").shell_substitute({}) == "${k//in/out}"

    assert ShellTemplate("${k/in/}").shell_substitute({"k": "in replace in"}) == " replace in"
    assert ShellTemplate("${k//in/}").shell_substitute({"k": "in replace in"}) == " replace "
    assert ShellTemplate("${k/in/a/b}").shell_substitute({"k": "in"}) == "a/b"
    assert ShellTemplate("${_ver/[a-z]/.${_ver//[0-9.]/}}").shell_substitute({"_ver": "1.1.1w"}) == "1.1.1.w"
    assert ShellTemplate("${k/in/${x}} $k").shell_substitute({"k": "in", "x": "out"}) == "out in"
    assert ShellTemplate("${k/in/${x}${y}}").shell_substitute({"k": "in", "x": "o", "y": "ut"}) == "out"
    assert ShellTemplate("${k/$x/$y}").shell_substitute({"k": "$x", "x": "in", "y": "out"}) == "out"
    assert ShellTemplate("${k/in/${missing}}").shell_substitute({"k": "in"}) == "${missing}"
    assert ShellTemplate("${k/in/${missing}}").shell_substitute({}) == "${k/in/${missing}}"
    assert ShellTemplate("$$k $k ${k}").shell_substitute({"k": "$other"}) == "$k $other $other"


def test_replace_back() -> None:
    """
    must replace substring from the back
    """
    assert ShellTemplate("${k/%in/out}").shell_substitute({"k": "in replace in"}) == "in replace out"
    assert ShellTemplate("${k/%in/out}").shell_substitute({"k": "in replace in "}) == "in replace in "


def test_replace_front() -> None:
    """
    must replace substring from the front
    """
    assert ShellTemplate("${k/#in/out}").shell_substitute({"k": "in replace in"}) == "out replace in"
    assert ShellTemplate("${k/#in/out}").shell_substitute({"k": " in replace in"}) == " in replace in"
