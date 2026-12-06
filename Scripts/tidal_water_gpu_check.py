"""Repeatable GPU captures of the live near-shore materials."""
import json
import time
import traceback
from pathlib import Path
import unreal


def defer():
    folder=Path(unreal.Paths.project_dir())/'Saved/WaterDetailReview'
    variant=(folder/'gpu_variant.txt').read_text().strip()
    state=dict(index=0)
    cvars={'r.ProfileGPU.ShowUI':0,'r.ProfileGPU.ThresholdPercent':0,
           'r.ProfileGPU.ShowLeafEvents':1,'r.EmitMeshDrawEvents':1}

    def command(world, value):
        unreal.SystemLibrary.execute_console_command(world,value)

    def capture(dt):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            return
        now=time.perf_counter()
        if 'next' not in state:
            cls=unreal.load_class(None,'/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater_C')
            actor=unreal.GameplayStatics.get_all_actors_of_class(world,cls)[0]
            mode=unreal.PropertyAccessChangeNotifyMode.NEVER
            actor.set_editor_property('AutoTide',False,mode)
            actor.set_editor_property('TideHeight',100.,mode)
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            cam.set_actor_location(unreal.Vector(-2800,-1600,410),False,True)
            cam.set_actor_rotation(unreal.Rotator(pitch=-24,yaw=35,roll=0),False)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
            state.update(next=now+5,restore={key:unreal.SystemLibrary.get_console_variable_float_value(key) for key in cvars})
            for key,value in cvars.items():
                command(world,f'{key} {value}')
            return
        if now < state['next']:
            return
        index=state['index']
        if index<6:
            unreal.log(f'WATER_GPU_FRAME {variant} {index}')
            command(world,'ProfileGPU')
            state.update(index=index+1,next=now+1.4)
        elif index<8:
            shot=folder/f'gpu_{variant}_{index-5}.png'
            command(world,f'HighResShot 1280x720 filename="{shot}"')
            state.update(index=index+1,next=now+1.2)
        else:
            for key,value in state['restore'].items():
                command(world,f'{key} {value}')
            (folder/f'gpu_{variant}.json').write_text(json.dumps(dict(profiles=6,tide_cm=100)))
            unreal.unregister_slate_post_tick_callback(handle)

    def tick(dt):
        try:
            capture(dt)
        except Exception:
            (folder/f'gpu_{variant}_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(handle)

    handle=unreal.register_slate_post_tick_callback(tick)

