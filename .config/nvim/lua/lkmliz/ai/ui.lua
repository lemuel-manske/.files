local context = require("lkmliz.ai.context")
local ui = {}

function ui.edit()
  local source = vim.api.nvim_get_current_buf()

  if vim.bo[source].buftype ~= "" then
    return
  end

  local buf = vim.api.nvim_create_buf(false, true)
  local width = math.max(1, math.min(76, vim.o.columns - 4))
  local height = math.max(1, math.min(8, vim.o.lines - 5))

  vim.bo[buf].bufhidden = "wipe"
  vim.bo[buf].swapfile = false
  vim.bo[buf].filetype = "ai_context"
  vim.api.nvim_buf_set_lines(buf, 0, -1, false, vim.split(context.intent(source), "\n", { plain = true }))

  local win = vim.api.nvim_open_win(buf, true, {
    relative = "editor",
    width = width,
    height = height,
    row = math.floor((vim.o.lines - height) / 2),
    col = math.floor((vim.o.columns - width) / 2),
    style = "minimal",
    border = "rounded",
    title = " Completion context ",
    title_pos = "center",
    footer = " Ctrl-S apply | Esc cancel | " .. #context.references(source) .. " refs ",
    footer_pos = "center",
  })

  vim.wo[win].wrap = true

  local function close(apply)
    if apply and vim.api.nvim_buf_is_valid(source) then
      local lines = vim.api.nvim_buf_get_lines(buf, 0, -1, false)

      context.set_intent(source, table.concat(lines, "\n"))
    end

    vim.cmd("stopinsert")
    vim.api.nvim_win_close(win, true)
    vim.cmd("redrawstatus")
  end

  vim.keymap.set({ "n", "i" }, "<C-s>", function()
    close(true)
  end, { buffer = buf, desc = "Apply completion context" })

  vim.keymap.set("n", "<Esc>", function()
    close(false)
  end, { buffer = buf, desc = "Cancel completion context" })

  vim.keymap.set("n", "q", function()
    close(false)
  end, { buffer = buf, desc = "Cancel completion context" })

  vim.api.nvim_win_set_cursor(win, { vim.api.nvim_buf_line_count(buf), 0 })

  if context.intent(source) == "" then
    vim.cmd("startinsert")
  end
end

function ui.pin_selection()
  local buf = vim.api.nvim_get_current_buf()
  local start = vim.fn.getpos("v")
  local finish = vim.fn.getpos(".")
  local lines = vim.fn.getregion(start, finish, {
    type = vim.fn.mode(),
    exclusive = vim.o.selection == "exclusive",
  })

  context.pin(buf, math.min(start[2], finish[2]), math.max(start[2], finish[2]), lines)
  vim.api.nvim_feedkeys(vim.api.nvim_replace_termcodes("<Esc>", true, false, true), "nx", false)
end

function ui.pin_file()
  local buf = vim.api.nvim_get_current_buf()

  context.pin(buf, 1, vim.api.nvim_buf_line_count(buf), vim.api.nvim_buf_get_lines(buf, 0, -1, false))
end

function ui.references()
  local buf = vim.api.nvim_get_current_buf()
  local refs = context.references(buf)

  if #refs == 0 then
    vim.notify("No pinned completion references")
    return
  end

  vim.ui.select(vim.list_extend({}, refs), {
    prompt = "Remove pinned reference",
    format_item = function(ref)
      return ref.label
    end,
  }, function(ref)
    if ref and vim.api.nvim_buf_is_valid(buf) then
      context.remove(buf, ref)
    end
  end)
end

function ui.status()
  local win = tonumber(vim.g.statusline_winid)
  local buf = win and vim.api.nvim_win_is_valid(win) and vim.api.nvim_win_get_buf(win)
    or vim.api.nvim_get_current_buf()

  local parts = {}

  if context.intent(buf) ~= "" then
    table.insert(parts, "intent")
  end

  local count = #context.references(buf)

  if count > 0 then
    table.insert(parts, count .. " refs")
  end

  return #parts > 0 and "AI: " .. table.concat(parts, " · ") or ""
end

function ui.setup()
  vim.keymap.set("n", "<leader>ai", ui.edit, { desc = "Edit completion context" })
  vim.keymap.set("x", "<leader>ap", ui.pin_selection, { desc = "Pin selection to AI context" })
  vim.keymap.set("n", "<leader>af", ui.pin_file, { desc = "Pin file to AI context" })
  vim.keymap.set("n", "<leader>av", ui.references, { desc = "Manage pinned AI references" })
  vim.keymap.set("n", "<leader>ac", function()
    context.clear(vim.api.nvim_get_current_buf())
  end, { desc = "Clear completion context" })

  _G.AIContextStatus = ui.status

  if vim.o.statusline == "" then
    vim.o.statusline = "%f %h%m%r%=%{v:lua.AIContextStatus()}  %l:%c %P"
  elseif not vim.o.statusline:find("AIContextStatus", 1, true) then
    vim.o.statusline = vim.o.statusline .. " %{v:lua.AIContextStatus()}"
  end
end

return ui
