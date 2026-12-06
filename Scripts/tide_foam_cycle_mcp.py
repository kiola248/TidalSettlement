import json,re
from pathlib import Path
from mcp_perf_client import Client
c=Client()
def call(s,n,a):
 r=c.call(s,n,a)
 if r.get('isError'):raise RuntimeError(r)
 return json.loads(r['content'][0]['text']).get('returnValue')
B='editor_toolset.toolsets.blueprint.BlueprintTools'
W='/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater'
g={'refPath':W+':EventGraph'}
code=(Path(__file__).resolve().parents[1]/'Saved/TideFoamCycle/event_before.dsl').read_text(encoding='utf-8')
p=Path(__file__).resolve().parents[1]/'Saved/TideFoamCycle';p.mkdir(exist_ok=True)
if 'foam_tide_phase' not in code:

 for name,value in re.findall(r'(?m)^  \(bind (\w+) (-?\d+(?:\.\d+)?)\)$',code):
  code=re.sub(r'(?m)^  \(bind '+name+r' '+re.escape(value)+r'\)\n','',code)
  code=re.sub(r'(?<!\w)'+name+r'(?!\w)',value,code)
 start=code.index('(event EventTick')
 head,tick=code[:start],code[start:]
 marker=next(line for line in tick.splitlines() if '"FoamWidth"' in line)
 phase='(/ (Variables|TidalWater|GetTideClock) _returnvalue_3)'
 lines=f'''  (bind foam_tide_phase {phase})
  (bind foam_rise (* foam_tide_phase 2.0))
  (bind foam_fade (* (- 1.0 foam_tide_phase) 2.0))
  (bind foam_gain (select (< foam_tide_phase 0.5) (+ 0.12 (* 1.28 foam_rise)) (+ 0.12 (* 1.28 (* foam_fade foam_fade)))))'''
 tick=tick.replace(marker,lines+'\n'+marker.replace('(Variables|FoamSettings|GetFoamWidth)','(* (Variables|FoamSettings|GetFoamWidth) (select (Variables|TidalWater|GetAutoTide) (+ 0.8 (* 0.4 foam_gain)) 1.0))'),1)
 old=next(line for line in tick.splitlines() if '"FoamStrength"' in line)
 getter=old[old.rindex('(Variables|'):-1]
 widthgetter=marker[marker.rindex('(Variables|'):-1]
 if widthgetter!='(Variables|FoamSettings|GetFoamWidth)':
  tick=tick.replace(marker,marker.replace(widthgetter,f'(* {widthgetter} (select (Variables|TidalWater|GetAutoTide) (+ 0.8 (* 0.4 foam_gain)) 1.0))'),1)
 tick=tick.replace(old,old.replace(getter,f'(* {getter} (select (Variables|TidalWater|GetAutoTide) foam_gain 1.0))'),1)
 try:call(B,'write_graph_dsl',{'graph':g,'code':head+tick})
 except Exception:
  call(B,'write_graph_dsl',{'graph':g,'code':code})
  raise
call(B,'compile_blueprint',{'blueprint':{'refPath':W},'warnings_as_errors':True})
print(call('editor_toolset.toolsets.asset.AssetTools','save_assets',{'asset_paths':[W]}))

