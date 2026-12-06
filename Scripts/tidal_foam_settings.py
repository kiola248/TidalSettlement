"""Editable shore foam controls; preserve clear water and offshore LOD."""
import unreal,json,os,traceback,re
ROOT='/Game/TidalSettlement';HANDLE=None
DEFAULTS=dict(FoamEnabled=1.,FoamPulseSpeed=1.,FoamPulseAmount=.45,FoamBubbleScale=.8)

def patch(m,c):
 from tidal_foam import cp
 from tidal_water import wire
 count=0
 for e in unreal.MaterialEditingLibrary.get_material_expressions(m):
  if not isinstance(e,unreal.MaterialExpressionCustom):continue
  code=e.get_editor_property('code'); names=[]
  if 'float wobble=sin(P.x*.031+T*1.7)' in code and 'FoamPulseSpeed' not in code:
   names=['FoamPulseSpeed','FoamPulseAmount','FoamBubbleScale']
   code=code.replace('float wobble=', 'T*=clamp(FoamPulseSpeed,.05,4);\nfloat wobble=')
   code=code.replace('P.xy*.045+','P.xy*(.045*clamp(FoamBubbleScale,.2,4))+')
   code=code.replace('float pulse=.68+.32*sin(', 'float pulse=1-saturate(FoamPulseAmount)+saturate(FoamPulseAmount)*(.5+.5*sin(')
   code=code.replace('sin(P.x*.025+P.y*.018));','sin(P.x*.025+P.y*.018)));')
  if 'return saturate(max(Contact,(floating+crest)*saturate(Strength)));' in code:
   names=['FoamEnabled'];code=code.replace('return saturate(max(Contact,(floating+crest)*saturate(Strength)));','return saturate(max(Contact,(floating+crest)*saturate(Strength)))*saturate(FoamEnabled);')
  if 'float wobble=' in code and 'FoamPulseSpeed' in code:
   names=['FoamPulseSpeed','FoamPulseAmount','FoamBubbleScale']
   code=re.sub(r'(T\*=clamp\(FoamPulseSpeed,\.05,4\);\s*)+', 'T*=clamp(FoamPulseSpeed,.05,4);\n',code)
  if 'saturate(FoamEnabled)' in code:names=['FoamEnabled']
  if names:
   inputs=[];seen=set()
   for item in e.get_editor_property('inputs'):
    key=str(item.get_editor_property('input_name'))
    if key not in seen:inputs.append(item);seen.add(key)
   for name in names:
    if name not in seen:
     v=unreal.CustomInput();v.set_editor_property('input_name',name);inputs.append(v)
   e.set_editor_property('inputs',inputs);e.set_editor_property('code',code)
   for name in names:wire(cp(m,c,name),e,name)
   count+=1
 if count:unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
 return count

def defer():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  folder=os.path.join(unreal.Paths.project_dir(),'Saved/FoamSettings');os.makedirs(folder,exist_ok=True)
  try:
   from tidal_foam import scalar_defaults
   c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');scalar_defaults(c,DEFAULTS);unreal.EditorAssetLibrary.save_loaded_asset(c)
   result={name:patch(unreal.load_asset(ROOT+'/Materials/'+name),c) for name in ['M_TidalSea','M_TidalSea_FarLOD']}
   with open(os.path.join(folder,'build.json'),'w') as f:json.dump(dict(complete=True,patched=result,defaults=DEFAULTS),f,indent=2)
  except Exception:
   with open(os.path.join(folder,'error.txt'),'w') as f:f.write(traceback.format_exc())
 HANDLE=unreal.register_slate_post_tick_callback(tick)

