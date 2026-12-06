import json,sys
from pathlib import Path
from mcp_perf_client import Client
p=Path(__file__).resolve().parents[1];o=p/'Saved/Standalone1080';o.mkdir(parents=True,exist_ok=True);c=Client();B='editor_toolset.toolsets.blueprint.BlueprintTools';O='editor_toolset.toolsets.object.ObjectTools';R='/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad'
def call(s,n,a):
 r=c.call(s,n,a)
 if r.get('isError'):raise RuntimeError(r)
 try:return json.loads(r['content'][0]['text']).get('returnValue')
 except:return r
if sys.argv[1] in ['stage','launch']:
 original=json.loads((p/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS'];code=original.replace('tidal_editor','tidal_standalone_stage').replace('request_rebuild()','defer_launch()' if sys.argv[1]=='launch' else 'defer()');call(B,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':code});call(O,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'});print('MCP staging native standalone test map')
