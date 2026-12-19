local Animal = {}
Animal.__index = Animal
function Animal.new(name, sound)
  return setmetatable({name=name, sound=sound}, Animal)
end
function Animal:speak()
  return self.name .. " says " .. self.sound
end
local dog = Animal.new("Rex", "Woof")
print(dog:speak())
local cat = Animal.new("Mia", "Meow")
print(cat:speak())
-- if-expression + compound
local n = 5
n += 3
n *= 2
local label = if n > 10 then "big" else "small"
print(n, label)
-- multi-assign swap
local a, b = 1, 2
a, b = b, a
print(a, b)
return dog:speak()
