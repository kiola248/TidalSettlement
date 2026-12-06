import json,time,traceback
import unreal
from tidal_landing_groups import ROOT,FOLDER,BASE,PREFIX

HANDLE=None

def defer():
    global HANDLE
    state=dict(world=None,start=0.,stage=-1,walk=[],profiles=[],cycle=[])
    poses=[(-2800,-1600,410),(-12000,-10500,3600)]
    def command(world,text):unreal.SystemLibrary.execute_console_command(world,text)
    def shot(world,name):command(world,'HighResShot 1280x720 filename="'+str(FOLDER/(name+'.png'))+'"')
    def save(status):
        (FOLDER/'landing_groups_review.json').write_text(json.dumps(dict(status=status,profiles=state['profiles'],walk=state['walk'],cycle=state['cycle']),indent=2))
    def profile_setup(index,now):
        state.update(stage=index,start=now,shot_taken=False)
        optimized=index%2==1
        state['baseline'].set_actor_hidden_in_game(optimized)
        for actor in state['groups']:actor.set_actor_hidden_in_game(not optimized)
        state['cam'].set_actor_location(unreal.Vector(*poses[index//2]),False,True)
    def tick(dt):
        try:step()
        except Exception:
            (FOLDER/'landing_groups_review_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(HANDLE)
    def step():
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        now=time.perf_counter()
        mode=unreal.PropertyAccessChangeNotifyMode.NEVER
        if state['world'] is None:
            by_label={a.get_actor_label():a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor)}
            water=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))[0]
            cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            pc=unreal.GameplayStatics.get_player_controller(world,0)
            pawn=pc.get_controlled_pawn()
            cam.set_actor_rotation(unreal.Rotator(pitch=-24,yaw=35,roll=0),False)
            pc.set_view_target_with_blend(cam,0)
            water.set_editor_property('AutoTide',False,mode)
            water.set_editor_property('TideHeight',90.,mode)
            road=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,ROOT+'/Tools/BP_TidalRoad.BP_TidalRoad_C'))[0]
            spline=road.get_component_by_class(unreal.SplineComponent)
            settings={'r.ProfileGPU.ShowUI':0,'r.ProfileGPU.ThresholdPercent':0,'r.ProfileGPU.ShowLeafEvents':1,'r.EmitMeshDrawEvents':1}
            cvars={k:unreal.SystemLibrary.get_console_variable_int_value(k) for k in settings}
            for k,v in settings.items():command(world,f'{k} {v}')
            state.update(world=world,water=water,cam=cam,pc=pc,pawn=pawn,spline=spline,baseline=by_label[BASE],groups=[a for label,a in by_label.items() if label.startswith(PREFIX)],cvars=cvars)
            profile_setup(0,now)
            return
        stage=state['stage'];elapsed=now-state['start']
        if stage<4:
            if elapsed>=2 and len(state['profiles'])==stage:
                label=['near_before','near_after','far_before','far_after'][stage]
                unreal.log('LANDING_GROUPS_GPU '+label)
                command(world,'ProfileGPU')

                state['profiles'].append(label)
            if elapsed>=2.85 and not state['shot_taken']:
                shot(world,'groups_'+state['profiles'][-1])
                state['shot_taken']=True
            if elapsed<3.9:return
            if stage<3:profile_setup(stage+1,now);return
            pawn=state['pawn'];pc=state['pc'];spline=state['spline']
            pc.set_view_target_with_blend(pawn,0)
            state.update(stage=4,start=now,distance=200.,last=now,walk_start=pawn.get_actor_location(),next_walk=0.)
            return
        if stage==4:
            spline=state['spline'];pawn=state['pawn'];position=pawn.get_actor_location()
            target_distance=min(spline.get_spline_length(),state['distance']+220)
            target=spline.get_location_at_distance_along_spline(target_distance,unreal.SplineCoordinateSpace.WORLD)
            delta=target-position;delta.z=0
            gap=delta.length()
            if gap<290:state['distance']=min(spline.get_spline_length()-220,state['distance']+max(0,now-state['last'])*300)
            state['last']=now
            if gap>25:pawn.add_movement_input(delta/gap,.78,True)
            if elapsed>=state['next_walk']:
                camera=state['pc'].player_camera_manager.get_camera_location()
                if not state['walk']:
                    state['first_group']=min(state['groups'],key=lambda a:(a.get_actor_bounds(False)[0]-camera).length())
                location=state['first_group'].get_actor_bounds(False)[0]
                dist=(location-camera).length()
                state['walk'].append(dict(seconds=elapsed,travel_cm=(position-state['walk_start']).length(),camera_to_first_group_cm=dist,group=state['first_group'].get_actor_label(),cutoff_cm=state['first_group'].static_mesh_component.get_editor_property('cached_max_draw_distance')))
                shot(world,f'groups_walk_{len(state["walk"]):02d}')
                state['next_walk']+=3
            if elapsed<22:return
            state['pc'].set_view_target_with_blend(state['cam'],0)
            state['cam'].set_actor_location(unreal.Vector(*poses[0]),False,True)
            state['water'].set_editor_property('AutoTide',True,mode)
            state.update(stage=5,start=now)
            save('walking_complete')
            return
        water=state['water']
        phase=water.get_editor_property('TideClock')/water.get_editor_property('CycleSeconds')
        i=len(state['cycle'])
        if phase<[.49,.76,.97][i]:return
        name=['high','ebb','low'][i]
        shot(world,'groups_cycle_'+name)
        state['cycle'].append(dict(phase=phase,tide=water.get_editor_property('TideHeight'),frame=name))
        save('complete' if i==2 else 'running')
        if i==2:
            for k,v in state['cvars'].items():command(world,f'{k} {v}')
            unreal.unregister_slate_post_tick_callback(HANDLE)
    HANDLE=unreal.register_slate_post_tick_callback(tick)

