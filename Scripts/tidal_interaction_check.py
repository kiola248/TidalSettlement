"""GPU checks and matched-phase PIE captures for local wall interaction."""
import unreal,os,json,traceback,math
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None

def build_probe():
 from tidal_water import material,node,custom,output
 from tidal_contact import wave_inputs,sampler_hlsl
 from tidal_foam import cp
 from tidal_foam_motion import rt_asset
 import tidal_waves,tidal_interaction
 c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');rt=rt_asset('RT_InteractionProbe')
 rt.set_editor_property('render_target_format',unreal.TextureRenderTargetFormat.RTF_RGBA32F);unreal.RenderingLibrary.resize_render_target2d(rt,192,96)
 m=material('M_InteractionProbe');m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
 uv=node(m,unreal.MaterialExpressionTextureCoordinate);args=wave_inputs(m,c,tidal_waves.wave_time_node(m,c));args.update(UV=uv,Domain=cp(m,c,'FoamDomain'))
 tail=tidal_interaction.EXTRA
 code=sampler_hlsl()+"float2 xy=Domain.xy+(UV*2-1)*Domain.zw;float4 full=surface.Sample(xy,T,Amp,Speed,Sharp"+tail+");float4 base=surface.Sample(xy,T,Amp,Speed,Sharp,BoundaryMap,BoundaryMapSampler,BoundaryDomain,0,ReflectionRange,FFTLong,FFTLongSampler,FFTLongPrev,FFTLongPrevSampler,FFTShort,FFTShortSampler,FFTShortPrev,FFTShortPrevSampler,FFTStamp,FFTDelta,FFTStrength,FFTNearBlend);return float3(full.x+512,full.x-base.x+128,full.w+512);"
 v=custom(m,code,args,3);output(v,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m);unreal.EditorAssetLibrary.save_loaded_asset(rt)

class Check:
 def __init__(self):
  self.busy=False;self.a=None;self.stage=0;self.samples=[];self.shots=[];self.checks={};self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/InteractionReview');os.makedirs(self.folder,exist_ok=True);self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
 def set(self,**values):
  for k,v in values.items():self.a.set_editor_property(k,v,unreal.PropertyAccessChangeNotifyMode.NEVER)
 def save(self,status,error=None):
  with open(os.path.join(self.folder,'interaction_report.json'),'w') as f:json.dump(dict(status=status,checks=self.checks,samples=self.samples,screenshots=self.shots,error=error,method='Nearest-wall mirror waves plus obstacle-aware flow map; not a shallow-water solver.'),f,indent=2)
 def capture(self,name):
  unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera);self.shots.append(name)
 def measure(self,label):
  rt=unreal.load_asset(ROOT+'/Materials/RT_InteractionProbe');unreal.RenderingLibrary.draw_material_to_render_target(self.world,rt,unreal.load_asset(ROOT+'/Materials/M_InteractionProbe'))
  data=unreal.RenderingLibrary.read_render_target_raw(self.world,rt,normalize=False)
  ds=[c.g-128 for c in data];sample=dict(label=label,max_reflected_cm=max(abs(v) for v in ds),affected_pixels=sum(abs(v)>.1 for v in ds),max_height_cm=max(abs(c.r-512) for c in data));self.samples.append(sample)
  if label=='enabled':
   self.checks['reflected_geometry_present']=sample['max_reflected_cm']>.5 and sample['affected_pixels']>10
   self.checks['bounded_reflection']=sample['max_reflected_cm']<32
   self.checks['offshore_unchanged']=max(abs(ds[y*192+x]) for y in range(16) for x in range(30))<.01
  if label=='disabled':self.checks['zero_strength_disables_reflection']=sample['max_reflected_cm']<.01
  if label=='submerged':self.checks['submerged_walls_stop_reflecting']=sample['max_reflected_cm']<.01
  if label=='flat':self.checks['zero_wave_amplitude_is_flat']=sample['max_reflected_cm']<.01 and sample['max_height_cm']<.01
 def flow(self):
  b=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_BoundaryMap'),normalize=False);v=unreal.RenderingLibrary.read_render_target_raw(self.world,unreal.load_asset(ROOT+'/Materials/RT_FlowMap'),normalize=False)
  angle=math.radians(20);drift=[45*math.cos(angle),45*math.sin(angle)];near=[];interior=[];rows=[]
  for i,(wall,flow) in enumerate(zip(b,v)):
   dist=wall.r-2048;nx=(wall.g-.5)*2;ny=(wall.b-.5)*2;n=math.hypot(nx,ny);vx=flow.r-256;vy=flow.g-256
   if n>.8:
    nx/=n;ny/=n;incoming=drift[0]*nx+drift[1]*ny
    if 0<dist<40 and incoming<-10:near.append(vx*nx+vy*ny)
    if dist<-40:interior.append(math.hypot(vx,vy))
   if i%8==0 and (i//768)%8==0:rows.append([i%768,i//768,dist,nx,ny,vx,vy])
  self.checks['incoming_flow_diverted']=len(near)>20 and min(near)>-8
  self.checks['flow_stops_inside_solids']=len(interior)>20 and max(interior)<.5
  self.samples.append(dict(label='flow',nearwall_count=len(near),minimum_normal_velocity=min(near) if near else None,interior_count=len(interior),maximum_interior_speed=max(interior) if interior else None))
  with open(os.path.join(self.folder,'flow_samples.json'),'w') as f:json.dump(rows,f)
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
   self.a=actors[0];self.c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.camera=unreal.GameplayStatics.get_all_actors_of_class(self.world,unreal.CameraActor)[0]
   self.camera.set_actor_location(unreal.Vector(-2500,-2400,250),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=-8,yaw=55,roll=0),False);self.camera.camera_component.set_field_of_view(70);unreal.GameplayStatics.get_player_controller(self.world,0).set_view_target_with_blend(self.camera,0)
   self.set(ReflectionStrength=0,WaveSpeedScale=0,WaveStrength=0,AutoTide=False,TideHeight=-140)
  t=unreal.MaterialLibrary.get_scalar_parameter_value(self.world,self.c,'WetClock')
  actions=[(2,lambda:(self.capture('01_ReflectionOff'),self.measure('disabled'),self.set(ReflectionStrength=.4))),
   (5,lambda:(self.capture('02_ReflectionOn'),self.measure('enabled'),self.flow(),self.set(WaveSpeedScale=1,WaveStrength=.18))),
   (9,lambda:self.capture('03_ReflectionFlow')),
   (11,lambda:self.set(TideHeight=900)),
   (13,lambda:(self.measure('submerged'),self.set(TideHeight=-140))),
   (17,lambda:self.capture('04_RetreatedInteraction')),
   (19,lambda:self.set(WaveAmplitudeScale=0)),
   (21,lambda:(self.measure('flat'),self.set(WaveAmplitudeScale=1))),
   (24,lambda:self.capture('05_FinalInteraction'))]
  if self.stage<len(actions) and t>=actions[self.stage][0]:actions[self.stage][1]();self.stage+=1;self.save('running')
  if self.stage==len(actions) and t>=25:unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_INTERACTION_COMPLETE')

def defer():
 global HANDLE
 def tick(dt):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;build_probe();RUNNER=Check()
 HANDLE=unreal.register_slate_post_tick_callback(tick)
