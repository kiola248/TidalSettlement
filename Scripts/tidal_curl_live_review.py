import json,time,traceback
import unreal
from tidal_curl_prototype import ROOT,FOLDER,LABELS

def defer():
    configuration=json.loads((FOLDER/'build.json').read_text())
    state=dict(world=None,i=0,shots=[])
    impact=unreal.load_asset(ROOT+'/Materials/MPC_CurlImpact')
    def step():
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        now=time.perf_counter()
        if state['world'] is None:
            wcls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            tide=unreal.GameplayStatics.get_all_actors_of_class(world,wcls)[0]
            mode=unreal.PropertyAccessChangeNotifyMode.NEVER
            tide.set_editor_property('AutoTide',False,mode)
            tide.set_editor_property('TideHeight',100.,mode)
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            x,y=configuration['center'];nx,ny=configuration['normal'];tx,ty=configuration['tangent']
            eye=unreal.Vector(x+nx*510+tx*180,y+ny*510+ty*180,configuration['top']+155)
            focus=unreal.Vector(x,y,configuration['top'])
            cam.set_actor_location(eye,False,True)
            cam.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye,focus),False)
            cam.camera_component.set_field_of_view(58.)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
            for actor in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor):
                label=actor.get_actor_label()
                if label.startswith('Tidal_SplashLanding') or label=='Tidal_ShoreSplash':actor.set_actor_hidden_in_game(True)
            unreal.GameplayStatics.set_global_time_dilation(world,4.)
            state.update(world=world,tide=tide,start=now,next=now+1,next_wave=.18,low=False)
            return
        c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
        wave=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,'WaveTime')
        if now<state['next'] or wave<state['next_wave']:return
        i=state['i']
        name=f'near_surge_{"ebb" if state["low"] else "high"}_{i:02d}'
        unreal.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
        c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
        state['shots'].append(dict(image=name+'.png',tide=state['tide'].get_editor_property('TideHeight'),wave_time=unreal.MaterialLibrary.get_scalar_parameter_value(world,c,'WaveTime')))
        if impact:
            values=state['shots'][-1]
            for name in ('CurlImpactHeight','CurlImpactStrength'):
                values[name]=unreal.MaterialLibrary.get_scalar_parameter_value(world,impact,name)
            for name in ('CurlPacketStamp','WaveAmplitudeScale','WaveSpeedScale','WaveSteepness'):
                values[name]=state['tide'].get_editor_property(name)
        (FOLDER/'near_surge_review.json').write_text(json.dumps(state['shots'],indent=2))
        state['i']+=1
        state['next']=now+.24
        state['next_wave']=wave+.38
        if i==18:
            state['tide'].set_editor_property('TideHeight',-60.,unreal.PropertyAccessChangeNotifyMode.NEVER)
            state['low']=True
            state['next']=now+1.6
        if i==25:
            unreal.GameplayStatics.set_global_time_dilation(world,1.)
            unreal.unregister_slate_post_tick_callback(state['handle'])
    def tick(dt):
        try:step()
        except Exception:
            (FOLDER/'near_surge_review_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(state['handle'])
    state['handle']=unreal.register_slate_post_tick_callback(tick)

