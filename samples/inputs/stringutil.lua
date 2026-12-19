-- String utilities: closures, varargs, string library, generic for.
local function split(s, sep)
    local parts = {}
    local i = 1
    for token in string.gmatch(s, "([^" .. sep .. "]+)") do
        parts[i] = token
        i = i + 1
    end
    return parts
end

local function trim(s)
    return (string.gsub(s, "^%s*(.-)%s*$", "%1"))
end

local function join(list, sep)
    local out = {}
    for idx = 1, #list do
        out[idx] = tostring(list[idx])
    end
    return table.concat(out, sep)
end

local function counter(start)
    local n = start
    return function()
        n = n + 1
        return n
    end
end

local function sum(...)
    local acc = 0
    local args = { ... }
    for i = 1, select("#", ...) do
        acc = acc + args[i]
    end
    return acc
end

local csv = "  alpha, beta ,gamma,delta  "
local fields = split(trim(csv), ",")
for i = 1, #fields do
    fields[i] = trim(fields[i])
end
print(join(fields, "|"))
print(#fields)

local next_id = counter(100)
print(next_id())
print(next_id())
print(next_id())

print(sum(1, 2, 3, 4, 5))
print(string.upper(join(fields, "-")))

return join(fields, ",")
