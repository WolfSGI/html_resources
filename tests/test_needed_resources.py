from pathlib import Path, PurePosixPath

import pytest
from html_resources.library import Library
from html_resources.resources import Resource, JSResource, CSSResource
from html_resources.needed import NeededResources, expand_resources


HERE = Path(__file__).parent.resolve()
OTHER_RESOURCES = HERE / "other_resources"


def test_expand_single():
    resource = Resource(
        path="/whatever"
    )
    expanded = expand_resources([resource])
    assert tuple(expanded) == (resource,)


def test_expand_complex():
    resource1 = Resource(path="/1")
    resource2 = Resource(path="/2", dependencies=(resource1,))
    resource3 = Resource(path="/3", dependencies=(resource2,))
    resource4 = Resource(path="/4", dependencies=(resource2, resource3))

    expanded = expand_resources([resource4, resource2])
    assert tuple(expanded) == (resource1,resource2, resource3, resource4)


def test_needed_with_dependency():
    store = Library.from_discovery("my_lib", OTHER_RESOURCES)
    js_resource = store.bind('resources/hello.js')
    assert js_resource == JSResource(
        path=PurePosixPath('my_lib/resources/hello.js'),
        root=None,
        bottom=False,
        integrity='sha256-yFZn6wscZfgJynmR6A9NFVN6HMNUwHhfE1TrMnJ2HPA=',
        crossorigin=None,
        dependencies=None
    )

    css_resource = store.bind('resources/example.css',
                              dependencies=[js_resource])
    assert css_resource == CSSResource(
        path=PurePosixPath('my_lib/resources/example.css'),
        root=None,
        bottom=False,
        integrity='sha256-ogCX0ULq8M9SOMyenKNy8HjkPNfr9lNokjg7i09IUBs=',
        crossorigin=None,
        dependencies=(js_resource,)
    )

    needed = NeededResources()
    needed.add(css_resource)
    assert needed.unfold() == (
        js_resource,
        css_resource,
    )


def test_expand_yields_each_resource_once():
    jquery = JSResource("jquery.js")
    plugin = JSResource("plugin.js", dependencies=(jquery,))
    page = JSResource("page.js", dependencies=(plugin,))

    assert tuple(expand_resources([jquery, plugin, page])) == (
        jquery, plugin, page)
    assert tuple(expand_resources([page, plugin, jquery])) == (
        jquery, plugin, page)


def test_expand_moves_dependencies_to_the_head():
    base = JSResource("base.js", bottom=True)
    lib = JSResource("lib.js", bottom=True, dependencies=(base,))
    page = JSResource("page.js", dependencies=(lib,))
    expected = [("base.js", False), ("lib.js", False), ("page.js", False)]

    # Whether or not they are also needed for themselves, in any order.
    for resources in ([page], [lib, page], [page, lib, base]):
        expanded = tuple(expand_resources(resources))
        assert [(r.path, r.bottom) for r in expanded] == expected
        assert all(isinstance(r, JSResource) for r in expanded)

    # The resources themselves are left as they were declared.
    assert lib.bottom and base.bottom


def test_expand_head_dependency_of_a_bottom_resource():
    base = JSResource("base.js", bottom=True)
    lib = JSResource("lib.js", dependencies=(base,))
    page = JSResource("page.js", bottom=True, dependencies=(lib,))

    expanded = expand_resources([page])
    assert [(r.path, r.bottom) for r in expanded] == [
        ("base.js", False), ("lib.js", False), ("page.js", True)]


def test_expand_keeps_the_bottom():
    lib = JSResource("lib.js", bottom=True)
    page = JSResource("page.js", bottom=True, dependencies=(lib,))
    assert tuple(expand_resources([page])) == (lib, page)


def test_expand_is_independent_from_previous_expansions():
    # Tuples: a script and a style are equal if they have the same fields.
    script = JSResource("widget", root="https://cdn")
    style = CSSResource("widget", root="https://cdn")

    for resource in (script, style):
        page = JSResource("page.js", dependencies=(resource,))
        expanded = tuple(expand_resources([page]))
        assert type(expanded[0]) is type(resource)


class PrefixedResources(NeededResources):
    """Like the bound resources of Wolf: the resources are not first.
    """
    def __init__(self, prefix, *args):
        self.prefix = prefix
        super().__init__(*args)


@pytest.mark.parametrize("needed", (
    NeededResources([Resource("a"), Resource("b"), Resource("c")]),
    PrefixedResources("x", [Resource("a"), Resource("b"), Resource("c")]),
))
def test_needed_operators(needed):
    a, b, c, d = (Resource(path) for path in "abcd")
    others = NeededResources([d, c, b])

    for result, expected in (
        (needed & others, [b, c]),
        (needed - others, [a]),
        (needed | others, [a, b, c, d]),
        (needed ^ others, [a, d]),
        ({a, d} - needed, [d]),
    ):
        assert type(result) is NeededResources
        assert list(result) == expected

    # The operands are left as they were.
    assert list(needed) == [a, b, c]


def test_needed_in_place():
    a, b, c = (Resource(path) for path in "abc")
    needed = NeededResources([a])

    needed.update([c, a])
    assert list(needed) == [a, c]

    same = needed
    same |= NeededResources([b])
    assert same is needed
    assert list(needed) == [a, c, b]

    needed.discard(c)
    needed.discard(c)
    assert list(needed) == [a, b]
    assert len(needed) == 2


def test_needed_precede():
    a, b, c = (Resource(path) for path in "abc")
    needed = NeededResources([a, b])

    # What was already there moves to the front as well.
    assert needed.precede([c, b]) is needed
    assert list(needed) == [c, b, a]


@pytest.mark.parametrize("rtype, factory", (
    ("js", JSResource),
    ("css", CSSResource),
))
def test_needed_add_resource(rtype, factory):
    needed = NeededResources()
    needed.add_resource("some/path", rtype)
    needed.add_resource(
        "other/path",
        rtype,
        root="https://cdn",
        bottom=True,
        integrity="sha256-abc",
        crossorigin="anonymous",
    )
    first, second = needed

    assert type(first) is type(second) is factory
    assert first == factory("some/path")
    assert second == factory(
        "other/path",
        root="https://cdn",
        bottom=True,
        integrity="sha256-abc",
        crossorigin="anonymous",
    )


def test_needed_add_resource_unknown_type():
    needed = NeededResources()
    with pytest.raises(KeyError):
        needed.add_resource("logo.png", "png")
    assert len(needed) == 0
