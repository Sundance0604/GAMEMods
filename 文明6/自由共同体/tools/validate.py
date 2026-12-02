"""Validate against copies of the actual Civ VI databases; never modify game caches."""
import hashlib
import json
import re
import sqlite3
import zlib
import zipfile
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path
from build import CACHE, OUT, ROOT, GAME, CIV, LEADER, TRIO, UI, UD, SHELTER, UA, pack

checks=[]
def check(ok,name):
    assert ok,name
    checks.append(name)

def clone_db(name):
    source=sqlite3.connect((CACHE/name).as_uri()+'?mode=ro',uri=True)
    target=sqlite3.connect(':memory:')
    source.backup(target); source.close()
    target.row_factory=sqlite3.Row
    # The engine registers this SQL helper for Types triggers. A deterministic
    # stand-in suffices for foreign-key validation; runtime hashes come from Civ VI.
    target.create_function('Make_Hash',1,lambda v:zlib.crc32(str(v).encode()) - (2**32 if zlib.crc32(str(v).encode()) >= 2**31 else 0))
    # The user has now run the old release. Strip only this mod's rows from
    # our in-memory test baseline before loading the revised release.
    for (table,) in target.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        columns=[r[1] for r in target.execute(f'PRAGMA table_info("{table}")')]
        if columns:
            condition=' OR '.join(f'instr(CAST("{col}" AS TEXT),\'FC21\')>0' for col in columns)
            target.execute(f'DELETE FROM "{table}" WHERE {condition}')
    return target

game=clone_db('DebugGameplay.sqlite')
# A front-end launch can replace the debug cache with standard-rule data.
# Restore the two GS terrain features directly from the shipped GS definitions
# in this in-memory validation database, without editing the actual cache.
feature_file=GAME/'DLC/Expansion2/Data/Expansion2_Features.xml'
if feature_file.exists():
    feature_root=ET.parse(feature_file).getroot()
    for row in feature_root.findall('Features/Row'):
        name=row.get('FeatureType')
        if name in ('FEATURE_FLOODPLAINS_GRASSLAND','FEATURE_FLOODPLAINS_PLAINS') and not game.execute('SELECT 1 FROM Features WHERE FeatureType=?',(name,)).fetchone():
            if not game.execute('SELECT 1 FROM Types WHERE Type=?',(name,)).fetchone():
                game.execute('INSERT INTO Types(Type,Kind) VALUES (?,?)',(name,'KIND_FEATURE'))
            columns={r[1] for r in game.execute('PRAGMA table_info(Features)')}
            data={k:({'true':1,'false':0}.get(v.lower(),v)) for k,v in row.attrib.items() if k in columns}
            game.execute('INSERT INTO Features ('+','.join(data)+') VALUES ('+','.join('?' for _ in data)+')',tuple(data.values()))
before={t:game.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for (t,) in game.execute("SELECT name FROM sqlite_master WHERE type='table'")}
baseline_fk={tuple(r) for r in game.execute('PRAGMA foreign_key_check')}
originals={b:dict(game.execute('SELECT * FROM Districts WHERE DistrictType=?',(b,)).fetchone()) for b in [b for b,_,_ in TRIO]+['DISTRICT_NEIGHBORHOOD']}
mission=dict(game.execute("SELECT * FROM Improvements WHERE ImprovementType='IMPROVEMENT_MISSION'").fetchone())
sql=(OUT/'Data/FreeCommunity.sql').read_text(encoding='utf8')
game.executescript(sql)
new_fk={tuple(r) for r in game.execute('PRAGMA foreign_key_check')}-baseline_fk
check(not new_fk,'Gameplay SQL loads without new broken foreign keys: '+str(new_fk))
check(not list(game.execute("SELECT r.RequirementType FROM Requirements r LEFT JOIN Types t ON t.Type=r.RequirementType WHERE r.RequirementId LIKE 'FC21_%' AND t.Type IS NULL")),'Every requirement type is registered in the shipped engine database')
check(not list(game.execute("SELECT m.ModifierType FROM Modifiers m LEFT JOIN DynamicModifiers d ON d.ModifierType=m.ModifierType WHERE m.ModifierId LIKE 'FC21_%' AND d.ModifierType IS NULL")),'Every modifier type has a registered effect and collection')
check('UPDATE ' not in sql and 'DELETE ' not in sql,'No changes to vanilla or other mod rows')
# Check both shipped American data and the generated SQL, so rebuilding without
# ReplacesAll fails even if the native effect still exists in the input cache.
native_path=GAME/'DLC/Expansion2/Data/Expansion1_Civilizations.xml'
native_root=ET.parse(native_path).getroot()
native_id='TRAIT_ALL_DIPLO_POLICY_ARE_WILDCARDS'
def row_values(row):
    return dict(row.attrib) or {child.tag:child.text for child in row}
native_rows=lambda table:[row_values(row) for row in native_root.findall(table+'/Row') if row_values(row).get('ModifierId')==native_id]
check(any(row.get('TraitType')=='TRAIT_CIVILIZATION_FOUNDING_FATHERS' for row in native_rows('TraitModifiers')) and any(row.get('ModifierType')=='MODIFIER_PLAYER_CULTURE_REPLACE_GOVERNMENT_SLOTS' for row in native_rows('Modifiers')),'Shipped America Founding Fathers uses the same native slot replacement effect')
native_args={row['Name']:row['Value'] for row in native_rows('ModifierArguments')}
check(native_args=={'ReplacedGovernmentSlotType':'SLOT_DIPLOMATIC','AddedGovernmentSlotType':'SLOT_WILDCARD','ReplacesAll':'true'},'Shipped America replaces every Diplomatic slot via ReplacesAll=true')
cached_native_args=dict(game.execute('SELECT Name,Value FROM ModifierArguments WHERE ModifierId=?',(native_id,)))
check(cached_native_args=={**native_args,'ReplacesAll':'1'},'Loaded native America arguments normalize ReplacesAll=true to 1')
replacement_id='FC21_MILITARY_TO_WILDCARD'
replacement_args=dict(game.execute('SELECT Name,Value FROM ModifierArguments WHERE ModifierId=?',(replacement_id,)))
replacement=game.execute('SELECT ModifierType,OwnerRequirementSetId,SubjectRequirementSetId FROM Modifiers WHERE ModifierId=?',(replacement_id,)).fetchone()
check(tuple(replacement)==('MODIFIER_PLAYER_CULTURE_REPLACE_GOVERNMENT_SLOTS',None,None) and replacement_args=={'ReplacedGovernmentSlotType':'SLOT_MILITARY','AddedGovernmentSlotType':'SLOT_WILDCARD','ReplacesAll':'1'},'Generated Free Community effect replaces ALL Military slots with Wildcards (ReplacesAll=1)')
check([tuple(row) for row in game.execute('SELECT TraitType FROM TraitModifiers WHERE ModifierId=?',(replacement_id,))]==[(UA,)],'Military-slot replacement belongs only to Free Community civilization ability')
for base,old,yieldtype in TRIO:
    check(not game.execute('SELECT 1 FROM Districts WHERE DistrictType=?',(old,)).fetchone(),base+' remains vanilla, no replacement district')
    check(dict(game.execute('SELECT * FROM Districts WHERE DistrictType=?',(base,)).fetchone())==originals[base],base+' original data untouched')
    args=dict(game.execute('SELECT Name,Value FROM ModifierArguments WHERE ModifierId=?',('FC21_FAST_'+base,)))
    hojo=dict(game.execute("SELECT Name,Value FROM ModifierArguments WHERE ModifierId='TRAIT_BOOST_THEATER_DISTRICT_PRODUCTION'"))
    check(args.get('Amount')==hojo['Amount']=='100' and args.get('DistrictType')==base,base+' uses Hojo native +100% production')
    native_rules={}
    for total in range(1,7):
        for eligible in range(1,total+1):
            mid=f'FC21_ADJ_{base}_N{eligible}_M{total}'
            mod=game.execute('SELECT ModifierType,SubjectRequirementSetId FROM Modifiers WHERE ModifierId=?',(mid,)).fetchone()
            a=dict(game.execute('SELECT Name,Value FROM ModifierArguments WHERE ModifierId=?',(mid,)))
            check(mod[0]=='MODIFIER_PLAYER_CITIES_DISTRICT_ADJACENCY' and a['DistrictType']==base and a['YieldType']==yieldtype,mid+' uses native district adjacency for the correct receiver and yield')
            check(int(a['TilesRequired'])==total and int(a['Amount'])==2*eligible and 'RequiredAppeal' not in a,mid+' integer group size and amount have no appeal dependency')
            requirements=list(game.execute('SELECT r.RequirementType,a.Name,a.Value FROM RequirementSetRequirements s JOIN Requirements r USING(RequirementId) JOIN RequirementArguments a USING(RequirementId) WHERE s.RequirementSetId=?',(mod[1],)))
            check(all(r[0]=='REQUIREMENT_PLOT_PROPERTY_MATCHES' for r in requirements) and any(r[1]=='PropertyName' and r[2]==f'FC21_CITY_ADJ_{base}_N{eligible}_M{total}' for r in requirements),mid+' exact city state flag selects the rule')
            native_rules[eligible,total]=(int(a['Amount']),int(a['TilesRequired']))
    # Independently evaluate the native integer grouping contract over every
    # six-neighbor arrangement: empty, same-type, either other core, unrelated.
    from itertools import product
    for neighborhood in product(range(5),repeat=6):
        total=sum(v!=0 for v in neighborhood)
        eligible=sum(v in (2,3) for v in neighborhood)
        amount,tiles=native_rules.get((eligible,total),(0,1))
        assert (total//tiles)*amount==2*eligible,(base,neighborhood)
    check(True,base+' all 15,625 six-neighbor arrangements produce exactly +2 per eligible neighbor')
    check(not list(game.execute("SELECT * FROM District_Adjacencies WHERE DistrictType=? AND YieldChangeId LIKE 'FC21_%'",(base,))),base+' does not grant the bonus globally')
for base,new in [('DISTRICT_NEIGHBORHOOD',UD)]:
    row=dict(game.execute('SELECT * FROM Districts WHERE DistrictType=?',(new,)).fetchone())
    check(row['Cost']*2==originals[base]['Cost'],new+' costs exactly half')
    check(dict(game.execute('SELECT * FROM Districts WHERE DistrictType=?',(base,)).fetchone())==originals[base],base+' unchanged')
    for table in ['District_CitizenYieldChanges','District_GreatPersonPoints','District_TradeRouteYields']:
        a=[tuple(r)[1:] for r in game.execute('SELECT * FROM '+table+' WHERE DistrictType=?',(base,))]
        b=[tuple(r)[1:] for r in game.execute('SELECT * FROM '+table+' WHERE DistrictType=?',(new,))]
        check(a==b,new+' preserves '+table)
appeal=[tuple(r)[1:] for r in game.execute('SELECT * FROM AppealHousingChanges WHERE DistrictType=? ORDER BY MinimumValue',('DISTRICT_NEIGHBORHOOD',))]
newappeal=[tuple(r)[1:] for r in game.execute('SELECT * FROM AppealHousingChanges WHERE DistrictType=? ORDER BY MinimumValue',(UD,))]
check(appeal==newappeal and len(appeal)==5,'Association keeps all five Neighborhood appeal/housing thresholds')
check(game.execute('SELECT PrereqCivic FROM Districts WHERE DistrictType=?',(UD,)).fetchone()[0]=='CIVIC_THE_ENLIGHTENMENT','Association unlocks at The Enlightenment')
check(game.execute('SELECT COUNT(*) FROM District_Adjacencies WHERE DistrictType=? AND YieldChangeId LIKE ?', (UD,'FC21_ASSOC_%')).fetchone()[0]==6,'Association has three food and three gold adjacency rules')
row=game.execute('SELECT * FROM Improvements WHERE ImprovementType=?',(UI,)).fetchone()
check(row['OnePerCity']==1 and row['EnforceTerrain']==1 and row['PrereqCivic']=='CIVIC_CRAFTSMANSHIP' and row['PrereqTech'] is None,'Landmark: one per city, enforced terrain, Craftsmanship')
check({r[0] for r in game.execute('SELECT TerrainType FROM Improvement_ValidTerrains WHERE ImprovementType=?',(UI,))}=={'TERRAIN_GRASS','TERRAIN_PLAINS'},'Landmark permits only flat Grassland/Plains')
check({r[0] for r in game.execute('SELECT FeatureType FROM Improvement_ValidFeatures WHERE ImprovementType=?',(UI,))}=={'FEATURE_FLOODPLAINS_GRASSLAND','FEATURE_FLOODPLAINS_PLAINS'},'Landmark permits only their two Floodplains feature types')
basey={r[0]:r[1] for r in game.execute('SELECT YieldType,YieldChange FROM Improvement_YieldChanges WHERE ImprovementType=?',(UI,))}
extra={r[0]:r[1] for r in game.execute("SELECT YieldType,BonusYieldChange FROM Improvement_BonusYieldChanges WHERE ImprovementType=? AND PrereqCivic='CIVIC_CIVIL_ENGINEERING'",(UI,))}
check(basey=={'YIELD_FOOD':3,'YIELD_PRODUCTION':3,'YIELD_GOLD':1},'Landmark initial yields 3/3/1')
check({k:basey[k]+extra[k] for k in basey}=={'YIELD_FOOD':6,'YIELD_PRODUCTION':6,'YIELD_GOLD':3},'Landmark upgraded yields 6/6/3')
check(dict(game.execute("SELECT * FROM Improvements WHERE ImprovementType='IMPROVEMENT_MISSION'").fetchone())==mission,'Spain Mission gameplay untouched')
check(not list(game.execute('SELECT * FROM ImprovementModifiers WHERE ImprovementType=?',(UI,))),'Landmark inherits no Mission faith/science/continent modifiers')
check(not game.execute("SELECT 1 FROM Modifiers WHERE ModifierId LIKE 'FC21_TRINITY_%'").fetchone(),'Removed all three city-wide +20% yield modifiers')
check(not game.execute("SELECT 1 FROM RequirementSets WHERE RequirementSetId='FC21_THREE_DISTRICTS'").fetchone(),'Removed obsolete three-district requirement set')
shelter=game.execute('SELECT * FROM Improvements WHERE ImprovementType=?',(SHELTER,)).fetchone()
pyramids=game.execute("SELECT PrereqTech FROM Buildings WHERE BuildingType='BUILDING_PYRAMIDS'").fetchone()[0]
check(shelter['PrereqTech']==pyramids=='TECH_MASONRY' and shelter['PrereqCivic'] is None,'Shelter unlocks at the Pyramids technology, Masonry')
check(shelter['OnePerCity']==0 and shelter['SameAdjacentValid']==1 and shelter['TilesRequired']==1,'Shelters have no city count limit and allow contiguous placement')
check(shelter['EnforceTerrain']==1,'Shelter terrain restriction remains enforced with features')
check({r[0] for r in game.execute('SELECT TerrainType FROM Improvement_ValidTerrains WHERE ImprovementType=?',(SHELTER,))}=={'TERRAIN_TUNDRA','TERRAIN_TUNDRA_HILLS','TERRAIN_DESERT','TERRAIN_DESERT_HILLS'},'Shelter permits exactly the four requested terrain types')
sy={r[0]:r[1] for r in game.execute('SELECT YieldType,YieldChange FROM Improvement_YieldChanges WHERE ImprovementType=?',(SHELTER,))}
se={r[0]:r[1] for r in game.execute("SELECT YieldType,BonusYieldChange FROM Improvement_BonusYieldChanges WHERE ImprovementType=? AND PrereqTech='TECH_EDUCATION' AND PrereqCivic IS NULL",(SHELTER,))}
check(sy=={'YIELD_FOOD':1,'YIELD_PRODUCTION':1,'YIELD_FAITH':0},'Shelter initial yields 1 food, 1 production, no faith')
check({k:sy[k]+se[k] for k in sy}=={'YIELD_FOOD':2,'YIELD_PRODUCTION':2,'YIELD_FAITH':1},'Education upgrades all Shelters to 2 food, 2 production, 1 faith')
check(not list(game.execute('SELECT * FROM ImprovementModifiers WHERE ImprovementType=?',(SHELTER,))) and not list(game.execute('SELECT * FROM Improvement_Adjacencies WHERE ImprovementType=?',(SHELTER,))),'Shelter inherits none of Hacienda gameplay bonuses or adjacency rules')
check(game.execute("SELECT ConsumesCharge FROM Improvement_ValidBuildUnits WHERE ImprovementType=? AND UnitType='UNIT_BUILDER'",(SHELTER,)).fetchone()[0]==1,'Shelter is built by a Builder using one charge')
check(not list(game.execute("SELECT * FROM Requirements WHERE RequirementId LIKE 'FC21_%' AND RequirementType='REQUIREMENT_PLAYER_PROPERTY_MATCHES'")),'No unsupported player-property requirement')
check(not list(game.execute("SELECT * FROM Modifiers WHERE ModifierId LIKE 'FC21_ADJ_%' AND ModifierType LIKE '%APPEAL%'")),'No appeal-based effects remain in the adjacency implementation')
config=clone_db('DebugConfiguration.sqlite')
config.executescript((OUT/'Config/Players.sql').read_text(encoding='utf8'))
check(config.execute('SELECT COUNT(*) FROM Players WHERE CivilizationType=? AND LeaderType=?',(CIV,LEADER)).fetchone()[0]==1,'Civilization selectable in Gathering Storm')
check(config.execute('SELECT COUNT(*) FROM PlayerItems WHERE CivilizationType=?',(CIV,)).fetchone()[0]==3,'Setup lists Association, Landmark and Shelter')
# Icons live in a separate DB in-game. Use vanilla SQL/XML icon definitions if
# a cache does not carry them; the lookup itself must resolve every alias.
icons=sqlite3.connect(':memory:')
icons.execute('CREATE TABLE IconDefinitions (Name TEXT PRIMARY KEY, Atlas TEXT, "Index" INTEGER)')
for name in ['ICON_CIVILIZATION_CHINA','ICON_LEADER_QIN','ICON_DISTRICT_NEIGHBORHOOD','ICON_IMPROVEMENT_MISSION','ICON_IMPROVEMENT_HACIENDA']+['ICON_'+b for b,_,_ in TRIO]:
    icons.execute('INSERT INTO IconDefinitions VALUES (?,?,0)',(name,'VANILLA'))
icons.executescript((OUT/'Config/Icons.sql').read_text(encoding='utf8'))
check(icons.execute("SELECT COUNT(*) FROM IconDefinitions WHERE Name LIKE '%FC21%'").fetchone()[0]==5,'Five custom icon aliases load; core districts use original icons')
icon_sql=(OUT/'Config/Icons.sql').read_text(encoding='utf8')
check("Name='ICON_IMPROVEMENT_MISSION'" in icon_sql and "Name='ICON_IMPROVEMENT_HACIENDA'" in icon_sql,'Landmark uses Mission icon; Shelter uses Hacienda icon')
text=ET.parse(OUT/'Text/FreeCommunity.xml').getroot()
tags={(r.get('Tag'),r.get('Language')) for r in text.find('LocalizedText')}
refs=set(re.findall(r'LOC_FC21_[A-Z0-9_]+',sql+(OUT/'Config/Players.sql').read_text(encoding='utf8')))
check(all((tag,lang) in tags for tag in refs for lang in ['zh_Hans_CN','en_US']),'All custom localization keys resolve in Chinese and English')
for path in OUT.rglob('*'):
    if path.suffix in ['.xml','.artdef','.dep','.modinfo']: ET.parse(path)
check(True,'All XML, artdefs, dependency files and mod manifest parse')
manifest=ET.parse(OUT/'FreeCommunity.modinfo').getroot()
check(all((OUT/r.text).is_file() for r in manifest.findall('Files/File')),'All manifest files exist')
listed={r.text for r in manifest.findall('Files/File')}
needed={p.relative_to(OUT).as_posix() for p in OUT.rglob('*') if p.is_file() and p.suffix not in ['.md','.modinfo']}
check(listed==needed,'Manifest lists every runtime file')
def nodes(path):
    root=ET.parse(path).getroot()
    return {n.find('m_Name').get('text'):n for col in root.find('m_RootCollections') for n in col.findall('Element') if n.find('m_Name') is not None}
for filename,mapping in [('Districts.artdef',{'DISTRICT_NEIGHBORHOOD':UD}),('Improvements.artdef',{'IMPROVEMENT_MISSION':UI}),('FallbackLeaders.artdef',{'LEADER_QIN':LEADER})]:
    source=nodes(GAME/'Base/ArtDefs'/filename); custom=nodes(OUT/'ArtDefs'/filename)
    for old,new in mapping.items():
        expected=deepcopy(source[old]); expected.find('m_Name').set('text',new)
        def canonical(n): return (n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(canonical(ch) for ch in n))
        check(canonical(expected)==canonical(custom[new]),new+' artwork exactly matches '+old)
shelter_source=nodes(GAME/'DLC/GranColombia_Maya/ArtDefs/Improvements.artdef')['IMPROVEMENT_HACIENDA']
expected=deepcopy(shelter_source); expected.find('m_Name').set('text',SHELTER)
check(canonical(expected)==canonical(nodes(OUT/'ArtDefs/Improvements.artdef')[SHELTER]),'Shelter artwork exactly matches Hacienda while Landmark uses Mission model')
archive=pack()
with zipfile.ZipFile(archive) as z: check(z.testzip() is None,'ZIP integrity passes')
result={'passed':len(checks),'checks':checks,'archive':archive.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'manifest_version':28,'threefold_adjacency_per_neighbor':2,'slot_replacement':{'source':native_path.relative_to(GAME).as_posix(),'native_modifier':native_id,'native_arguments':cached_native_args,'generated_arguments':replacement_args},'in_game_tested':False,'player_report':{'date':'2026-12-02','version':26,'adjacency':'Player confirmed the version 26 adjacency fix works; this does not verify the slot conversion fix.'},'note':'Offline checks for version 28 (ReplacesAll=1). Military-slot conversion and subsequent yields have NOT been verified in the game. Lua slot-conversion tests model native semantics, not the engine. Other ability values remain unchanged.'}
(Path(__file__).resolve().parent/'validation.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps({'passed':len(checks),'archive':archive.relative_to(ROOT).as_posix(),'sha256':result['sha256']},ensure_ascii=False))
