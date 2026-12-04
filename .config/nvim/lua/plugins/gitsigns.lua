return {
  "lewis6991/gitsigns.nvim",

  config = function()
    require("gitsigns").setup({
      linehl = true,
      signs = {
        add = { text = "┃" },
        change = { text = "┃" },
        delete = { text = "_" },
        topdelete = { text = "‾" },
        changedelete = { text = "~" },
        untracked = { text = "┆" },
      },
      signs_staged = {
        add = { text = "┃" },
        change = { text = "┃" },
        delete = { text = "_" },
        topdelete = { text = "‾" },
        changedelete = { text = "~" },
        untracked = { text = "┆" },
      },
    })

    local gitsigns = require("gitsigns")

    vim.keymap.set("n", "<leader>xd", gitsigns.preview_hunk, {
      desc = "Git diff under cursor",
    })

    vim.api.nvim_set_hl(0, "GitSignsAddLn", {
      bg = "#142019",
    })

    vim.api.nvim_set_hl(0, "GitSignsChangeLn", {
      bg = "#272316",
    })

    vim.api.nvim_set_hl(0, "GitSignsDeleteLn", {
      bg = "#281818",
    })
  end,
}
