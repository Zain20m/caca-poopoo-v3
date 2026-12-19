local function counter()
  local n = 0
  return function() n = n + 1; return n end
end
local c = counter()
print(c(), c(), c())
-- loop capture (fresh per iteration)
local fns = {}
for i=1,3 do fns[i] = function() return i end end
print(fns[1](), fns[2](), fns[3]())
-- shared upvalue
local function make()
  local t = {}
  local function get() return t end
  local function put(k,v) t[k]=v end
  return get, put
end
local g, p = make()
p("a", 1); p("b", 2)
local tt = g()
print(tt.a, tt.b)
return c()
