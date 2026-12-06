import unreal,json,os,traceback
HANDLE=None
def defer():
 global HANDLE
 def tick(delta):
  global HANDLE
  unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
  folder=os.path.join(unreal.Paths.project_dir(),'Saved/PerformanceBaseline');result={}
  try:
   paths=['/Game/TidalSettlement/Tools/BP_TidalWater','/Game/TidalSettlement/Tools/BP_TidalRoad']
   packages=[unreal.load_package(p) for p in paths]
   result['reload']=str(unreal.EditorLoadingAndSavingUtils.reload_packages(packages,unreal.ReloadPackagesInteractionMode.ASSUME_POSITIVE))
   result['success']=True
  except Exception:result={'success':False,'error':traceback.format_exc()}
  with open(os.path.join(folder,'restoration.json'),'w') as f:json.dump(result,f,indent=2)
 HANDLE=unreal.register_slate_post_tick_callback(tick)

