"""Measured render-only water optimization; physical queries and simulation unchanged."""
import unreal,os,json,traceback,math
ROOT='/Game/TidalSettlement';HANDLE=None

def optimized_fft():
 import tidal_fft
 code=tidal_fft.surface_hlsl()
 start=code.index(' float hL=');end=code.index(' float fftGain=')
 block=code[start:end]
 declarations=' float hL=0,pL=0,hS=0,pS=0,gxL=0,gyL=0,gxS=0,gyS=0;\n'
 groups=[]
 for suffix,weight in [('L','wLong'),('S','wShort')]:
  lines=[line for line in block.splitlines() if any(line.strip().startswith('float '+v+suffix+'=') for v in ['h','p','gx','gy'])]
  assert len(lines)==4,(suffix,lines)
  groups.append(' [branch]if('+weight+'>0){\n'+'\n'.join(line.replace('float ','',1) for line in lines)+'\n }\n')
 return code[:start]+declarations+''.join(groups)+code[end:]

def apply_render_optimizations(material):
 """Skip only provably zero render contributions; no changes to near-shore equations."""
 import tidal_fft,tidal_interaction
 reflection=tidal_interaction.reflection_hlsl();marker='[unroll]for(int r=0;r<6;r++){'
 guarded=reflection.replace(marker,'[branch]if(valid>0 && reflectedFade>0){\n'+marker)+'\n}\n'
 changed=[]
 for e in unreal.MaterialEditingLibrary.get_material_expressions(material):
  if not isinstance(e,unreal.MaterialExpressionCustom):continue
  old=e.get_editor_property('code');code=old.replace(reflection,guarded).replace(tidal_fft.surface_hlsl(),optimized_fft())
  if code!=old:e.set_editor_property('code',code);changed.append(e.get_name())
 return changed

def import_grid():
 from pathlib import Path
 source=Path(unreal.Paths.project_dir())/'SourceAssets/TidalSea_Horizon.obj';xs=set();ys=set()
 for line in source.open():
  if line.startswith('v '):
   _,x,y,z=line.split();xs.add(float(x));ys.add(float(y))
 def graded(values,inner):
  # Preserve all original near cells and the transition where displaced wavelengths remain.
  keep=[v for v in sorted(values) if abs(v)<=inner+3000];edge=max(keep);step=500;positive=[]
  while edge<1000000:
   step=min(100000,step*1.65);edge=min(1000000,edge+step);positive.append(edge)
  return [-v for v in reversed(positive)]+keep+positive
 xs=graded(xs,6000);ys=graded(ys,2500);f=source.with_name('TidalSea_Graded.obj');cols=len(xs);rows=len(ys)
 with f.open('w',encoding='ascii') as out:
  out.write('o TidalSea_Graded\n')
  for y in ys:
   for x in xs:out.write('v %.6f %.6f 0\n'%(x,y))
  for y in ys:
   for x in xs:out.write('vt %.9f %.9f\n'%((x+1000000)/2000000,(y+1000000)/2000000))
  out.write('vn 0 0 1\ns 1\n')
  for j in range(rows-1):
   for i in range(cols-1):
    a=j*cols+i+1;b=a+1;c=a+cols;d=c+1
    out.write('f %d/%d/1 %d/%d/1 %d/%d/1\nf %d/%d/1 %d/%d/1 %d/%d/1\n'%(a,a,b,b,d,d,a,a,d,d,c,c))
 options=unreal.FbxImportUI()
 for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False).items():options.set_editor_property(k,v)
 options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_STATIC_MESH)
 data=options.get_editor_property('static_mesh_import_data')
 for k,v in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():data.set_editor_property(k,v)
 task=unreal.AssetImportTask()
 for k,v in dict(filename=str(f),destination_path=ROOT+'/Meshes',destination_name='SM_TidalSea_Graded',automated=True,replace_existing=True,replace_existing_settings=True,save=True,options=options,factory=unreal.FbxFactory()).items():task.set_editor_property(k,v)
 unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_Graded')
 assert mesh and mesh.get_bounds().box_extent.z<1
 mesh.set_editor_property('positive_bounds_extension',unreal.Vector(150,150,600));mesh.set_editor_property('negative_bounds_extension',unreal.Vector(150,150,400));unreal.EditorAssetLibrary.save_loaded_asset(mesh)
 return dict(vertices=cols*rows,triangles=2*(cols-1)*(rows-1),columns=cols,rows=rows,near_cell_cm=40,preserved_local_rectangle=[-6000,6000,-2500,2500],preserved_transition_margin_cm=3000)

def build():
 import tidal_interaction
 from tidal_water import output,vector,scalar
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization');os.makedirs(folder,exist_ok=True)
 source=unreal.load_asset(ROOT+'/Materials/M_TidalSea');original_mi=unreal.load_asset(ROOT+'/Materials/MI_TidalSea_Optics');report={}
 for suffix in ['NoReflection','CheapPixels','Optimized']:
  path=ROOT+'/Materials/M_TidalSea_'+suffix;m=unreal.load_asset(path)
  if not m:m=unreal.EditorAssetLibrary.duplicate_asset(source.get_path_name(),path)
  # These variants are produced once from the preserved original.
  if suffix=='NoReflection':
   count=0
   for e in unreal.MaterialEditingLibrary.get_material_expressions(m):
    if isinstance(e,unreal.MaterialExpressionCustom):
     code=e.get_editor_property('code');new=code.replace(tidal_interaction.reflection_hlsl(),'')
     if code!=new:e.set_editor_property('code',new);count+=1
   report[suffix]=count
  elif suffix=='CheapPixels':
   for prop,value in [(unreal.MaterialProperty.MP_NORMAL,vector(m,(0,0,1))),(unreal.MaterialProperty.MP_BASE_COLOR,vector(m,(.004,.016,.022))),(unreal.MaterialProperty.MP_ROUGHNESS,scalar(m,.13)),(unreal.MaterialProperty.MP_OPACITY,scalar(m,.045)),(unreal.MaterialProperty.MP_EMISSIVE_COLOR,vector(m,(0,0,0)))]:output(value,m,prop)
   report[suffix]='diagnostic: original WPO and water optics retained; flat normal/no foam shading'
  else:report[suffix]=apply_render_optimizations(m)
  unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
  mi_path=ROOT+'/Materials/MI_TidalSea_'+suffix;mi=unreal.load_asset(mi_path) or unreal.EditorAssetLibrary.duplicate_asset(original_mi.get_path_name(),mi_path)
  unreal.MaterialEditingLibrary.set_material_instance_parent(mi,m);unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
 report['grid']=import_grid();report['status']='built'
 with open(os.path.join(folder,'build.json'),'w') as f:json.dump(report,f,indent=2)
 unreal.log('TIDAL_SURFACE_OPT_BUILT '+str(report))

def defer_build():defer('build')
def defer_commit():defer('commit')
def defer(action):
 global HANDLE
 def tick(delta):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  try:globals()[action]()
  except Exception:
   folder=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization');os.makedirs(folder,exist_ok=True)
   with open(os.path.join(folder,action+'_error.json'),'w') as f:json.dump(dict(error=traceback.format_exc()),f)
   unreal.log_error(traceback.format_exc())
 HANDLE=unreal.register_slate_post_tick_callback(tick)

def apply_contact_culling(material):
 """Exact conservative rejection: preserve every nonzero contact-foam contribution."""
 marker='float4 b=bounds[i];float4 f=frames[i];float2 v=P.xy-b.xy;'
 replacement='''float4 b=bounds[i];float4 f=frames[i];
 [branch]if(b.z<=0 || H<f.z || H>f.w)continue;
 float2 v=P.xy-b.xy;
 // Circumscribed building radius + maximum foam reach + 11cm animated wobble.
 float reach=length(b.zw)+max(Width,8)+11;
 [branch]if(max(abs(v.x),abs(v.y))>reach)continue;'''
 count=0
 for e in unreal.MaterialEditingLibrary.get_material_expressions(material):
  if isinstance(e,unreal.MaterialExpressionCustom):
   code=e.get_editor_property('code')
   if marker in code and 'float dist=100000;float2 outward=float2(1,0);' in code:e.set_editor_property('code',code.replace(marker,replacement));count+=1
 return count

def refine():
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization');source=unreal.load_asset(ROOT+'/Materials/M_TidalSea')
 path=ROOT+'/Materials/M_TidalSea_Culled';m=unreal.load_asset(path) or unreal.EditorAssetLibrary.duplicate_asset(source.get_path_name(),path)
 report=dict(render_changed=apply_render_optimizations(m),contact_changed=apply_contact_culling(m));unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
 path=ROOT+'/Materials/MI_TidalSea_Culled';mi=unreal.load_asset(path) or unreal.EditorAssetLibrary.duplicate_asset(ROOT+'/Materials/MI_TidalSea_Optics',path);unreal.MaterialEditingLibrary.set_material_instance_parent(mi,m);unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
 with open(os.path.join(folder,'refine.json'),'w') as f:json.dump(report,f,indent=2)

def defer_refine():defer('refine')

def cleanup_previous():
 import tidal_surface_run
 runner=getattr(tidal_surface_run,'RUNNER',None)
 world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 if runner:
  try:unreal.unregister_slate_post_tick_callback(runner.handle)
  except Exception:pass
  runner.phase='interrupted';runner.save('interrupted','PIE ended before all cases completed; unfinished and unpaired cases excluded')
  for k,v in runner.cvars.items():unreal.SystemLibrary.execute_console_command(world,k+' '+str(v))
 for command in ['csvprofile stop','Trace.Stop']:unreal.SystemLibrary.execute_console_command(world,command)

def defer_cleanup():defer('cleanup_previous')

def defer_verify():
 import tidal_surface_check,importlib
 importlib.reload(tidal_surface_check);tidal_surface_check.defer()

def shading_lod():
 """Full shore shading, interpolated macro normal offshore; one watertight two-section mesh."""
 from pathlib import Path
 from tidal_water import node,custom,wire,output,vector,scalar
 from tidal_foam import cp
 import tidal_waves,tidal_contact,tidal_optics
 folder=Path(unreal.Paths.project_dir())/'Saved/SurfaceOptimization';c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
 path=ROOT+'/Materials/M_TidalSea_FarLOD';m=unreal.load_asset(path) or unreal.EditorAssetLibrary.duplicate_asset(ROOT+'/Materials/M_TidalSea',path)
 pos=node(m,unreal.MaterialExpressionWorldPosition);enum=unreal.WorldPositionIncludedOffsets;pos.set_editor_property('world_position_shader_offset',next(getattr(enum,n) for n in dir(enum) if 'EXCLUDE' in n and 'CAMERA' not in n));time_node=tidal_waves.wave_time_node(m,c)
 args=tidal_contact.wave_inputs(m,c,time_node);args['P']=pos
 macro=custom(m,tidal_waves.shader_core()+'return normalize(cross(tx,ty));',args,3)
 interpolator=node(m,unreal.MaterialExpressionVertexInterpolator);wire(macro,interpolator,'')
 code=tidal_optics.NORMAL_DETAIL.replace('float3 n=normalize(cross(tx,ty));','float3 n=normalize(MacroN);')
 camera=node(m,unreal.MaterialExpressionCameraPositionWS);normal=custom(m,code,dict(MacroN=interpolator,P=pos,T=time_node,Camera=camera,Micro=cp(m,c,'WaveStrength')),3);output(normal,m,unreal.MaterialProperty.MP_NORMAL)
 worldpos=node(m,unreal.MaterialExpressionWorldPosition);rough=custom(m,'return lerp(.13,.29,smoothstep(1800,14000,length(Camera-P)));',dict(Camera=camera,P=worldpos))
 for prop,value in [(unreal.MaterialProperty.MP_BASE_COLOR,vector(m,(.004,.016,.022))),(unreal.MaterialProperty.MP_ROUGHNESS,rough),(unreal.MaterialProperty.MP_OPACITY,scalar(m,.045)),(unreal.MaterialProperty.MP_EMISSIVE_COLOR,vector(m,(0,0,0)))]:output(value,m,prop)
 changed=apply_render_optimizations(m)
 if os.path.exists(os.path.join(unreal.Paths.project_dir(),'Config/water_clarity.json')):
  import tidal_transparency
  tidal_transparency.apply_tuning(m)
 unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
 path=ROOT+'/Materials/MI_TidalSea_FarLOD';mi=unreal.load_asset(path) or unreal.EditorAssetLibrary.duplicate_asset(ROOT+'/Materials/MI_TidalSea_Optics',path);unreal.MaterialEditingLibrary.set_material_instance_parent(mi,m);unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
 # All faces share coordinates and boundary edges; only the material section changes.
 source=Path(unreal.Paths.project_dir())/'SourceAssets/TidalSea_Graded.obj';prefix=[];coordinates=[];groups=[[],[]]
 for line in source.open():
  if line.startswith('f '):
   points=[coordinates[int(v.split('/')[0])-1] for v in line.split()[1:]]
   far=all(x>=9000 for x,y in points) or all(x<=-9000 for x,y in points) or all(y>=5500 for x,y in points) or all(y<=-5500 for x,y in points)
   groups[int(far)].append(line)
  else:
   prefix.append(line)
   if line.startswith('v '):
    _,x,y,z=line.split();coordinates.append((float(x),float(y)))
 target=source.with_name('TidalSea_ShadingLOD.obj');mtl=target.with_suffix('.mtl');mtl.write_text('newmtl NearWater\nKd 0.1 0.3 0.4\nnewmtl FarWater\nKd 0.1 0.3 0.4\n',encoding='ascii')
 with target.open('w',encoding='ascii') as f:
  f.write('mtllib '+mtl.name+'\n');f.writelines(prefix)
  for name,faces in zip(['NearWater','FarWater'],groups):f.write('g '+name+'\nusemtl '+name+'\n');f.writelines(faces)
 options=unreal.FbxImportUI()
 for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False).items():options.set_editor_property(k,v)
 options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_STATIC_MESH)
 for k,v in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():options.static_mesh_import_data.set_editor_property(k,v)
 task=unreal.AssetImportTask()
 for k,v in dict(filename=str(target),destination_path=ROOT+'/Meshes',destination_name='SM_TidalSea_ShadingLOD',automated=True,replace_existing=True,save=True,options=options,factory=unreal.FbxFactory()).items():task.set_editor_property(k,v)
 unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_ShadingLOD');assert mesh and mesh.get_num_sections(0)==2
 slots=mesh.get_editor_property('static_materials');slot_names=[str(s.get_editor_property('material_slot_name')) for s in slots]
 near_index=next(i for i,n in enumerate(slot_names) if n=='NearWater');far_index=next(i for i,n in enumerate(slot_names) if n=='FarWater')
 mesh.set_material(near_index,unreal.load_asset(ROOT+'/Materials/MI_TidalSea_Optics'));mesh.set_material(far_index,mi)
 mesh.set_editor_property('positive_bounds_extension',unreal.Vector(150,150,600));mesh.set_editor_property('negative_bounds_extension',unreal.Vector(150,150,400));unreal.EditorAssetLibrary.save_loaded_asset(mesh)
 report=dict(status='built',sections=2,slot_names=slot_names,near_index=near_index,far_index=far_index,near_triangles=len(groups[0]),far_triangles=len(groups[1]),protected_local_rectangle=[-9000,9000,-5500,5500],changed=changed)
 (folder/'shading_lod.json').write_text(json.dumps(report,indent=2))

def defer_shading():defer('shading_lod')


def selected_config():
 path=os.path.join(unreal.Paths.project_dir(),'Config/surface_render.json')
 return json.load(open(path)) if os.path.exists(path) else {}

def assign_selected_surface():
 """Apply saved near/far assets; use full shading if roads outgrow the protected zone."""
 cfg=selected_config()
 if cfg.get('mode')!='shading_lod':return dict(selected=False)
 mesh=unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_ShadingLOD');near=unreal.load_asset(ROOT+'/Materials/MI_TidalSea_Optics');far=unreal.load_asset(ROOT+'/Materials/MI_TidalSea_FarLOD')
 if not all([mesh,near,far]):raise RuntimeError('Missing selected near/far water assets')
 slots=[str(x.material_slot_name) for x in mesh.static_materials];ni=slots.index('NearWater');fi=slots.index('FarWater')
 c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');params={str(v.get_editor_property('parameter_name')):v.get_editor_property('default_value') for v in c.get_editor_property('vector_parameters')};scalars={str(v.get_editor_property('parameter_name')):v.get_editor_property('default_value') for v in c.get_editor_property('scalar_parameters')};margin=max(scalars.get('FoamWidth',60)+11,min(1200,max(150,scalars.get('ReflectionRange',650))))+150
 cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C');actors=[unreal.get_default_object(cls)]+[a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if a.get_class()==cls];states=[]
 for a in actors:
  comp=a.get_component_by_class(unreal.StaticMeshComponent);origin=a.get_actor_location();safe=True
  for i in range(24):
   b=params.get('FoamBounds%02d'%i)
   if not b or b.b<=0:continue
   reach=math.hypot(b.b,b.a)+margin
   if abs(b.r-origin.x)+reach>=9000 or abs(b.g-origin.y)+reach>=5500:safe=False
  comp.set_static_mesh(mesh);comp.set_material(ni,near);comp.set_material(fi,far if safe else near);states.append(dict(actor=a.get_path_name(),far_shading_enabled=safe))
 return dict(selected=True,states=states,near_slot=ni,far_slot=fi)

def refresh_shore_safety(collection=None):
 return assign_selected_surface()

# Final selection replaces only rendering assets; native FFT/foam/wet update graphs remain intact.
def commit():
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization');cfg=json.load(open(os.path.join(folder,'selection.json')))
 if cfg.get('mode')!='shading_lod':raise RuntimeError('Only a validated selection can be committed')
 with open(os.path.join(unreal.Paths.project_dir(),'Config/surface_render.json'),'w') as f:json.dump(cfg,f,indent=2)
 result=assign_selected_surface();unreal.EditorAssetLibrary.save_asset(ROOT+'/Tools/BP_TidalWater');unreal.EditorLevelLibrary.save_current_level()
 with open(os.path.join(folder,'commit.json'),'w') as f:json.dump(dict(status='committed',**result),f,indent=2)

def defer_accept():
 global HANDLE
 state={}
 def tick(dt):
  global HANDLE
  import time
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  try:
   c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C');a=unreal.GameplayStatics.get_all_actors_of_class(world,cls)[0]
   if not state:
    state.update(start=time.perf_counter(),fft=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,'FFTStamp'),wet=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,'WetClock'));return
   if time.perf_counter()-state['start']<2:return
   comp=a.static_mesh_component;mesh=comp.static_mesh;slots=[str(x.material_slot_name) for x in mesh.static_materials];materials=[comp.get_material(i).get_path_name() for i in range(len(slots))];sub=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem);old=unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_Horizon')
   fft=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,'FFTStamp');wet=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,'WetClock');report=dict(status='complete',mesh=mesh.get_path_name(),slot_names=slots,materials=materials,original_render_vertices=sub.get_number_verts(old,0),optimized_render_vertices=sub.get_number_verts(mesh,0),fft_stamp_advance=fft-state['fft'],wet_clock_advance=wet-state['wet'],passed='ShadingLOD' in mesh.get_name() and any('FarLOD' in m for m in materials) and fft>state['fft'] and wet>state['wet'])
   for kind in ['wave','contact']:
    for suffix in ['Before','After']:
     asset=unreal.load_asset(ROOT+'/Materials/M_VerifySurface_'+kind+suffix)
     if asset:unreal.EditorAssetLibrary.save_loaded_asset(asset)
   with open(os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization/acceptance.json'),'w') as f:json.dump(report,f,indent=2)
   unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  except Exception:
   with open(os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization/acceptance.json'),'w') as f:json.dump(dict(status='error',error=traceback.format_exc()),f)
   unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
 HANDLE=unreal.register_slate_post_tick_callback(tick)

def inspect_saved():
 folder=os.path.join(unreal.Paths.project_dir(),'Saved/SurfaceOptimization');path=os.path.join(folder,'acceptance.json');report=json.load(open(path));sub=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
 report['original_render_vertices']=sub.get_number_verts(unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_Horizon'),0);report['optimized_render_vertices']=sub.get_number_verts(unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_ShadingLOD'),0)
 report['editor_vertex_query_valid']=report['original_render_vertices']>0 and report['optimized_render_vertices']>0
 with open(path,'w') as f:json.dump(report,f,indent=2)

def defer_stats():defer('inspect_saved')
