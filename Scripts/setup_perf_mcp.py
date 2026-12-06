import json,time,sys,re,hashlib
from pathlib import Path
from mcp_perf_client import Client
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'Saved/PerformanceBaseline';OUT.mkdir(parents=True,exist_ok=True)
c=Client()
def call(s,n,a=None):
 r=c.call(s,n,a or {})
 if r.get('isError'):raise RuntimeError(r)
 t=r.get('content',[{}])[0].get('text','')
 try:return json.loads(t).get('returnValue')
 except (ValueError,AttributeError):return t
BP='editor_toolset.toolsets.blueprint.BlueprintTools';OBJ='editor_toolset.toolsets.object.ObjectTools';W='/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater';R='/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad'
if sys.argv[1]=='inspect':
 schemas={}
 for s in [BP,OBJ,'EditorToolset.EditorAppToolset','editor_toolset.toolsets.asset.AssetTools']:
  r=c.tool('describe_toolset',{'toolset_name':s});schemas[s]=json.loads(r['content'][0]['text'])
 (OUT/'tool_schemas.json').write_text(json.dumps(schemas,ensure_ascii=False,indent=2),encoding='utf-8')
 graphs={}
 for n in ['EventGraph','UpdateFFT','UpdateFoamState','SetFoamParameters','UserConstructionScript']:
  graphs[n]=call(BP,'read_graph_dsl',{'graph':{'refPath':W+':'+n}})
 graphs['RoadCS']=call(BP,'read_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'}})
 target=OUT/'original_graphs.json'
 if target.exists():raise RuntimeError('Original backup already exists; inspect before overwriting')
 target.write_text(json.dumps(graphs,ensure_ascii=False,indent=2),encoding='utf-8')
 backup={}
 for name,path,props in [('editor','/Script/UnrealEd.Default__EditorPerformanceSettings',['bThrottleCPUWhenNotForeground']),('play','/Script/UnrealEd.Default__LevelEditorPlaySettings',['newWindowWidth','newWindowHeight','newWindowPosition']),('water','/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalWater_C_0',['TideHeight','WetHistoryHeight','AutoTide','FFTStrength','AtlasUpdateInterval','FoamStrength','WaveAmplitudeScale'])]:
  backup[name]=dict(path=path,properties=call(OBJ,'get_properties',{'instance':{'refPath':path},'properties':props}))
 (OUT/'original_properties.json').write_text(json.dumps(backup,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({'graphs':{k:len(v) for k,v in graphs.items()},'properties':backup},ensure_ascii=False))
elif sys.argv[1]=='setup':
 graphs=json.loads((OUT/'original_graphs.json').read_text(encoding='utf-8'));bp={'refPath':W}
 existing=call(BP,'list_variables',{'blueprint':bp})
 for name in ['PerfSkipFFT','PerfSkipFoam','PerfSkipWet']:
  if name not in existing:call(BP,'add_variable',{'blueprint':bp,'name':name,'type_name':'bool'})
  call(BP,'set_variable_category',{'blueprint':bp,'variable_name':name,'category':'Performance Baseline'})
  call(BP,'set_variable_instance_editable',{'blueprint':bp,'variable_name':name,'instance_editable':True})
 def guard_function(text,flag):
  first=text.index('\n');body=text[first+1:].rstrip();assert body.endswith(')');body=body[:-1]
  return text[:first+1]+'  (if (not (Variables|PerformanceBaseline|Get'+flag+'))\n'+body+'))\n'
 fft=guard_function(graphs['UpdateFFT'],'PerfSkipFFT')
 foam=graphs['UpdateFoamState'];a=foam.index('  (Rendering|DrawMaterialToRenderTarget');body=foam[a:].rstrip();body=body[:-1];foam=foam[:a]+'  (if (not (Variables|PerformanceBaseline|GetPerfSkipFoam))\n'+body+'))\n'
 for name,code in [('UpdateFFT',fft),('UpdateFoamState',foam)]:
  call(BP,'write_graph_dsl',{'graph':{'refPath':W+':'+name},'code':code})
 # Gate only the existing tick wet-atlas chain, preserving every original event node.
 infos=json.loads((OUT/'draw_node_infos.json').read_text(encoding='utf-8'))
 wet_a=next(n for n in infos if n['node']['refPath'].endswith('K2Node_CallFunction_81'))
 wet_b=next(n for n in infos if n['node']['refPath'].endswith('K2Node_CallFunction_82'))
 source=wet_a['input_pins'][0]['connected_pins'][0];destination=wet_b['output_pins'][0]['connected_pins'][0]
 branch=call(BP,'create_node',{'graph':{'refPath':W+':EventGraph'},'type_id':'Utilities|FlowControl|Branch','pos':{'x':40020,'y':600}})
 getter=call(BP,'create_node',{'graph':{'refPath':W+':EventGraph'},'type_id':'Variables|PerformanceBaseline|GetPerfSkipWet','pos':{'x':39740,'y':800}})
 details=call(BP,'get_node_infos',{'nodes':[branch,getter]});b,g=details
 exec_in=next(x['pin_id'] for x in b['input_pins'] if x['type_id']=='Exec');condition=next(x['pin_id'] for x in b['input_pins'] if x['name']=='Condition')
 yes=next(x['pin_id'] for x in b['output_pins'] if x['name']=='then');no=next(x['pin_id'] for x in b['output_pins'] if x['name']=='else');value=g['output_pins'][0]['pin_id']
 call(BP,'break_pins',{'output_pin':source,'input_pin':wet_a['input_pins'][0]['pin_id']})
 for out_pin,in_pin in [(source,exec_in),(value,condition),(yes,destination),(no,wet_a['input_pins'][0]['pin_id'])]:call(BP,'connect_pins',{'output_pin':out_pin,'input_pin':in_pin})
 (OUT/'wet_gate.json').write_text(json.dumps(dict(branch=branch,getter=getter,source=source,destination=destination,original_input=wet_a['input_pins'][0]['pin_id']),indent=2),encoding='utf-8')
 call(BP,'compile_blueprint',{'blueprint':bp,'warnings_as_errors':True})
 call(OBJ,'set_properties',{'instance':{'refPath':'/Script/UnrealEd.Default__EditorPerformanceSettings'},'values':json.dumps({'bThrottleCPUWhenNotForeground':False})})
 call(OBJ,'set_properties',{'instance':{'refPath':'/Script/UnrealEd.Default__LevelEditorPlaySettings'},'values':json.dumps({'newWindowWidth':1600,'newWindowHeight':900})})
 trigger=graphs['RoadCS'].replace('tidal_editor','tidal_perf').replace('request_rebuild()','defer()')
 call(BP,'write_graph_dsl',{'graph':{'refPath':R+':UserConstructionScript'},'code':trigger})
 print('Transient test gates installed and compiled; production graphs backed up')
elif sys.argv[1]=='trigger':
 call(OBJ,'set_properties',{'instance':{'refPath':'/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'},'values':'{"rebuildRequested":true}'})
 print('MCP armed performance runner')
elif sys.argv[1]=='play':
 print(call('EditorToolset.EditorAppToolset','StartPIE',{'options':{'bSimulate':False,'playMode':'PlayMode_InEditorFloating','warmupSeconds':0}}))
elif sys.argv[1]=='stop':print(call('EditorToolset.EditorAppToolset','StopPIE',{}))

elif sys.argv[1]=='nodes':
 nodes=call(BP,'find_nodes',{'graph':{'refPath':W+':EventGraph'},'title':'DrawMaterial','entry_points_only':False})
 infos=call(BP,'get_node_infos',{'nodes':nodes});(OUT/'draw_node_infos.json').write_text(json.dumps(infos,indent=2),encoding='utf-8')
 print(json.dumps(infos,ensure_ascii=False))

elif sys.argv[1]=='size':
 call(OBJ,'set_properties',{'instance':{'refPath':'/Script/UnrealEd.Default__LevelEditorPlaySettings'},'values':'{"newWindowWidth":1280,"newWindowHeight":746}'})
 print('Target client area 1280x720, allowing room for the PIE title bar')

elif sys.argv[1]=='mode':
 mode=sys.argv[2];config={'mode':mode}
 if mode=='main':config.update(initial_warmup_seconds=8,warmup_seconds=4,capture_seconds=8,cameras=['overview','near'])
 if mode=='pilot':config.update(initial_warmup_seconds=5,warmup_seconds=3,capture_seconds=6)
 (OUT/'run_config.json').write_text(json.dumps(config),encoding='utf-8');print('Next run mode:',mode)
