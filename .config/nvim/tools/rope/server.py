# /// script
# requires-python = ">=3.10"
# dependencies = ["rope==1.16.0", "pygls==3.0.0"]
# ///
import ast
import keyword
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

from lsprotocol import types
from pygls.lsp.server import LanguageServer
from rope.base.change import ChangeContents, MoveResource
from rope.base.project import Project
from rope.refactor.move import create_move
from rope.refactor.rename import Rename

server = LanguageServer("rope", "0.1.0")
MOVE = "rope.moveModule"
MOVE_CLASS = "rope.moveClass"


def uri_path(uri: str) -> Path:
    parsed = urlparse(uri)

    if parsed.scheme != "file" or parsed.netloc not in ("", "localhost"):
        raise ValueError("Rope requires local files")

    return Path(url2pathname(parsed.path)).resolve()


def move_module(root: Path, source: Path, destination: Path) -> types.WorkspaceEdit:
    source_path = source.relative_to(root).as_posix()
    destination_path = destination.relative_to(root).as_posix()

    if not source.is_file() or source.suffix != ".py" or source.name == "__init__.py":
        raise ValueError("Select an existing Python module")

    if not destination.is_dir() or not (destination / "__init__.py").is_file():
        raise ValueError("Destination must be an existing Python package")

    if (destination / source.name).exists():
        raise ValueError("Destination module already exists")

    project = Project(str(root), ropefolder=None)

    try:
        mover = create_move(project, project.get_file(source_path))
        changes = mover.get_changes(project.get_folder(destination_path))
        return workspace_edit(changes)
    finally:
        project.close()


def move_class(
    root: Path, source: Path, name: str, destination: Path
) -> types.WorkspaceEdit:
    source_path = source.relative_to(root).as_posix()
    destination_path = destination.relative_to(root).as_posix()

    if not source.is_file() or source.suffix != ".py":
        raise ValueError("Select an existing Python module")

    if not destination.is_file() or destination.suffix != ".py":
        raise ValueError("Destination must be an existing Python module")

    if source == destination:
        raise ValueError("Destination must be a different module")

    contents = source.read_text(encoding="utf-8")
    node = next(
        (node for node in ast.parse(contents).body
         if isinstance(node, ast.ClassDef) and node.name == name),
        None,
    )

    if node is None:
        raise ValueError("Select a top-level Python class")

    lines = contents.splitlines(keepends=True)
    offset = sum(map(len, lines[:node.lineno - 1]))
    offset += lines[node.lineno - 1].index(name, node.col_offset + len("class"))
    project = Project(str(root), ropefolder=None)

    try:
        resource = project.get_file(source_path)
        target = project.get_file(destination_path)

        if name in project.get_pymodule(target).get_attributes():
            raise ValueError("Destination already defines this name")

        changes = create_move(project, resource, offset).get_changes(target)
        return workspace_edit(changes)
    finally:
        project.close()


def workspace_edit(changes) -> types.WorkspaceEdit:
    edits = []

    for change in changes.changes:
        if isinstance(change, ChangeContents):
            old = change.resource.read()
            lines = old.split("\n")
            end = types.Position(
                len(lines) - 1, len(lines[-1].encode("utf-16-le")) // 2
            )
            edits.append(types.TextDocumentEdit(
                text_document=types.OptionalVersionedTextDocumentIdentifier(
                    uri=Path(change.resource.real_path).as_uri(), version=None
                ),
                edits=[types.TextEdit(
                    range=types.Range(types.Position(0, 0), end),
                    new_text=change.new_contents,
                )],
            ))
        elif isinstance(change, MoveResource):
            edits.append(types.RenameFile(
                old_uri=Path(change.resource.real_path).as_uri(),
                new_uri=Path(change.new_resource.real_path).as_uri(),
            ))
        else:
            raise ValueError(f"Unsupported Rope change: {type(change).__name__}")

    return types.WorkspaceEdit(document_changes=edits)


def rename_symbol(
    root: Path, source: Path, position: types.Position, new_name: str
) -> types.WorkspaceEdit:
    source_path = source.relative_to(root).as_posix()

    if not new_name.isidentifier() or keyword.iskeyword(new_name):
        raise ValueError("Enter a valid Python identifier")

    project = Project(str(root), ropefolder=None)

    try:
        resource = project.get_file(source_path)
        lines = resource.read().splitlines(keepends=True)
        line = lines[position.line]
        column = len(
            line.encode("utf-16-le")[:position.character * 2].decode("utf-16-le")
        )
        offset = sum(map(len, lines[:position.line])) + column
        changes = Rename(project, resource, offset).get_changes(new_name)
        return workspace_edit(changes)
    finally:
        project.close()


@server.feature(types.TEXT_DOCUMENT_RENAME)
def rename(ls: LanguageServer, params: types.RenameParams) -> types.WorkspaceEdit:
    if not ls.workspace.root_uri:
        raise ValueError("No workspace root")
    return rename_symbol(
        uri_path(ls.workspace.root_uri),
        uri_path(params.text_document.uri),
        params.position,
        params.new_name,
    )


@server.feature(types.TEXT_DOCUMENT_CODE_ACTION, types.CodeActionOptions(
    code_action_kinds=[types.CodeActionKind.RefactorMove],
))
def code_actions(params: types.CodeActionParams):
    path = uri_path(params.text_document.uri)

    if path.suffix != ".py":
        return []

    if params.context.only and not any(
        "refactor.move" == kind or "refactor.move".startswith(kind + ".")
        for kind in params.context.only
    ):
        return []

    actions = []

    if path.name != "__init__.py":
        actions.append(types.CodeAction(
            title="Move Python module",
            kind=types.CodeActionKind.RefactorMove,
            command=types.Command(
                title="Move Python module",
                command=MOVE,
                arguments=[params.text_document.uri],
            ),
        ))

    document = server.workspace.get_text_document(params.text_document.uri)

    try:
        nodes = ast.parse(document.source).body
    except SyntaxError:
        return actions

    for node in nodes:
        if not isinstance(node, ast.ClassDef):
            continue

        start = min([node.lineno] + [item.lineno for item in node.decorator_list])

        if start <= params.range.start.line + 1 <= node.end_lineno:
            actions.append(types.CodeAction(
                title=f"Move Python class '{node.name}'",
                kind=types.CodeActionKind.RefactorMove,
                command=types.Command(
                    title="Move Python class",
                    command=MOVE_CLASS,
                    arguments=[params.text_document.uri, node.name],
                ),
            ))

    return actions


@server.command(MOVE)
def execute_move(ls: LanguageServer, uri: str, destination: str) -> types.WorkspaceEdit:
    if not ls.workspace.root_uri:
        raise ValueError("No workspace root")
    return move_module(
        uri_path(ls.workspace.root_uri), uri_path(uri), uri_path(destination)
    )


@server.command(MOVE_CLASS)
def execute_move_class(
    ls: LanguageServer, uri: str, name: str, destination: str
) -> types.WorkspaceEdit:
    if not ls.workspace.root_uri:
        raise ValueError("No workspace root")
    return move_class(
        uri_path(ls.workspace.root_uri), uri_path(uri), name, uri_path(destination)
    )


if __name__ == "__main__":
    server.start_io()
