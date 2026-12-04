local prompt = require("lkmliz.ai.prompt")
local commit = {}

local limit = 20000

local function git_dir(buf)
  local name = vim.api.nvim_buf_get_name(buf)

  if vim.fn.fnamemodify(name, ":t") == "COMMIT_EDITMSG" then
    return vim.fs.dirname(name)
  end

  if vim.fn.exists("*FugitiveGitDir") == 1 then
    local directory = vim.fn.FugitiveGitDir()

    if directory ~= "" then
      return directory
    end
  end
end

local function git(directory, args)
  local command = { "git", "--git-dir=" .. directory }

  vim.list_extend(command, args)

  local result = vim.system(command, { text = true }):wait(1500)

  if result.code == 0 then
    return vim.trim(result.stdout or "")
  end
end

function commit.prompt(buf)
  local directory = git_dir(buf)

  if not directory then
    return prompt.render("commit", { history = "", diff = "" })
  end

  local diff = git(directory, {
    "diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv", "--stat", "--patch", "--",
  })

  if not diff or diff == "" then
    return prompt.render("commit", { history = "", diff = "" })
  end

  local history = git(directory, {
    "log", "-5", "--format=%s",
  }) or ""

  if vim.fn.strchars(diff) > limit then
    diff = vim.fn.strcharpart(diff, 0, limit) .. "\n[Diff truncated]"
  end

  return prompt.render("commit", { history = history, diff = diff })
end

return commit
