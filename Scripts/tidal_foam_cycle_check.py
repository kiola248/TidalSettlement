import json, os, unreal
ROOT='/Game/TidalSettlement'
FOLDER=os.path.join(unreal.Paths.project_dir(),'Saved/TideFoamCycle')
HANDLE=None
class Review:
 def __init__(self):
  self.actor=None
  self.samples=[]
  self.index=0
 def tick(self, dt):
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if self.actor is None:
   self.actor=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))[0]
   mode=unreal.PropertyAccessChangeNotifyMode.NEVER
   for k,v in dict(AutoTide=True).items():self.actor.set_editor_property(k,v,mode)
   camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
   camera.set_actor_location(unreal.Vector(-2800,-1600,410),False,True)
   camera.set_actor_rotation(unreal.Rotator(pitch=-24,yaw=35,roll=0),False)
   unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(camera,0)
   return
  elapsed=self.actor.get_editor_property('TideClock')
  targets=[self.actor.get_editor_property('CycleSeconds')*f for f in [.02,.25,.49,.52,.75,.98]]
  if elapsed<targets[self.index]:return
  c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
  name=['01_low','02_rising','03_high','04_ebb_start','05_ebb','06_low_return'][self.index]
  sample=dict(frame=name,seconds=elapsed,tide=self.actor.get_editor_property('TideHeight'))
  for k in ['FoamStrength','FoamWidth','FoamLifetime']:sample[k]=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,k)
  self.samples.append(sample)
  unreal.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+os.path.join(FOLDER,name+'.png')+'"')
  self.index+=1
  with open(os.path.join(FOLDER,'review.json'),'w') as f:json.dump(self.samples,f,indent=2)
  if self.index==len(targets):unreal.unregister_slate_post_tick_callback(HANDLE)
def defer():
 global HANDLE
 review=Review()
 HANDLE=unreal.register_slate_post_tick_callback(review.tick)


