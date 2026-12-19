-- SYNTHETIC INERT FIXTURE: input capture + sender tokens (no real logic)
local svc = "UserInputService"
-- InputBegan
local function send() return request("nowhere") end  -- placeholder
return svc, send
