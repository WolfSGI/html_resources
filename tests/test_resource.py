import pytest
from html_resources.resources import Resource, CSSResource, JSResource


def test_resource():

    resource = Resource(
        path="/whatever"
    )

    assert resource.root is None
    assert resource.bottom is False
    assert resource.integrity is None
    assert resource.crossorigin is None
    assert resource.dependencies is None


def test_resource_rendering():
    with pytest.raises(NotImplementedError):
        Resource("some_path").render()


def test_css_resource_rendering():
    css = CSSResource("some_path")
    assert css.render() == b'<link rel="stylesheet" href="some_path" />\n'


def test_js_resource_rendering():
    js = JSResource("some_path")
    assert js.render() == b'<script src="some_path"></script>\n'


@pytest.mark.parametrize("path, root, application_uri, expected", (
    ("/static/x.js", None, "", "/static/x.js"),
    ("x.js", "/static/", "", "/static/x.js"),
    ("x.js", None, "/static", "/static/x.js"),
    ("/x.js", None, "/", "/x.js"),
    ("/x.js", "https://cdn/lib/", "/static", "https://cdn/lib/x.js"),
    ("/x.js", None, "http://localhost/static", "http://localhost/static/x.js"),
    ("lib/x.js", None, "", "lib/x.js"),
))
def test_resource_url(path, root, application_uri, expected):
    js = JSResource(path, root=root)
    assert js.render(application_uri) == (
        f'<script src="{expected}"></script>\n'.encode())
    css = CSSResource(path, root=root)
    assert css.render(application_uri) == (
        f'<link rel="stylesheet" href="{expected}" />\n'.encode())


def test_resource_attributes():
    values = {"integrity": "sha256-abc", "crossorigin": "anonymous"}
    assert JSResource("x.js", **values).render() == (
        b'<script src="x.js" crossorigin="anonymous" '
        b'integrity="sha256-abc"></script>\n')
    assert CSSResource("x.css", **values).render() == (
        b'<link rel="stylesheet" href="x.css" crossorigin="anonymous" '
        b'integrity="sha256-abc" />\n')
