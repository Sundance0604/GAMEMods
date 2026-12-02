"""Build a standalone Civ VI Gathering Storm mod from the locally installed data schema."""
from copy import deepcopy
from pathlib import Path
import json
import os
import sqlite3
import uuid
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'FreeCommunity_V2_1'
GAME = Path(os.environ.get('CIV6_GAME_ROOT', str(
    Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)')) /
    "Steam/steamapps/common/Sid Meier's Civilization VI")))
CACHE = Path(os.environ.get('CIV6_CACHE_ROOT', str(
    Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'AppData/Local'))) /
    "Firaxis Games/Sid Meier's Civilization VI/Cache")))
MODID = 'fe482d2e-e38b-50cc-9644-1e009b0ba021'
CIV = 'CIVILIZATION_FC21_FREE_COMMUNITY'
LEADER = 'LEADER_FC21_COMMUNITY'
UA = 'TRAIT_FC21_FREE_COMMUNITY'
LA = 'TRAIT_FC21_THREEFOLD'
UI = 'IMPROVEMENT_FC21_LANDMARK'
SHELTER = 'IMPROVEMENT_FC21_SHELTER'
UD = 'DISTRICT_FC21_ASSOCIATION'
TRIO = [('DISTRICT_HOLY_SITE','DISTRICT_FC21_HOLY_SITE','YIELD_FAITH'),
        ('DISTRICT_CAMPUS','DISTRICT_FC21_CAMPUS','YIELD_SCIENCE'),
        ('DISTRICT_THEATER','DISTRICT_FC21_THEATER','YIELD_CULTURE')]
db = sqlite3.connect((CACHE/'DebugGameplay.sqlite').as_uri()+'?mode=ro',uri=True)
db.row_factory = sqlite3.Row
sql = []

def lit(value):
    if value is None: return 'NULL'
    if isinstance(value,(int,float)): return str(value)
    return "'"+str(value).replace("'","''")+"'"

def insert(table, **row):
    sql.append(f'INSERT INTO "{table}" ('+', '.join('"'+k+'"' for k in row)+') VALUES ('+', '.join(lit(v) for v in row.values())+');')

def clone(table,key,source,target,**changes):
    for r in db.execute(f'SELECT * FROM "{table}" WHERE "{key}"=?',(source,)):
        row=dict(r); row[key]=target; row.update(changes); insert(table,**row)

def modifier(mid,kind,args,trait=None,owner=None,subject=None):
    insert('Modifiers',ModifierId=mid,ModifierType=kind,OwnerRequirementSetId=owner,SubjectRequirementSetId=subject)
    for k,v in args.items(): insert('ModifierArguments',ModifierId=mid,Name=k,Value=v)
    if trait: insert('TraitModifiers',TraitType=trait,ModifierId=mid)

def req(rid,kind,**args):
    insert('Requirements',RequirementId=rid,RequirementType=kind)
    for k,v in args.items(): insert('RequirementArguments',RequirementId=rid,Name=k,Value=v)

def reqset(sid,*rids):
    insert('RequirementSets',RequirementSetId=sid,RequirementSetType='REQUIREMENTSET_TEST_ALL')
    for rid in rids: insert('RequirementSetRequirements',RequirementSetId=sid,RequirementId=rid)

def write(rel,content):
    path=OUT/rel; path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content,encoding='utf-8')

def xml(rel,root):
    ET.indent(root,space='  ')
    write(rel,ET.tostring(root,encoding='unicode',xml_declaration=True))

def build_data():
    for t,k in [(CIV,'KIND_CIVILIZATION'),(LEADER,'KIND_LEADER'),(UA,'KIND_TRAIT'),(LA,'KIND_TRAIT'),
                ('TRAIT_FC21_ASSOCIATION','KIND_TRAIT'),('TRAIT_FC21_LANDMARK','KIND_TRAIT'),('TRAIT_FC21_SHELTER','KIND_TRAIT'),
                (UD,'KIND_DISTRICT'),(UI,'KIND_IMPROVEMENT'),(SHELTER,'KIND_IMPROVEMENT')]:
        insert('Types',Type=t,Kind=k)
    for t,name,desc in [(UA,'LOC_FC21_UA_NAME','LOC_FC21_UA_DESC'),(LA,'LOC_FC21_LA_NAME','LOC_FC21_LA_DESC'),
                        ('TRAIT_FC21_ASSOCIATION','LOC_FC21_UD_NAME','LOC_FC21_UD_DESC'),('TRAIT_FC21_LANDMARK','LOC_FC21_UI_NAME','LOC_FC21_UI_DESC'),('TRAIT_FC21_SHELTER','LOC_FC21_SHELTER_NAME','LOC_FC21_SHELTER_DESC')]:
        insert('Traits',TraitType=t,Name=name,Description=desc)
    insert('Civilizations',CivilizationType=CIV,Name='LOC_FC21_CIV_NAME',Description='LOC_FC21_CIV_DESC',Adjective='LOC_FC21_CIV_ADJ',StartingCivilizationLevelType='CIVILIZATION_LEVEL_FULL_CIV',RandomCityNameDepth=10,Ethnicity='ETHNICITY_ASIAN')
    insert('Leaders',LeaderType=LEADER,Name='LOC_FC21_LEADER_NAME',InheritFrom='LEADER_DEFAULT',Sex='Male')
    insert('CivilizationLeaders',CivilizationType=CIV,LeaderType=LEADER,CapitalName='LOC_FC21_CITY_1')
    for t in [UA,'TRAIT_FC21_ASSOCIATION','TRAIT_FC21_LANDMARK','TRAIT_FC21_SHELTER']: insert('CivilizationTraits',CivilizationType=CIV,TraitType=t)
    insert('LeaderTraits',LeaderType=LEADER,TraitType=LA)
    for i in range(1,25): insert('CityNames',CivilizationType=CIV,CityName=f'LOC_FC21_CITY_{i}')
    clone('CivilizationCitizenNames','CivilizationType','CIVILIZATION_CHINA',CIV)
    clone('LoadingInfo','LeaderType','LEADER_QIN',LEADER,LeaderText='LOC_FC21_LOADING',PlayDawnOfManAudio=0)
    clone('DiplomacyInfo','Type','LEADER_QIN',LEADER)
    insert('HistoricalAgendas',LeaderType=LEADER,AgendaType='AGENDA_PEACEKEEPER')
    # Keep the ordinary district art, housing, specialists, trade yields and adjacency.
    child_tables=[]
    for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name GLOB 'District_*' OR name IN ('Districts_XP2','AppealHousingChanges'))"):
        t=r[0]
        if 'DistrictType' in [r[1] for r in db.execute(f'PRAGMA table_info("{t}")')]: child_tables.append(t)
    for base,new in [('DISTRICT_NEIGHBORHOOD',UD)]:
        changes={'TraitType':'TRAIT_FC21_ASSOCIATION' if new==UD else 'TRAIT_FC21_DISTRICTS'}
        row=dict(db.execute('SELECT * FROM Districts WHERE DistrictType=?',(base,)).fetchone())
        # Literal base-cost halving, so policy and other production bonuses still stack normally.
        changes['Cost']=row['Cost']//2
        if new==UD: changes.update(Name='LOC_FC21_UD_NAME',Description='LOC_FC21_UD_DESC',PrereqCivic='CIVIC_THE_ENLIGHTENMENT',PrereqTech=None)
        clone('Districts','DistrictType',base,new,**changes)
        insert('DistrictReplaces',CivUniqueDistrictType=new,ReplacesDistrictType=base)
        for t in child_tables: clone(t,'DistrictType',base,new)
    # Keep all three original districts. Use Hojo's native +100% district
    # production modifier, including its ordinary additive stacking behavior.
    # Use the native district adjacency effect. If N of M adjacent districts
    # qualify, grant 2*N per group of M districts: floor(M/M)*2*N = 2*N.
    # Exact city flags select just one (N,M) rule. This avoids appeal-based
    # effects, replacement districts and phantom civics, and retains real
    # adjacency yields and normal adjacency-doubling policies.
    for base,_,yieldtype in TRIO:
        modifier('FC21_FAST_'+base,'MODIFIER_PLAYER_CITIES_ADJUST_DISTRICT_PRODUCTION',{'DistrictType':base,'Amount':100},LA)
        for total in range(1,7):
            for eligible in range(1,total+1):
                prop=f'FC21_CITY_ADJ_{base}_N{eligible}_M{total}'
                pr=f'FC21_ADJ_{base}_N{eligible}_M{total}'
                req(pr,'REQUIREMENT_PLOT_PROPERTY_MATCHES',PropertyName=prop,PropertyMinimum=1)
                sid=pr+'_REQSET'
                reqset(sid,pr)
                modifier(pr,'MODIFIER_PLAYER_CITIES_DISTRICT_ADJACENCY',
                         {'DistrictType':base,'YieldType':yieldtype,'TilesRequired':total,
                          'Amount':2*eligible,'Description':'LOC_FC21_TRINITY_ADJ'},LA,subject=sid)
    for base,_,_ in TRIO:
        for y in ['YIELD_FOOD','YIELD_GOLD']:
            aid=f'FC21_ASSOC_{base}_{y}'
            insert('Adjacency_YieldChanges',ID=aid,Description='LOC_FC21_ASSOC_ADJ_'+base,YieldType=y,YieldChange=3,TilesRequired=1,AdjacentDistrict=base)
            insert('District_Adjacencies',DistrictType=UD,YieldChangeId=aid)
    # Match America's Founding Fathers: omitting ReplacesAll converts only one slot.
    modifier('FC21_MILITARY_TO_WILDCARD','MODIFIER_PLAYER_CULTURE_REPLACE_GOVERNMENT_SLOTS',{'ReplacedGovernmentSlotType':'SLOT_MILITARY','AddedGovernmentSlotType':'SLOT_WILDCARD','ReplacesAll':1},UA)
    # The shipped engine exposes PROPERTY_MATCHES for plots, not players.
    # Gate each city's yield with the corresponding city-center plot properties.
    for bit in range(16):
        prop=f'FC21_PRODUCTION_BIT_{bit}'
        req(prop,'REQUIREMENT_PLOT_PROPERTY_MATCHES',PropertyName=prop,PropertyMinimum=1)
        reqset(prop+'_REQSET',prop)
        modifier(prop,'MODIFIER_PLAYER_CITIES_ADJUST_CITY_YIELD_CHANGE',{'YieldType':'YIELD_PRODUCTION','Amount':2**bit},UA,subject=prop+'_REQSET')
    insert('Improvements',ImprovementType=UI,Name='LOC_FC21_UI_NAME',Description='LOC_FC21_UI_DESC',Icon='ICON_IMPROVEMENT_FC21_LANDMARK',PrereqCivic='CIVIC_CRAFTSMANSHIP',Buildable=1,PlunderType='PLUNDER_GOLD',PlunderAmount=25,TraitType='TRAIT_FC21_LANDMARK',OnePerCity=1,EnforceTerrain=1,SameAdjacentValid=1)
    insert('Improvement_ValidBuildUnits',ImprovementType=UI,UnitType='UNIT_BUILDER',ConsumesCharge=1)
    for t in ['TERRAIN_GRASS','TERRAIN_PLAINS']: insert('Improvement_ValidTerrains',ImprovementType=UI,TerrainType=t)
    for f in ['FEATURE_FLOODPLAINS_GRASSLAND','FEATURE_FLOODPLAINS_PLAINS']: insert('Improvement_ValidFeatures',ImprovementType=UI,FeatureType=f)
    for y,initial,extra in [('YIELD_FOOD',3,3),('YIELD_PRODUCTION',3,3),('YIELD_GOLD',1,2)]:
        insert('Improvement_YieldChanges',ImprovementType=UI,YieldType=y,YieldChange=initial)
        insert('Improvement_BonusYieldChanges',Id=1,ImprovementType=UI,YieldType=y,BonusYieldChange=extra,PrereqCivic='CIVIC_CIVIL_ENGINEERING')
    # Unrestricted number and adjacency. Copy only Hacienda visuals, not its
    # terrain, spacing, housing, plantation or yield rules.
    insert('Improvements',ImprovementType=SHELTER,Name='LOC_FC21_SHELTER_NAME',Description='LOC_FC21_SHELTER_DESC',Icon='ICON_'+SHELTER,PrereqTech='TECH_MASONRY',Buildable=1,PlunderType='PLUNDER_GOLD',PlunderAmount=25,TraitType='TRAIT_FC21_SHELTER',OnePerCity=0,EnforceTerrain=1,SameAdjacentValid=1,TilesRequired=1)
    insert('Improvement_ValidBuildUnits',ImprovementType=SHELTER,UnitType='UNIT_BUILDER',ConsumesCharge=1)
    for t in ['TERRAIN_TUNDRA','TERRAIN_TUNDRA_HILLS','TERRAIN_DESERT','TERRAIN_DESERT_HILLS']:
        insert('Improvement_ValidTerrains',ImprovementType=SHELTER,TerrainType=t)
    insert('Improvement_ValidFeatures',ImprovementType=SHELTER,FeatureType='FEATURE_FLOODPLAINS')
    for y,initial in [('YIELD_FOOD',1),('YIELD_PRODUCTION',1),('YIELD_FAITH',0)]:
        insert('Improvement_YieldChanges',ImprovementType=SHELTER,YieldType=y,YieldChange=initial)
        insert('Improvement_BonusYieldChanges',Id=1,ImprovementType=SHELTER,YieldType=y,BonusYieldChange=1,PrereqTech='TECH_EDUCATION')
    # AI is optional in setup; guide it toward the actual engine of this civilization.
    for suffix,system,items in [('Yields','Yields',[('YIELD_CULTURE',35),('YIELD_PRODUCTION',20),('YIELD_SCIENCE',15)]),('Districts','Districts',[(b,0) for b,_,_ in TRIO]+[(UD,0)]),('Improvements','Improvements',[(UI,0),(SHELTER,0)])]:
        name='FC21_AI_'+suffix
        insert('AiListTypes',ListType=name); insert('AiLists',ListType=name,LeaderType=LA,System=system)
        for item,value in items: insert('AiFavoredItems',ListType=name,Item=item,Favored=1,Value=value)
    write('Data/FreeCommunity.sql','-- Free Community V2.1. Generated from vanilla Gathering Storm schema.\n'+'\n'.join(sql)+'\n')

TEXT={
'LOC_FC21_CIV_NAME':('自由共同体','Free Community'),
'LOC_FC21_CIV_DESC':('自由共同体文明','Free Community civilization'),
'LOC_FC21_CIV_ADJ':('自由共同体的','Free Community'),
'LOC_FC21_LEADER_NAME':('共同体议会','Community Council'),
'LOC_FC21_UA_NAME':('自由共同体','Free Community'),
'LOC_FC21_UA_DESC':('所有军事政策槽转换为通配政策槽。通配槽中每启用一张非军事政策卡，所有城市获得+1 [ICON_Production] 生产力；每提升一级政体，该数值增加2。酋邦为0级，T0至T4每张卡分别提供+1/+3/+5/+7/+9。原生和转换而来的通配槽均适用；经济槽与外交槽中的卡不计入。','All Military policy slots become Wildcard slots. Each non-Military policy in a Wildcard slot grants +1 Production to every city, plus 2 per government tier. Chiefdom is tier 0: tiers 0–4 grant +1/+3/+5/+7/+9 per eligible policy. Includes both native and converted Wildcard slots.'),
'LOC_FC21_LA_NAME':('三相之力','Threefold Power'),
'LOC_FC21_TRINITY_ADJ':('来自三相之力的+{1_num}相邻加成。','+{1_num} adjacency from Threefold Power.'),
'LOC_FC21_LA_DESC':('圣地、学院、剧院广场每相邻一个另外两类区域，额外获得+2对应产出的相邻加成，可跨城市累计。同类区域及其他区域不提供本能力的额外加成，原版相邻规则正常保留。三种区域建造速度+100%（与北条时宗的半价机制相同），使用原版区域及其全部外观。','Each Holy Site, Campus and Theater Square gains +2 additional adjacency for every adjacent district of either of the other two types, including districts of neighboring cities. Same-type and unrelated districts provide only their normal adjacency. These three districts receive +100% construction Production using Hojo Tokimune’s mechanism, and retain all original artwork.'),
'LOC_FC21_SHELTER_NAME':('收容所','Shelter'),
'LOC_FC21_SHELTER_DESC':('砌砖科技（金字塔所需科技）解锁，由建造者修建。只能修在冻土、冻土丘陵、沙漠、沙漠丘陵，可修在沙漠泛滥平原。不限制建造数量，允许相邻建造。+1 [ICON_Food] 食物、+1 [ICON_Production] 生产力；研究教育科技后，全国收容所提升至+2食物、+2生产力、+1 [ICON_Faith] 信仰。使用大哥伦比亚庄园的图标与模型；地块产出需要市民工作。','Builder improvement unlocked at Masonry, the Pyramids technology. Only on Tundra, Tundra Hills, Desert or Desert Hills, including Desert Floodplains. No per-city limit; adjacent Shelters are allowed. +1 Food and +1 Production; Education upgrades all Shelters to +2 Food, +2 Production and +1 Faith. Uses the Hacienda icon and model. Tile yields require a working citizen.'),
'LOC_FC21_UD_NAME':('自由结社','Free Association'),
'LOC_FC21_UD_DESC':('替代社区的特色区域，启蒙运动市政解锁，建造成本降低50%。保留原版社区基于魅力的住房机制与外观。每相邻一个圣地、学院或剧院广场，+3 [ICON_Food] 食物与+3 [ICON_Gold] 金币。','Unique Neighborhood replacement unlocked at The Enlightenment, with 50% lower construction cost. Retains the original Neighborhood appearance and Appeal-based Housing. +3 Food and +3 Gold for each adjacent Holy Site, Campus or Theater Square.'),
'LOC_FC21_UI_NAME':('城市地标','City Landmark'),
'LOC_FC21_UI_DESC':('技艺市政解锁，由建造者建造，每座城市限建一个。仅可建于平坦草原、平原及其泛滥平原。+3 [ICON_Food] 食物、+3 [ICON_Production] 生产力与+1 [ICON_Gold] 金币；土木工程市政解锁后提升至+6食物、+6生产力与+3金币。使用西班牙传教团的图标与模型。需要市民工作此地块才能获取地块产出。','Builder improvement unlocked at Craftsmanship. One per city, on flat Grassland, Plains or their Floodplains only. +3 Food, +3 Production and +1 Gold, increasing to +6 Food, +6 Production and +3 Gold at Civil Engineering. Uses Spain’s Mission icon and model. Tile yields require a citizen to work the tile.'),
'LOC_FC21_LOADING':('文化不是繁荣之后的奢侈品，而是创造繁荣的生产要素。以文化推动制度进步，以自由结社汇聚城市力量。','Culture creates prosperity. Advance your institutions and bring the cities together through free association.'),
'LOC_FC21_STATUS':('制度红利：T{1}，通配槽非军事政策 {2} 张，每城 +{3} [ICON_Production] 生产力。','Institutional dividend: T{1}, {2} eligible policies, +{3} Production per city.'),
}

def build_text():
    cities=['共生','启明','知行','新章','和光','明理','同舟','求真','新知','广益','望舒','长风','青禾','星桥','云川','丰宁','清和','观澜','远志','春晖','新民','文汇','开元','自由港']
    for i,name in enumerate(cities,1): TEXT[f'LOC_FC21_CITY_{i}']=(name, ['Symbiosis','Enlightenment','Praxis','New Charter','Concord','Reason','Solidarity','Inquiry','Discovery','Commonweal','Moonrise','Longwind','Greenfields','Starbridge','Cloudriver','Prosperity','Serenity','Tidewatch','Aspiration','Springlight','Renewal','Scholarhaven','New Dawn','Freeport'][i-1])
    for b,_,_ in TRIO:
        zh={'DISTRICT_HOLY_SITE':'圣地','DISTRICT_CAMPUS':'学院','DISTRICT_THEATER':'剧院广场'}[b]
        en={'DISTRICT_HOLY_SITE':'Holy Site','DISTRICT_CAMPUS':'Campus','DISTRICT_THEATER':'Theater Square'}[b]
        TEXT['LOC_FC21_ADJ_'+b]=(f'来自相邻{zh}的+{{1_num}}相邻加成。',f'+{{1_num}} from an adjacent {en}.')
        TEXT['LOC_FC21_ASSOC_ADJ_'+b]=(f'来自相邻{zh}的+{{1_num}}产出。',f'+{{1_num}} from an adjacent {en}.')
    root=ET.Element('GameData'); rows=ET.SubElement(root,'LocalizedText')
    for tag,(zh,en) in TEXT.items():
        for lang,value in [('zh_Hans_CN',zh),('en_US',en)]:
            r=ET.SubElement(rows,'Row',Tag=tag,Language=lang); ET.SubElement(r,'Text').text=value
    xml('Text/FreeCommunity.xml',root)

def build_config():
    rows=[]
    row=dict(Domain='Players:Expansion2_Players',CivilizationType=CIV,LeaderType=LEADER,LeaderName='LOC_FC21_LEADER_NAME',LeaderIcon='ICON_LEADER_FC21_COMMUNITY',CivilizationName='LOC_FC21_CIV_NAME',CivilizationIcon='ICON_CIVILIZATION_FC21_FREE_COMMUNITY',LeaderAbilityName='LOC_FC21_LA_NAME',LeaderAbilityDescription='LOC_FC21_LA_DESC',LeaderAbilityIcon='ICON_LEADER_FC21_COMMUNITY',CivilizationAbilityName='LOC_FC21_UA_NAME',CivilizationAbilityDescription='LOC_FC21_UA_DESC',CivilizationAbilityIcon='ICON_CIVILIZATION_FC21_FREE_COMMUNITY',PlayerColor=LEADER)
    rows.append('INSERT INTO Players ('+','.join(row)+') VALUES ('+','.join(lit(v) for v in row.values())+');')
    for typ,icon,name,desc,order in [(UD,'ICON_'+UD,'LOC_FC21_UD_NAME','LOC_FC21_UD_DESC',10),(UI,'ICON_'+UI,'LOC_FC21_UI_NAME','LOC_FC21_UI_DESC',20),(SHELTER,'ICON_'+SHELTER,'LOC_FC21_SHELTER_NAME','LOC_FC21_SHELTER_DESC',30)]:
        rows.append('INSERT INTO PlayerItems (Domain,CivilizationType,LeaderType,Type,Icon,Name,Description,SortIndex) VALUES ('+','.join(lit(v) for v in ['Players:Expansion2_Players',CIV,LEADER,typ,icon,name,desc,order])+');')
    write('Config/Players.sql','\n'.join(rows)+'\n')
    icons={'ICON_'+CIV:'ICON_CIVILIZATION_CHINA','ICON_'+LEADER:'ICON_LEADER_QIN','ICON_'+UD:'ICON_DISTRICT_NEIGHBORHOOD','ICON_'+UI:'ICON_IMPROVEMENT_MISSION','ICON_'+SHELTER:'ICON_IMPROVEMENT_HACIENDA'}
    write('Config/Icons.sql','\n'.join(f"INSERT INTO IconDefinitions (Name,Atlas,'Index') SELECT {lit(new)},Atlas,\"Index\" FROM IconDefinitions WHERE Name={lit(base)};" for new,base in icons.items())+'\n')
    root=ET.Element('GameData'); colors=ET.SubElement(root,'PlayerColors')
    ET.SubElement(colors,'Row',Type=LEADER,Usage='Unique',PrimaryColor='COLOR_STANDARD_BLUE_DK',SecondaryColor='COLOR_STANDARD_YELLOW_LT',Alt1PrimaryColor='COLOR_STANDARD_GREEN_DK',Alt1SecondaryColor='COLOR_STANDARD_WHITE_LT',Alt2PrimaryColor='COLOR_STANDARD_PURPLE_DK',Alt2SecondaryColor='COLOR_STANDARD_YELLOW_LT',Alt3PrimaryColor='COLOR_STANDARD_RED_DK',Alt3SecondaryColor='COLOR_STANDARD_BLUE_LT')
    xml('Config/Colors.xml',root)

def art_subset(filename,rename,source=None,append=False):
    root=ET.parse(source or GAME/'Base/ArtDefs'/filename).getroot()
    count=0
    for collection in root.find('m_RootCollections'):
        for node in list(collection.findall('Element')):
            name=node.find('m_Name')
            if name is not None and name.get('text') in rename:
                name.set('text',rename[name.get('text')]); count+=1
            else: collection.remove(node)
    assert count==len(rename),(filename,count,rename)
    if append:
        existing=ET.parse(OUT/'ArtDefs'/filename).getroot()
        for col in root.find('m_RootCollections'):
            cname=col.find('m_CollectionName').get('text')
            destination=next(x for x in existing.find('m_RootCollections') if x.find('m_CollectionName').get('text')==cname)
            for node in col.findall('Element'): destination.append(node)
        root=existing
    xml('ArtDefs/'+filename,root)

def build_art():
    art_subset('Civilizations.artdef',{'CIVILIZATION_CHINA':CIV})
    art_subset('FallbackLeaders.artdef',{'LEADER_QIN':LEADER})
    art_subset('Improvements.artdef',{'IMPROVEMENT_MISSION':UI})
    art_subset('Improvements.artdef',{'IMPROVEMENT_HACIENDA':SHELTER},source=GAME/'DLC/GranColombia_Maya/ArtDefs/Improvements.artdef',append=True)
    # Districts.artdef is the engine's type -> visual mapping. The old release
    # cloned a Landmarks entry without this wrapper, leaving invisible districts.
    # Keep the wrapper's original Neighborhood references and rename only its key.
    art_subset('Districts.artdef',{'DISTRICT_NEIGHBORHOOD':UD})
    # Append only our civilization to all culture sets used by China. Never replace a vanilla set.
    root=ET.parse(GAME/'Base/ArtDefs/Cultures.artdef').getroot()
    count=0
    for collection in root.find('m_RootCollections'):
        for node in list(collection.findall('Element')):
            found=False
            for values in node.findall('.//m_Values'):
                for child in list(values):
                    ref=child.find('m_ElementName')
                    if ref is not None and ref.get('text')=='CIVILIZATION_CHINA':
                        ref.set('text',CIV)
                        param=child.find('m_ParamName')
                        if param is not None: param.set('text','FC21_Civilization')
                        found=True; count+=1
                    elif child.get('class')=='AssetObjects..ArtDefReferenceValue': values.remove(child)
            if not found: collection.remove(node)
            else:
                node.find('m_AppendMergedParameterCollections').text='true'
    assert count>0
    xml('ArtDefs/Cultures.artdef',root)
    # A small, explicit dependency graph; all visuals refer back to shipped art libraries.
    dep=ET.Element('AssetObjects..GameDependencyData'); ident=ET.SubElement(dep,'ID')
    ET.SubElement(ident,'name',text='FreeCommunity'); ET.SubElement(ident,'id',text=MODID)
    required=ET.SubElement(dep,'RequiredGameArtIDs'); entry=ET.SubElement(required,'Element')
    ET.SubElement(entry,'name',text='Expansion2'); ET.SubElement(entry,'id',text='b1b63999-6b16-4dd2-a5b6-eb19794aa8ca')
    entry=ET.SubElement(required,'Element')
    ET.SubElement(entry,'name',text='GranColombia_Maya'); ET.SubElement(entry,'id',text='89B8DAD9-EAE5-4D47-9686-A63A54846A2C')
    systems=ET.SubElement(dep,'SystemDependencies')
    for consumer,paths,libraries in [('Civilizations',['Civilizations.artdef'],[]),('Cultures',['Civilizations.artdef','Cultures.artdef'],[]),('Improvements',['Improvements.artdef'],[]),('IndirectGrid',['Improvements.artdef','Districts.artdef'],[]),('Landmarks',['Districts.artdef','Improvements.artdef','Cultures.artdef'],['CityBuildings','TileBase','RouteDecalMaterial']),('StrategicView_Sprite',['Districts.artdef','Improvements.artdef'],[]),('LeaderFallback',['FallbackLeaders.artdef'],['LeaderFallback']),('Audio',['Civilizations.artdef','Districts.artdef'],[]),('Units',['Cultures.artdef'],['Unit'])]:
        e=ET.SubElement(systems,'Element'); ET.SubElement(e,'ConsumerName',text=consumer)
        p=ET.SubElement(e,'ArtDefDependencyPaths')
        for path in paths: ET.SubElement(p,'Element',text=path)
        lib=ET.SubElement(e,'LibraryDependencies')
        for name in libraries: ET.SubElement(lib,'Element',text=name)
        ET.SubElement(e,'LoadsLibraries').text='true' if libraries else 'false'
    artdeps=ET.SubElement(dep,'ArtDefDependencies')
    for path in ['Civilizations.artdef','Cultures.artdef','FallbackLeaders.artdef','Improvements.artdef','Districts.artdef']:
        e=ET.SubElement(artdeps,'Element'); ET.SubElement(e,'ArtDefPath',text=path); ET.SubElement(e,'ArtDefDependencyPaths')
    ET.SubElement(dep,'LibraryDependencies')
    xml('FreeCommunity.dep',dep)

def manifest():
    root=ET.Element('Mod',id=MODID,version='28'); p=ET.SubElement(root,'Properties')
    for key,value in [('Name','自由共同体 · V2.1 / Free Community'),('Description','文化驱动制度，制度创造生产力。三相异类区域相邻、传教团城市地标与收容所。需要风云变幻及玛雅/大哥伦比亚DLC。'),('Authors','Local custom civilization'),('Teaser','自由共同体 V2.1'),('CompatibleVersions','2.0'),('AffectsSavedGames','1')]: ET.SubElement(p,key).text=value
    deps=ET.SubElement(root,'Dependencies'); ET.SubElement(deps,'Mod',id='4873eb62-8ccc-4574-b784-dda455e74e68',title='Gathering Storm')
    for folder in ['GranColombia_Maya']:
        native=ET.parse(next((GAME/'DLC'/folder).glob('*.modinfo'))).getroot()
        ET.SubElement(deps,'Mod',id=native.get('id'),title=folder)
    for section in ['FrontEndActions','InGameActions']:
        a=ET.SubElement(root,section)
        for action,identifier,files in [('UpdateDatabase','Data',['Config/Players.sql'] if section=='FrontEndActions' else ['Data/FreeCommunity.sql']),('UpdateText','Text',['Text/FreeCommunity.xml']),('UpdateIcons','Icons',['Config/Icons.sql']),('UpdateColors','Colors',['Config/Colors.xml']),('UpdateArt','Art',['FreeCommunity.dep'])]:
            node=ET.SubElement(a,action,id='FC21_'+section+'_'+identifier)
            props=ET.SubElement(node,'Properties'); ET.SubElement(props,'LoadOrder').text='1000'
            for path in files: ET.SubElement(node,'File').text=path
        if section=='InGameActions':
            node=ET.SubElement(a,'AddGameplayScripts',id='FC21_Gameplay'); ET.SubElement(node,'File').text='Scripts/Gameplay.lua'
            node=ET.SubElement(a,'ImportFiles',id='FC21_Import'); ET.SubElement(node,'File').text='Scripts/Bridge.lua'
            node=ET.SubElement(a,'AddUserInterfaces',id='FC21_Bridge'); props=ET.SubElement(node,'Properties'); ET.SubElement(props,'Context').text='InGame'; ET.SubElement(node,'File').text='Scripts/Bridge.xml'
    files=ET.SubElement(root,'Files')
    for file in sorted(OUT.rglob('*')):
        if file.is_file() and file.suffix not in ['.modinfo','.md']: ET.SubElement(files,'File').text=file.relative_to(OUT).as_posix()
    xml('FreeCommunity.modinfo',root)

def pack():
    archive=ROOT/'FreeCommunity_V2_1.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.rglob('*')):
            if path.is_file():
                entry=zipfile.ZipInfo(path.relative_to(ROOT).as_posix(),(1980,1,1,0,0,0))
                entry.compress_type=zipfile.ZIP_DEFLATED
                entry.external_attr=0o100644 << 16
                z.writestr(entry,path.read_bytes())
    return archive

if __name__=='__main__':
    build_data(); build_text(); build_config(); build_art(); manifest()
    print('Built',OUT)
