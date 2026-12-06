"""PIE review: calibrated water, deep/shallow appearance, low horizons, tide regression."""
import unreal,os,json,traceback,math
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
class Review:
 def __init__(self):
  self.a=None;self.stage=0;self.busy=False;self.shots=[];self.samples=[];self.checks={};self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/OpticsReview');os.makedirs(self.folder,exist_ok=True);self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
 def save(self,status,error=None):
  with open(os.path.join(self.folder,'optics_report.json'),'w') as f:json.dump(dict(status=status,checks=self.checks,samples=self.samples,screenshots=self.shots,error=error),f,indent=2)
 def pose(self,loc,rot,fov=65):
  self.camera.set_actor_location(unreal.Vector(*loc),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=0),False);self.camera.camera_component.set_field_of_view(fov)
 def shot(self,name):
  unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera);self.shots.append(name)
 def set(self,**values):
  for k,v in values.items():self.a.set_editor_property(k,v,unreal.PropertyAccessChangeNotifyMode.NEVER)
 def inspect(self):
  actors=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.Actor);by={a.get_actor_label():a for a in actors};comp=self.a.static_mesh_component;extent=comp.static_mesh.get_bounds().box_extent
  self.checks['horizon_mesh_20km']=extent.x>=1000000 and extent.y>=1000000
  self.checks['optics_material_assigned']='MI_TidalSea_Optics' in comp.get_material(0).get_path_name()
  self.checks['water_remains_noncolliding']=str(comp.get_collision_profile_name())=='NoCollision'
  sun=by['Tidal Sun'].light_component;sky=by['Tidal Sky Light'].light_component;pp=by['Tidal Daylight Exposure'].get_editor_property('settings')
  self.checks['sun_drives_atmosphere']=sun.get_editor_property('atmosphere_sun_light')
  self.checks['sky_reflection_realtime']=sky.get_editor_property('real_time_capture')
  self.checks['stable_manual_exposure']=pp.get_editor_property('auto_exposure_method')==unreal.AutoExposureMethod.AEM_MANUAL
  self.checks['smooth_seabed_present']='Tidal Smooth Seabed' in by
  ground=by.get('Ground')
  self.checks['prototype_floor_hidden_with_collision']=ground is not None and not ground.static_mesh_component.is_visible() and str(ground.static_mesh_component.get_collision_profile_name())!='NoCollision'
  self.samples.append(dict(label='scene',mesh=comp.static_mesh.get_path_name(),sun_lux=sun.get_editor_property('intensity'),exposure_bias=pp.get_editor_property('auto_exposure_bias'),ground=ground.get_path_name() if ground else None))
  absorption=(.0035,.0011,.00045);scatter=(.00018,.00065,.00085)
  self.samples.append(dict(label='analytic_reference_only',note='Beer-Lambert attenuation reference; not measured framebuffer color.',transmittance={str(d):[math.exp(-(a+b)*d) for a,b in zip(absorption,scatter)] for d in [50,200,1000]}))
 def state(self,label):
  foam=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_FoamB'),normalize=False)
  wet=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_WetAtlasB'),normalize=False)
  count=sum(c.r>.01 for c in foam);wetcount=sum(c.r>1 and c.b>.001 for c in wet)
  self.samples.append(dict(label=label,tide=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'TideHeight'),foam_pixels=count,wet_pixels=wetcount))
  self.checks['foam_updates_'+label]=count>50;self.checks['wet_history_updates_'+label]=wetcount>50
 def tick(self,dt):
  if self.busy:return
  self.busy=True
  try:self.step()
  except Exception:
   unreal.unregister_slate_post_tick_callback(self.handle);self.save('error',traceback.format_exc());unreal.log_error(traceback.format_exc())
  finally:self.busy=False
 def step(self):
  self.world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not self.world:return
  if self.a is None:
   water=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))
   if not water:return
   self.a=water[0];self.c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.camera=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.CameraActor)[0];unreal.GameplayStatics.get_player_controller(self.world,0).set_view_target_with_blend(self.camera,0)
   self.set(TideHeight=-140,AutoTide=False);self.pose((-2500,-2400,330),(-9,55),70);self.inspect()
  clock=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'WetClock')
  actions=[(3,lambda:(self.shot('01_NearWaterLowTide'),self.state('low'))),
   (4,lambda:self.pose((-6500,-9000,1800),(-8,45),60)),
   (6,lambda:self.shot('02_ShallowToDeepOverview')),
   (7,lambda:self.pose((1800,-6000,220),(0,-90),75)),
   (9,lambda:self.shot('03_SeaLevelHorizonSouth')),
   (10,lambda:self.pose((-5000,0,300),(0,180),75)),
   (12,lambda:self.shot('04_SeaLevelHorizonWest')),
   (13,lambda:(self.set(TideHeight=100),self.pose((-2500,-2400,330),(-9,55),70))),
   (16,lambda:(self.shot('05_HighTideOptics'),self.state('high'))),
   (17,lambda:self.set(TideHeight=-140)),
   (21,lambda:self.shot('06_RetreatedWetFoam')),
   (22,lambda:self.pose((-6500,-9000,1800),(-8,45),60)),
   (25,lambda:self.shot('07_FinalOverview'))]
  if self.stage<len(actions) and clock>=actions[self.stage][0]:actions[self.stage][1]();self.stage+=1;self.save('running')
  if self.stage==len(actions) and clock>=26:unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_OPTICS_REVIEW_COMPLETE')
def defer():
 global HANDLE
 def tick(dt):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=Review()
 HANDLE=unreal.register_slate_post_tick_callback(tick)
