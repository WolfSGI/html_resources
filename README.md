# html_resources

Declare the scripts and the styles of HTML pages with their dependencies, and
render the tags in the right order.

```
pip install "html_resources @ git+https://github.com/WolfSGI/html_resources.git"
```

## Declaring resources

A `Library` holds the files of a directory, under a name that starts their
URL. `bind` makes a resource from one of them:

```python
from pathlib import Path
from html_resources.library import Library
from html_resources.resources import CSSResource, JSResource


HERE = Path(__file__).parent.resolve()

library = Library.from_discovery("my_app", HERE / "static")
style = library.bind("style.css")
```

The path of the directory must be absolute. For the files of a Python package,
use `Library.from_package_directory("my_app", "my_package:static")`.

The files that are hosted elsewhere are declared directly:

```python
jquery = JSResource(
    "/jquery-3.7.1.min.js",
    root="https://code.jquery.com",
    integrity="sha256-/JqT3SQfawRcv/BIHPThkBvs0OEvtFFmqPF/lYI/Cxo=",
    crossorigin="anonymous",
)
menu = library.bind("menu.js", dependencies=[jquery])
```

## Rendering them

`NeededResources` is an ordered set with what a page needs. `unfold` adds the
dependencies: each resource comes once, after the ones it depends on.

```python
from html_resources.needed import NeededResources


needed = NeededResources([style, menu])
assert needed.unfold() == (style, jquery, menu)

assert style.render("https://example.com/static").startswith(
    b'<link rel="stylesheet" '
    b'href="https://example.com/static/my_app/style.css" integrity="sha256-')
```

`render` receives the URL under which the libraries are served. It is ignored
by the resources that have a `root`.

**The values are not escaped**: don't build a resource from what a user sent.

### Head or bottom

A resource goes to the head of the page, unless it is declared with
`bottom=True`. Inserting the tags is up to you, according to this attribute:

```python
tracking = JSResource("/t.js", root="https://example.com", bottom=True)

needed.add(tracking)
assert [r for r in needed.unfold() if r.bottom] == [tracking]
```

If a resource of the head depends on a resource of the bottom, `unfold`
**moves the dependency to the head**. Otherwise, it would be loaded too late:

```python
needed.add(JSResource("/stats.js", dependencies=(tracking,)))
assert not any(r.bottom for r in needed.unfold())
```

## Serving the files

A `Repository` gathers the files of several libraries, and finds them from the
path of a URL:

```python
from html_resources.store import Repository


repository = Repository()
repository.add(library)

info = repository.match("my_app/style.css")
assert info.filepath == HERE / "static" / "style.css"
assert info.content_type == "text/css"
```

`match` raises a `KeyError` if the file is unknown. **All the files that are
discovered can be served**: use `restrict` to choose them, as in
`from_discovery("my_app", path, restrict=("*.js", "*.css"))`. The files and
directories whose name starts with a dot are left out, but `add` accepts them.
For files that are served without being bound, a `Filestore` is enough.

## What it costs

The disk is read when a library is created, and when a file is bound for the
first time, to compute its hash. After that, **the sizes and the hashes don't
change**: restart the application if you edit a file. Otherwise the browser
will refuse it, as its hash is wrong.

Nothing else is kept: `unfold` goes through the resources and their
dependencies each time it is called, which is usually once for each page.

## Credits

The idea of html_resources comes from [fanstatic](https://www.fanstatic.org).
The code is written from scratch.
