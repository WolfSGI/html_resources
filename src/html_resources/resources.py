import re
from pathlib import PurePosixPath
from typing import NamedTuple, Union


def multi_urljoin(*parts: str | PurePosixPath | None) -> str:
    """Join the parts that are not empty with a single slash.
    """
    url = None
    for part in parts:
        if part:
            part = str(part)
            if url is None:
                # Its leading slash makes the URL absolute: it is kept.
                url = part.rstrip("/")
            else:
                url = f"{url}/{part.strip('/')}"
    return url or ""


class Resource(NamedTuple):
    path: str | PurePosixPath
    root: str | None = None
    bottom: bool = False
    integrity: str | None = None
    crossorigin: str | None = None
    dependencies: tuple["AnyResource", ...] | None = None

    def render(self, application_uri: str = "") -> bytes:
        raise NotImplementedError(
            f"{type(self).__name__} does not define how to render itself.")

    def _attributes(self, url_attribute: str, application_uri: str) -> str:
        url = multi_urljoin(self.root or application_uri, self.path)
        attributes = f'{url_attribute}="{url}"'
        if self.crossorigin:
            attributes += f' crossorigin="{self.crossorigin}"'
        if self.integrity:
            attributes += f' integrity="{self.integrity}"'
        return attributes


class JSResource(Resource):

    def render(self, application_uri: str = "") -> bytes:
        attributes = self._attributes("src", application_uri)
        return f"<script {attributes}></script>\n".encode()


class CSSResource(Resource):

    def render(self, application_uri: str = "") -> bytes:
        attributes = self._attributes("href", application_uri)
        return f'<link rel="stylesheet" {attributes} />\n'.encode()


class _InlineFields(NamedTuple):
    code: str
    bottom: bool
    dependencies: tuple["AnyResource", ...] | None


class InlineResource(_InlineFields):
    """A resource whose code is written in the page, instead of its URL.
    """
    # What would end the tag too early: this can't be escaped safely.
    forbidden: re.Pattern | None = None

    def __new__(
        cls,
        code: str,
        bottom: bool = False,
        dependencies: tuple["AnyResource", ...] | None = None,
    ):
        if cls.forbidden and (found := cls.forbidden.search(code)):
            raise ValueError(
                f"This code can't be inline: it contains {found[0][:20]!r}.")
        return super().__new__(cls, code, bottom, dependencies)

    def render(self, application_uri: str = "") -> bytes:
        raise NotImplementedError(
            f"{type(self).__name__} does not define how to render itself.")


class InlineJSResource(InlineResource):

    # After "<!--" and "<script", the next closing tag is ignored.
    forbidden = re.compile(r"</script|<!--.*<script", re.I | re.S)

    def render(self, application_uri: str = "") -> bytes:
        return f"<script>{self.code}</script>\n".encode()


class InlineCSSResource(InlineResource):

    forbidden = re.compile(r"</style", re.I)

    def render(self, application_uri: str = "") -> bytes:
        return f"<style>{self.code}</style>\n".encode()


AnyResource = Union[Resource, InlineResource]
