import importlib.resources
from collections.abc import Iterable, Iterator, Mapping
from mimetypes import guess_type
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import NamedTuple, Self


class FileInfo(NamedTuple):
    filepath: Path
    size: int
    last_modified: float
    content_type: str
    digest: str | None = None


class Filestore(Mapping[PurePosixPath, FileInfo]):
    name: PurePosixPath
    base_path: Path
    _store: dict[PurePosixPath, FileInfo]

    def __init__(self, name: str | PurePosixPath, base_path: str | Path):
        directory = Path(base_path)
        if not directory.exists():
            raise OSError(f"{directory} does not exist.")
        if not directory.is_dir():
            raise TypeError("Library base path must be a directory.")
        if not directory.is_absolute():
            raise ValueError("Base path needs to be absolute.")
        self.name = PurePosixPath(name)
        self.base_path = directory
        self._store = {}

    @property
    def store(self) -> Mapping[PurePosixPath, FileInfo]:
        return MappingProxyType(self._store)

    def __getitem__(self, path: str | PurePosixPath) -> FileInfo:
        return self._store[PurePosixPath(path)]

    def __len__(self) -> int:
        return len(self._store)

    def __iter__(self) -> Iterator[PurePosixPath]:
        return iter(self._store)

    def add(self, path: str | Path) -> FileInfo:
        path = Path(path)
        if path.is_absolute():
            full_path = path
            uri = full_path.relative_to(self.base_path)
        else:
            full_path = self.base_path / path
            uri = path

        if ".." in uri.parts:
            raise ValueError(f"{path} must not contain '..'.")
        if not full_path.exists():
            raise OSError(f"{full_path} does not exist.")
        if full_path.is_dir():
            raise TypeError("Filestore can only contain files.")
        stats = full_path.stat()
        content_type, _ = guess_type(full_path)
        if not content_type:
            content_type = "application/octet-stream"
        info = FileInfo(
            filepath=full_path,
            size=stats.st_size,
            last_modified=stats.st_mtime,
            content_type=content_type,
        )
        self._store[self.name / uri] = info
        return info

    @classmethod
    def from_discovery(
            cls,
            name: str | PurePosixPath,
            base_path: str | Path,
            restrict: Iterable[str] = ("*",)
    ) -> Self:
        """Create a store with the files of a directory, at any depth.

        Only the files matching one of the `restrict` patterns are added. The
        hidden ones, or in a hidden directory, are left out: use `add`.
        """
        store = cls(name, base_path)
        for matcher in restrict:
            for path in store.base_path.rglob(matcher):
                parts = path.relative_to(store.base_path).parts
                if any(part.startswith(".") for part in parts):
                    continue
                if not path.is_dir():
                    store.add(path)
        return store

    @classmethod
    def from_package_directory(
            cls,
            name: str | PurePosixPath,
            package_dir: str,
            restrict: Iterable[str] = ("*",)
    ) -> Self:
        """Same as `from_discovery`, with a directory of a Python package.

        The directory is given as `package_name:path`.
        """
        pkg, resource_name = package_dir.split(":")
        resource = Path(
            importlib.resources.files(pkg) / resource_name
        )
        return cls.from_discovery(name, resource, restrict=restrict)


class Repository(dict[PurePosixPath, FileInfo]):

    def add(self, filestore: Filestore) -> None:
        self |= filestore

    def match(self, path: str | PurePosixPath) -> FileInfo:
        path = PurePosixPath(path)
        if (info := self.get(path)) is not None:
            return info
        raise KeyError(path)
