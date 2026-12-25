from collections.abc import Hashable, Iterable, Iterator, MutableSet
from pathlib import PurePosixPath
from typing import Self
from orderedsets import OrderedSet
from .resources import CSSResource, JSResource, Resource


def collect(resource: Resource, collected: dict[Resource, None]) -> None:
    """Add the resource to the collected ones, after its dependencies.
    """
    if resource.dependencies:
        if resource in collected:
            return
        for dependency in resource.dependencies:
            collect(dependency, collected)
    collected[resource] = None


def expand_resources(resources: Iterable[Resource]) -> tuple[Resource, ...]:
    """Return each resource once, after its dependencies.

    A dependency of a resource of the head is needed there as well: it is
    moved to the head, even if it was meant for the bottom of the page.
    """
    collected: dict[Resource, None] = {}
    for resource in resources:
        collect(resource, collected)

    # Backwards, a resource always comes before its dependencies: when we
    # reach it, we already know if it has to move.
    moved = set()
    for resource in reversed(collected):
        if resource.dependencies and (
                not resource.bottom or resource in moved):
            for dependency in resource.dependencies:
                if dependency.bottom:
                    moved.add(dependency)

    if not moved:
        return tuple(collected)

    return tuple(dict.fromkeys(
        resource._replace(bottom=False) if resource in moved else resource
        for resource in collected
    ))


class NeededResources(Hashable, MutableSet[Resource]):

    __hash__ = MutableSet._hash

    known_extensions = {
        "js": JSResource,
        "css": CSSResource,
    }

    def __init__(self, *args, **kwargs):
        self.data = OrderedSet(*args, **kwargs)

    @classmethod
    def _from_iterable(cls, resources: Iterable[Resource]) -> "NeededResources":
        # Used by the set operators: a subclass can have another signature.
        return NeededResources(resources)

    def __contains__(self, value: object) -> bool:
        return value in self.data

    def __iter__(self) -> Iterator[Resource]:
        return iter(self.data)

    def __len__(self) -> int:
        return len(self.data)

    def __repr__(self) -> str:
        return repr(self.data)

    def __and__(self, other: Iterable[Resource]) -> "NeededResources":
        # The inherited one follows the order of the other set.
        return NeededResources(self.data & other)

    def __or__(self, other: Iterable[Resource]) -> "NeededResources":
        return NeededResources(self.data | other)

    def __ior__(self, other: Iterable[Resource]) -> Self:
        self.data |= other
        return self

    def add(self, value: Resource) -> None:
        self.data.add(value)

    def discard(self, value: Resource) -> None:
        self.data.discard(value)

    def update(self, other: Iterable[Resource]) -> None:
        self.data.update(other)

    def precede(self, other: Iterable[Resource]) -> Self:
        """Put the other resources before the current ones."""
        self.data = OrderedSet((*other, *self.data))
        return self

    def unfold(self) -> tuple[Resource, ...]:
        """Return the resources to render, with their dependencies."""
        return expand_resources(self.data)

    def add_resource(
        self,
        path: str | PurePosixPath,
        rtype: str,
        *,
        root: str | None = None,
        bottom: bool = False,
        integrity: str | None = None,
        crossorigin: str | None = None,
    ) -> None:
        factory = self.known_extensions.get(rtype)
        if factory is None:
            raise KeyError(f"Unknown resource type: {rtype}.")

        self.add(factory(
            path,
            root=root,
            bottom=bottom,
            integrity=integrity,
            crossorigin=crossorigin,
        ))
