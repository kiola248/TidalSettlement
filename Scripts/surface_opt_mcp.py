import json,sys
from pathlib import Path
from mcp_perf_client import Client
p=Path(__file__).resolve().parents[1];o=p/'Saved/SurfaceOptimization';o.mkdir(parents=True,exist_ok=True);c=Client();BP='editor_toolset.toolsets.blueprint.BlueprintTools';OBJ='editor_toolset.toolsets.object.ObjectTools';R='/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad'
def call(s,n,a):
 r=c.call(s,n,a)
 if r.get('isError'):raise RuntimeError(r)
 try:return json.loads(r['content'][0]['text']).get('returnValue')
 except:return r
original=json.loads((p/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS']
a=sys.argv[1]
if a in ['build','run','commit','verify','refine','cleanup','shading','accept','stats']:
 module='tidal_surface_run' if a=='run' else 'tidal_surface_opt';func='defer()' if a=='run' else 'defer_'+a+'()'
 code=original.replace('tidal_editor',module).replace('request_rebuild()',func)
 call(BP,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':code})
 call(OBJ,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
 print('MCP armed '+a)
elif a=='restore':
 call(BP,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':original});call(BP,'compile_blueprint',{'blueprint':{'refPath':R},'warnings_as_errors':True});print('Road trigger restored')
elif a=='prepare':
 props={}
 for k,path,names,values in [('editor','/Script/UnrealEd.Default__EditorPerformanceSettings',['bThrottleCPUWhenNotForeground'],{'bThrottleCPUWhenNotForeground':False}),('play','/Script/UnrealEd.Default__LevelEditorPlaySettings',['newWindowWidth','newWindowHeight','newWindowPosition'],{'newWindowWidth':1280,'newWindowHeight':746})]:
  props[k]=dict(path=path,properties=call(OBJ,'get_properties',{'instance':{'refPath':path},'properties':names}));call(OBJ,'set_properties',{'instance':{'refPath':path},'values':json.dumps(values)})
 if not (o/'original_preferences.json').exists():(o/'original_preferences.json').write_text(json.dumps(props),encoding='utf-8')
 print('Prepared fixed profiling viewport')
elif a=='preferences':
 for v in json.loads((o/'original_preferences.json').read_text()).values():call(OBJ,'set_properties',{'instance':{'refPath':v['path']},'values':v['properties']})
 print('Preferences restored')


elif a=='check':
 g=json.loads((p/'Saved/PerformanceBaseline/original_graphs.json').read_text());W='/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater';result={'graphs':{}}
 for name in ['EventGraph','UpdateFFT','UpdateFoamState','RoadCS']:
  ref=R+':UserConstructionScript' if name=='RoadCS' else W+':'+name
  result['graphs'][name]=call(BP,'read_graph_dsl',{'graph':{'refPath':ref}})==g[name]
 call(BP,'compile_blueprint',{'blueprint':{'refPath':W},'warnings_as_errors':True});result['strict_compile_passed']=True
 result['no_temporary_flags']='PerfSkip' not in str(call(BP,'list_variables',{'blueprint':{'refPath':W}}));result['passed']=all(result['graphs'].values()) and result['no_temporary_flags'];(o/'final_graph_verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
