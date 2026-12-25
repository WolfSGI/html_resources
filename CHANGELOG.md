# Changelog

## 0.1 (unreleased)

First release:

- `JSResource` and `CSSResource` describe the scripts and the styles, and
  render their tags.
- `Library` makes resources from the files of a directory or a package, with
  their integrity.
- `InlineJSResource` and `InlineCSSResource`, or `Library.bind` with
  `inline=True`, write the code in the page.
- `NeededResources` gathers what a page needs. Each resource comes once, after
  its dependencies, which are moved to the head if they are needed there.
- `Filestore` and `Repository` find the files to serve.
