local prompt = {}

local templates = {}

function prompt.load(name)
  if not templates[name] then
    local path = vim.fs.joinpath(vim.fn.stdpath("config"), "prompts", name .. ".txt")

    templates[name] = table.concat(vim.fn.readfile(path), "\n")
  end

  return templates[name]
end

function prompt.render(name, values)
  local rendered = prompt.load(name):gsub("{{{([%w_]+)}}}", function(key)
    assert(values[key] ~= nil, "Missing prompt variable: " .. key)

    return values[key]
  end)

  return rendered
end

return prompt
