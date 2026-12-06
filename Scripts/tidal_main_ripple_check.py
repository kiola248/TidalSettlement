import json,time,traceback
import unreal
from tidal_main_ripple import ROOT,FOLDER,MAT

def defer():
    config=json.loads((FOLDER/'build.json').read_text())
    state=dict(world=None,i=0,shots=[])
    def toggle(world,collection,name,value):unreal.MaterialLibrary.set_scalar_parameter_value(world,collection,name,value)
    def step():
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        collection=unreal.load_asset(MAT+'MPC_TidalState')
        if state['world'] is None:
            cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            water=unreal.GameplayStatics.get_all_actors_of_class(world,cls)[0]
            mode=unreal.PropertyAccessChangeNotifyMode.NEVER
            water.set_editor_property('AutoTide',False,mode)
            water.set_editor_property('TideHeight',85.,mode)
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            x,y=config['center'];nx,ny=config['normal']
            eye=unreal.Vector(x+nx*580+150,y+ny*580,430)
            focus=unreal.Vector(x+nx*100,y+ny*100,85)
            cam.set_actor_location(eye,False,True)
            cam.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye,focus),False)
            cam.camera_component.set_field_of_view(56.)
            pc=unreal.GameplayStatics.get_player_controller(world,0)
            pc.set_view_target_with_blend(cam,0)
            toggle(world,collection,'MainRipplePreview',1)
            state.update(world=world,water=water,pc=pc)
            return
        clock=unreal.MaterialLibrary.get_scalar_parameter_value(world,collection,'WaveTime')
        cases=[(3.25+.91,'first_impact'),(6.5+1.25,'two_impacts'),(9.75+1.85,'overlap_wall'),(13+2.8,'decay')]
        i=state['i']
        if clock<cases[i][0]:return
        name=cases[i][1]
        unreal.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
        target=unreal.load_asset(MAT+'RT_MainRippleB')
        result=unreal.RenderingLibrary.read_render_target_raw(world,target,False)
        pixels=result[1] if isinstance(result,tuple) else result
        if len(pixels)!=128*128:raise RuntimeError('Unexpected ripple readback size')
        vals=[(x,y,pixels[y*128+x].r-.5,pixels[y*128+x].g-.5) for y in [11,15,21,28] for x in range(43,86,4)]
        state['shots'].append(dict(name=name,wave_time=clock,peak=max(abs(v[2]) for v in vals),samples=vals))
        (FOLDER/'review.json').write_text(json.dumps(state['shots'],indent=2))
        state['i']+=1
        if state['i']==len(cases):
            toggle(world,collection,'MainRipplePreview',0)
            unreal.unregister_slate_post_tick_callback(state['handle'])
    def tick(dt):
        try:step()
        except Exception:
            (FOLDER/'review_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(state['handle'])
    state['handle']=unreal.register_slate_post_tick_callback(tick)

