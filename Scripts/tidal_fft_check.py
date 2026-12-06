"""Independent CPU-vs-GPU validation plus PIE hybrid-ocean acceptance."""
import unreal,os,json,traceback,math,importlib
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None

def compare(world,t,speed):
 import tidal_fft_math as ref
 records=[]
 for cfg in ref.CASCADES:
  seed,scale,_=ref.spectrum(cfg);expected=ref.ifft2(ref.evolve(seed,cfg['length'],t,speed));data=unreal.RenderingLibrary.read_render_target_raw(world,unreal.load_asset(ROOT+'/Materials/RT_FFT'+cfg['name']+'A'),normalize=False)
  errors=[abs(c.r-v.real) for c,v in zip(data,expected)];records.append(dict(name=cfg['name'],max_error_cm=max(errors),rms_error_cm=math.sqrt(sum(e*e for e in errors)/len(errors)),max_imaginary_cm=max(abs(c.g) for c in data),rms_height_cm=math.sqrt(sum(c.r*c.r for c in data)/len(data)),cpu_rms_cm=math.sqrt(sum(v.real*v.real for v in expected)/len(expected)),minimum_height_cm=min(c.r for c in data),maximum_height_cm=max(c.r for c in data)))
 return records

def validate_editor():
 import tidal_fft
 c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/FFTReview');os.makedirs(folder,exist_ok=True)
 unreal.MaterialLibrary.set_scalar_parameter_value(world,c,'WaveRuntimeClock',1);unreal.MaterialLibrary.set_scalar_parameter_value(world,c,'WaveTime',3.7);unreal.MaterialLibrary.set_scalar_parameter_value(world,c,'WaveSpeedScale',1)
 try:
  importlib.reload(tidal_fft);tidal_fft.build(c)
  records=compare(world,3.7,1);report=dict(status='complete',records=records,passed=all(r['max_error_cm']<.05 and r['max_imaginary_cm']<.02 for r in records))
 except Exception:report=dict(status='error',error=traceback.format_exc());unreal.log_error(report['error'])
 finally:unreal.MaterialLibrary.set_scalar_parameter_value(world,c,'WaveRuntimeClock',0)
 with open(os.path.join(folder,'gpu_fft_reference.json'),'w') as f:json.dump(report,f,indent=2)
 unreal.log('TIDAL_FFT_REFERENCE '+str(report))

def build_probe():
 import tidal_waves,tidal_interaction
 from tidal_water import material,node,custom,output
 from tidal_contact import wave_inputs,sampler_hlsl
 from tidal_foam import cp
 rt=unreal.load_asset(ROOT+'/Materials/RT_FFTProbe')
 if not rt:rt=unreal.AssetToolsHelpers.get_asset_tools().create_asset('RT_FFTProbe',ROOT+'/Materials',unreal.TextureRenderTarget2D,unreal.TextureRenderTargetFactoryNew())
 rt.set_editor_property('render_target_format',unreal.TextureRenderTargetFormat.RTF_RGBA32F);unreal.RenderingLibrary.resize_render_target2d(rt,192,96);unreal.EditorAssetLibrary.save_loaded_asset(rt)
 c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');m=material('M_FFTProbe');m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
 uv=node(m,unreal.MaterialExpressionTextureCoordinate);args=wave_inputs(m,c,tidal_waves.wave_time_node(m,c));args.update(UV=uv,Domain=cp(m,c,'FoamDomain'))
 tail=tidal_interaction.EXTRA;zero=tail.replace(',FFTStrength,',',0,')
 code=sampler_hlsl()+"float2 xy=Domain.xy+(UV*2-1)*Domain.zw;float4 full=surface.Sample(xy,T,Amp,Speed,Sharp"+tail+");float4 base=surface.Sample(xy,T,Amp,Speed,Sharp"+zero+");return float3(full.x+512,full.x-base.x+128,full.w+512);"
 color=custom(m,code,args,3);output(color,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)

class Review:
 def __init__(self):
  self.a=None;self.busy=False;self.stage=0;self.shots=[];self.samples=[];self.checks={};self.field=None
  self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/FFTReview');os.makedirs(self.folder,exist_ok=True);self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
 def save(self,status,error=None):
  with open(os.path.join(self.folder,'ue_fft_report.json'),'w') as f:json.dump(dict(status=status,checks=self.checks,samples=self.samples,screenshots=self.shots,error=error),f,indent=2)
 def set(self,**values):
  for k,v in values.items():self.a.set_editor_property(k,v,unreal.PropertyAccessChangeNotifyMode.NEVER)
 def pose(self,loc,rot,fov=65):
  self.camera.set_actor_location(unreal.Vector(*loc),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=0),False);self.camera.camera_component.set_field_of_view(fov)
 def shot(self,name):
  unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera);self.shots.append(name)
 def probe(self,label):
  unreal.GameplayStatics.set_game_paused(self.world,True)
  try:
   rt=unreal.load_asset(ROOT+'/Materials/RT_FFTProbe');unreal.RenderingLibrary.draw_material_to_render_target(self.world,rt,unreal.load_asset(ROOT+'/Materials/M_FFTProbe'));data=unreal.RenderingLibrary.read_render_target_raw(self.world,rt,normalize=False)
   sample=dict(label=label,max_fft_contribution_cm=max(abs(c.g-128) for c in data),max_total_height_cm=max(abs(c.r-512) for c in data));self.samples.append(sample)
   if label=='off':self.checks['strength_zero_restores_previous_waves']=sample['max_fft_contribution_cm']<.01
   if label=='hybrid':self.checks['fft_contributes_to_shared_height']=sample['max_fft_contribution_cm']>.5 and sample['max_fft_contribution_cm']<150
   if label=='flat':self.checks['zero_amplitude_remains_flat']=sample['max_total_height_cm']<.01
  finally:unreal.GameplayStatics.set_game_paused(self.world,False)
 def gpu(self):
  unreal.GameplayStatics.set_game_paused(self.world,True)
  try:
   stamp=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'FFTStamp');speed=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'WaveSpeedScale');records=compare(self.world,stamp,speed)
   self.samples.append(dict(label='gpu_cpu_reference',stamp=stamp,records=records));self.checks['gpu_matches_independent_cpu_ifft']=all(r['max_error_cm']<.05 for r in records);self.checks['hermitian_result_is_real']=all(r['max_imaginary_cm']<.02 for r in records);self.checks['signed_heights_preserved']=all(r['minimum_height_cm']<-.5 and r['maximum_height_cm']>.5 for r in records)
  finally:unreal.GameplayStatics.set_game_paused(self.world,False)
 def motion(self):
  data=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_FFTLongA'),normalize=False);field=[c.r for c in data]
  if self.field is None:self.field=field
  else:
   delta=math.sqrt(sum((a-b)**2 for a,b in zip(field,self.field))/len(field));self.samples.append(dict(label='evolution',rms_change_cm=delta));self.checks['spectrum_evolves_over_time']=delta>.5
 def history(self):
  foam=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_FoamB'),normalize=False);wet=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_WetAtlasB'),normalize=False)
  self.checks['foam_history_updates']=sum(c.r>.01 for c in foam)>100;self.checks['wet_history_updates']=sum(c.r>1 and c.b>.001 for c in wet)>100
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
   actors=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))
   if not actors:return
   self.a=actors[0];self.c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.camera=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.CameraActor)[0];unreal.GameplayStatics.get_player_controller(self.world,0).set_view_target_with_blend(self.camera,0)
   self.set(FFTStrength=0,FFTNearBlend=.25,TideHeight=-140,AutoTide=False);self.pose((-2500,-2400,330),(-9,55),70)
  clock=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'WetClock')
  actions=[(3,lambda:(self.shot('01_GerstnerBaseline'),self.probe('off'),self.set(FFTStrength=1))),
   (7,lambda:(self.shot('02_HybridNearshore'),self.probe('hybrid'),self.gpu(),self.motion())),
   (8,lambda:self.pose((1800,-4500,200),(-2,0),75)),
   (11,lambda:self.shot('03_OffshoreFFT')),
   (15,lambda:(self.shot('04_OffshoreLater'),self.motion())),
   (16,lambda:self.set(WaveAmplitudeScale=0)),
   (18,lambda:(self.probe('flat'),self.set(WaveAmplitudeScale=1,TideHeight=100),self.pose((-2500,-2400,330),(-9,55),70))),
   (22,lambda:(self.shot('05_HighTideHybrid'),self.history(),self.set(TideHeight=-140))),
   (27,lambda:self.shot('06_RetreatedHybrid')),
   (28,lambda:self.pose((-6500,-9000,1800),(-8,45),60)),
   (31,lambda:self.shot('07_FinalHybridOverview'))]
  if self.stage<len(actions) and clock>=actions[self.stage][0]:actions[self.stage][1]();self.stage+=1;self.save('running')
  if self.stage==len(actions) and clock>=32:unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_FFT_REVIEW_COMPLETE')

def defer(mode='editor'):
 global HANDLE
 def tick(dt):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  if mode=='editor':validate_editor()
  else:build_probe();RUNNER=Review()
 HANDLE=unreal.register_slate_post_tick_callback(tick)
