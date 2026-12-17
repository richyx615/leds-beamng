-- UDP protocol for BeamNG.drive: sends the RPM, the real rev limiter and the damage of the
-- player's car to leds_beamng.py (127.0.0.1:4445), which shows them on the wheel LEDs.
-- BeamNG loads it only if "Other protocols" is enabled (it is by default).
-- Ver https://go.beamng.com/protocols

local M = {}

local engine

local function findEngine()
  engine = powertrain.getDevice("mainEngine")
  if not engine then
    local engines = powertrain.getDevicesByCategory("engine")
    engine = engines and engines[1]
  end
end

local function init()  engine = nil end
local function reset() engine = nil end
local function getAddress()       return "127.0.0.1" end
local function getPort()          return 4445 end
local function getMaxUpdateRate() return 60 end
local function isPhysicsStepUsed() return false end

local function getStructDefinition()
  return [[
    char  format[4];   // siempre "LEDB"
    float rpm;         // RPM actuales
    float maxRPM;      // corte (limitador) del motor
    float idleRPM;     // ralenti
    float throttle;    // acelerador 0..1
    int   shouldShift; // 1 si el auto tiene luz de cambio y esta encendida
    float damage;      // dano acumulado (energia de deformacion); vuelve a 0 al reiniciar el auto
  ]]
end

local function fillStruct(o, dtSim)
  if not engine then findEngine() end
  o.format = "LEDB"
  o.rpm = electrics.values.rpm or 0
  o.maxRPM = engine and (engine.revLimiterRPM or engine.maxRPM) or 0
  o.idleRPM = engine and engine.idleRPM or 0
  o.throttle = electrics.values.throttle or 0
  o.shouldShift = electrics.values.shouldShift and 1 or 0
  o.damage = beamstate.damage or 0
end

M.init = init
M.reset = reset
M.getAddress = getAddress
M.getPort = getPort
M.getMaxUpdateRate = getMaxUpdateRate
M.getStructDefinition = getStructDefinition
M.fillStruct = fillStruct
M.isPhysicsStepUsed = isPhysicsStepUsed

return M
