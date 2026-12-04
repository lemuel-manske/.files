local context = {}

local workspaces = {}
local roots = {}
local limit = 8000

local function root(buf)
  local name = vim.api.nvim_buf_get_name(buf)

  if name == "" or vim.bo[buf].buftype ~= "" then
    return nil
  end

  if not roots[name] then
    roots[name] = vim.fs.root(buf, ".git") or vim.fs.dirname(name)
  end

  return roots[name]
end

local function workspace(buf)
  local directory = root(buf)

  if not directory then
    return nil
  end

  workspaces[directory] = workspaces[directory] or {}

  return workspaces[directory]
end

function context.intent(buf)
  return vim.b[buf].ai_context or ""
end

function context.set_intent(buf, value)
  vim.b[buf].ai_context = vim.trim(value)
end

function context.references(buf)
  return workspaces[root(buf)] or {}
end

function context.pin(buf, first, last, lines)
  local refs = workspace(buf)

  if not refs then
    return
  end

  local path = vim.api.nvim_buf_get_name(buf)
  local label = vim.fn.fnamemodify(path, ":~:.") .. ":" .. first .. "-" .. last
  local content = table.concat(lines, "\n")

  if content == "" then
    return
  end

  local size = #content

  local existing

  for i, ref in ipairs(refs) do
    if ref.label == label then
      existing = i
    else
      size = size + #ref.content
    end
  end

  if size > limit then
    vim.notify("AI context limit reached (8000 bytes)", vim.log.levels.WARN)
    return
  end

  local reference = { label = label, content = content }

  if existing then
    refs[existing] = reference
  else
    table.insert(refs, reference)
  end
  vim.cmd("redrawstatus")
end

function context.remove(buf, ref)
  local refs = context.references(buf)

  for i, item in ipairs(refs) do
    if item == ref then
      table.remove(refs, i)
      break
    end
  end

  vim.cmd("redrawstatus")
end

function context.clear(buf)
  context.set_intent(buf, "")

  local directory = root(buf)

  if directory then
    workspaces[directory] = nil
  end

  vim.cmd("redrawstatus")
end

function context.prompt(buf)
  local sections = {}
  local intent = context.intent(buf)

  if intent ~= "" then
    table.insert(sections, "<developerIntent>\n" .. intent .. "\n</developerIntent>")
  end

  for _, ref in ipairs(context.references(buf)) do
    table.insert(sections, "<reference>\n" .. ref.label .. "\n" .. ref.content .. "\n</reference>")
  end

  return table.concat(sections, "\n\n")
end

return context
