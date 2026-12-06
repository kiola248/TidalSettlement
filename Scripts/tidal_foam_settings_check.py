import unreal,os,json,traceback
import tidal_transparency as base
from tidal_foam_settings import DEFAULTS
HANDLE=None;RUNNER=None
class Review(base.Review):
 def __init__(s):
  super().__init__();s.folder=os.path.join(unreal.Paths.project_dir(),'Saved/FoamSettings');s.save('armed')
 def next(s):
  s.cases=[(140,'shore','off'),(140,'shore','slow'),(140,'shore','fast'),(140,'shore','after'),(-140,'depth','after')]
  super().next()
 def materials(s,before):
  if not hasattr(s,'initial_mesh'):
   comp=s.a.static_mesh_component
   s.initial_mesh=dict(mesh=str(comp.static_mesh),materials=[str(comp.get_material(i)) for i in range(comp.get_num_materials())],location=str(s.a.get_actor_location()),scale=str(s.a.get_actor_scale3d()))
   with open(os.path.join(s.folder,'initial_water.json'),'w') as f:json.dump(s.initial_mesh,f,indent=2)
  base.Review.materials(s,False)
  c=unreal.load_asset(base.ROOT+'/Materials/MPC_TidalState');v=dict(DEFAULTS)
  if s.index<len(s.cases):
   version=s.cases[s.index][2]
   if version=='off':v['FoamEnabled']=0
   if version=='slow':v['FoamPulseSpeed']=.3;v['FoamPulseAmount']=.8
   if version=='fast':v['FoamPulseSpeed']=2.5;v['FoamPulseAmount']=.8
  for k,value in v.items():unreal.MaterialLibrary.set_scalar_parameter_value(s.world,c,k,value)
  if s.index<len(s.cases):
   s.last_values={k:unreal.MaterialLibrary.get_scalar_parameter_value(s.world,c,k) for k in v}
 def save(s,status,error=None):
  super().save(status,error)
  if hasattr(s,'last_values'):
   with open(os.path.join(s.folder,'last_runtime_values.json'),'w') as f:json.dump(s.last_values,f,indent=2)

def defer():
 global HANDLE,RUNNER
 def tick(dt):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=Review()
 HANDLE=unreal.register_slate_post_tick_callback(tick)

