import base64
import enum
import hashlib
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from .resources import CSSResource, JSResource, Resource
from .store import Filestore


class HashAlgorithm(enum.Enum):
    sha256 = hashlib.sha256
    sha384 = hashlib.sha384
    sha512 = hashlib.sha512


def generate_hash(filepath: Path, algorithm: HashAlgorithm) -> bytes:
    with filepath.open("rb") as f:
        return hashlib.file_digest(f, algorithm.value).digest()


class Library(Filestore):

    known_extensions = {
        "js": JSResource,
        "css": CSSResource,
    }

    def bind(
        self,
        path: str | PurePosixPath,
        *,
        bottom: bool = False,
        dependencies: Iterable[Resource] | None = None,
    ) -> Resource:
        """Create the resource of a file of this library, with its integrity.

        The file is read at the first call only, to compute its hash.
        """
        path = PurePosixPath(path)
        if path.is_absolute():
            uri = self.name / path.relative_to(self.base_path)
        else:
            uri = self.name / path

        if uri not in self._store:
            raise KeyError(f"{uri} does not belong to this library.")

        if not uri.suffix:
            raise NameError("Filename needs an extension.")

        ext = uri.suffix[1:]
        cls = self.known_extensions.get(ext)
        if not cls:
            raise TypeError("Unknown extension.")

        info = self._store[uri]
        if not info.digest:
            digest = generate_hash(info.filepath, HashAlgorithm.sha256)
            integrity = f"sha256-{base64.b64encode(digest).decode()}"
            info = self._store[uri] = info._replace(digest=integrity)

        if dependencies is not None:
            dependencies = tuple(dependencies)
        return cls(
            uri,
            bottom=bottom,
            integrity=info.digest,
            dependencies=dependencies,
        )
