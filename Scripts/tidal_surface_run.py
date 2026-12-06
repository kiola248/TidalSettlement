"""Paired render-only water diagnostics; screenshots occur outside timed regions."""
import unreal,time,json,os,traceback
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
class Review:
 def __init__(s):
  s.folder=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization');s.a=None;s.busy=False;s.phase='armed';s.records=[];s.shots=[];s.cvars={};s.capturing=False;s.index=-1;s.config=json.load(open(os.path.join(s.folder,'run_config.json'),encoding='utf-8-sig'));s.handle=unreal.register_slate_post_tick_callback(s.tick);s.save('armed')
 def save(s,status,error=None):
  with open(os.path.join(s.folder,'run_'+s.config.get('name','decompose')+'.json'),'w') as f:json.dump(dict(status=status,phase=s.phase,index=s.index,records=s.records,shots=s.shots,original_cvars=s.cvars,config=s.config,error=error),f,indent=2)
 def cmd(s,text):unreal.SystemLibrary.execute_console_command(s.world,text)
 def pose(s,name):
  loc,rot,fov={'overview':((-6500,-9000,1800),(-8,45),60),'near':((-2500,-2400,330),(-9,55),70),'shore':((-2800,-1600,180),(-8,35),70)}[name]
  s.camera.set_actor_location(unreal.Vector(*loc),False,True);s.camera.set_actor_rotation(unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=0),False);s.camera.camera_component.set_field_of_view(fov)
 def variant(s,name):
  if name in ['split_baseline','shading_lod']:
   info=json.load(open(os.path.join(s.folder,'shading_lod.json')));s.a.static_mesh_component.set_static_mesh(unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_ShadingLOD'))
   for index in [info['near_index'],info['far_index']]:s.a.static_mesh_component.set_material(index,unreal.load_asset(ROOT+'/Materials/MI_TidalSea_'+('FarLOD' if name=='shading_lod' and index==info['far_index'] else 'Optics')))
   return
  mat={'baseline':'Optics','no_reflection':'NoReflection','cheap_pixels':'CheapPixels','grid':'Optics','opt_material':'Optimized','combined':'Optimized','culled':'Culled','culled_grid':'Culled'}[name]
  s.a.static_mesh_component.set_material(0,unreal.load_asset(ROOT+'/Materials/MI_TidalSea_'+mat));s.a.static_mesh_component.set_static_mesh(unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_'+('Graded' if name in ['grid','combined','culled_grid'] else 'Horizon')))
 def close(s,status='complete',error=None):
  if s.capturing:s.cmd('csvprofile stop');s.capturing=False
  if s.a:
   unreal.GameplayStatics.set_game_paused(s.world,False);s.variant('baseline');s.cmd('Trace.Stop')
   if hasattr(s,'old_pause_camera'):unreal.GameplayStatics.get_player_controller(s.world,0).set_editor_property('should_perform_full_tick_when_paused',s.old_pause_camera)
   for name,value in s.cvars.items():s.cmd(name+' '+str(value))
  unreal.unregister_slate_post_tick_callback(s.handle);s.phase='finished';s.save(status,error);unreal.log('TIDAL_SURFACE_RUN_FINISHED '+status)
 def next_case(s):
  s.index+=1
  if s.index>=len(s.cases):
   if s.config.get('screenshots',False):s.begin_visual();return
   s.close();return
  camera,variant=s.cases[s.index];s.variant(variant);s.pose(camera);s.phase='warming';s.start=time.perf_counter();s.record=dict(name='surface_'+s.config.get('name','decompose')+'_%02d_%s_%s'%(s.index,camera,variant),camera=camera,variant=variant,viewport=list(unreal.GameplayStatics.get_player_controller(s.world,0).get_viewport_size()));s.records.append(s.record);s.save('running')
 def begin_visual(s):
  controller=unreal.GameplayStatics.get_player_controller(s.world,0);s.old_pause_camera=controller.get_editor_property('should_perform_full_tick_when_paused');controller.set_editor_property('should_perform_full_tick_when_paused',True)
  s.visuals=[(tide,view,v) for tide in [-140,140] for view in ['overview','near','shore'] for v in ['baseline','baseline_repeat',s.config.get('visual_variant','combined')]];s.vi=-1;s.last_tide=None;s.cmd('Trace.Stop');s.next_visual()
 def next_visual(s):
  s.vi+=1
  if s.vi>=len(s.visuals):s.close();return
  tide,view,v=s.visuals[s.vi];s.pose(view)
  if tide!=s.last_tide:
   unreal.GameplayStatics.set_game_paused(s.world,False)
   for k in ['TideHeight','WetHistoryHeight']:s.a.set_editor_property(k,tide,unreal.PropertyAccessChangeNotifyMode.NEVER)
   s.last_tide=tide;s.phase='visual_tide';s.start=time.perf_counter();return
  s.arm_shot()
 def arm_shot(s):
  tide,view,v=s.visuals[s.vi];unreal.GameplayStatics.set_game_paused(s.world,True);s.variant('baseline' if v=='baseline_repeat' else v);s.phase='visual_warm';s.start=time.perf_counter()
 def tick(s,dt):
  if s.busy:return
  s.busy=True
  try:s.step()
  except Exception:s.close('error',traceback.format_exc());unreal.log_error(traceback.format_exc())
  finally:s.busy=False
 def step(s):
  s.world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not s.world:return
  now=time.perf_counter()
  if s.a is None:
   actors=unreal.GameplayStatics.get_all_actors_of_class(s.world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))
   if not actors:return
   s.a=actors[0];s.camera=unreal.GameplayStatics.get_all_actors_of_class(s.world,unreal.CameraActor)[0];unreal.GameplayStatics.get_player_controller(s.world,0).set_view_target_with_blend(s.camera,0);s.c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
   for k,v in dict(TideHeight=-140,WetHistoryHeight=-140,AutoTide=False).items():s.a.set_editor_property(k,v,unreal.PropertyAccessChangeNotifyMode.NEVER)
   settings={'r.VSync':0,'r.VSyncEditor':0,'t.MaxFPS':240,'t.IdleWhenNotForeground':0,'Slate.bAllowThrottling':0,'Slate.AllowSlateToSleep':0,'r.ScreenPercentage':100,'r.DynamicRes.OperationMode':0,'r.GPUCsvStatsEnabled':1,'csv.CompressionMode':0}
   for k,v in settings.items():s.cvars[k]=unreal.SystemLibrary.get_console_variable_float_value(k);s.cmd(k+' '+str(v))
   unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_viewport_realtime(True);s.cmd('Trace.File C:/Users/tiany/AppData/Local/Temp/TidalPerfBaseline/surface_'+s.config.get('name','decompose')+'.utrace gpu,frame,bookmark')
   seq=s.config.get('sequence',['baseline','no_reflection','baseline','cheap_pixels','baseline','grid','baseline','opt_material','baseline','combined','baseline']);s.cases=[(cam,v) for cam in s.config.get('cameras',['overview','near']) for v in seq];s.variant('baseline');s.pose('overview');s.phase='initial';s.start=now;s.save('running');return
  elapsed=now-s.start
  if s.phase=='initial' and elapsed>8:s.next_case()
  elif s.phase=='warming' and elapsed>s.config.get('warmup_seconds',3):
   s.cmd('csvprofile startfile='+s.record['name']);s.cmd('csvprofile start');s.capturing=True;s.phase='capturing';s.start=now;s.record['start']=now;s.save('running')
  elif s.phase=='capturing' and elapsed>s.config.get('capture_seconds',6):
   s.cmd('csvprofile stop');s.capturing=False;s.record.update(end=now,finished=True);s.phase='flushing';s.start=now;s.save('running')
  elif s.phase=='flushing' and elapsed>1.2:s.next_case()
  elif s.phase=='visual_tide' and elapsed>4:s.arm_shot()
  elif s.phase=='visual_warm' and elapsed>1.5:
   tide,view,v=s.visuals[s.vi];name='visual_'+s.config.get('name','decompose')+'_'+str(tide)+'_'+view+'_'+v+'.png';s.cmd('HighResShot 1280x720 filename="'+os.path.join(s.folder,name)+'"');s.shots.append(dict(file=name,tide=tide,camera=view,variant=v,wave_time=unreal.MaterialLibrary.get_scalar_parameter_value(s.world,s.c,'WaveTime'),fft_stamp=unreal.MaterialLibrary.get_scalar_parameter_value(s.world,s.c,'FFTStamp')));s.phase='visual_save';s.start=now;s.save('running')
  elif s.phase=='visual_save' and elapsed>1.2:s.next_visual()

def defer():
 global HANDLE
 def tick(dt):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=Review()
 HANDLE=unreal.register_slate_post_tick_callback(tick)
