-- Standalone LuaJIT runner for meguru/panel.lua outside KOReader.
-- Python prepares grayscale PGM pages; the stubs below satisfy RenderImage and
-- meguru/doc/image without changing panel.lua.

local ffi = require("ffi")

local opts = {}
do
    local i = 1
    while i <= #arg do
        local a = arg[i]
        if a == "--repo" or a == "--manifest" or a == "--out" then
            opts[a:sub(3)] = arg[i + 1]
            i = i + 2
        else
            error("unknown argument: " .. tostring(a))
        end
    end
end
if not (opts.repo and opts.manifest and opts.out) then
    error("usage: lua_runner.lua --repo DIR --manifest FILE --out FILE")
end

package.path = opts.repo .. "/?.lua;" .. package.path

local Bb = {}
Bb.__index = Bb

local function newBb(w, h, data)
    return setmetatable({ w = w, h = h, data = data }, Bb)
end

function Bb:getWidth()
    return self.w
end

function Bb:getHeight()
    return self.h
end

function Bb:free()
    self.data = nil
end

local RenderImage = {}

-- Deterministic bilinear gray resampling; close enough for regression work.
function RenderImage.scaleBlitBuffer(self, bb, sw, sh, keep_aspect)
    local w, h, src = bb.w, bb.h, bb.data
    local dst = ffi.new("uint8_t[?]", sw * sh)
    for y = 0, sh - 1 do
        local sy = (y + 0.5) * h / sh - 0.5
        local y0 = math.floor(sy)
        local fy = sy - y0
        if y0 < 0 then
            y0, fy = 0, 0.0
        elseif y0 >= h - 1 then
            y0, fy = h - 1, 0.0
        end
        local y1 = math.min(h - 1, y0 + 1)
        local row0 = y0 * w
        local row1 = y1 * w
        local row = y * sw
        for x = 0, sw - 1 do
            local sx = (x + 0.5) * w / sw - 0.5
            local x0 = math.floor(sx)
            local fx = sx - x0
            if x0 < 0 then
                x0, fx = 0, 0.0
            elseif x0 >= w - 1 then
                x0, fx = w - 1, 0.0
            end
            local x1 = math.min(w - 1, x0 + 1)
            local v00 = src[row0 + x0]
            local v10 = src[row0 + x1]
            local v01 = src[row1 + x0]
            local v11 = src[row1 + x1]
            local top = v00 * (1 - fx) + v10 * fx
            local bot = v01 * (1 - fx) + v11 * fx
            local v = math.floor(top * (1 - fy) + bot * fy + 0.5)
            if v < 0 then v = 0 elseif v > 255 then v = 255 end
            dst[row + x] = v
        end
    end
    return newBb(sw, sh, dst)
end

local Image = {}

function Image.rasterFor(bb)
    if not (bb and bb.getWidth and bb.getHeight) then
        return nil
    end
    local w, h = bb:getWidth(), bb:getHeight()
    if not w or not h or w < 2 or h < 2 or not bb.data then
        return nil
    end
    local data = bb.data
    return {
        w = w,
        h = h,
        luma = function(y, x)
            return data[y * w + x]
        end,
    }
end

package.preload["ui/renderimage"] = function()
    return RenderImage
end
package.preload["meguru/doc/image"] = function()
    return Image
end

local Panel = require("meguru/panel")

local function readPgm(path)
    local fh, err = io.open(path, "rb")
    if not fh then
        error("cannot open PGM " .. tostring(path) .. ": " .. tostring(err))
    end
    local s = fh:read("*a")
    fh:close()
    local pos = 1
    local tokens = {}
    local function skipWs()
        while pos <= #s do
            local c = s:sub(pos, pos)
            if c:match("%s") then
                pos = pos + 1
            elseif c == "#" then
                local nl = s:find("\n", pos, true)
                pos = nl and nl + 1 or #s + 1
            else
                break
            end
        end
    end
    while #tokens < 4 do
        skipWs()
        local start = pos
        while pos <= #s do
            local c = s:sub(pos, pos)
            if c:match("%s") or c == "#" then
                break
            end
            pos = pos + 1
        end
        if pos == start then
            error("malformed PGM header: " .. tostring(path))
        end
        tokens[#tokens + 1] = s:sub(start, pos - 1)
    end
    if tokens[1] ~= "P5" or tonumber(tokens[4]) ~= 255 then
        error("unsupported PGM format: " .. tostring(path))
    end
    local w, h = tonumber(tokens[2]), tonumber(tokens[3])
    if not w or not h or pos > #s then
        error("bad PGM dimensions: " .. tostring(path))
    end
    -- Exactly one whitespace byte follows maxval in the P5 header.
    pos = pos + 1
    local bytes = s:sub(pos, pos + w * h - 1)
    if #bytes ~= w * h then
        error("truncated PGM data: " .. tostring(path))
    end
    local buf = ffi.new("uint8_t[?]", w * h)
    ffi.copy(buf, bytes, w * h)
    return newBb(w, h, buf)
end

local function jsonString(value)
    local s = tostring(value or "")
    s = s:gsub("\\", "\\\\")
    s = s:gsub('"', '\\"')
    s = s:gsub("\n", "\\n")
    s = s:gsub("\r", "\\r")
    s = s:gsub("\t", "\\t")
    return '"' .. s .. '"'
end

local function frac(value)
    if value < 0 then return 0.0 end
    if value > 1 then return 1.0 end
    return value
end

local function emitLine(out, bb, image, manga, ok, panels, accepted, reason)
    local w, h = bb:getWidth(), bb:getHeight()
    local parts = {}
    if ok then
        for i = 1, #panels do
            local p = panels[i]
            local x0 = frac(p.x / w)
            local y0 = frac(p.y / h)
            local x1 = frac((p.x + p.w) / w)
            local y1 = frac((p.y + p.h) / h)
            parts[#parts + 1] = string.format(
                '{"x0":%.6f,"y0":%.6f,"x1":%.6f,"y1":%.6f}', x0, y0, x1, y1)
        end
        out:write(string.format(
            '{"image":%s,"width":%d,"height":%d,"panels":[%s],"source":"lua","accepted":%s,"reason":%s}\n',
            jsonString(image), w, h, table.concat(parts, ","),
            accepted and "true" or "false",
            reason == nil and "null" or jsonString(reason)))
    else
        out:write(string.format(
            '{"image":%s,"width":%d,"height":%d,"panels":[],"source":"lua","accepted":false,"reason":%s}\n',
            jsonString(image), w, h, jsonString("error: " .. tostring(panels))))
    end
end

local out, err = io.open(opts.out, "w")
if not out then
    error("cannot open output: " .. tostring(err))
end

for line in io.lines(opts.manifest) do
    if line ~= "" then
        local image, pgm, manga = line:match("^([^\t]+)\t([^\t]+)\t([^\t]+)$")
        if not image then
            error("bad manifest line: " .. line)
        end
        local bb = readPgm(pgm)
        local ok, panels, accepted, reason = pcall(Panel.detect, bb, manga == "1")
        if ok then
            emitLine(out, bb, image, manga == "1", true, panels, accepted, reason)
        else
            emitLine(out, bb, image, manga == "1", false, panels, false, reason)
        end
    end
end
out:close()
