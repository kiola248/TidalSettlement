import json,time,statistics
import unreal
from tidal_shore_splash import ROOT,LABEL,FOLDER

HANDLE=None
def defer():
    global HANDLE
    state=dict(samples=[],timings=[],index=0,t0=0,stage=0)
    def tick(dt):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:
            if state['t0']:unreal.unregister_slate_post_tick_callback(state['handle'])
            return
        now=time.perf_counter()
        if not state['t0']:
            water=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))[0]
            splash=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor) if 'Tidal_SplashLanding' in a.get_actor_label())
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            cam.set_actor_location(unreal.Vector(-2800,-1600,410),False,True)
            cam.set_actor_rotation(unreal.Rotator(pitch=-24,yaw=35,roll=0),False)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
            mode=unreal.PropertyAccessChangeNotifyMode.NEVER
            water.set_editor_property('AutoTide',False,mode)
            water.set_editor_property('TideHeight',90.,mode)
            state.update(water=water,splash=splash,camera=cam,t0=now,last=now,frames=[])
            settings={'r.ProfileGPU.ShowUI':0,'r.ProfileGPU.ThresholdPercent':0,'r.ProfileGPU.ShowLeafEvents':1,'r.ProfileGPU.Pattern':'*','r.EmitMeshDrawEvents':1,'r.GPUCsvStatsEnabled':1,'csv.CompressionMode':0}
            state['cvars']={k:unreal.SystemLibrary.get_console_variable_float_value(k) for k in settings if isinstance(settings[k],int)}
            for k,v in settings.items():unreal.SystemLibrary.execute_console_command(world,f'{k} {v}')
            splash.set_actor_hidden_in_game(True)
            return
        water=state['water'];splash=state['splash']
        if state.get('visibility_pending'):
            if now-state['t0']<.3:return
            state['visibility_pending']=False
            splash.set_actor_hidden_in_game(state['stage']==3)
            if state['stage']==4:
                state['camera'].set_actor_location(unreal.Vector(-12000,-10500,3600),False,True)
            elif state['stage']==5:
                state['camera'].set_actor_location(unreal.Vector(-2800,-1600,410),False,True)
                water.set_editor_property('AutoTide',True,unreal.PropertyAccessChangeNotifyMode.NEVER)
        if state['stage']<5:
            elapsed=now-state['t0']
            if elapsed>1 and not state['frames']:
                unreal.SystemLibrary.execute_console_command(world,'csvprofile startfile=shore_landing_opt_gpu_'+str(state['stage']))
                unreal.SystemLibrary.execute_console_command(world,'csvprofile start')
            if elapsed>1:state['frames'].append((now-state['last'])*1000)
            state['last']=now
            if elapsed<4:return
            unreal.SystemLibrary.execute_console_command(world,'csvprofile stop')
            unreal.log('SHORE_LANDING_OPT_STAGE '+str(state['stage']))
            unreal.SystemLibrary.execute_console_command(world,'ProfileGPU')
            frames=sorted(state['frames'])
            state['timings'].append(dict(enabled=state['stage'] in (1,2,4),view='far' if state['stage']==4 else 'shore',frames=len(frames),median_ms=statistics.median(frames),p95_ms=frames[int((len(frames)-1)*.95)]))
            state['stage']+=1
            state['visibility_pending']=True
            state.update(t0=now,frames=[])

            return
        phase=water.get_editor_property('TideClock')/water.get_editor_property('CycleSeconds')
        i=state['index']
        if phase<[.03,.32,.45,.465,.48,.49,.505,.52,.54,.58,.76,.97][i]:return
        name=['low','rising','impact_01','impact_02','impact_03','high','impact_04','impact_05','impact_06','ebb_early','ebb','low_return'][i]
        collection=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
        state['samples'].append(dict(phase=phase,frame=name,tide=water.get_editor_property('TideHeight'),strength=unreal.MaterialLibrary.get_scalar_parameter_value(world,collection,'FoamStrength')))
        unreal.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
        state['index']+=1
        (FOLDER/'review.json').write_text(json.dumps(dict(timings=state['timings'],samples=state['samples']),indent=2))
        if state['index']==12:
            for k,v in state['cvars'].items():unreal.SystemLibrary.execute_console_command(world,f'{k} {v}')
            unreal.unregister_slate_post_tick_callback(state['handle'])
    HANDLE=unreal.register_slate_post_tick_callback(tick)
    state['handle']=HANDLE





