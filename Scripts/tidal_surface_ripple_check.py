import json, time, traceback
import unreal
from tidal_shore_splash import ROOT,FOLDER

def defer():
    variant=(FOLDER/'surface_ripple_variant.txt').read_text().strip()
    state=dict(actor=None,start=0,index=0,profiles=0,samples=[])
    phases=[.45,.465,.48,.49,.505,.52,.54,.58,.76,.97]
    def step():
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        now=time.perf_counter()
        mode=unreal.PropertyAccessChangeNotifyMode.NEVER
        if state['actor'] is None:
            cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            actor=unreal.GameplayStatics.get_all_actors_of_class(world,cls)[0]
            actor.set_editor_property('AutoTide',False,mode)
            actor.set_editor_property('TideHeight',90.,mode)
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            cam.set_actor_location(unreal.Vector(-2800,-1600,410),False,True)
            cam.set_actor_rotation(unreal.Rotator(pitch=-24,yaw=35,roll=0),False)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
            settings={'r.ProfileGPU.ShowUI':0,'r.ProfileGPU.ThresholdPercent':0,'r.ProfileGPU.ShowLeafEvents':1,'r.EmitMeshDrawEvents':1}
            state['cvars']={k:unreal.SystemLibrary.get_console_variable_float_value(k) for k in settings}
            for k,v in settings.items():unreal.SystemLibrary.execute_console_command(world,f'{k} {v}')
            state.update(actor=actor,start=now)
            return
        age=now-state['start']
        if state['profiles']<3:
            if age<2+state['profiles']*1.4:return
            unreal.log('SURFACE_RIPPLE_GPU '+variant+' '+str(state['profiles']))
            unreal.SystemLibrary.execute_console_command(world,'ProfileGPU')
            state['profiles']+=1
            return
        if age<7:return
        actor=state['actor']
        if not state.get('cycle'):
            actor.set_editor_property('AutoTide',True,mode)
            state['cycle']=True
        phase=actor.get_editor_property('TideClock')/actor.get_editor_property('CycleSeconds')
        i=state['index']
        if phase<phases[i]:return
        name=f'surface_ripple_{variant}_{i+1:02d}'
        unreal.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
        state['samples'].append(dict(phase=phase,image=name+'.png'))
        state['index']+=1
        (FOLDER/f'surface_ripple_{variant}.json').write_text(json.dumps(state['samples'],indent=2))
        if state['index']==len(phases):
            for k,v in state['cvars'].items():unreal.SystemLibrary.execute_console_command(world,f'{k} {v}')
            unreal.unregister_slate_post_tick_callback(state['handle'])
    def tick(dt):
        try:step()
        except Exception:
            (FOLDER/f'surface_ripple_{variant}_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(state['handle'])
    state['handle']=unreal.register_slate_post_tick_callback(tick)
