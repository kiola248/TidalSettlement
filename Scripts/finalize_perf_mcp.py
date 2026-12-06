import json,sys,time
from pathlib import Path
from mcp_perf_client import Client
p=Path(__file__).resolve().parents[1];o=p/'Saved/PerformanceBaseline';c=Client();bp='editor_toolset.toolsets.blueprint.BlueprintTools';obj='editor_toolset.toolsets.object.ObjectTools';w='/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater';r='/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad'
def call(s,n,a):
 v=c.call(s,n,a)
 if v.get('isError'):raise RuntimeError(v)
 try:return json.loads(v['content'][0]['text']).get('returnValue')
 except:return v
if sys.argv[1]=='restore':
 g=json.loads((o/'original_graphs.json').read_text());code=g['RoadCS'].replace('tidal_editor','tidal_perf_restore').replace('request_rebuild()','defer()');call(bp,'write_graph_dsl',{'graph':{'refPath':r+':UserConstructionScript'},'code':code});call(obj,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'});print('Deferred exact package restoration armed')
elif sys.argv[1]=='verify':
 props=json.loads((o/'original_properties.json').read_text());result={}
 for k,v in props.items():
  call(obj,'set_properties',{'instance':{'refPath':v['path']},'values':v['properties']});result[k]=call(obj,'get_properties',{'instance':{'refPath':v['path']},'properties':list(json.loads(v['properties']))})
 variables=call(bp,'list_variables',{'blueprint':{'refPath':w}});result['temporary_flags_absent']='PerfSkip' not in str(variables)
 g=json.loads((o/'original_graphs.json').read_text());result['graphs']={}
 for name in ['EventGraph','UpdateFFT','UpdateFoamState','RoadCS']:
  ref=(r+':UserConstructionScript') if name=='RoadCS' else w+':'+name
  result['graphs'][name]=call(bp,'read_graph_dsl',{'graph':{'refPath':ref}})==g[name]
 result['compile']=call(bp,'compile_blueprint',{'blueprint':{'refPath':w},'warnings_as_errors':True})
 (o/'restoration_verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
