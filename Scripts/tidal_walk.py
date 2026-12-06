"""Third-person setup and live CharacterMovement traversal checks."""
import unreal, os, json, traceback, math, time
ROOT='/Game/TidalSettlement'
ES=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
HANDLE=None

def output(data):
    path=os.path.join(unreal.Paths.project_dir(),'Saved/walk_setup_report.json')
    with open(path,'w') as f:json.dump(data,f,indent=2)
    unreal.log('TIDAL_WALK '+str(data))

def setup():
    import gc
    for old in gc.get_objects():
        if type(old).__name__=='WalkTests' and hasattr(old,'handle'):
            try:unreal.unregister_slate_post_tick_callback(old.handle)
            except Exception:pass
    ar=unreal.AssetRegistryHelpers.get_asset_registry()
    ar.scan_paths_synchronous(['/Game/ThirdPerson','/Game/Characters','/Game/Input'],True)
    source='/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter'
    target=ROOT+'/Player/BP_TidalCharacter'
    if not unreal.EditorAssetLibrary.does_asset_exist(target):
        if not unreal.EditorAssetLibrary.duplicate_asset(source,target):raise RuntimeError('Cannot duplicate official character')
    cls=unreal.load_class(None,target+'.BP_TidalCharacter_C')
    cdo=unreal.get_default_object(cls)
    move=cdo.get_component_by_class(unreal.CharacterMovementComponent)
    move.set_editor_property('max_step_height',35.0)
    move.set_editor_property('max_walk_speed',350.0)
    move.set_editor_property('walkable_floor_angle',46.0)
    cap=cdo.get_component_by_class(unreal.CapsuleComponent)
    cap.set_capsule_size(34,88)
    gm=ROOT+'/Player/BP_TidalGameMode'
    if not unreal.EditorAssetLibrary.does_asset_exist(gm):
        unreal.EditorAssetLibrary.duplicate_asset('/Game/ThirdPerson/Blueprints/BP_ThirdPersonGameMode',gm)
    gcls=unreal.load_class(None,gm+'.BP_TidalGameMode_C')
    unreal.get_default_object(gcls).set_editor_property('default_pawn_class',cls)
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property('default_game_mode',gcls)
    spline=next(a for a in ES.get_all_level_actors() if a.get_class().get_name()=='BP_TidalRoad_C').get_component_by_class(unreal.SplineComponent)
    p=spline.get_location_at_distance_along_spline(200,unreal.SplineCoordinateSpace.WORLD)
    t=spline.get_direction_at_distance_along_spline(200,unreal.SplineCoordinateSpace.WORLD)
    starts=[a for a in ES.get_all_level_actors() if isinstance(a,unreal.PlayerStart)]
    start=starts[0] if starts else ES.spawn_actor_from_class(unreal.PlayerStart,p)
    start.set_actor_location(p+unreal.Vector(0,0,100),False,False)
    start.set_actor_rotation(unreal.Rotator(yaw=math.degrees(math.atan2(t.y,t.x))),False)
    start.set_actor_label('Tidal Player Start')
    for asset in [target,gm]:unreal.EditorAssetLibrary.save_asset(asset)
    unreal.EditorLevelLibrary.save_current_level()
    output(dict(status='ready',character=cls.get_path_name(),mesh=str(cdo.get_component_by_class(unreal.SkeletalMeshComponent).get_editor_property('skeletal_mesh_asset')),step_height=move.max_step_height,capsule_radius=cap.get_scaled_capsule_radius()))

def defer():
    global HANDLE
    def tick(delta):
        global HANDLE
        unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
        try:setup();arm_tests()
        except Exception:output(dict(status='error',traceback=traceback.format_exc()))
    HANDLE=unreal.register_slate_post_tick_callback(tick)

class WalkTests:
    """Drive the possessed character with movement input, never teleport within a case."""
    def __init__(self):
        import tidal_editor
        actor=tidal_editor.controller();spline=tidal_editor.spline_of(actor)
        result,at,samples,cfg=tidal_editor.plan(actor,spline)
        self.cases=[];self.results=[];self.active=None;self.world=None;self.character=None
        for offset in [0,-(cfg['width']+cfg['sidewalk'])/2,(cfg['width']+cfg['sidewalk'])/2]:
            points=[]
            for p in samples[2:-2:2]:
                pos,t=at(p[3]);angle=math.atan2(t[1],t[0])
                points.append((pos[0]-math.sin(angle)*offset,pos[1]+math.cos(angle)*offset,pos[2]))
            self.cases.append(dict(name='road' if offset==0 else 'sidewalk_'+str(offset),points=points,kind='walk'))
            if offset==0:self.cases.append(dict(name='road_reverse',points=list(reversed(points)),kind='walk'))
        for b in result['houses']:
            p=b['anchor'];v=(-math.sin(b['angle'])*b['side'],math.cos(b['angle'])*b['side'])
            edge=cfg['width']/2+cfg['sidewalk'];rise=b['stairs']['rise']
            def point(distance,z):return (p[0]+v[0]*distance,p[1]+v[1]*distance,z)
            route=[point(0,p[2]),point(edge-35,p[2]),point(edge+cfg['setback']-50,p[2]+rise)]
            for direction,points in [('up',route),('down',list(reversed(route)))]:
                self.cases.append(dict(name='entry_%02d_%s'%(b['id'],direction),points=points,kind='walk'))
            self.cases.append(dict(name='wall_%02d'%b['id'],points=[route[-1],point(edge+cfg['setback']+150,p[2]+rise)],kind='wall',wall_edge=point(edge+cfg['setback']-7,p[2]+rise),normal=v))
        self.handle=unreal.register_slate_post_tick_callback(self.tick)
        self.save('armed')
    def save(self,status):
        path=os.path.join(unreal.Paths.project_dir(),'Saved/walk_collision_report.json')
        with open(path,'w') as f:json.dump(dict(status=status,total=len(self.cases)+len(self.results)+(1 if self.active else 0),completed=len(self.results),passed=sum(r['passed'] for r in self.results),failed=sum(not r['passed'] for r in self.results),current=self.active['name'] if self.active else None,results=self.results),f,indent=2)
    def finish(self,passed,reason):
        p=self.character.get_actor_location()
        self.results.append(dict(name=self.active['name'],passed=bool(passed),reason=reason,end=[p.x,p.y,p.z],elapsed_game_seconds=round(self.now-self.start_time,2)))
        self.active=None;self.save('running')
    def tick(self,delta):
        try:self.step(delta)
        except Exception:
            unreal.unregister_slate_post_tick_callback(self.handle)
            self.save('error');output(dict(status='test_error',traceback=traceback.format_exc()))
    def step(self,delta):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        char=unreal.GameplayStatics.get_player_character(world,0)
        if char is None:return
        self.world=world;self.character=char;self.now=unreal.GameplayStatics.get_time_seconds(world)
        move=char.get_component_by_class(unreal.CharacterMovementComponent)
        if self.active is None:
            if not self.cases:
                unreal.unregister_slate_post_tick_callback(self.handle)
                self.save('complete');unreal.log('TIDAL_WALK_TESTS_COMPLETE');return
            self.active=self.cases.pop(0);self.index=1;self.start_time=self.now;self.settle=self.now+.5
            self.last_progress=self.now;self.best=1e9
            p=self.active['points'][0];q=self.active['points'][1]
            move.stop_movement_immediately()
            char.set_actor_location(unreal.Vector(p[0],p[1],p[2]+90.5),False,True)
            char.set_actor_rotation(unreal.Rotator(yaw=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))),False)
            pc=unreal.GameplayStatics.get_player_controller(world,0)
            pc.set_control_rotation(unreal.Rotator(pitch=-12,yaw=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))))
            self.save('running');return
        if self.now<self.settle:return
        p=char.get_actor_location();target=self.active['points'][self.index]
        dx,dy=target[0]-p.x,target[1]-p.y;dist=math.hypot(dx,dy)
        if self.active['kind']=='wall':
            if self.now-self.settle>1.7:
                wall=self.active['wall_edge'];v=self.active['normal'];gap=(wall[0]-p.x)*v[0]+(wall[1]-p.y)*v[1]
                self.finish(28<=gap<=45 and abs(p.z-88-self.active['points'][0][2])<8,'wall_gap_cm=%.2f'%gap);return
        elif dist<20:
            if self.index==len(self.active['points'])-1:
                err=p.z-88-target[2]
                self.finish(abs(err)<10 and not move.is_falling(),'feet_error_cm=%.2f'%err);return
            self.index+=1;self.best=1e9;self.last_progress=self.now;return
        if dist<self.best-3:self.best=dist;self.last_progress=self.now
        if self.active['kind']=='walk' and self.now-self.last_progress>2.5:
            self.finish(False,'blocked at waypoint %d, distance %.1f'%(self.index,dist));return
        if self.now-self.start_time>75:
            self.finish(False,'case timeout');return
        # A real movement input feeds the same CharacterMovement sweeps as WASD.
        char.add_movement_input(unreal.Vector(dx/max(dist,.001),dy/max(dist,.001),0),min(1.0,dist/100.0),False)

RUNNER=None
def arm_tests():
    global RUNNER
    RUNNER=WalkTests()




if __name__=='__main__':defer()

