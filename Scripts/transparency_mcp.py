import json,sys
from pathlib import Path
from mcp_perf_client import Client
p=Path(__file__).resolve().parents[1];c=Client();B='editor_toolset.toolsets.blueprint.BlueprintTools';O='editor_toolset.toolsets.object.ObjectTools';R='/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad'
def call(s,n,a):
 r=c.call(s,n,a)
 if r.get('isError'):raise RuntimeError(r)
 return r
original=json.loads((p/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS']
if sys.argv[1]=='restore':code=original
else:code=original.replace('tidal_editor','tidal_transparency').replace('request_rebuild()','defer_review()' if sys.argv[1]=='review' else ('defer_clear()' if sys.argv[1]=='clear' else ('defer_guard()' if sys.argv[1]=='guard' else 'defer()')))
call(B,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':code})
if sys.argv[1]!='restore':call(O,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
print('MCP transparency '+sys.argv[1])

