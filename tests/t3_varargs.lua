local function sum(...)
  local s = 0
  for _, v in ipairs({...}) do s = s + v end
  return s, select("#", ...)
end
print(sum(1,2,3,4))
local function fwd(...) return ... end
print(fwd(10, 20, 30))
local function tail(a, ...) return a, select("#", ...) end
print(tail(1, 2, 3))
local t = {...}
print(#t)
return sum(5,5,5)
