import gc
import importlib.resources
import operator
import tracemalloc
from mimetypes import guess_type
from pathlib import Path, PurePosixPath

import pytest
from html_resources.store import Filestore, FileInfo, Repository, normalize


HERE = Path(__file__).parent.resolve()
THERE = Path(importlib.resources.files("html_resources") / "testing")
RESOURCES = HERE / "resources"
OTHER_RESOURCES = HERE / "other_resources"

# With Python 3.11, it depends on the files of the system.
JAVASCRIPT = guess_type("hello.js")[0]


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

    with pytest.raises(OSError, match='does not exist'):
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
            content_type=JAVASCRIPT,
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
            content_type=JAVASCRIPT,
            filepath=OTHER_RESOURCES / 'resources' / 'hello.js',
            last_modified=mtime(OTHER_RESOURCES / 'resources' / 'hello.js'),
            size=55,
        )
    }


def test_filestore_discovery_hidden_files(tmp_path):
    # The directory itself can be in a hidden one, like a virtualenv.
    root = tmp_path / '.venv' / 'static'
    for name in ('app.js', '.env', '.git/config', 'js/.cache/old.js'):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text('content')

    store = Filestore.from_discovery('/test', root, restrict=('*', '.*'))
    assert list(store) == [PurePosixPath('/test/app.js')]

    store.add('.env')
    assert '/test/.env' in store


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


def test_filestore_invalid_base_path(tmp_path):
    with pytest.raises(OSError, match='does not exist'):
        Filestore('/test', tmp_path / 'unknown')
    with pytest.raises(TypeError):
        Filestore('/test', RESOURCES / 'sample.json')


@pytest.mark.parametrize("path", (
    '../resources/sample.json',
    'docs/../../resources/sample.json',
    OTHER_RESOURCES / '../resources/sample.json',
))
def test_filestore_add_parent_directory(path):
    store = Filestore('/test', OTHER_RESOURCES)
    with pytest.raises(ValueError):
        store.add(path)
    assert len(store) == 0


def test_filestore_add_directory():
    store = Filestore('/test', OTHER_RESOURCES)
    with pytest.raises(TypeError):
        store.add('docs')
    assert len(store) == 0


def test_filestore_package_directory_restrict():
    store = Filestore.from_package_directory(
        '/test', "html_resources:testing", restrict=("*.js",))
    assert len(store) == 0


def test_repository_match():
    repository = Repository()
    store = Filestore.from_discovery("my_lib", RESOURCES)
    repository.add(store)

    info = store["my_lib/sample.json"]
    assert repository.match("my_lib/sample.json") is info
    assert repository.match(PurePosixPath("my_lib/sample.json")) is info
    with pytest.raises(KeyError):
        repository.match("my_lib/unknown.json")


@pytest.mark.parametrize("path", (
    "a/b.js", "/a/b.js", "//a/b.js", "///a/b.js", "a//b.js", "./a/./b.js",
    "a/b.js/", "a/../b.js", "../a", "a/.b", "a/b..js", "a\\b", " a/b", "a%2Fb",
    "", ".", "/", "//", "///", "/.", "..",
))
def test_normalize(path):
    assert normalize(path) == str(PurePosixPath(path))
    assert normalize(PurePosixPath(path)) == str(PurePosixPath(path))


def test_repository_match_other_forms():
    repository = Repository()
    repository.add(Filestore.from_discovery("my_lib", RESOURCES))

    info = repository.match("my_lib/sample.json")
    assert repository.match("./my_lib//sample.json") is info

    for path in (
        "/my_lib/sample.json",
        "my_lib/../my_lib/sample.json",
        "my_lib/../../sample.json",
        "my_lib",
        "",
        str(RESOURCES / "sample.json"),
    ):
        with pytest.raises(KeyError):
            repository.match(path)


def test_repository_mapping():
    path = PurePosixPath("my_lib/sample.json")
    info = Filestore.from_discovery("my_lib", RESOURCES)[path]
    repository = Repository({path: info})

    assert repository == {path: info}
    assert path in repository
    assert "my_lib/sample.json" in repository
    assert "my_lib/unknown.json" not in repository

    del repository["my_lib/sample.json"]
    assert len(repository) == 0
    repository["my_lib/sample.json"] = info
    assert list(repository) == [path]


def create_repository(name, base_path):
    repository = Repository()
    repository.add(Filestore.from_discovery(name, base_path))
    return repository


@pytest.mark.parametrize("merge", (operator.or_, operator.ior))
def test_repository_merging(merge):
    left = create_repository("left", RESOURCES)
    right = create_repository("right", OTHER_RESOURCES)
    expected = {**left, **right}
    before = dict(right)

    merged = merge(left, right)
    assert type(merged) is Repository
    assert merged == expected
    assert merged.match("left/sample.json").size == 434
    assert merged.match("right/docs/user.json").size == 92
    assert right == before


def test_repository_merging_identity():
    left = create_repository("left", RESOURCES)
    right = create_repository("right", OTHER_RESOURCES)
    before = dict(left)

    merged = left | right
    assert merged is not left
    assert left == before
    # The new one is independent.
    del merged["left/sample.json"]
    del merged["right/docs/user.json"]
    assert "left/sample.json" in left
    assert "right/docs/user.json" in right

    same = left
    left |= right
    assert left is same

    class Custom(Repository):
        pass

    assert type(Custom() | right) is Custom


@pytest.mark.parametrize("merge", (operator.or_, operator.ior))
def test_repository_merging_same_path(tmp_path, merge):
    # Two libraries with the same name: the last one wins, file by file.
    for name, files in (("a", ("app.js", "a.js")), ("b", ("app.js", "b.js"))):
        (tmp_path / name).mkdir()
        for file in files:
            (tmp_path / name / file).write_text(name)

    merged = merge(
        create_repository("lib", tmp_path / "a"),
        create_repository("lib", tmp_path / "b"))
    assert len(merged) == 3
    assert merged.match("lib/app.js").filepath == tmp_path / "b" / "app.js"
    assert merged.match("lib/a.js").filepath == tmp_path / "a" / "a.js"
    assert merged.match("lib/b.js").filepath == tmp_path / "b" / "b.js"


@pytest.mark.parametrize("merge", (operator.or_, operator.ior))
def test_repository_merging_another_type(merge):
    store = Filestore.from_discovery("my_lib", RESOURCES)
    for other in (store, dict(store), None):
        repository = Repository()
        with pytest.raises(TypeError):
            merge(repository, other)
        assert len(repository) == 0


def test_repository_match_memory():
    # The visitors choose the URLs: Python 3.12 keeps the parts of the paths.
    repository = Repository()

    def match(start, stop):
        for i in range(start, stop):
            with pytest.raises(KeyError):
                repository.match(f"my_lib/{i}" + "x" * 2000)
        gc.collect()
        return tracemalloc.get_traced_memory()[0]

    tracemalloc.start()
    try:
        before = match(0, 100)
        after = match(100, 1100)
    finally:
        tracemalloc.stop()
    assert after - before < 200_000
