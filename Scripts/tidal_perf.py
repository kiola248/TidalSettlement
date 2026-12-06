"""CSV/GPU baseline with native Blueprint dispatch gates and paired controls.
No readback, screenshot, or material compilation is performed during a timed capture.
"""
import unreal,os,json,time,traceback
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
class Baseline:
 def __init__(self):
  self.a=None;self.busy=False;self.case_index=-1;self.phase='armed';self.started=time.perf_counter();self.records=[];self.cvars={};self.capturing=False;self.profile_index=0
  self.folder=unreal.Paths.convert_relative_path_to_full(os.path.join(unreal.Paths.project_dir(),'Saved/PerformanceBaseline'));os.makedirs(self.folder,exist_ok=True)
  cfg=os.path.join(self.folder,'run_config.json');self.config=json.load(open(cfg)) if os.path.exists(cfg) else {'mode':'pilot'}
  self.mode=self.config.get('mode','pilot');self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
 def save(self,status,error=None):
  value=dict(status=status,mode=self.mode,phase=self.phase,case_index=self.case_index,records=self.records,original_cvars=self.cvars,config=self.config,error=error)
  with open(os.path.join(self.folder,'run_'+self.mode+'.json'),'w') as f:json.dump(value,f,indent=2)
 def cmd(self,text):unreal.SystemLibrary.execute_console_command(self.world,text)
 def set(self,**values):
  for k,v in values.items():self.a.set_editor_property(k,v,unreal.PropertyAccessChangeNotifyMode.NEVER)
 def pose(self,name):
  loc,rot,fov={'overview':((-6500,-9000,1800),(-8,45),60),'near':((-2500,-2400,330),(-9,55),70)}[name]
  self.camera.set_actor_location(unreal.Vector(*loc),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=0),False);self.camera.camera_component.set_field_of_view(fov)
 def reset_flags(self):
  self.set(PerfSkipFFT=False,PerfSkipFoam=False,PerfSkipWet=False);self.a.static_mesh_component.set_visibility(True,True)
 def close(self,status='complete',error=None):
  if self.capturing:self.cmd('csvprofile stop');self.capturing=False
  if self.mode in ['main','pilot']:self.cmd('Trace.Stop')
  if self.a:
   self.reset_flags()
   for name,value in self.cvars.items():self.cmd(name+' '+str(value))
   unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_viewport_realtime(True)
  unreal.unregister_slate_post_tick_callback(self.handle);self.phase='finished';self.save(status,error);unreal.log('TIDAL_PERF_FINISHED '+self.mode+' '+status)
 def begin_case(self):
  self.case_index+=1
  if self.case_index>=len(self.cases):self.close();return
  camera,variant=self.cases[self.case_index];self.reset_flags();self.pose(camera);self.set(TideHeight=-140,WetHistoryHeight=-140,AutoTide=False)
  if variant=='no_fft':self.set(PerfSkipFFT=True)
  if variant=='no_foam':self.set(PerfSkipFoam=True)
  if variant=='no_wet':self.set(PerfSkipWet=True)
  if variant=='no_water':self.a.static_mesh_component.set_visibility(False,True)
  self.case_name='tidal_'+self.mode+'_%02d_%s_%s'%(self.case_index,camera,variant)
  self.record=dict(name=self.case_name,camera=camera,variant=variant,warmup_seconds=self.config.get('warmup_seconds',5),capture_seconds=self.config.get('capture_seconds',8),viewport_size=list(unreal.GameplayStatics.get_player_controller(self.world,0).get_viewport_size()))
  self.phase='warming';self.phase_start=time.perf_counter();self.records.append(self.record);self.save('running');unreal.log('TIDAL_PERF_CASE '+self.case_name)
 def start_capture(self):
  self.cmd('csvprofile startfile='+self.case_name);self.cmd('csvprofile start');self.capturing=True;self.phase='capturing';self.phase_start=time.perf_counter();self.record['capture_start_wall']=self.phase_start
  self.record['fft_stamp_start']=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'FFTStamp');self.save('running')
 def profile_step(self,now):
  if self.profile_index>=8:self.close();return
  if now-self.phase_start<1.3:return
  unreal.log('TIDAL_GPU_PROFILE_REQUEST '+self.config.get('profile_camera','overview')+' '+str(self.profile_index));self.cmd('ProfileGPU');self.profile_index+=1;self.phase_start=now;self.save('running')
 def tick(self,delta):
  if self.busy:return
  self.busy=True
  try:self.step()
  except Exception:
   self.close('error',traceback.format_exc());unreal.log_error(traceback.format_exc())
  finally:self.busy=False
 def step(self):
  self.world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not self.world:return
  now=time.perf_counter()
  if self.a is None:
   actors=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))
   if not actors:return
   self.a=actors[0];self.c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.camera=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.CameraActor)[0]
   unreal.GameplayStatics.get_player_controller(self.world,0).set_view_target_with_blend(self.camera,0)
   settings={'r.VSync':0,'r.VSyncEditor':0,'t.MaxFPS':240,'t.IdleWhenNotForeground':0,'Slate.bAllowThrottling':0,'Slate.AllowSlateToSleep':0,'r.ScreenPercentage':100,'r.DynamicRes.OperationMode':0,'r.GPUCsvStatsEnabled':1,'csv.CompressionMode':0,'r.ProfileGPU.ShowUI':0}
   if self.mode in ['profile','diagnostic']:settings.update({'r.ProfileGPU.TableFormatting':0,'r.ProfileGPU.ThresholdPercent':0,'r.ProfileGPU.ShowLeafEvents':1})
   for key,value in settings.items():self.cvars[key]=unreal.SystemLibrary.get_console_variable_float_value(key);self.cmd(key+' '+str(value))
   unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_viewport_realtime(True)
   self.environment={key:unreal.SystemLibrary.get_console_variable_float_value(key) for key in ['r.VSync','r.VSyncEditor','t.MaxFPS','r.ScreenPercentage','r.DynamicRes.OperationMode','r.AntiAliasingMethod','sg.ViewDistanceQuality','sg.ShadowQuality','sg.EffectsQuality','sg.PostProcessQuality','sg.ReflectionQuality','sg.ShadingQuality']}
   with open(os.path.join(self.folder,'environment.json'),'w') as f:json.dump(dict(cvars=self.environment,resolution=list(unreal.GameplayStatics.get_player_controller(self.world,0).get_viewport_size()),atlas_interval=self.a.get_editor_property('AtlasUpdateInterval'),note='UE Editor PIE, profiler overhead included; editor viewport realtime retained to prevent editor idle-frame throttling; no GPU readbacks during timed captures.'),f,indent=2)
   if self.mode=='diagnostic':
    self.reset_flags();self.pose('overview');self.cmd('Trace.File '+self.config.get('trace_path','C:/Users/tiany/AppData/Local/Temp/TidalPerfBaseline/diagnostic.utrace')+' cpu,gpu,frame,bookmark');self.phase='trace';self.phase_start=now;self.save('running');return
   if self.mode in ['main','pilot']:self.cmd('Trace.File C:/Users/tiany/AppData/Local/Temp/TidalPerfBaseline/'+self.mode+'.utrace gpu,frame,bookmark')
   if self.mode=='pilot':self.cases=[('overview','full')]
   elif self.mode=='profile':
    self.pose(self.config.get('profile_camera','overview'));self.reset_flags();self.phase='profiles';self.phase_start=now;self.save('running');return
   else:
    sequence=['full','no_fft','full','no_foam','full','no_wet','full','no_water','full']
    self.cases=[(camera,v) for camera in self.config.get('cameras',['overview','near']) for v in sequence]
   self.phase='initial_warmup';self.phase_start=now;return
  if self.phase=='trace':
   if now-self.phase_start>6:self.cmd('Trace.Stop');self.close()
   return
  if self.phase=='profiles':self.profile_step(now);return
  if self.phase=='initial_warmup':
   if now-self.phase_start>=self.config.get('initial_warmup_seconds',15):self.begin_case()
  elif self.phase=='warming':
   if now-self.phase_start>=self.record['warmup_seconds']:self.start_capture()
  elif self.phase=='capturing':
   if now-self.phase_start>=self.record['capture_seconds']:
    self.cmd('csvprofile stop');self.capturing=False;self.record['capture_end_wall']=now;self.record['fft_stamp_end']=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'FFTStamp');self.record['finished']=True;self.phase='flushing';self.phase_start=now;self.save('running')
  elif self.phase=='flushing':
   if now-self.phase_start>1.2:self.begin_case()

def defer():
 global HANDLE
 def tick(delta):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=Baseline()
 HANDLE=unreal.register_slate_post_tick_callback(tick)
