"""Editor-only preparation of a separate native-runtime benchmark map."""
import unreal,os,json,math,traceback,hashlib
ROOT='/Game/TidalSettlement';HANDLE=None

def stage():
 from pathlib import Path
 folder=Path(unreal.Paths.project_dir())/'Saved/Standalone1080';folder.mkdir(parents=True,exist_ok=True)
 original=Path(unreal.Paths.project_dir())/'Content/TidalSettlement/Maps/L_Tidal_Blockout.umap';before=hashlib.sha256(original.read_bytes()).hexdigest()
 # Remove only our temporary editor trigger before cloning the map.
 unreal.EditorLoadingAndSavingUtils.reload_packages([unreal.load_package(ROOT+'/Tools/BP_TidalRoad')],unreal.ReloadPackagesInteractionMode.ASSUME_POSITIVE)
 import tidal_editor,importlib
 importlib.reload(tidal_editor);road=tidal_editor.controller();spline=tidal_editor.spline_of(road);layout,at,samples,cfg=tidal_editor.plan(road,spline)
 route=[];selected={0,10};branches=[]
 for point in samples[2:-2:2]:
  pos,tangent=at(point[3]);route.append(tuple(pos))
  for b in layout['houses']:
   if b['id'] not in selected:continue
   anchor=b['anchor']
   if math.hypot(anchor[0]-pos[0],anchor[1]-pos[1])>120:continue
   selected.remove(b['id']);v=(-math.sin(b['angle'])*b['side'],math.cos(b['angle'])*b['side']);edge=cfg['width']/2+cfg['sidewalk'];rise=b['stairs']['rise']
   edgepoint=(anchor[0]+v[0]*(edge-35),anchor[1]+v[1]*(edge-35),anchor[2]);top=(anchor[0]+v[0]*(edge+cfg['setback']-80),anchor[1]+v[1]*(edge+cfg['setback']-80),anchor[2]+rise)
   route.extend([tuple(anchor),edgepoint,top,edgepoint,tuple(anchor),tuple(pos)]);branches.append(dict(id=b['id'],route_end_index=len(route)-4,rise_cm=rise))
 assert len(route)>10 and branches,'Benchmark must include a road and at least one real stair route'
 unreal.EditorAssetLibrary.save_asset(ROOT+'/Tests/BP_StandaloneBenchmark')
 template=ROOT+'/Maps/L_Tidal_Blockout';target=ROOT+'/Tests/L_Standalone1080'
 level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
 if unreal.EditorAssetLibrary.does_asset_exist(target):assert level.load_level(target)
 else:assert level.new_level_from_template(target,template)
 actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);all_actors=actors.get_all_level_actors();water=next(a for a in all_actors if a.get_class().get_name()=='BP_TidalWater_C');camera=next(a for a in all_actors if isinstance(a,unreal.CameraActor))
 camera.set_actor_location(unreal.Vector(-6500,-9000,1800),False,True);camera.set_actor_rotation(unreal.Rotator(pitch=-8,yaw=45,roll=0),False);camera.camera_component.set_field_of_view(60)
 for k,v in dict(AutoTide=True,TideHeight=-140,WetHistoryHeight=-140,LowTide=-140,HighTide=140,CycleSeconds=60).items():water.set_editor_property(k,v,unreal.PropertyAccessChangeNotifyMode.NEVER)
 # The generated meshes stay intact; the editor Python road controller is unnecessary at runtime.
 removed=[]
 for a in all_actors:
  if a.get_class().get_name() in ['BP_TidalRoad_C','BP_StandaloneBenchmark_C']:removed.append(a.get_path_name());actors.destroy_actor(a)
 cls=unreal.load_class(None,ROOT+'/Tests/BP_StandaloneBenchmark.BP_StandaloneBenchmark_C');h=actors.spawn_actor_from_class(cls,unreal.Vector(0,0,0));h.set_actor_label('Standalone 1080p Benchmark');h.set_editor_property('Camera',camera);h.set_editor_property('Water',water);h.set_editor_property('Route',[unreal.Vector(*p) for p in route])
 unreal.EditorAssetLibrary.save_asset(ROOT+'/Tests/BP_StandaloneBenchmark');assert level.save_current_level()
 report=dict(status='ready',map=target,route=route,stairs=branches,removed_editor_only_controllers=removed,production_map_sha256_before=before,production_map_sha256_after=hashlib.sha256(original.read_bytes()).hexdigest(),quit_editor_available=hasattr(unreal.SystemLibrary,'quit_editor'),pid=os.getpid())
 with open(folder/'stage.json','w') as f:json.dump(report,f,indent=2)
 assert level.load_level(template)
 unreal.log('TIDAL_STANDALONE_MAP_READY '+target)

def defer():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  try:stage()
  except Exception:
   folder=os.path.join(unreal.Paths.project_dir(),'Saved/Standalone1080');os.makedirs(folder,exist_ok=True)
   with open(os.path.join(folder,'stage_error.json'),'w') as f:json.dump(dict(error=traceback.format_exc()),f)
   unreal.log_error(traceback.format_exc())
 HANDLE=unreal.register_slate_post_tick_callback(tick)

def defer_launch():
 global HANDLE
 def tick(dt):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  try:
   from pathlib import Path
   import subprocess
   folder=Path(unreal.Paths.project_dir())/'Saved/Standalone1080';cfg=json.load(open(folder/'launch_config.json'));mode=cfg.get('mode','pilot')
   unreal.EditorLoadingAndSavingUtils.reload_packages([unreal.load_package(ROOT+'/Tools/BP_TidalRoad')],unreal.ReloadPackagesInteractionMode.ASSUME_POSITIVE)
   # The editor is our freshly started test session; release it to avoid double rendering.
   output=open(folder/('launcher_'+mode+'.log'),'wb');process=subprocess.Popen([cfg['python_exe'],str(Path(unreal.Paths.project_dir())/'Scripts/run_standalone_process.py'),mode,str(os.getpid())],stdout=output,stderr=subprocess.STDOUT,creationflags=0x08000000)
   with open(folder/'launch.json','w') as f:json.dump(dict(status='launched',mode=mode,editor_pid=os.getpid(),launcher_pid=process.pid),f,indent=2)
   unreal.SystemLibrary.quit_editor()
  except Exception:
   with open(os.path.join(unreal.Paths.project_dir(),'Saved/Standalone1080/launch_error.json'),'w') as f:json.dump(dict(error=traceback.format_exc()),f)
 HANDLE=unreal.register_slate_post_tick_callback(tick)

