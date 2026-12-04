return {
  cmd = {
    "basedpyright-langserver",
    "--stdio",
  },

  filetypes = {
    "python",
  },

  root_dir = function(bufnr, on_dir)
    local root = vim.fs.root(bufnr, {
      "pyrightconfig.json",
      "pyproject.toml",
      "uv.lock",
      "requirements.txt",
    })

    on_dir(root or vim.fs.root(bufnr, ".git"))
  end,

  settings = {
    python = {},
    basedpyright = {
      analysis = {
        autoSearchPaths = true,
        useLibraryCodeForTypes = true,
        diagnosticMode = "openFilesOnly",
        typeCheckingMode = "standard",
      },
    },
  },

  before_init = function(_, config)
    local root = config.root_dir

    if not root then
      return
    end

    local venv_python = root .. "/.venv/bin/python"

    if vim.fn.executable(venv_python) == 1 then
      config.settings.python.pythonPath = venv_python
    elseif vim.env.VIRTUAL_ENV then
      config.settings.python.pythonPath = vim.env.VIRTUAL_ENV .. "/bin/python"
    else
      config.settings.python.pythonPath = vim.fn.exepath("python3")
    end
  end,
}
