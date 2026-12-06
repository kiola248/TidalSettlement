"""Depth-dependent water clarity with identical near/far optics and foam preservation."""
import unreal,os,json,time,traceback
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
DEFAULTS={'WaterClarity':1.0,'ShallowDepthCm':250.0,'DeepDepthCm':850.0,'ShallowAbsorptionScale':.22,'ShallowScatteringScale':.30,'ShallowSurfaceOpacity':.016}

def apply_tuning(m):
 from tidal_water import node,custom,wire,output
 L=unreal.MaterialEditingLibrary;expr=list(L.get_material_expressions(m))
 existing=next((e for e in expr if isinstance(e,unreal.MaterialExpressionCustom) and '// TidalClarityBlend' in e.get_editor_property('code')),None)
 if existing:
  current=L.get_material_property_input_node(m,unreal.MaterialProperty.MP_OPACITY)
  if isinstance(current,unreal.MaterialExpressionCustom) and 'float foam=saturate((Original-.045)/.955)' in current.get_editor_property('code'):return False
  shallow=next(e for e in expr if isinstance(e,unreal.MaterialExpressionScalarParameter) and str(e.get_editor_property('parameter_name'))=='ShallowSurfaceOpacity')
  opacity=custom(m,'float foam=saturate((Original-.045)/.955);return lerp(lerp(.045,ShallowOpacity,Blend),1,foam);',dict(Original=current,ShallowOpacity=shallow,Blend=existing));output(opacity,m,unreal.MaterialProperty.MP_OPACITY)
  return True
 water=next(e for e in expr if isinstance(e,unreal.MaterialExpressionSingleLayerWaterMaterialOutput));old=L.get_material_property_input_node(m,unreal.MaterialProperty.MP_OPACITY)
 def param(name):return node(m,unreal.MaterialExpressionScalarParameter,parameter_name=name,default_value=DEFAULTS[name],group='Water Clarity')
 depth=node(m,unreal.MaterialExpressionSceneDepthWithoutWater,fallback_depth=1000000.0);pixel=node(m,unreal.MaterialExpressionPixelDepth);view=node(m,unreal.MaterialExpressionCameraVectorWS)
 blend=custom(m,'// TidalClarityBlend\nif(Depth>=900000.0)return 0.0;float thickness=max(Depth-Pixel,0)*max(abs(View.z),.035);return (1-smoothstep(max(Shallow,1),max(Deep,Shallow+1),thickness))*saturate(Clarity);',dict(Depth=depth,Pixel=pixel,View=view,Shallow=param('ShallowDepthCm'),Deep=param('DeepDepthCm'),Clarity=param('WaterClarity')))
 for name,pin,scale in [('WaterAbsorption','AbsorptionCoefficients','ShallowAbsorptionScale'),('WaterScattering','ScatteringCoefficients','ShallowScatteringScale')]:
  base=next(e for e in expr if isinstance(e,unreal.MaterialExpressionVectorParameter) and str(e.get_editor_property('parameter_name'))==name)
  value=custom(m,'return Coefficient*lerp(1,max(Scale,.05),Blend);',dict(Coefficient=base,Scale=param(scale),Blend=blend),3);wire(value,water,pin)
 opacity=custom(m,'float foam=saturate((Original-.045)/.955);return lerp(lerp(.045,ShallowOpacity,Blend),1,foam);',dict(Original=old,ShallowOpacity=param('ShallowSurfaceOpacity'),Blend=blend));output(opacity,m,unreal.MaterialProperty.MP_OPACITY)
 return True

def build():
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/TransparencyReview');os.makedirs(folder,exist_ok=True);report={'status':'built','parameters':DEFAULTS,'materials':[]}
 for suffix,label in [('','Near'),('_FarLOD','Far')]:
  source=ROOT+'/Materials/M_TidalSea'+suffix;backup=ROOT+'/Review/Transparency/M_'+label+'_BeforeTransparency'
  if not unreal.EditorAssetLibrary.does_asset_exist(backup):unreal.EditorAssetLibrary.duplicate_asset(source,backup)
  source_mi=ROOT+'/Materials/MI_TidalSea_'+('Optics' if label=='Near' else 'FarLOD');backup_mi=ROOT+'/Review/Transparency/MI_'+label+'_BeforeTransparency'
  if not unreal.EditorAssetLibrary.does_asset_exist(backup_mi):
   mi=unreal.EditorAssetLibrary.duplicate_asset(source_mi,backup_mi);unreal.MaterialEditingLibrary.set_material_instance_parent(mi,unreal.load_asset(backup));unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
  m=unreal.load_asset(source);changed=apply_tuning(m);unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m);report['materials'].append(dict(material=source,changed=changed,backup=backup))
 with open(os.path.join(unreal.Paths.project_dir(),'Config/water_clarity.json'),'w') as f:json.dump(DEFAULTS,f,indent=2)
 with open(os.path.join(folder,'build.json'),'w') as f:json.dump(report,f,indent=2)

def defer():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  try:build()
  except Exception:
   folder=os.path.join(unreal.Paths.project_dir(),'Saved/TransparencyReview');os.makedirs(folder,exist_ok=True)
   with open(os.path.join(folder,'build_error.json'),'w') as f:json.dump({'error':traceback.format_exc()},f)
   unreal.log_error(traceback.format_exc())
 HANDLE=unreal.register_slate_post_tick_callback(tick)

class Review:
 def __init__(s):
  s.world=None;s.a=None;s.busy=False;s.index=-1;s.phase='armed';s.shots=[];s.last_tide=None;s.folder=os.path.join(unreal.Paths.project_dir(),'Saved/TransparencyReview');s.handle=unreal.register_slate_post_tick_callback(s.tick);s.save('armed')
 def save(s,status,error=None):
  with open(os.path.join(s.folder,'review.json'),'w') as f:json.dump(dict(status=status,phase=s.phase,shots=s.shots,error=error),f,indent=2)
 def materials(s,before):
  for i,slot in enumerate(s.a.static_mesh_component.static_mesh.static_materials):
   near=str(slot.material_slot_name)=='NearWater';path=(ROOT+'/Review/Transparency/MI_'+('Near' if near else 'Far')+'_BeforeTransparency') if before else ROOT+'/Materials/MI_TidalSea_'+('Optics' if near else 'FarLOD');s.a.static_mesh_component.set_material(i,unreal.load_asset(path))
 def next(s):
  s.index+=1
  if s.index>=len(s.cases):s.close();return
  tide,view,version=s.cases[s.index];loc,rot,fov={'overview':((-6500,-9000,1800),(-8,45),60),'shore':((-2800,-1600,300),(-22,35),70),'depth':((-3500,-4000,2800),(-45,50),65)}[view]
  s.camera.set_actor_location(unreal.Vector(*loc),False,True);s.camera.set_actor_rotation(unreal.Rotator(pitch=rot[0],yaw=rot[1],roll=0),False);s.camera.camera_component.set_field_of_view(fov)
  if tide!=s.last_tide:
   unreal.GameplayStatics.set_game_paused(s.world,False)
   for k in ['TideHeight','WetHistoryHeight']:s.a.set_editor_property(k,tide,unreal.PropertyAccessChangeNotifyMode.NEVER)
   s.last_tide=tide;s.phase='tide';s.started=time.perf_counter();return
  s.arm()
 def arm(s):
  unreal.GameplayStatics.set_game_paused(s.world,True);s.materials(s.cases[s.index][2]=='before');s.phase='warm';s.started=time.perf_counter()
 def close(s,error=None):
  if s.world:
   unreal.GameplayStatics.set_game_paused(s.world,False);s.materials(False);unreal.GameplayStatics.get_player_controller(s.world,0).set_editor_property('should_perform_full_tick_when_paused',s.old_camera)
  unreal.unregister_slate_post_tick_callback(s.handle);s.phase='finished';s.save('error' if error else 'complete',error)
 def tick(s,dt):
  if s.busy:return
  s.busy=True
  try:s.step()
  except Exception:s.close(traceback.format_exc())
  finally:s.busy=False
 def step(s):
  s.world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not s.world:return
  now=time.perf_counter()
  if s.a is None:
   s.a=unreal.GameplayStatics.get_all_actors_of_class(s.world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))[0];s.a.set_editor_property('AutoTide',False,unreal.PropertyAccessChangeNotifyMode.NEVER);s.camera=unreal.GameplayStatics.get_all_actors_of_class(s.world,unreal.CameraActor)[0];pc=unreal.GameplayStatics.get_player_controller(s.world,0);s.old_camera=pc.get_editor_property('should_perform_full_tick_when_paused');pc.set_editor_property('should_perform_full_tick_when_paused',True);pc.set_view_target_with_blend(s.camera,0);s.cases=[(tide,view,version) for tide in [-140,140] for view in ['shore','depth','overview'] for version in ['before','after']];s.next();return
  elapsed=now-s.started
  if s.phase=='tide' and elapsed>3:s.arm()
  elif s.phase=='warm' and elapsed>1.2:
   tide,view,version=s.cases[s.index];name=str(tide)+'_'+view+'_'+version+'.png';unreal.SystemLibrary.execute_console_command(s.world,'HighResShot 1280x720 filename="'+os.path.join(s.folder,name)+'"');c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');s.shots.append(dict(file=name,tide=tide,view=view,version=version,wave_time=unreal.MaterialLibrary.get_scalar_parameter_value(s.world,c,'WaveTime')));s.phase='save';s.started=now;s.save('running')
  elif s.phase=='save' and elapsed>1:s.next()

def defer_review():
 global HANDLE,RUNNER
 def tick(dt):
  global HANDLE,RUNNER
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=Review()
 HANDLE=unreal.register_slate_post_tick_callback(tick)


def defer_guard():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  for suffix,label in [('', 'Near'),('_FarLOD','Far')]:
   backup=unreal.load_asset(ROOT+'/Review/Transparency/M_'+label+'_BeforeTransparency');unreal.EditorAssetLibrary.save_loaded_asset(backup)
   m=unreal.load_asset(ROOT+'/Materials/M_TidalSea'+suffix)
   for e in unreal.MaterialEditingLibrary.get_material_expressions(m):
    if isinstance(e,unreal.MaterialExpressionCustom):
     code=e.get_editor_property('code')
     if '// TidalClarityBlend' in code and 'Depth>=900000.0' not in code:e.set_editor_property('code',code.replace('float thickness=max(Depth-Pixel,0)*abs(View.z);','if(Depth>=900000.0)return 0.0;float thickness=max(Depth-Pixel,0)*max(abs(View.z),.035);'))
   unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
   mi=unreal.load_asset(ROOT+'/Materials/MI_TidalSea_'+('Optics' if label=='Near' else 'FarLOD'));unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
  with open(os.path.join(unreal.Paths.project_dir(),'Saved/TransparencyReview/guard.json'),'w') as f:json.dump({'complete':True},f)
 HANDLE=unreal.register_slate_post_tick_callback(tick)


def defer_clear():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  try:
   for name in ['MI_TidalSea_Optics','MI_TidalSea_FarLOD']:
    mi=unreal.load_asset(ROOT+'/Materials/'+name)
    for key,value in DEFAULTS.items():unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi,key,value)
    unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
   with open(os.path.join(unreal.Paths.project_dir(),'Config/water_clarity.json'),'w') as f:json.dump(DEFAULTS,f,indent=2)
   with open(os.path.join(unreal.Paths.project_dir(),'Saved/TransparencyReview/clear.json'),'w') as f:json.dump(dict(complete=True,parameters=DEFAULTS),f,indent=2)
  except Exception:unreal.log_error(traceback.format_exc())
 HANDLE=unreal.register_slate_post_tick_callback(tick)
