-- A tiny state machine: nested closures, upvalues, numeric + generic for,
-- control flow, table of handlers.
local function makeMachine(initial)
    local state = initial
    local log = {}
    local transitions = {}

    local function on(from, event, to)
        transitions[from .. ":" .. event] = to
    end

    local function fire(event)
        local key = state .. ":" .. event
        local nextState = transitions[key]
        if nextState == nil then
            log[#log + 1] = "reject " .. event .. " in " .. state
            return false
        end
        log[#log + 1] = state .. " -(" .. event .. ")-> " .. nextState
        state = nextState
        return true
    end

    return {
        on = on,
        fire = fire,
        getState = function() return state end,
        dump = function() return table.concat(log, "\n") end,
    }
end

local m = makeMachine("idle")
m.on("idle", "start", "running")
m.on("running", "pause", "paused")
m.on("paused", "start", "running")
m.on("running", "stop", "idle")

local script = { "start", "pause", "start", "boom", "stop" }
local accepted = 0
for _, ev in ipairs(script) do
    if m.fire(ev) then
        accepted = accepted + 1
    end
end

-- numeric for with a step
local total = 0
for i = 10, 1, -2 do
    total = total + i
end

print(m.getState())
print(accepted)
print(total)
print(m.dump())

return m.getState() .. "/" .. accepted
