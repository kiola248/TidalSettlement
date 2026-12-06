"""Create a pure-runtime Blueprint benchmark through the Unreal MCP server."""
import json,sys
from pathlib import Path
from mcp_perf_client import Client
P='/Game/TidalSettlement/Tests/BP_StandaloneBenchmark.BP_StandaloneBenchmark';B='editor_toolset.toolsets.blueprint.BlueprintTools';c=Client();folder=Path(__file__).resolve().parents[1]/'Saved/Standalone1080';folder.mkdir(parents=True,exist_ok=True)
def call(n,a):
 r=c.call(B,n,a)
 if r.get('isError'):raise RuntimeError(r)
 t=r['content'][0]['text']
 try:return json.loads(t).get('returnValue')
 except:return t
G=lambda n:'(Variables|Default|Get'+n+')'
S=lambda n,v:'(Variables|Default|Set'+n+' '+str(v)+')'
Q=lambda t:json.dumps(t)
E=lambda x:'(Development|ExecuteConsoleCommand :Command '+(Q(x) if not x.startswith('(') else x)+')'
PR=lambda x:'(Development|PrintString :InString '+x+' :bPrintToScreen false :bPrintToLog true)'
A=lambda a,b:'(Utilities|String|Append '+a+' '+b+')'
def fmt(base,prefix,value,kind='Float'):
 return '(Utilities|String|BuildString('+kind+') :AppendTo '+base+' :Prefix '+Q(prefix)+' :In'+{'Float':'Double','Integer':'Int','Vector':'Vector'}[kind]+' '+value+')'
tag='(select '+G('Pilot')+' "pilot" (select '+G('Cap60')+' "cap60" "uncapped"))'
route0='(Utilities|Array|Get(acopy) '+G('Route')+' 0)'
clock=G('BenchClock');stage=G('Stage');pc='(Game|GetPlayerController 0)';char=G('Character')
start=E(A(Q('Trace.File C:/Users/tiany/AppData/Local/Temp/TidalStandalone1080/'),A(tag,Q('.utrace cpu,gpu,frame,bookmark'))))
begin=['(event EventBeginPlay',S('BenchClock','0.0'),S('Stage','-1'),S('PreviousStage','-1'),S('RouteIndex','1'),S('Direction','1'),S('NextLog','0.0'),S('Pilot','(Utilities|String|Contains (Utilities|GetCommandLine) "BenchPilot")'),S('Cap60','(Utilities|String|Contains (Utilities|GetCommandLine) "BenchCap60")'),S('Character','(Game|GetPlayerCharacter 0)')]
for command in ['r.VSync 0','r.DynamicRes.OperationMode 0','r.ScreenPercentage 100','sg.ViewDistanceQuality 3','sg.AntiAliasingQuality 3','sg.ShadowQuality 3','sg.PostProcessQuality 3','sg.TextureQuality 3','sg.EffectsQuality 3','sg.FoliageQuality 3','sg.ShadingQuality 3','sg.ReflectionQuality 3','sg.GlobalIlluminationQuality 3','r.AntiAliasingMethod 4','r.GPUCsvStatsEnabled 1','csv.CompressionMode 0','t.IdleWhenNotForeground 0','Slate.bAllowThrottling 0']:begin.append(E(command))
begin +=[E('(select '+G('Cap60')+' "t.MaxFPS 60" "t.MaxFPS 0")'),start,'(Game|Player|SetViewTargetwithBlend :self '+pc+' :NewViewTarget '+G('Camera')+' :BlendTime 0.0)',PR(A(Q('TIDAL_BENCH_START|mode='),tag)),')']
# Each performance interval is a complete 60-second native tide cycle. Screenshots are in separate intervals.
enter=['(fn EnterStage ()',PR(fmt(Q('TIDAL_STAGE'), '|stage=',stage,'Integer'))]
for value,body in [(1,[E(A(Q('csvprofile startfile=standalone1080_'),A(tag,Q('_overview')))),E('csvprofile start')]),(2,[E('csvprofile stop'),S('NextShot','90.0')]),(3,['(Game|Player|SetViewTargetwithBlend :self '+pc+' :NewViewTarget '+char+' :BlendTime 0.0)','(Transformation|SetActorLocation :self '+char+' :NewLocation (+ '+route0+' (Math|Vector|MakeVector 0.0 0.0 91.0)) :bSweep false :bTeleport true)',S('RouteIndex','1'),S('Direction','1')]),(4,[E(A(Q('csvprofile startfile=standalone1080_'),A(tag,Q('_walk')))),E('csvprofile start')]),(5,[E('csvprofile stop'),S('NextShot','211.0')]),(6,[E('Trace.Stop'),PR(Q('TIDAL_BENCH_COMPLETE')), '(Game|QuitGame :QuitPreference "Quit" :bIgnorePlatformRestrictions true)'])]:
 enter.append('(if (== '+stage+' '+str(value)+')\n'+'\n'.join(body)+')')
enter.append(')')
move='''(fn MoveCharacter ()
 (bind target (Utilities|Array|Get(acopy) ROUTE INDEX))
 (bind position (Transformation|GetActorLocation :self CHAR))
 (bind delta (- target position))
 (bind distance (Math|Vector|VectorLengthXY delta))
 (if (< distance 50.0)
  SETINDEX
  (if (>= INDEX (- (Utilities|Array|Length ROUTE) 1)) SETBACK SETLAST)
  (if (< INDEX 0) SETFORWARD SETFIRST)
  (else
   (bind rotation (Math|Rotator|FindLookatRotation position target))
   (Pawn|SetControlRotation :self PC :NewRotation (Math|Rotator|MakeRotator :Pitch -12.0 :Yaw (.yaw rotation)))
   (Pawn|Input|AddMovementInput :self CHAR :WorldDirection (Math|Vector|Normalize2D(Vector) delta) :ScaleValue 1.0 :bForce true))))'''
replace={'ROUTE':G('Route'),'INDEX':G('RouteIndex'),'CHAR':char,'PC':pc,'SETINDEX':S('RouteIndex','(+ '+G('RouteIndex')+' '+G('Direction')+')'),'SETBACK':S('Direction','-1'),'SETLAST':S('RouteIndex','(- (Utilities|Array|Length '+G('Route')+') 2)'),'SETFORWARD':S('Direction','1'),'SETFIRST':S('RouteIndex','1')}
# Replace longer tokens first so property expressions are not touched twice.
for key in sorted(replace,key=len,reverse=True):move=move.replace(key,replace[key])
msg=Q('TIDAL_SAMPLE');msg=fmt(msg,'|t=',clock);msg=fmt(msg,'|stage=',stage,'Integer');msg=fmt(msg,'|index=',G('RouteIndex'),'Integer');msg=fmt(msg,'|tide=','(Class|BPTidalWater|GetTideHeight :self '+G('Water')+')');msg=fmt(msg,'|wet=','(Class|BPTidalWater|GetWetClock :self '+G('Water')+')');msg=fmt(msg,'|pos=','(Transformation|GetActorLocation :self '+char+')','Vector')
shotcmd=A(Q('HighResShot 1920x1080 filename=C:/Users/tiany/AppData/Local/Temp/TidalStandalone1080/Shots/'),A(tag,A('(select (== '+stage+' 2) "_overview_" "_walk_")',fmt('""','',G('NextShot')))));shotcmd=A(shotcmd,Q('.png'))
tick=['(event EventTick (DeltaSeconds)',S('Character','(Game|GetPlayerCharacter 0)'),S('BenchClock','(+ '+clock+' (* DeltaSeconds (select '+G('Pilot')+' 10.0 1.0)))'),S('Stage','(select (< '+clock+' 20.0) 0 (select (< '+clock+' 80.0) 1 (select (< '+clock+' 140.0) 2 (select (< '+clock+' 150.0) 3 (select (< '+clock+' 210.0) 4 (select (< '+clock+' 270.0) 5 6))))))'),'(if (!= '+stage+' '+G('PreviousStage')+') (CallFunction|EnterStage) '+S('PreviousStage',stage)+')','(if (and (>= '+stage+' 3) (< '+stage+' 6)) (CallFunction|MoveCharacter))','(if (>= '+clock+' '+G('NextLog')+') '+PR(msg)+' '+S('NextLog','(+ '+clock+' 1.0)')+')','(if (and (or (== '+stage+' 2) (== '+stage+' 5)) (>= '+clock+' '+G('NextShot')+')) '+E(shotcmd)+' '+S('NextShot','(+ '+G('NextShot')+' 15.0)')+')',')']
for name,code in [('EnterStage','\n'.join(enter)),('MoveCharacter',move)]:
 try:call('add_function_graph',{'blueprint':{'refPath':P},'graph_name':name})
 except Exception:pass
 (folder/(name+'.dsl')).write_text(code,encoding='utf-8');result=call('write_graph_dsl',{'graph':{'refPath':P+':'+name},'code':code});print(name,str(result)[:250],flush=True)
code='\n'.join(begin)+'\n\n'+'\n'.join(tick);(folder/'EventGraph.dsl').write_text(code,encoding='utf-8');print('EventGraph',call('write_graph_dsl',{'graph':{'refPath':P+':EventGraph'},'code':code}),flush=True)
print('compile',call('compile_blueprint',{'blueprint':{'refPath':P},'warnings_as_errors':True}),flush=True)
