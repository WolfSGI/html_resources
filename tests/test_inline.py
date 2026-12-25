import pytest
from html_resources.library import Library
from html_resources.needed import NeededResources
from html_resources.resources import (
    CSSResource,
    InlineCSSResource,
    InlineJSResource,
    InlineResource,
    JSResource,
)


@pytest.fixture
def library(tmp_path):
    (tmp_path / "theme.js").write_text("setTheme('\u00e9');", encoding="utf-8")
    (tmp_path / "critical.css").write_text("a > b {}", encoding="utf-8")
    (tmp_path / "unsafe.js").write_text("var a = '</script>';")
    (tmp_path / "bom.js").write_bytes(b"\xef\xbb\xbfstart();")
    (tmp_path / "data.json").write_text("{}")
    return Library.from_discovery("my_lib", tmp_path)


def test_inline_rendering():
    # The code is not escaped: "<", "&" and quotes mean something there.
    assert InlineJSResource("a < b && c('d')").render("http://host") == (
        b"<script>a < b && c('d')</script>\n")
    assert InlineCSSResource('a > b { content: "&" }').render() == (
        b'<style>a > b { content: "&" }</style>\n')
    with pytest.raises(NotImplementedError):
        InlineResource("code").render()


@pytest.mark.parametrize("factory, code", (
    (InlineJSResource, "var a = '</script>';"),
    (InlineJSResource, "var a = '</SCRIPT >';"),
    (InlineJSResource, "var a = '<!--';\nvar b = '<script>';"),
    (InlineJSResource, "// </script\n>"),
    (InlineJSResource, "/* <!-- <Script> */"),
    (InlineCSSResource, "a { content: '</style>' }"),
    (InlineCSSResource, "/* </sTyLe/ */"),
))
def test_inline_closing_tag(factory, code):
    with pytest.raises(ValueError, match="can't be inline"):
        factory(code)


@pytest.mark.parametrize("factory, code", (
    (InlineJSResource, "var a = '<\\/script>';"),
    (InlineJSResource, "var a = '<script>', b = '<!--';"),
    (InlineJSResource, "var a = '</style>';"),
    (InlineCSSResource, "a { content: '</script>' }"),
))
def test_inline_allowed_code(factory, code):
    assert factory(code).code == code


def test_bind_inline(library):
    base = library.bind("critical.css", inline=True)
    assert type(base) is InlineCSSResource
    assert base == InlineCSSResource("a > b {}")

    script = library.bind(
        "theme.js", inline=True, bottom=True, dependencies=[base])
    assert type(script) is InlineJSResource
    assert script.bottom is True
    assert script.dependencies == (base,)
    # In UTF-8, whatever the locale is.
    assert script.render() == (
        "<script>setTheme('\u00e9');</script>\n".encode())


def test_bind_inline_byte_order_mark(library):
    assert library.bind("bom.js", inline=True).code == "start();"


def test_bind_inline_errors(library):
    with pytest.raises(ValueError, match="can't be inline"):
        library.bind("unsafe.js", inline=True)
    with pytest.raises(TypeError, match="Unknown extension"):
        library.bind("data.json", inline=True)
    with pytest.raises(KeyError):
        library.bind("unknown.js", inline=True)


def test_inline_and_linked_dependencies():
    config = InlineJSResource("config = {}")
    lib = JSResource("lib.js", dependencies=(config,))
    start = InlineJSResource("start()", dependencies=(lib,))
    style = CSSResource("style.css")

    needed = NeededResources([config, start, style])
    assert needed.unfold() == (config, lib, start, style)


def test_inline_dependencies_move_to_the_head():
    config = InlineJSResource("config = {}", bottom=True)
    lib = JSResource("lib.js", bottom=True, dependencies=(config,))
    start = InlineJSResource("start()", dependencies=(lib,))

    first, second, third = NeededResources([lib, start]).unfold()
    assert first == InlineJSResource("config = {}")
    assert type(first) is InlineJSResource
    assert (second.path, second.bottom) == ("lib.js", False)
    assert third == start


def test_inline_mixed_chain_moves_to_the_head():
    # Linked and inline in turn, all meant for the bottom but the last one.
    resource = InlineJSResource("0", bottom=True)
    for i in range(1, 5):
        factory = JSResource if i % 2 else InlineJSResource
        resource = factory(str(i), bottom=i < 4, dependencies=(resource,))
    end = InlineJSResource("end", bottom=True, dependencies=(resource,))

    unfolded = NeededResources([end]).unfold()
    assert [(type(r), r[0], r.bottom) for r in unfolded] == [
        (InlineJSResource, "0", False),
        (JSResource, "1", False),
        (InlineJSResource, "2", False),
        (JSResource, "3", False),
        (InlineJSResource, "4", False),
        (InlineJSResource, "end", True),
    ]


def test_inline_same_code_once(library):
    # Bound twice, but this is the same code.
    needed = NeededResources([
        library.bind("critical.css", inline=True),
        library.bind("critical.css", inline=True),
        CSSResource("other.css", dependencies=(
            InlineCSSResource("a > b {}"),)),
    ])
    assert [r[0] for r in needed.unfold()] == ["a > b {}", "other.css"]
