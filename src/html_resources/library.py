import base64
import enum
import hashlib
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from .resources import (
    AnyResource,
    CSSResource,
    InlineCSSResource,
    InlineJSResource,
    JSResource,
)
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

    inline_extensions = {
        "js": InlineJSResource,
        "css": InlineCSSResource,
    }

    def bind(
        self,
        path: str | PurePosixPath,
        *,
        bottom: bool = False,
        inline: bool = False,
        dependencies: Iterable[AnyResource] | None = None,
    ) -> AnyResource:
        """Create the resource of a file of this library, with its integrity.

        The file is read at the first call only, to compute its hash. If the
        resource is inline, it is read at each call, and its code is kept.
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
        extensions = self.inline_extensions if inline else self.known_extensions
        cls = extensions.get(ext)
        if not cls:
            raise TypeError("Unknown extension.")

        if dependencies is not None:
            dependencies = tuple(dependencies)

        info = self._store[uri]
        if inline:
            # Without the byte order mark, that is only valid in a file.
            code = info.filepath.read_text(encoding="utf-8-sig")
            return cls(code, bottom=bottom, dependencies=dependencies)

        if not info.digest:
            digest = generate_hash(info.filepath, HashAlgorithm.sha256)
            integrity = f"sha256-{base64.b64encode(digest).decode()}"
            info = self._store[uri] = info._replace(digest=integrity)

        return cls(
            uri,
            bottom=bottom,
            integrity=info.digest,
            dependencies=dependencies,
        )
