from pathlib import Path, PurePosixPath
import importlib.resources

import pytest
from html_resources.store import Filestore, FileInfo, Repository


HERE = Path(__file__).parent.resolve()
THERE = Path(importlib.resources.files("html_resources") / "testing")
RESOURCES = HERE / "resources"
OTHER_RESOURCES = HERE / "other_resources"


def mtime(path):
    return path.stat().st_mtime


def test_filestore():
    empty = Filestore('/test', RESOURCES)
    assert len(empty) == 0
    assert empty.base_path == RESOURCES


def test_filestore_base_path_as_string():
    store = Filestore.from_discovery('/test', str(RESOURCES))
    assert store.base_path == RESOURCES
    assert PurePosixPath('/test/sample.json') in store.store


def test_filestore_relative_base_path(monkeypatch):
    monkeypatch.chdir(HERE)
    with pytest.raises(ValueError):
        Filestore('/test', 'resources')


def test_filestore_unknown_content_type(tmp_path):
    (tmp_path / 'data.unknown-type').write_bytes(b'data')
    info = Filestore('/test', tmp_path).add('data.unknown-type')
    assert info.content_type == 'application/octet-stream'


def test_filestore_add_not_in_tree():
    empty = Filestore('/test', RESOURCES)

    with pytest.raises(ValueError):
        empty.add('/something')

    with pytest.raises(OSError):
        empty.add('something')


def test_filestore_add():
    store = Filestore('/test', RESOURCES)
    info = store.add('sample.json')
    assert info == FileInfo(
        content_type='application/json',
        filepath=RESOURCES / 'sample.json',
        last_modified=mtime(RESOURCES / 'sample.json'),
        size=434
    )
    assert PurePosixPath('/test/sample.json') in store.store


def test_filestore_mapping():
    store = Filestore('/test', RESOURCES)
    info = store.add('sample.json')
    path = PurePosixPath('/test/sample.json')

    assert path in store
    assert '/test/sample.json' in store
    assert store[path] == store['/test/sample.json'] == info
    assert list(store) == [path]
    assert list(store.items()) == [(path, info)]

    assert '/test/unknown.json' not in store
    assert store.get('/test/unknown.json') is None
    with pytest.raises(KeyError):
        store['/test/unknown.json']


def test_filestore_discovery():
    store = Filestore.from_discovery('/test', OTHER_RESOURCES)
    assert dict(store) == {
        PurePosixPath('/test/img/border.jpg'): FileInfo(
            content_type='image/jpeg',
            filepath=OTHER_RESOURCES / 'img' / 'border.jpg',
            last_modified=mtime(OTHER_RESOURCES / 'img' / 'border.jpg'),
            size=364563,
        ),
        PurePosixPath('/test/resources/example.css'): FileInfo(
            content_type='text/css',
            filepath=OTHER_RESOURCES / 'resources' / 'example.css',
            last_modified=mtime(OTHER_RESOURCES / 'resources' / 'example.css'),
            size=38,
        ),
        PurePosixPath('/test/resources/hello.js'): FileInfo(
            content_type='text/javascript',
            filepath=OTHER_RESOURCES / 'resources' / 'hello.js',
            last_modified=mtime(OTHER_RESOURCES / 'resources' / 'hello.js'),
            size=55,
        ),
        PurePosixPath('/test/docs/user.json'): FileInfo(
            content_type='application/json',
            filepath=OTHER_RESOURCES / 'docs' / 'user.json',
            last_modified=mtime(OTHER_RESOURCES / 'docs' / 'user.json'),
            size=92,
        ),
        PurePosixPath('/test/docs/french.txt'): FileInfo(
            content_type='text/plain',
            filepath=OTHER_RESOURCES / 'docs' / 'french.txt',
            last_modified=mtime(OTHER_RESOURCES / 'docs' / 'french.txt'),
            size=39,
        ),
    }


def test_filestore_discovery_restrict():
    store = Filestore.from_discovery('/test', OTHER_RESOURCES, restrict=("*.js",))
    assert dict(store) == {
        PurePosixPath('/test/resources/hello.js'): FileInfo(
            content_type='text/javascript',
            filepath=OTHER_RESOURCES / 'resources' / 'hello.js',
            last_modified=mtime(OTHER_RESOURCES / 'resources' / 'hello.js'),
            size=55,
        )
    }


def test_filestore_package_directory():
    store = Filestore.from_package_directory('/test', "html_resources:testing")
    assert dict(store) == {
        PurePosixPath('/test/whatever.txt'): FileInfo(
            content_type='text/plain',
            filepath=THERE / 'whatever.txt',
            last_modified=mtime(THERE / 'whatever.txt'),
            size=29,
        )
    }


def test_empty_repository():
    empty = Repository()
    assert len(empty) == 0


def test_repository_add():
    repository = Repository()
    assert len(repository) == 0

    store = Filestore.from_discovery("/", OTHER_RESOURCES)
    repository.add(store)
    assert len(repository) == 5
    assert repository == store.store

    store = Filestore.from_discovery("/", RESOURCES)
    repository.add(store)
    assert len(repository) == 6


def test_repository_add_duplicate():
    repository = Repository()
    assert len(repository) == 0

    store = Filestore.from_discovery("/", OTHER_RESOURCES)
    repository.add(store)
    repository.add(store)

    assert len(repository) == 5


def test_repository_add_with_prefix_root():
    repository = Repository()
    assert len(repository) == 0

    store = Filestore.from_discovery("/some_prefix", RESOURCES)
    repository.add(store)
    assert repository == {
        PurePosixPath('/some_prefix/sample.json'): FileInfo(
            content_type='application/json',
            filepath=RESOURCES / 'sample.json',
            last_modified=mtime(RESOURCES / 'sample.json'),
            size=434
        )
    }
