# /// script
# requires-python = ">=3.10"
# dependencies = ["rope==1.16.0", "pygls==3.0.0"]
# ///
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

from lsprotocol import types
from pygls.lsp.server import LanguageServer
from rope.base.change import ChangeContents, MoveResource
from rope.base.project import Project
from rope.refactor.move import create_move

server = LanguageServer("rope", "0.1.0")
MOVE = "rope.moveModule"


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
    finally:
        project.close()


@server.feature(types.TEXT_DOCUMENT_CODE_ACTION, types.CodeActionOptions(
    code_action_kinds=[types.CodeActionKind.RefactorMove],
))
def code_actions(params: types.CodeActionParams):
    path = uri_path(params.text_document.uri)

    if path.suffix != ".py" or path.name == "__init__.py":
        return []

    if params.context.only and not any(
        "refactor.move" == kind or "refactor.move".startswith(kind + ".")
        for kind in params.context.only
    ):
        return []

    return [types.CodeAction(
        title="Move Python module",
        kind=types.CodeActionKind.RefactorMove,
        command=types.Command(
            title="Move Python module",
            command=MOVE,
            arguments=[params.text_document.uri],
        ),
    )]


@server.command(MOVE)
def execute_move(ls: LanguageServer, uri: str, destination: str) -> types.WorkspaceEdit:
    if not ls.workspace.root_uri:
        raise ValueError("No workspace root")
    return move_module(
        uri_path(ls.workspace.root_uri), uri_path(uri), uri_path(destination)
    )


if __name__ == "__main__":
    server.start_io()
