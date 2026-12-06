"""Single Layer Water optical calibration, band-limited detail, daylight and horizon."""
import unreal,os,json,traceback,importlib
ROOT='/Game/TidalSettlement';HANDLE=None
NORMAL_DETAIL=r"""
float3 n=normalize(cross(tx,ty));
float distanceFade=1-smoothstep(1800,10000,length(Camera-P));
float2 detail=0;
float4 bands[4]={float4(.041,.023,1.17,.45),float4(-.067,.051,-1.51,.28),float4(.112,-.036,1.91,.18),float4(.057,.139,-2.33,.09)};
[unroll]for(int j=0;j<4;j++){
 float4 band=bands[j];float phase=dot(P.xy,band.xy)+T*band.z;
 float filtered=1-smoothstep(.45,2.2,fwidth(phase));
 float modulation=.72+.28*sin(dot(P.xy,float2(.0037,-.0049))+j*2.1+T*.13);
 detail+=normalize(band.xy)*cos(phase)*band.w*filtered*modulation;
}
return normalize(n+float3(detail*Micro*.14*distanceFade,0));
"""
def apply_material(m):
 from tidal_water import node,wire,custom,scalar,output
 L=unreal.MaterialEditingLibrary
 expr=list(L.get_material_expressions(m));water=next(e for e in expr if isinstance(e,unreal.MaterialExpressionSingleLayerWaterMaterialOutput))
 def parameter(name,rgb):
  old=next((e for e in expr if isinstance(e,unreal.MaterialExpressionVectorParameter) and str(e.get_editor_property('parameter_name'))==name),None)
  return old or node(m,unreal.MaterialExpressionVectorParameter,parameter_name=name,default_value=unreal.LinearColor(*rgb,1))
 output(scalar(m,.255),m,unreal.MaterialProperty.MP_SPECULAR)
 wire(parameter('WaterAbsorption',(.0035,.0011,.00045)),water,'AbsorptionCoefficients')
 wire(parameter('WaterScattering',(.00018,.00065,.00085)),water,'ScatteringCoefficients')
 for e in expr:
  if not isinstance(e,unreal.MaterialExpressionCustom):continue
  code=e.get_editor_property('code')
  if 'float fade=1-smoothstep(3500' in code:
   code=code[:code.index('float3 n=normalize(cross(tx,ty));')]+NORMAL_DETAIL
  elif 'lerp(float3(.014,.055,.065)' in code:code='return lerp(float3(.004,.016,.022),float3(.62,.70,.66),F);'
  elif 'return lerp(.18,.78,F)' in code:
   cam=node(m,unreal.MaterialExpressionCameraPositionWS);pos=node(m,unreal.MaterialExpressionWorldPosition)
   # Keep the existing F input and add world-space distance inputs for roughness filtering.
   values=list(e.get_editor_property('inputs'))
   for name,value in [('Camera',cam),('P',pos)]:
    pin=unreal.CustomInput();pin.set_editor_property('input_name',name);values.append(pin)
   e.set_editor_property('inputs',values);wire(cam,e,'Camera');wire(pos,e,'P')
   code='float far= smoothstep(1800,14000,length(Camera-P));return lerp(lerp(.13,.29,far),.78,F);'
  elif 'return lerp(.16,1.0,F)' in code:code='return lerp(.045,1.0,F);'
  elif 'float3(.045,.055,.045)*F' in code:code='return float3(0,0,0);'
  e.set_editor_property('code',code)
 if os.path.exists(os.path.join(unreal.Paths.project_dir(),'Config/water_clarity.json')):
  import tidal_transparency
  tidal_transparency.apply_tuning(m)
 if os.path.exists(os.path.join(unreal.Paths.project_dir(),'Config/foam_settings.json')):
  import tidal_foam_settings
  tidal_foam_settings.patch(m,unreal.load_asset(ROOT+'/Materials/MPC_TidalState'))
 L.layout_material_expressions(m);L.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)

def get_actor(cls,label,loc=None):
 es=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 actors=[a for a in es.get_all_level_actors() if isinstance(a,cls)]
 a=next((a for a in actors if a.get_actor_label()==label),None) or (actors[0] if actors else es.spawn_actor_from_class(cls,loc or unreal.Vector(0,0,0)))
 a.set_actor_label(label);a.set_folder_path('Tidal Environment');return a

def environment():
 sun=get_actor(unreal.DirectionalLight,'Tidal Sun',unreal.Vector(0,0,3000));sun.set_actor_rotation(unreal.Rotator(pitch=-32,yaw=-35,roll=0),False)
 light=sun.light_component;light.set_mobility(unreal.ComponentMobility.MOVABLE)
 light.set_editor_property('atmosphere_sun_light',True);light.set_editor_property('intensity',60000);light.set_editor_property('light_source_angle',1.2)
 atmosphere=get_actor(unreal.SkyAtmosphere,'Tidal Sky Atmosphere');atmosphere.set_actor_location(unreal.Vector(0,0,0),False,True)
 sky=get_actor(unreal.SkyLight,'Tidal Sky Light',unreal.Vector(0,0,2000));c=sky.light_component;c.set_mobility(unreal.ComponentMobility.MOVABLE);c.set_editor_property('intensity',1.2);c.set_editor_property('real_time_capture',True);c.set_editor_property('lower_hemisphere_is_black',False)
 fog=get_actor(unreal.ExponentialHeightFog,'Tidal Sea Haze',unreal.Vector(0,0,-200));c=fog.component
 c.set_editor_property('fog_density',.009);c.set_editor_property('fog_height_falloff',.12);c.set_editor_property('start_distance',2500);c.set_editor_property('fog_max_opacity',.75)
 pp=get_actor(unreal.PostProcessVolume,'Tidal Daylight Exposure');pp.set_editor_property('unbound',True);pp.set_editor_property('priority',10)
 settings=pp.get_editor_property('settings')
 values=dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,auto_exposure_apply_physical_camera_exposure=True,camera_iso=100,camera_shutter_speed=200,depth_of_field_fstop=8,auto_exposure_bias=1.3,bloom_intensity=.15,motion_blur_amount=0)
 for k,v in values.items():settings.set_editor_property('override_'+k,True);settings.set_editor_property(k,v)
 pp.set_editor_property('settings',settings)
 return dict(sun_lux=60000,sky_realtime=True,manual_exposure=dict(iso=100,shutter=200,fstop=8,bias=1.3))

def finish():
 import tidal_waves
 importlib.reload(tidal_waves);mesh=tidal_waves.ensure_grid()
 sea=unreal.load_asset(ROOT+'/Materials/M_TidalSea');mi=unreal.load_asset(ROOT+'/Materials/MI_TidalSea_Optics')
 if not mi:mi=unreal.AssetToolsHelpers.get_asset_tools().create_asset('MI_TidalSea_Optics',ROOT+'/Materials',unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew())
 unreal.MaterialEditingLibrary.set_material_instance_parent(mi,sea);unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
 cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C');cdo=unreal.get_default_object(cls)
 actors=[cdo]+[a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if a.get_class()==cls]
 for a in actors:a.static_mesh_component.set_static_mesh(mesh);a.static_mesh_component.set_material(0,mi)
 import tidal_surface_opt
 tidal_surface_opt.assign_selected_surface()
 return mesh

def seabed():
 """Smooth visual bathymetry; original ground retains its collision."""
 import math
 path=ROOT+'/Meshes/SM_TidalSeabed';mesh=unreal.load_asset(path)
 if not mesh:
  source=os.path.join(unreal.Paths.project_dir(),'SourceAssets/TidalSeabed.obj');xs=list(range(-18000,18001,300));ys=list(range(-15000,15001,300));cols=len(xs)
  def z(x,y):
   radius=math.hypot(x,y*1.5);u=max(0,min(1,(radius-3000)/11000));return -250-4500*u*u*(3-2*u)
  with open(source,'w') as out:
   out.write('o TidalSeabed\n')
   for y in ys:
    for x in xs:out.write('v %f %f %f\n'%(x,y,z(x,y)))
   for y in ys:
    for x in xs:out.write('vt %f %f\n'%((x+18000)/36000,(y+15000)/30000))
   for y in ys:
    for x in xs:
     nx=-(z(x+1,y)-z(x-1,y))/2;ny=-(z(x,y+1)-z(x,y-1))/2;length=math.sqrt(nx*nx+ny*ny+1);out.write('vn %f %f %f\n'%(nx/length,ny/length,1/length))
   out.write('s 1\n')
   for j in range(len(ys)-1):
    for i in range(cols-1):
     a=j*cols+i+1;b=a+1;c=a+cols;d=c+1;out.write('f %d/%d/%d %d/%d/%d %d/%d/%d\nf %d/%d/%d %d/%d/%d %d/%d/%d\n'%((a,a,a,b,b,b,d,d,d)+(a,a,a,d,d,d,c,c,c)))
  options=unreal.FbxImportUI()
  for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False).items():options.set_editor_property(k,v)
  options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_STATIC_MESH)
  data=options.get_editor_property('static_mesh_import_data')
  for k,v in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():data.set_editor_property(k,v)
  task=unreal.AssetImportTask()
  for k,v in dict(filename=source,destination_path=ROOT+'/Meshes',destination_name='SM_TidalSeabed',automated=True,save=True,options=options,factory=unreal.FbxFactory()).items():task.set_editor_property(k,v)
  unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=unreal.load_asset(path)
  if not mesh:raise RuntimeError('Seabed import failed')
 from tidal_water import material,node,custom,output,scalar
 mat=material('M_TidalSeabed');pos=node(mat,unreal.MaterialExpressionWorldPosition)
 color=custom(mat,'float grain=.5+.5*sin(P.x*.017+sin(P.y*.021))*sin(P.y*.029);return lerp(float3(.21,.19,.13),float3(.34,.31,.22),grain*.5);',dict(P=pos),3)
 output(color,mat,unreal.MaterialProperty.MP_BASE_COLOR);output(scalar(mat,.92),mat,unreal.MaterialProperty.MP_ROUGHNESS);unreal.MaterialEditingLibrary.recompile_material(mat);unreal.EditorAssetLibrary.save_loaded_asset(mat)
 es=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors=es.get_all_level_actors();a=next((a for a in actors if a.get_actor_label()=='Tidal Smooth Seabed'),None)
 if not a:a=es.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(1800,0,0));a.set_actor_label('Tidal Smooth Seabed');a.set_folder_path('Tidal Environment')
 a.static_mesh_component.set_static_mesh(mesh);a.static_mesh_component.set_material(0,mat);a.static_mesh_component.set_collision_profile_name('NoCollision')
 for ground in actors:
  if ground.get_actor_label()=='Ground':ground.set_actor_hidden_in_game(True);ground.static_mesh_component.set_visibility(False,True);ground.set_is_temporarily_hidden_in_editor(True)
 return a

def build():
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/OpticsReview');os.makedirs(folder,exist_ok=True)
 try:
  # Save the material baseline once for review and recovery.
  if not unreal.EditorAssetLibrary.does_asset_exist(ROOT+'/Materials/M_TidalSea_BeforeOptics'):unreal.EditorAssetLibrary.duplicate_asset(ROOT+'/Materials/M_TidalSea',ROOT+'/Materials/M_TidalSea_BeforeOptics')
  apply_material(unreal.load_asset(ROOT+'/Materials/M_TidalSea'));mesh=finish();seabed();env=environment()
  unreal.EditorAssetLibrary.save_asset(ROOT+'/Tools/BP_TidalWater');unreal.EditorLevelLibrary.save_current_level()
  report=dict(status='built',mesh=mesh.get_path_name(),extent_cm=[mesh.get_bounds().box_extent.x,mesh.get_bounds().box_extent.y],environment=env,material=ROOT+'/Materials/MI_TidalSea_Optics')
 except Exception:report=dict(status='error',traceback=traceback.format_exc());unreal.log_error(report['traceback'])
 with open(os.path.join(folder,'build_report.json'),'w') as f:json.dump(report,f,indent=2)
 unreal.log('TIDAL_OPTICS '+str(report))
def defer():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;build()
 HANDLE=unreal.register_slate_post_tick_callback(tick)


