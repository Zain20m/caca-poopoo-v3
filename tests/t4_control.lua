local out = {}
local i = 1
while i <= 10 do
  if i % 2 == 0 then i = i + 1; continue end
  if i > 7 then break end
  out[#out+1] = i
  i = i + 1
end
print(table.concat(out, ","))
local j = 0
repeat j = j + 1 until j >= 5
print("repeat", j)
local acc = 0
for k = 10, 1, -1 do acc = acc + k end
print("down", acc)
local m = {x=1, y=2, z=3}
local tot = 0
for key, val in pairs(m) do tot = tot + val end
print("pairs", tot)
return acc
