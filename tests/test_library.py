from pathlib import Path, PurePosixPath

import pytest
from html_resources.library import Library
from html_resources.resources import JSResource, CSSResource


HERE = Path(__file__).parent.resolve()
OTHER_RESOURCES = HERE / "other_resources"


def test_library_bind():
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

    css_resource = store.bind('resources/example.css')
    assert css_resource == CSSResource(
        path=PurePosixPath('my_lib/resources/example.css'),
        root=None,
        bottom=False,
        integrity='sha256-ogCX0ULq8M9SOMyenKNy8HjkPNfr9lNokjg7i09IUBs=',
        crossorigin=None,
        dependencies=None
    )


def test_library_unknown_suffix():
    store = Library.from_discovery("my_lib", OTHER_RESOURCES)
    with pytest.raises(TypeError, match='Unknown extension'):
        store.bind('docs/user.json')


def test_library_bind_errors(tmp_path):
    (tmp_path / 'LICENSE').write_text('MIT')
    store = Library.from_discovery("my_lib", tmp_path)

    with pytest.raises(KeyError, match='does not belong'):
        store.bind('unknown.js')
    with pytest.raises(NameError):
        store.bind('LICENSE')


def test_library_bind_absolute_path():
    store = Library.from_discovery("my_lib", OTHER_RESOURCES)
    resource = store.bind(OTHER_RESOURCES / 'resources' / 'hello.js')
    assert resource == store.bind('resources/hello.js')

    with pytest.raises(ValueError):
        store.bind('/somewhere/else.js')


def test_library_bind_bottom():
    store = Library.from_discovery("my_lib", OTHER_RESOURCES)
    assert store.bind('resources/hello.js', bottom=True).bottom is True


def test_library_bind_reads_the_file_once(tmp_path):
    script = tmp_path / 'app.js'
    script.write_text('before')
    store = Library.from_discovery("my_lib", tmp_path)
    resource = store.bind('app.js')

    script.write_text('after')
    assert store.bind('app.js') == resource
