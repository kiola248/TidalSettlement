import json, time
from pathlib import Path
from mcp_perf_client import Client
c=Client()
BP='editor_toolset.toolsets.blueprint.BlueprintTools'
W='/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater'
M='/Game/TidalSettlement/Materials/'
folder=Path(__file__).resolve().parents[1]/'Saved/MainRipple'
graph={'refPath':W+':UpdateFoamState'}

def call(s,n,a):
    r=c.call(s,n,a)
    if r.get('isError'):raise RuntimeError(r)
    return json.loads(r['content'][0]['text']).get('returnValue')

deadline=time.monotonic()+260
while not (folder/'build.json').exists():
    if (folder/'build_error.txt').exists():raise RuntimeError((folder/'build_error.txt').read_text())
    if time.monotonic()>deadline:raise TimeoutError('Material compilation did not finish')
    time.sleep(2)
code=call(BP,'read_graph_dsl',{'graph':graph})
if 'RT_MainRippleA' not in code:
    (folder/'UpdateFoamState.before.dsl').write_text(code,encoding='utf-8')
    code=code.rstrip()
    if not code.endswith('))'):raise RuntimeError('Unexpected function syntax')
    code=code[:-1]
    for suffix in 'AB':
        target='RT_MainRipple'+suffix
        material='MI_MainRipple'+suffix
        code+=f'\n  (Rendering|DrawMaterialToRenderTarget "{M}{target}.{target}" "{M}{material}.{material}")'
    call(BP,'write_graph_dsl',{'graph':graph,'code':code+')\n'})
call(BP,'compile_blueprint',{'blueprint':{'refPath':W},'warnings_as_errors':True})
print(call('editor_toolset.toolsets.asset.AssetTools','save_assets',{'asset_paths':[W]}))
