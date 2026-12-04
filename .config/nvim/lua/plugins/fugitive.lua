return {
  "tpope/vim-fugitive",

  cmd = { "Git" },

  keys = {
    { "<leader>xs", "<cmd>Git<CR>", desc = "Git status" },
    { "<leader>xp", "<cmd>Git push<CR>", desc = "Git push" },
  },
}
