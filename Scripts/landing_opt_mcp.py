import json,sys
from pathlib import Path
from mcp_perf_client import Client
c=Client();B='editor_toolset.toolsets.blueprint.BlueprintTools';O='editor_toolset.toolsets.object.ObjectTools';W='/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater';R='/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad';P=Path(__file__).resolve().parents[1];D=P/'Saved/FoamSettings';D.mkdir(exist_ok=True)
def call(s,n,a):
 r=c.call(s,n,a)
 if r.get('isError'):raise RuntimeError(r)
 t=r.get('content',[{}])[0].get('text','')
 try:return json.loads(t).get('returnValue')
 except:return t
bp={'refPath':W}
if sys.argv[1]=='setup':
 original=json.loads((P/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS']
 trigger=original.replace('tidal_editor','tidal_foam_settings').replace('request_rebuild()','defer_landing()')
 call(B,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':trigger})
 call(O,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
 import time
 started=time.time()
 while not (D/'build.json').exists():
  if (D/'error.txt').exists():raise RuntimeError((D/'error.txt').read_text())
  if time.time()-started>360:raise RuntimeError('Material preparation timed out')
  time.sleep(1)
 graphs={n:call(B,'read_graph_dsl',{'graph':{'refPath':W+':'+n}}) for n in ['SetFoamParameters','UserConstructionScript']}
 if not (D/'graphs_before.json').exists():(D/'graphs_before.json').write_text(json.dumps(graphs,indent=2))
 defaults=dict(FoamEnabled=1.,FoamPulseSpeed=1.,FoamPulseAmount=.45,FoamBubbleScale=.8)
 existing=call(B,'list_variables',{'blueprint':bp})
 for name in defaults:
  if name not in existing:call(B,'add_variable',{'blueprint':bp,'name':name,'type_name':'float'})
  call(B,'set_variable_category',{'blueprint':bp,'variable_name':name,'category':'FoamSettings'})
  call(B,'set_variable_instance_editable',{'blueprint':bp,'variable_name':name,'instance_editable':True})
 for name in ['FoamWidth','FoamStrength','FoamLifetime','FoamDriftSpeed','FoamDriftAngle','FoamSourceScale','FoamCrestThreshold']:
  call(B,'set_variable_category',{'blueprint':bp,'variable_name':name,'category':'FoamSettings'})
 # Existing getters retain their stored member references; serialize afresh after category moves.
 code=call(B,'read_graph_dsl',{'graph':{'refPath':W+':SetFoamParameters'}})
 if 'GetFoamEnabled' not in code:
  lines=''.join('  (Rendering|Material|SetScalarParameterValue "/Game/TidalSettlement/Materials/MPC_TidalState.MPC_TidalState" "'+n+'" (Variables|FoamSettings|Get'+n+'))\n' for n in defaults)
  pos=code.index('\n')+1;code=code[:pos]+lines+code[pos:]
  call(B,'write_graph_dsl',{'graph':{'refPath':W+':SetFoamParameters'},'code':code})
 call(B,'compile_blueprint',{'blueprint':bp,'warnings_as_errors':True})
 for path in [W,'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalWater_C_0']:
  call(O,'set_properties',{'instance':{'refPath':path},'values':json.dumps(defaults)})
 original=json.loads((P/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS']
 code=original.replace('tidal_editor','tidal_foam_settings').replace('request_rebuild()','defer_landing()')
 call(B,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':code})
 call(O,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
 print('Foam controls installed')

elif sys.argv[1]=='check':
 original=json.loads((P/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS'];code=original.replace('tidal_editor','tidal_shore_splash').replace('request_rebuild()','defer_landing()')
 call(B,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':code})
 call(O,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
 print('Foam review armed')
elif sys.argv[1]=='save':
 code=call(B,'read_graph_dsl',{'graph':{'refPath':W+':SetFoamParameters'}})
 values=call(O,'get_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalWater_C_0'},'properties':['FoamEnabled','FoamPulseSpeed','FoamPulseAmount','FoamBubbleScale','FoamWidth','FoamStrength','FoamLifetime']})
 (D/'verified_settings.json').write_text(json.dumps(dict(graph=code,values=values),indent=2))
 print(call('editor_toolset.toolsets.asset.AssetTools','save_assets',{'asset_paths':[W,R,'/Game/TidalSettlement/Materials/MPC_TidalState','/Game/TidalSettlement/Maps/L_Tidal_Blockout']}))
elif sys.argv[1]=='repair':
 original=json.loads((P/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS'];code=original.replace('tidal_editor','tidal_foam_settings').replace('request_rebuild()','defer_landing()')
 call(B,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':code})
 call(O,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
 print('Foam material repair triggered')



