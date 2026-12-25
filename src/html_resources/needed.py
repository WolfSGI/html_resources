from collections.abc import Hashable, MutableSet, Iterable
from orderedsets import OrderedSet
from .resources import Resource, JSResource, CSSResource


def collect(resource: Resource, collected: dict[Resource, None]):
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

    def __contains__(self, value):
        return value in self.data

    def __iter__(self):
        return iter(self.data)

    def __len__(self):
        return len(self.data)

    def __repr__(self):
        return repr(self.data)

    def __or__(self, other: set):
        return NeededResources(self.data | other)

    def __ior__(self, other: set):
        self.data |= other
        return self

    def add(self, value):
        self.data.add(value)

    def discard(self, value):
        self.data.discard(value)

    def update(self, other: set):
        self.data.update(other)

    def precede(self, other: set):
        self.data = OrderedSet((*other, *self.data))
        return self

    def unfold(self) -> tuple[Resource, ...]:
        return expand_resources(self.data)

    def add_resource(
        self,
        path: str,
        rtype: str,
        *,
        root: str | None = None,
        bottom: bool = False,
        integrity: str | None = None,
        crossorigin: str | None = None,
    ):
        if factory := self.known_extensions.get(rtype):
            resource = factory(
                path,
                root=root,
                bottom=bottom,
                integrity=integrity,
                crossorigin=crossorigin,
            )
            self.add(resource)
        else:
            raise KeyError(f"Unknown resource type: {rtype}.")
