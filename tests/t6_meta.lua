local V = {}
V.__index = V
V.__add = function(a,b) return setmetatable({x=a.x+b.x}, V) end
V.__eq = function(a,b) return a.x == b.x end
V.__call = function(self, n) return self.x * n end
V.__tostring = function(self) return "V("..self.x..")" end
local function v(x) return setmetatable({x=x}, V) end
local a, b = v(3), v(4)
local c = a + b
print(c.x, tostring(c))
print(a == v(3), a == b)
print(c(10))
-- stateful iterator
local function range(n)
  local i = 0
  return function() i = i + 1; if i <= n then return i end end
end
local sum = 0
for k in range(5) do sum = sum + k end
print("iter", sum)
-- mutual recursion via locals
local isEven, isOdd
isEven = function(n) if n == 0 then return true else return isOdd(n-1) end end
isOdd = function(n) if n == 0 then return false else return isEven(n-1) end end
print(isEven(10), isOdd(7))
return c.x, a==v(3)
