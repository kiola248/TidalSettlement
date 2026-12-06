"""Editor-only spline generator. Invoked by BP_TidalRoad.RebuildSettlement."""
import unreal,math,json,os,sys,importlib,time
SCRIPT_DIR=os.path.join(unreal.Paths.project_dir(),'Scripts')
if SCRIPT_DIR not in sys.path:sys.path.insert(0,SCRIPT_DIR)
import tidal_rules
importlib.reload(tidal_rules)
ES=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ROOT='/Game/TidalSettlement'
TAG='TidalGeneratedV2'
def controller():
    actors=[a for a in ES.get_all_level_actors() if a.get_class().get_name()=='BP_TidalRoad_C']
    if len(actors)!=1:raise RuntimeError('Exactly one BP_TidalRoad controller is required')
    return actors[0]
def spline_of(actor):
    return actor.get_component_by_class(unreal.SplineComponent)
def initialize(actor,spline):
    if 'TidalInitialized' in [str(t) for t in actor.tags]:return
    cfg=json.load(open(os.path.join(unreal.Paths.project_dir(),'Config/layout.json'),encoding='utf-8'))
    spline.set_spline_points([unreal.Vector(*p) for p in cfg['road']],unreal.SplineCoordinateSpace.WORLD,False)
    for i in range(len(cfg['road'])):spline.set_spline_point_type(i,unreal.SplinePointType.CURVE,False)
    spline.update_spline()
    spline.set_editor_property('spline_has_been_edited',True)
    actor.set_editor_property('tags',list(actor.tags)+[unreal.Name('TidalInitialized')])
def value(a,name,default):
    try:return float(a.get_editor_property(name))
    except Exception:return default
def plan(actor,spline):
    length=spline.get_spline_length()
    if length<1800 or length>30000:raise ValueError('Road length must be 18-300 metres')
    def at(s):
        p=spline.get_location_at_distance_along_spline(s,unreal.SplineCoordinateSpace.WORLD)
        t=spline.get_direction_at_distance_along_spline(s,unreal.SplineCoordinateSpace.WORLD)
        return ((p.x,p.y,p.z),(t.x,t.y,t.z))
    count=math.ceil(length/100)
    samples=[(*at(length*i/count)[0],length*i/count) for i in range(count+1)]
    cfg=dict(width=value(actor,'RoadWidth',520),sidewalk=value(actor,'SidewalkWidth',110),seed=int(value(actor,'Seed',42)),spacing=value(actor,'BuildingSpacing',800),setback=value(actor,'EntranceSetback',400))
    result=tidal_rules.layout(samples,at,**cfg)
    return result,at,samples,cfg
def rebuild():
    started=time.time();actor=controller();spline=spline_of(actor);initialize(actor,spline);spline=spline_of(actor);spline.update_spline()
    if 'TidalCurveV2' not in [str(t) for t in actor.tags]:
        for i in range(spline.get_number_of_spline_points()):spline.set_spline_point_type(i,unreal.SplinePointType.CURVE,False)
        spline.update_spline();spline.set_editor_property('spline_has_been_edited',True)
        actor.set_editor_property('tags',list(actor.tags)+[unreal.Name('TidalCurveV2')])
        spline=spline_of(actor);spline.update_spline()
    result,at,samples,cfg=plan(actor,spline)
    existing=list(ES.get_all_level_actors())
    previous=[a for a in existing if TAG in [str(t) for t in a.tags]]
    legacy=[a for a in existing if str(a.get_folder_path()).startswith('Generated/') and TAG not in [str(t) for t in a.tags]]
    cube=unreal.load_asset('/Engine/BasicShapes/Cube')
    mats={k:unreal.load_asset(ROOT+'/Materials/M_'+k) for k in ['Plaster','Stone','Roof','Timber','Glass','Road','Water','Salt','Blue']}
    if not cube or any(m is None for m in mats.values()):raise RuntimeError('Required blockout meshes/materials missing')
    created=[]
    def box(label,loc,size,mat,yaw=0,pitch=0):
        a=ES.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(*loc),unreal.Rotator(pitch=pitch,yaw=yaw,roll=0))
        if a is None:raise RuntimeError('Actor creation was rejected by the editor')
        created.append(a);a.set_actor_label(label)
        comp=a.static_mesh_component
        comp.set_mobility(unreal.ComponentMobility.MOVABLE)
        comp.set_static_mesh(cube);comp.set_material(0,mats[mat])
        a.set_actor_scale3d(unreal.Vector(*(v/100 for v in size)))
        a.set_editor_property('tags',[unreal.Name(TAG)])
        a.set_folder_path('TidalGenerated/'+label.split('_')[0])
        return a
    report=None
    try:
        # Continuous, overlapping short chords approximate the visible spline.
        for i,(p,q) in enumerate(zip(samples,samples[1:])):
            dx,dy,dz=q[0]-p[0],q[1]-p[1],q[2]-p[2]
            horizontal=math.hypot(dx,dy);length=math.sqrt(dx*dx+dy*dy+dz*dz)
            yaw=math.degrees(math.atan2(dy,dx));pitch=math.degrees(math.atan2(dz,horizontal))
            cx,cy,cz=(p[0]+q[0])/2,(p[1]+q[1])/2,(p[2]+q[2])/2
            box('Road_'+str(i),(cx,cy,cz-20),(length+5,cfg['width'],40),'Road',yaw,pitch)
            for side in (-1,1):
                off=(cfg['width']+cfg['sidewalk'])/2
                box('Walk_'+str(i),(cx-math.sin(math.radians(yaw))*off*side,cy+math.cos(math.radians(yaw))*off*side,cz-10),(length+6,cfg['sidewalk'],20),'Stone',yaw,pitch)
        for b in result['houses']:
            x,y,z=b['x'],b['y'],b['z'];w,d,h=b['width'],b['depth'],b['height'];a=b['angle'];side=b['side'];yaw=math.degrees(a);label=str(b['id']).zfill(2)
            def local(name,lx,ly,lz,sx,sy,sz,mat,pitch=0):
                return box(name+'_'+label,(x+math.cos(a)*lx-math.sin(a)*ly,y+math.sin(a)*lx+math.cos(a)*ly,z+lz),(sx,sy,sz),mat,yaw,pitch)
            # Solid plinth ends at the door threshold; no void under the doorway.
            bottom=min(-220,b['road_z']-160)
            local('Terrace',0,0,(bottom-z)/2,w+80,d+80,z-bottom,'Stone')
            local('House',0,0,h/2,w,d,h,'Blue' if b['id']%4==0 else 'Plaster')
            local('Cornice',0,0,h-18,w+20,d+20,28,'Salt')
            rise=125;half=w/2+30;rooflen=math.hypot(half,rise)
            for s in (-1,1):local('Roof',s*half/2,0,h+rise/2+12,rooflen+4,d+60,24,'Roof',-s*math.degrees(math.atan2(rise,half)))
            face=-side*(d/2+7)
            local('Door',0,face,115,110,14,230,'Timber')
            for floor in range(1 if h<700 else 2):
                for wx in (-w*.29,w*.29):
                    local('Frame',wx,face,200+floor*300,100,18,140,'Timber')
                    local('Window',wx,face-side*12,200+floor*300,78,6,115,'Glass')
            # Horizontal landing at exactly the threshold height.
            local('Landing',0,-side*(d/2+50),-10,180,100,20,'Stone')
            # Begin at the outside edge of the sidewalk, finish at the landing.
            p=b['anchor'];v=(-math.sin(a)*side,math.cos(a)*side)
            st=b['stairs'];start=cfg['width']/2+cfg['sidewalk']
            for step in range(st['count']):
                distance=start+(step+.5)*st['tread']
                top=b['road_z']+(step+1)*st['riser']
                low=b['road_z']-30
                box('Stair_'+label+'_'+str(step),(p[0]+v[0]*distance,p[1]+v[1]*distance,(top+low)/2),(180,st['tread']+.5,top-low),'Stone',yaw)
        doors={a.get_actor_label().split('_')[1]:a for a in created if a.get_actor_label().startswith('Door_')}
        landings={a.get_actor_label().split('_')[1]:a for a in created if a.get_actor_label().startswith('Landing_')}
        threshold_error=max(abs((a.get_actor_location().z-115)-(landings[k].get_actor_location().z+10)) for k,a in doors.items())
        if threshold_error>.1:raise RuntimeError('Door and landing height mismatch')
        report=dict(stage='spline-editor-v2',buildings=len(result['houses']),generated_actors=len(created),rejected=result['rejected'],road_points=spline.get_number_of_spline_points(),road_length_cm=spline.get_spline_length(),max_riser_cm=max(b['stairs']['riser'] for b in result['houses']),min_tread_cm=min(b['stairs']['tread'] for b in result['houses']),entry_threshold_error_cm=threshold_error,seed=cfg['seed'],elapsed_seconds=round(time.time()-started,3))
    except Exception:
        for a in created:ES.destroy_actor(a)
        raise
    # Commit only after every new actor was successfully created.
    for a in previous:ES.destroy_actor(a)
    for a in legacy:
        if a.get_actor_label().split('_')[0] in ['Road','Walk','Base','House','Cornice','Roof','Door','Entry','Frame','Window','Terrace']:
            ES.destroy_actor(a)
    for light in ES.get_all_level_actors():
        if isinstance(light,unreal.DirectionalLight):
            light.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        elif isinstance(light,unreal.SkyLight):
            light.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    spline.set_editor_property('spline_has_been_edited',True)
    actor.set_editor_property('last_build_summary',str(report)) if hasattr(actor,'last_build_summary') else None
    import tidal_foam
    tidal_foam.refresh_footprints()
    unreal.EditorLevelLibrary.save_current_level()
    unreal.EditorAssetLibrary.save_asset(ROOT+'/Tools/BP_TidalRoad')
    os.makedirs(os.path.join(unreal.Paths.project_dir(),'Saved'),exist_ok=True)
    json.dump(report,open(os.path.join(unreal.Paths.project_dir(),'Saved/spline_build_report.json'),'w'),indent=2)
    unreal.log('TIDAL_SPLINE_REBUILD '+str(report))
    return report
_pending_handle=None
def request_rebuild():
    """Defer actor spawning until after construction finishes."""
    global _pending_handle
    if _pending_handle is not None:return
    def on_tick(delta):
        global _pending_handle
        unreal.unregister_slate_post_tick_callback(_pending_handle)
        _pending_handle=None
        try:rebuild()
        except Exception as error:unreal.log_error('Tidal rebuild failed: '+str(error))
    _pending_handle=unreal.register_slate_post_tick_callback(on_tick)
if __name__=='__main__':rebuild()



