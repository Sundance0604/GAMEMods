-- Keep UI-only methods in a distinct table, so accidental gameplay calls fail.
ExposedMembers = {};
local function Event()
    local handlers = {};
    local e = { Add = function(f) handlers[#handlers+1]=f; end,
        Fire = function(...) for _,f in ipairs(handlers) do f(...); end end };
    e.Call=e.Fire; return e;
end
Events = {};
for _,name in ipairs({'GovernmentChanged','GovernmentPolicyChanged','GovernmentPolicyObsoleted','PlayerTurnActivated','LoadGameViewStateDone','CityAddedToMap','DistrictAddedToMap','DistrictRemovedFromMap'}) do Events[name]=Event(); end
GameEvents = { PlayerTurnStarted=Event(), FC21_GovernmentSnapshot=Event() };
ContextPtr = {SetInitHandler=function(self,f) self.Init=f; end};
GameInfo = {
    Governments={[0]={Tier=nil},[1]={Tier='Tier1'},[2]={Tier='Tier2'},[3]={Tier='Tier3'},[4]={Tier='Tier4'}},
    GovernmentTiers={Tier1={Sorting=1},Tier2={Sorting=2},Tier3={Sorting=3},Tier4={Sorting=4}},
    GovernmentSlots={[0]={GovernmentSlotType='SLOT_WILDCARD'},[1]={GovernmentSlotType='SLOT_ECONOMIC'},[2]={GovernmentSlotType='SLOT_DIPLOMATIC'},[3]={GovernmentSlotType='SLOT_MILITARY'}},
    Policies={[0]={GovernmentSlotType='SLOT_MILITARY'},[1]={GovernmentSlotType='SLOT_ECONOMIC'},[2]={GovernmentSlotType='SLOT_DIPLOMATIC'},[3]={GovernmentSlotType='SLOT_WILDCARD'},[4]={GovernmentSlotType='SLOT_GREAT_PERSON'}},
    Districts={[0]={DistrictType='DISTRICT_HOLY_SITE'},[1]={DistrictType='DISTRICT_CAMPUS'},[2]={DistrictType='DISTRICT_THEATER'},[3]={DistrictType='DISTRICT_COMMERCIAL_HUB'},[4]={DistrictType='DISTRICT_SEOWON'},[5]={DistrictType='DISTRICT_INDUSTRIAL_ZONE'}},
    DistrictReplaces={DISTRICT_SEOWON={ReplacesDistrictType='DISTRICT_CAMPUS'}}
};
Map={plots={}};
function Map.GetPlot(x,y) return Map.plots[x]; end
function Map.GetAdjacentPlot(x,y,direction) return Map.plots[x].neighbors and Map.plots[x].neighbors[direction]; end
function NewObject()
    return {properties={},writes=0,GetProperty=function(self,k) return self.properties[k]; end,
        SetProperty=function(self,k,v) self.properties[k]=v; self.writes=self.writes+1; end};
end
function NewCity(x)
    Map.plots[x]=NewObject();
    return {GetID=function()return x;end,GetX=function()return x;end,GetY=function()return 0;end};
end
function NewPlayer(id,civ)
    local p=NewObject(); p.cities={NewCity(id*100+1)}; p.districts={};
    p.culture={government=0,slots={}};
    function p.culture:GetCurrentGovernment() return self.government; end
    function p.culture:GetNumPolicySlots() return #self.slots; end
    function p.culture:GetSlotType(index) return self.slots[index+1][1]; end
    function p.culture:GetSlotPolicy(index) return self.slots[index+1][2]; end
    function p:GetCulture() return self.culture; end
    function p:GetCities() return {Members=function()return ipairs(p.cities);end}; end
    function p:GetDistricts() return {Members=function()return ipairs(p.districts);end}; end
    Players[id]=p;
    PlayerConfigurations[id]={GetCivilizationTypeName=function()return civ;end};
    return p;
end
Players={}; PlayerConfigurations={};
PlayerManager={GetAliveIDs=function()return {0,1,2};end};
Human=NewPlayer(0,'CIVILIZATION_FC21_FREE_COMMUNITY');
AI=NewPlayer(1,'CIVILIZATION_FC21_FREE_COMMUNITY');
Other=NewPlayer(2,'CIVILIZATION_CHINA');
-- The UI sees read-only player/plot facades. Gameplay callbacks retain _G.
local uiPlayers={};
for id,p in pairs(Players) do
    uiPlayers[id]={GetCulture=function()return p.culture;end,GetDistricts=function()return p:GetDistricts();end};
end
UiEnvironment=setmetatable({Players=uiPlayers,Map={GetPlot=function(x,y)return {GetProperty=function(_,k)return Map.plots[x]:GetProperty(k);end};end}},{__index=_G});
function Bonus(city)
    local p=Map.GetPlot(city:GetX(),city:GetY()); local n=0;
    for bit=0,15 do n=n+(p:GetProperty('FC21_PRODUCTION_BIT_'..bit) or 0)*2^bit; end
    return n;
end
