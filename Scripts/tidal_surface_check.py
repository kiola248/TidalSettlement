"""GPU comparisons of render height/gradients and exact contact-foam culling."""
import unreal,time,json,os,traceback
HANDLE=None;STATE={};ROOT='/Game/TidalSettlement'
def defer():
 global HANDLE,STATE
 STATE={'stage':0};HANDLE=unreal.register_slate_post_tick_callback(tick)
def tick(dt):
 global HANDLE
 try:step()
 except Exception:
  if STATE.get('world'):unreal.GameplayStatics.set_game_paused(STATE['world'],False)
  path=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization/gpu_equivalence.json')
  with open(path,'w') as f:json.dump(dict(status='error',error=traceback.format_exc()),f)
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None

def step():
 global HANDLE
 world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
 if not world:return
 from tidal_water import material,node,custom,output
 from tidal_contact import wave_inputs
 from tidal_foam import cp,CAPACITY
 import tidal_waves,tidal_surface_opt
 now=time.perf_counter()
 if STATE['stage']==0:
  STATE['world']=world;STATE['targets']=[];STATE['materials']=[];c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');unreal.GameplayStatics.set_game_paused(world,True)
  original=unreal.load_asset(ROOT+'/Materials/M_TidalSea');contact=next(e.get_editor_property('code') for e in unreal.MaterialEditingLibrary.get_material_expressions(original) if isinstance(e,unreal.MaterialExpressionCustom) and 'float dist=100000;float2 outward=float2(1,0);' in e.get_editor_property('code'))
  for kind in ['wave','contact']:
   for suffix in ['Before','After']:
    m=material('M_VerifySurface_'+kind+suffix);m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);uv=node(m,unreal.MaterialExpressionTextureCoordinate);t=tidal_waves.wave_time_node(m,c)
    if kind=='wave':
     position=custom(m,'return float3((UV*2-1)*float2(18000,13000)+float2(1800,0),0);',dict(UV=uv),3);args=wave_inputs(m,c,t);args['P']=position;code=tidal_waves.shader_core()+'return float3(offset.z+512,tx.z+512,ty.z+512);';v=custom(m,code,args,3)
     if suffix=='After':tidal_surface_opt.apply_render_optimizations(m)
     width,height=256,128
    else:
     position=custom(m,'return float3((UV*2-1)*float2(8000,4000)+float2(1800,0),H+60*sin(UV.x*70)*sin(UV.y*60));',dict(UV=uv,H=cp(m,c,'TideHeight')),3)
     state=custom(m,'return float4(15,-10,.6,20);',{},4)
     args=dict(P=position,T=t,H=custom(m,'return P.z;',dict(P=position)),State=state,Width=cp(m,c,'FoamWidth'),Strength=cp(m,c,'FoamStrength'))
     args.update({'B%02d'%i:cp(m,c,'FoamBounds%02d'%i) for i in range(CAPACITY)});args.update({'F%02d'%i:cp(m,c,'FoamFrame%02d'%i) for i in range(CAPACITY)})
     v=custom(m,contact,args);width,height=512,256
     if suffix=='After':tidal_surface_opt.apply_contact_culling(m)
    output(v,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(m)
    rt=unreal.RenderingLibrary.create_render_target2d(world,width,height,unreal.TextureRenderTargetFormat.RTF_RGBA32F,unreal.LinearColor(0,0,0,1),False,False);STATE['targets'].append(rt);STATE['materials'].append(m)
  STATE['stage']=1;STATE['start']=now;return
 if STATE['stage']==1 and now-STATE['start']>4:
  for rt,m in zip(STATE['targets'],STATE['materials']):unreal.RenderingLibrary.draw_material_to_render_target(world,rt,m)
  STATE['stage']=2;STATE['start']=now;return
 if STATE['stage']==2 and now-STATE['start']>1:
  data=[unreal.RenderingLibrary.read_render_target_raw(world,rt,normalize=False) for rt in STATE['targets']];a,b,fa,fb=data;maxima=[0,0,0];nearmax=[0,0,0];n=0;near_n=0
  for i,(x,y) in enumerate(zip(a,b)):
   px=((i%256+.5)/256*2-1)*18000;py=((i//256+.5)/128*2-1)*13000;near=abs(px)<6000 and abs(py)<2500;n+=1
   if near:near_n+=1
   for j,key in enumerate(['r','g','b']):
    error=abs(getattr(x,key)-getattr(y,key));maxima[j]=max(maxima[j],error)
    if near:nearmax[j]=max(nearmax[j],error)
  contact_error=max(abs(x.r-y.r) for x,y in zip(fa,fb));nonzero=sum(x.r>.001 for x in fa);wave_range=max(x.r for x in a)-min(x.r for x in a)
  report=dict(status='complete',wave_samples=n,near_samples=near_n,wave_channels=['height_cm','tangent_x_z','tangent_y_z'],max_wave_error=maxima,near_max_wave_error=nearmax,wave_height_range_cm=wave_range,contact_samples=len(fa),nonzero_contact_samples=nonzero,max_contact_error=contact_error,passed=n==32768 and len(fa)==131072 and maxima[0]<.01 and max(maxima[1:])<.001 and contact_error<.0001 and nonzero>0 and wave_range>1)
  with open(os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization/gpu_equivalence.json'),'w') as f:json.dump(report,f,indent=2)
  unreal.GameplayStatics.set_game_paused(world,False);unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
