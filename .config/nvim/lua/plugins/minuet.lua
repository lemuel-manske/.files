return {
  "milanglacier/minuet-ai.nvim",

  enabled = vim.env.NVIM_AI_PROVIDER ~= "copilot",

  dependencies = { "nvim-lua/plenary.nvim" },

  event = "InsertEnter",

  keys = {
    { "<leader>ai", mode = "n" },
    { "<leader>ap", mode = "x" },
    { "<leader>af", mode = "n" },
    { "<leader>av", mode = "n" },
    { "<leader>ac", mode = "n" },
  },

  config = function()
    local context = require("lkmliz.ai.context")
    local commit = require("lkmliz.ai.commit")

    require("minuet").setup({
      provider = "openai_compatible",

      request_timeout = 10,

      n_completions = 1,

      context_window = 4096,

      throttle = 1000,
      debounce = 280,

      enable_predicates = {
        function()
          return vim.bo.buftype == "" and not vim.fn.expand("%:t"):match("^%.env")
        end,
      },

      provider_options = {
        openai_compatible = {
          name = "Copilot",
          api_key = "TERM",
          end_point = "http://localhost:4141/v1/chat/completions",
          model = "gpt-4.1",

          stream = true,

          chat_input = {
            template = [[
{{{language}}}
{{{tab}}}
{{{developer_context}}}
<contextBeforeCursor>
{{{context_before_cursor}}}<cursorPosition>
<contextAfterCursor>
{{{context_after_cursor}}}
]],

            developer_context = function()
              local buf = vim.api.nvim_get_current_buf()

              if vim.bo[buf].filetype == "gitcommit" then
                return commit.prompt(buf)
              end

              return context.prompt(buf)
            end,
          },
        },
      },

      virtualtext = {
        auto_trigger_ft = { "*" },
        auto_trigger_ignore_ft = { "ai_context", "gitcommit", "gitrebase" },

        keymap = {
          accept = "<Tab>",
          accept_line = "<M-l>",
          accept_word = "<M-w>",
          next = "<C-g>",
          dismiss = "<M-x>",
        },
      },
    })

    require("lkmliz.ai.ui").setup()
  end,
}
