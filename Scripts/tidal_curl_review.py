import json, math, time, traceback
import unreal
from tidal_curl_prototype import ROOT,FOLDER,LABELS

def defer():
    configuration=json.loads((FOLDER/'build.json').read_text())
    tests=[('weak',.18,True,True),('rising',.47,True,True),('overflow',1.,True,True),
           ('sheet_gpu',1.,True,False),('spray_gpu',1.,False,True),('ebb',1.,True,True)]
    state=dict(index=-1,records=[])
    def cmd(world,command):unreal.SystemLibrary.execute_console_command(world,command)
    def advance(now):
        state['index']+=1
        idx=state['index'];world=state['world']
        if idx==len(tests):
            for k,v in state['cvars'].items():cmd(world,f'{k} {v}')
            (FOLDER/'review.json').write_text(json.dumps(state['records'],indent=2))
            unreal.unregister_slate_post_tick_callback(state['handle']);return
        name,tier,sheet,spray=tests[idx]
        tide=configuration['top']-78 if name!='ebb' else configuration['top']-172
        state['water'].set_editor_property('TideHeight',tide,unreal.PropertyAccessChangeNotifyMode.NEVER)
        for actor,mi,visible in zip(state['actors'],state['mids'],(sheet,spray)):
            actor.set_actor_hidden_in_game(not visible)
            mi.set_scalar_parameter_value('ImpactPreview',tier)
            mi.set_scalar_parameter_value('PreviewPhase',.54)
        for actor in state['ambient']:actor.set_actor_hidden_in_game(name.endswith('_gpu') or actor.get_actor_label()=='Tidal_SplashLanding')
        state.update(start=now,count=0)
        f=min(1.,max(0.,(tide-configuration['top']+185)/100))
        rise=(7+153*tier**1.16)*(.4+.6*f*f*(3-2*f))*math.sin(1.82)
        state['records'].append(dict(name=name,tier=tier,tide=tide,crest=tide+rise,top=configuration['top'],over_cm=tide+rise-configuration['top']))
    def step():
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        now=time.perf_counter()
        if state['index']==-1:
            meshes=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor)
            labels={a.get_actor_label():a for a in meshes}
            actors=[labels[label] for label in LABELS]
            mids=[a.static_mesh_component.create_dynamic_material_instance(0) for a in actors]
            ambient=[a for label,a in labels.items() if label.startswith('Tidal_SplashLanding') or label=='Tidal_ShoreSplash']
            wcls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            water=unreal.GameplayStatics.get_all_actors_of_class(world,wcls)[0]
            water.set_editor_property('AutoTide',False,unreal.PropertyAccessChangeNotifyMode.NEVER)
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            x,y=configuration['center'];nx,ny=configuration['normal'];tx,ty=configuration['tangent']
            look=unreal.Vector(x,y,configuration['top']-35)
            distance=max(440,configuration['width']*1.25)
            eye=unreal.Vector(x+nx*distance+tx*190,y+ny*distance+ty*190,configuration['top']+125)
            cam.set_actor_location(eye,False,True)
            cam.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye,look),False)
            cam.camera_component.set_field_of_view(55)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
            settings={'r.ProfileGPU.ShowUI':0,'r.ProfileGPU.ThresholdPercent':0,'r.ProfileGPU.ShowLeafEvents':1,'r.EmitMeshDrawEvents':1}
            values={k:unreal.SystemLibrary.get_console_variable_float_value(k) for k in settings}
            for k,v in settings.items():cmd(world,f'{k} {v}')
            state.update(world=world,actors=actors,mids=mids,ambient=ambient,water=water,cvars=values)
            advance(now)
            return
        name=tests[state['index']][0]
        elapsed=now-state['start']
        if elapsed<1+state['count']*1.15:return
        if name.endswith('_gpu'):
            if state['count']<3:
                unreal.log('CURL_GPU '+name+' '+str(state['count']))
                cmd(world,'ProfileGPU')
                state['count']+=1;return
        elif state['count']==0:
            cmd(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
            state['count']=1;return
        advance(now)
    def tick(dt):
        try:step()
        except Exception:
            (FOLDER/'review_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(state['handle'])
    state['handle']=unreal.register_slate_post_tick_callback(tick)




