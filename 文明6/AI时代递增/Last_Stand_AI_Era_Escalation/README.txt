LAST STAND - AI ERA ESCALATION (CIVILIZATION VI: GATHERING STORM)

What it does
------------
From the GLOBAL/WORLD Classical Era onward, every new World Era grants all
AI-controlled major civilizations:
  +5 percentage points to each city's Food, Production, Science, Culture,
  Faith and Gold yields;
  +10 percentage points to military unit production in each city.

The bonuses are linear/additive and cumulative (not exponential).

World Era        City Yields   Extra Military Production
Ancient             +0%                 +0%
Classical           +5%                +10%
Medieval           +10%                +20%
Renaissance        +15%                +30%
Industrial         +20%                +40%
Modern             +25%                +50%
Atomic             +30%                +60%
Information        +35%                +70%
Future             +40%                +80%

Note: baseline Production yield bonuses also help build military units. E.g.
in the Industrial World Era, military training may benefit from both the +20%
Production yield modifier and a distinct +40% military production modifier.
Actual stacking with policies/other mods follows Civ VI engine rules.

All human players and city-states are excluded. Applies to all surviving AI
major civilizations, even if on your team. No military-unit spawning.
Does not modify AI tactics, production preferences, base difficulty, starting
units or World Era dates. Bonuses are only to CITY yield modifiers, not
necessarily every resource source (e.g. non-city gold grants).

Install
-------
1. Unzip the zip file. Place folder Last_Stand_AI_Era_Escalation directly in:
   Documents/My Games/Sid Meier's Civilization VI/Mods/
2. Enable 'Last Stand - AI Era Escalation' in Additional Content > Mods.
3. Select Gathering Storm ruleset. Start a NEW test game.
4. Keep Real Strategy and Late Game AI if desired; this is a separate
   database-only modifier. Additional bonuses will stack where applicable.
5. Avoid another era scaling mod that already grants similar bonuses unless
   intentionally stacking their effects.

If it does not work
-------------------
The mod has been checked for XML structure and valid SQL, but cannot be
run-tested in Civilization VI here. Please verify via AI city yield tooltips
and AI military build queue in Classical and Medieval World Eras. If the mod
is disabled or fails to load, check: Documents/My Games/Sid Meier's
Civilization VI/Logs/Database.log and Modding.log.

Compatibility notes
-------------------
Requires the Gathering Storm rule set. Intended for local single player and
LAN-vs-AI test setups. It uses no UI scripts or gameplay Lua events, reducing
multiplayer synchronization risk; actual LAN behavior remains unverified.

Implementation
--------------
Each World Era has a REQUIREMENT_GAME_ERA_ATLEAST_EXPANSION EraType condition,
combined with REQUIRES_PLAYER_IS_AI, attached to common TRAIT_LEADER_MAJOR_CIV.
Each World Era condition holds its own modifier (5 or 10). New tiers add up.
All SQL identifiers use LS_ prefixes to avoid ID collisions.
