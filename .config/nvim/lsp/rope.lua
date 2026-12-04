local function has_unsaved_buffers(root)
  for _, buf in ipairs(vim.api.nvim_list_bufs()) do
    local name = vim.api.nvim_buf_get_name(buf)

    if vim.bo[buf].modified and vim.startswith(name, root .. "/") then
      vim.notify("Save workspace buffers before refactoring Python code", vim.log.levels.WARN)
      return true
    end
  end

  return false
end

local function move(command, prompt, completion, message)
  return function(action, ctx)
    local client = vim.lsp.get_client_by_id(ctx.client_id)

    if not client or not client.root_dir then
      return
    end

    local root = vim.fs.normalize(client.root_dir)

    if has_unsaved_buffers(root) then
      return
    end

    vim.ui.input({
      prompt = prompt,
      default = root .. "/",
      completion = completion,
    }, function(destination)
      if not destination or destination == "" or has_unsaved_buffers(root) then
        return
      end

      destination = vim.fs.normalize(vim.fn.fnamemodify(destination, ":p"))
      local arguments = vim.deepcopy(action.arguments)
      table.insert(arguments, vim.uri_from_fname(destination))

      client:request("workspace/executeCommand", {
        command = command,
        arguments = arguments,
      }, function(err, edit)
        if err then
          vim.notify(err.message, vim.log.levels.ERROR)
          return
        end

        if not edit or has_unsaved_buffers(root) then
          return
        end

        vim.lsp.util.apply_workspace_edit(edit, client.offset_encoding)
        vim.notify(message .. " Review and save updated files.")
      end, ctx.bufnr)
    end)
  end
end

return {
  cmd = {
    "uv",
    "run",
    "--script",
    vim.fn.stdpath("config") .. "/tools/rope/server.py",
  },

  filetypes = { "python" },

  root_dir = function(bufnr, on_dir)
    local root = vim.fs.root(bufnr, {
      "pyrightconfig.json",
      "pyproject.toml",
      "uv.lock",
      "requirements.txt",
    })

    on_dir(root or vim.fs.root(bufnr, ".git"))
  end,

  workspace_required = true,

  capabilities = {
    general = {
      positionEncodings = { "utf-16" },
    },
  },

  handlers = {
    ["textDocument/rename"] = function(err, edit, ctx, config)
      local client = vim.lsp.get_client_by_id(ctx.client_id)

      if not err and client and has_unsaved_buffers(vim.fs.normalize(client.root_dir)) then
        return
      end

      vim.lsp.handlers["textDocument/rename"](err, edit, ctx, config)
    end,
  },

  commands = {
    ["rope.moveModule"] = move(
      "rope.moveModule", "Destination Python package: ", "dir", "Module moved."
    ),
    ["rope.moveClass"] = move(
      "rope.moveClass", "Destination Python module: ", "file", "Class moved."
    ),
  },
}
