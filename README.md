# .files

_Not about being stylish, but simply what makes me a better dev_

This repository keeps my development environment configuration, targeting Ubuntu/Debian (WSL2 primary).

## Python module refactoring

The Neovim config includes a refactoring-only Rope language server, enabled when
`uv` is available on PATH. Install uv separately if needed. Its dependencies
are managed by uv rather than installed into each Python project.

In a saved Python module, use `<leader>ca` and select **Move Python module**.
Enter the path of an existing Python package directory (with `__init__.py`).
The server calculates import edits and a file rename; Neovim applies the
workspace edit. Review and save the updated buffers (e.g. `:wall`).

Save workspace buffers before moving modules. This initial version does not
support package moves, namespace package destinations, or automatic updates
when moving files outside the code action.

Run the server tests with:

```sh
uv run --with rope==1.16.0 --with pygls==3.0.0 python -m unittest discover -s .config/nvim/tools/rope
```
