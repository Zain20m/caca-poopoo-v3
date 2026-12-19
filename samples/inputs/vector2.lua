-- A small Vector2 class: OOP, metatables, operator overloading.
local Vector2 = {}
Vector2.__index = Vector2

function Vector2.new(x, y)
    return setmetatable({ x = x, y = y }, Vector2)
end

function Vector2.__add(a, b)
    return Vector2.new(a.x + b.x, a.y + b.y)
end

function Vector2.__sub(a, b)
    return Vector2.new(a.x - b.x, a.y - b.y)
end

function Vector2.__mul(a, s)
    return Vector2.new(a.x * s, a.y * s)
end

function Vector2.__eq(a, b)
    return a.x == b.x and a.y == b.y
end

function Vector2.__tostring(v)
    return "(" .. v.x .. ", " .. v.y .. ")"
end

function Vector2:magnitudeSq()
    return self.x * self.x + self.y * self.y
end

function Vector2:dot(other)
    return self.x * other.x + self.y * other.y
end

local a = Vector2.new(3, 4)
local b = Vector2.new(1, 2)
local c = a + b
local d = (a - b) * 2

print(tostring(c))
print(tostring(d))
print(a:magnitudeSq())
print(a:dot(b))
print(c == Vector2.new(4, 6))
print(a == b)

return c:magnitudeSq()
