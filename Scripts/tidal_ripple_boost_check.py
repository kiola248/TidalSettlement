import json
import unreal
from tidal_shore_splash import ROOT,FOLDER

def defer():
    state=dict(actor=None,index=0,samples=[])
    phases=[.45,.465,.48,.49,.505,.52,.54,.58,.76,.97]
    def tick(dt):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['actor'] is None:
            water_class=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            state['actor']=unreal.GameplayStatics.get_all_actors_of_class(world,water_class)[0]
            state['actor'].set_editor_property('AutoTide',True,unreal.PropertyAccessChangeNotifyMode.NEVER)
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            cam.set_actor_location(unreal.Vector(-2800,-1600,410),False,True)
            cam.set_actor_rotation(unreal.Rotator(pitch=-24,yaw=35,roll=0),False)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
        actor=state['actor']
        phase=actor.get_editor_property('TideClock')/actor.get_editor_property('CycleSeconds')
        i=state['index']
        if phase<phases[i]:return
        name=f'ripple_boost_{i+1:02d}'
        unreal.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
        state['samples'].append(dict(phase=phase,image=name+'.png'))
        state['index']+=1
        (FOLDER/'ripple_boost_review.json').write_text(json.dumps(state['samples'],indent=2))
        if state['index']==len(phases):unreal.unregister_slate_post_tick_callback(state['handle'])
    state['handle']=unreal.register_slate_post_tick_callback(tick)
