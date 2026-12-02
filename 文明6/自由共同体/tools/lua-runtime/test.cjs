const fs = require('fs');
const path = require('path');
const {lua,lauxlib,lualib,to_luastring,to_jsstring} = require('fengari');
const L=lauxlib.luaL_newstate(); lualib.luaL_openlibs(L);
function run(code,name){
  let status=lauxlib.luaL_loadbuffer(L,to_luastring(code),null,to_luastring(name));
  if(status===lua.LUA_OK)status=lua.lua_pcall(L,0,0,0);
  if(status!==lua.LUA_OK)throw new Error(name+': '+to_jsstring(lua.lua_tostring(L,-1)));
}
// Read the release SQL rather than independently hard-coding the fix in mocks.
// An optional file argument is used to prove missing/false ReplacesAll is rejected.
const sqlPath=process.argv[2] || path.join(__dirname,'../../FreeCommunity_V2_1/Data/FreeCommunity.sql');
const sql=fs.readFileSync(sqlPath,'utf8');
const replacement={};
for(const row of sql.matchAll(/VALUES \('FC21_MILITARY_TO_WILDCARD', '([^']+)', ('[^']*'|\d+)\);/g)) {
  replacement[row[1]]=row[2].startsWith("'")?row[2].slice(1,-1):Number(row[2]);
}
if(replacement.ReplacesAll!==1 || replacement.ReplacedGovernmentSlotType!=='SLOT_MILITARY' || replacement.AddedGovernmentSlotType!=='SLOT_WILDCARD') {
  throw new Error('Generated SQL must replace ALL Military slots with Wildcards (ReplacesAll=1)');
}
run('FC21_SLOT_REPLACEMENT={'+Object.entries(replacement).map(([key,value])=>key+'='+JSON.stringify(value)).join(',')+'}','generated slot replacement arguments');
run(fs.readFileSync(path.join(__dirname,'mocks.lua'),'utf8'),'mocks');
run(fs.readFileSync(path.join(__dirname,'../../FreeCommunity_V2_1/Scripts/Gameplay.lua'),'utf8'),'Gameplay');
lua.lua_pushstring(L,to_luastring(fs.readFileSync(path.join(__dirname,'../../FreeCommunity_V2_1/Scripts/Bridge.lua'),'utf8')));
lua.lua_setglobal(L,to_luastring('BRIDGE_SOURCE'));
run('assert(load(BRIDGE_SOURCE,"Bridge","t",UiEnvironment))()','Bridge (read-only UI context)');
run(fs.readFileSync(path.join(__dirname,'cases.lua'),'utf8'),'cases');
