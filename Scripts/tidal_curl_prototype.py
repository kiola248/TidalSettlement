"""Single-plinth overturning wave prototype."""
import json,math,traceback,random
from pathlib import Path
import unreal
from tidal_water import node,custom,output,material,vector,scalar,wire
from tidal_foam import cp, scalar_defaults
import tidal_waves

ROOT='/Game/TidalSettlement'
FOLDER=Path(unreal.Paths.project_dir())/'Saved/CurlPrototype'
LABELS=('Tidal_CurlSheet','Tidal_CurlSecondary')
CURL_CONTROLS = {
    'CurlHeightCm': 118.,
    'CurlTurnScale': 1.,
    'CurlOvertopCm': 0.,
    'CurlDropLifetimeSeconds': .38,
}

def geometry(name, points, faces):
    directory=Path(unreal.Paths.project_dir())/'SourceAssets'
    path=directory/(name+'.obj')
    rows=['o '+name]
    rows.extend(f'v {x:.5f} {-y:.5f} {z:.5f}' for x,y,z,u,v in points)
    rows.extend(f'vt {u:.6f} {1-v:.6f}' for x,y,z,u,v in points)
    rows.extend('f '+' '.join(f'{i+1}/{i+1}' for i in triangle) for triangle in faces)
    path.write_text('\n'.join(rows)+'\n',encoding='ascii')
    options=unreal.FbxImportUI()
    for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False,mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():options.set_editor_property(k,v)
    for k,v in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():options.static_mesh_import_data.set_editor_property(k,v)
    task=unreal.AssetImportTask()
    for k,v in dict(filename=str(path),destination_path=ROOT+'/Meshes',automated=True,replace_existing=True,save=True,options=options,factory=unreal.FbxFactory()).items():task.set_editor_property(k,v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=unreal.load_asset(ROOT+'/Meshes/'+name)
    if not mesh:raise RuntimeError('Mesh import failed: '+name)
    return mesh

def build():
    es=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors=es.get_all_level_actors()
    plinth=min((a for a in actors if a.get_actor_label().startswith('Terrace_')),key=lambda a:(a.get_actor_location()-unreal.Vector(-2400,-1100,0)).length())
    p=plinth.get_actor_location()
    scale=plinth.get_actor_scale3d()
    yaw=math.radians(plinth.get_actor_rotation().yaw)
    tangent=(math.cos(yaw),math.sin(yaw))
    normal=(math.sin(yaw),-math.cos(yaw))
    center=(p.x+normal[0]*(abs(scale.y)*50+4),p.y+normal[1]*(abs(scale.y)*50+4))
    top=p.z+abs(scale.z)*50
    bottom=p.z-abs(scale.z)*50
    width=min(410,abs(scale.x)*94)
    def point(x,z,u,v):
        return (center[0]+tangent[0]*x,center[1]+tangent[1]*x,z,u,v)
    grid=[point((i/24-.5)*width,j*.12,i/24,j/12) for i in range(25) for j in range(13)]
    faces=[]
    for i in range(24):
        for j in range(12):
            a=i*13+j
            faces.extend(((a,a+13,a+14),(a,a+14,a+1)))
    rng=random.Random(2701)
    spray=[];spray_faces=[]
    for i in range(36):
        u=(i+.5)/40
        size=rng.uniform(1.2,4.0)
        x=(rng.random()-.5)*width*.89
        for axis in range(2):
            index=len(spray)
            for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                other=normal if axis else tangent
                spray.append((center[0]+tangent[0]*x+other[0]*a*size,center[1]+tangent[1]*x+other[1]*a*size,b*size,u+a*.008,.5+b*.22))
            spray_faces.extend(((index,index+1,index+2),(index,index+2,index+3)))
    collection=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
    impact_collection=prepare_impact_collection()
    stats=[]
    for flight,(label,points,tris) in enumerate(zip(LABELS,(grid,spray),(faces,spray_faces))):
        mesh=geometry('SM_'+label,points,tris)
        mat=material('M_'+label)
        mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property('translucency_lighting_mode',unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        mat.set_editor_property('translucency_pass',unreal.MaterialTranslucencyPass.MTP_AFTER_DOF if flight else unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF)
        mat.set_editor_property('two_sided',True)
        uv=node(mat,unreal.MaterialExpressionTextureCoordinate)
        pos=node(mat,unreal.MaterialExpressionWorldPosition)
        pos.set_editor_property('world_position_shader_offset',next(getattr(unreal.WorldPositionIncludedOffsets,n) for n in dir(unreal.WorldPositionIncludedOffsets) if 'EXCLUDE' in n and 'CAMERA' not in n))
        time=tidal_waves.wave_time_node(mat,collection)
        args=dict(T=time,SharedHeight=cp(mat,impact_collection,'CurlImpactHeight'),
                  SharedStrength=cp(mat,impact_collection,'CurlImpactStrength'))
        args.update({name:cp(mat,impact_collection,name) for name in CURL_CONTROLS})
        args.update(UV=uv,P=pos,H=cp(mat,collection,'TideHeight'),Foam=cp(mat,collection,'FoamStrength'),
                    Control=node(mat,unreal.MaterialExpressionScalarParameter,parameter_name='ImpactPreview',default_value=-1.),
                    Snapshot=node(mat,unreal.MaterialExpressionScalarParameter,parameter_name='PreviewPhase',default_value=-1.))
        constants=f'float2 N=float2({normal[0]:.8f},{normal[1]:.8f});float2 Along=float2({tangent[0]:.8f},{tangent[1]:.8f});float TOP={top:.6f};float BOTTOM={bottom:.6f};static const bool Spray={str(bool(flight)).lower()};'
        code=motion_code(constants,center,width)
        motion=custom(mat,code,args,4)
        output(custom(mat,'return M.xyz;',dict(M=motion),3),mat,unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
        i=node(mat,unreal.MaterialExpressionVertexInterpolator)
        wire(custom(mat,'return M.w;',dict(M=motion)),i,'')
        alpha_code=SPRAY_ALPHA if flight else SHEET_ALPHA
        output(custom(mat,alpha_code,dict(A=i,UV=uv)),mat,unreal.MaterialProperty.MP_OPACITY)
        output(vector(mat,(.19,.39,.43) if not flight else (.76,.88,.91)),mat,unreal.MaterialProperty.MP_BASE_COLOR)
        output(custom(mat,SHEET_LIGHT if not flight else 'return float3(.52,.63,.65)*A;',dict(A=i,UV=uv),3),mat,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        output(scalar(mat,.26),mat,unreal.MaterialProperty.MP_ROUGHNESS)
        unreal.MaterialEditingLibrary.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
        mesh.set_material(0,mat)
        mesh.set_editor_property('positive_bounds_extension',unreal.Vector(180,180,480))
        mesh.set_editor_property('negative_bounds_extension',unreal.Vector(180,180,400))
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        a=next((a for a in actors if a.get_actor_label()==label),None) or es.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector())
        a.set_actor_label(label)
        comp=a.static_mesh_component
        comp.set_static_mesh(mesh);comp.set_material(0,mat)
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        comp.set_cast_shadow(False)
        bounds,extent=a.get_actor_bounds(False)
        location=a.get_actor_location()
        a.set_actor_location(location+unreal.Vector(center[0]-bounds.x,center[1]-bounds.y,0),False,True)
        comp.set_cull_distance(2400)
        for prop in ('visible_in_ray_tracing','visible_in_reflection_captures','affect_distance_field_lighting','affect_dynamic_indirect_lighting'):
            comp.set_editor_property(prop,False)
        stats.append(dict(label=label,triangles=len(tris),imported_bounds=str(bounds),aligned_bounds=str(a.get_actor_bounds(False)[0]),extent=str(extent)))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    (FOLDER/'build.json').write_text(json.dumps(dict(plinth=plinth.get_actor_label(),center=center,normal=normal,tangent=tangent,top=top,bottom=bottom,width=width,assets=stats),indent=2))

def defer():
    FOLDER.mkdir(exist_ok=True)
    handle=None
    def tick(dt):
        unreal.unregister_slate_post_tick_callback(handle)
        try:build()
        except Exception:(FOLDER/'error.txt').write_text(traceback.format_exc())
    handle=unreal.register_slate_post_tick_callback(tick)







def prepare_collection(name, defaults):
    folder = ROOT + '/Materials'
    path = folder + '/' + name
    collection = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if collection is None:
        collection = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    names = {str(param.get_editor_property('parameter_name'))
             for param in collection.get_editor_property('scalar_parameters')}
    if not defaults.keys() <= names:
        scalar_defaults(collection, defaults)
        if not unreal.EditorAssetLibrary.save_loaded_asset(collection, False):
            raise RuntimeError('Cannot save '+path)
    return collection


def prepare_impact_collection():
    return prepare_collection('MPC_CurlImpact',
                              dict(CurlImpactHeight=0., CurlImpactStrength=0., **CURL_CONTROLS))


def update_existing_materials():
    import re
    collection = prepare_impact_collection()
    editor = unreal.MaterialEditingLibrary
    updated = []
    for label in LABELS:
        mat = unreal.load_asset(ROOT+'/Materials/M_'+label)
        expressions = list(editor.get_material_expressions(mat))
        motion = next(e for e in expressions if isinstance(e, unreal.MaterialExpressionCustom)
                      and 'float packetClock=T*.78;' in e.get_editor_property('code'))
        code = motion.get_editor_property('code')
        configuration = json.loads((FOLDER/'build.json').read_text())
        dirty = False
        for expression in expressions:
            if not isinstance(expression, unreal.MaterialExpressionCustom):
                continue
            alpha = expression.get_editor_property('code')
            is_spray_alpha = 'dot(q,q)' in alpha and 'frac(UV.x*40)' in alpha
            is_sheet_alpha = ('float tip=smoothstep(.63,1,UV.y)' in alpha or
                              ('float rim=' in alpha and 'float body=' in alpha))
            is_sheet_light = 'float3(.35,.48,.49)*A' in alpha or '// Tidal surge crest light' in alpha
            wanted = SPRAY_ALPHA if is_spray_alpha else SHEET_ALPHA if is_sheet_alpha else SHEET_LIGHT if is_sheet_light else alpha
            if alpha != wanted:
                expression.set_editor_property('code', wanted)
                dirty = True
        if 'waves[6]' in code:
            inputs = [pin for pin in motion.get_editor_property('inputs')
                      if str(pin.get_editor_property('input_name')) not in {'Amp', 'Speed', 'Sharp'}]
            for name in ('SharedHeight', 'SharedStrength'):
                pin = unreal.CustomInput()
                pin.set_editor_property('input_name', name)
                inputs.append(pin)
            motion.set_editor_property('inputs', inputs)
            for name, parameter in [('SharedHeight', 'CurlImpactHeight'), ('SharedStrength', 'CurlImpactStrength')]:
                wire(cp(mat, collection, parameter), motion, name)
            for expression in expressions:
                if (isinstance(expression, unreal.MaterialExpressionCollectionParameter) and
                        str(expression.get_editor_property('parameter_name')) in
                        {'WaveAmplitudeScale', 'WaveSpeedScale', 'WaveSteepness'}):
                    editor.delete_material_expression(mat, expression)
            dirty = True
        inputs = list(motion.get_editor_property('inputs'))
        existing_names = {str(pin.get_editor_property('input_name')) for pin in inputs}
        missing_controls = [name for name in CURL_CONTROLS if name not in existing_names]
        for name in missing_controls:
            pin = unreal.CustomInput()
            pin.set_editor_property('input_name', name)
            inputs.append(pin)
        if missing_controls:
            motion.set_editor_property('inputs', inputs)
            for name in missing_controls:
                wire(cp(mat, collection, name), motion, name)
            dirty = True
        for expression in expressions:
            if (isinstance(expression, unreal.MaterialExpressionCollectionParameter) and
                    str(expression.get_editor_property('parameter_name')) in CURL_CONTROLS and
                    expression.get_editor_property('collection') != collection):
                expression.set_editor_property('collection', collection)
                dirty = True
        header = code[:code.index('static const bool Spray=')]
        spray = str(label == LABELS[1]).lower()
        header += f'static const bool Spray={spray};'
        header = re.sub(r'float2 Anchor=[^;]+;', '', header)
        wanted = motion_code(header, configuration['center'], configuration['width'])
        if wanted != code:
            motion.set_editor_property('code', wanted)
            code = wanted
            dirty = True
        if dirty:
            editor.recompile_material(mat)
            if not unreal.EditorAssetLibrary.save_loaded_asset(mat, False):
                raise RuntimeError('Cannot save '+mat.get_path_name())
        if 'flightSeconds' not in code or 'waves[6]' in code:
            raise RuntimeError('Unexpected motion shader '+label)
        updated.append(mat.get_path_name())
    return updated


def motion_code(constants, center, width):
    origin = f'float2 EdgeCenter=float2({center[0]:.8f},{center[1]:.8f});float EdgeWidth={width:.6f};'
    return constants+origin+CURL_MOTION


CURL_MOTION = """
float packetClock=T*.78;
float packet=frac(packetClock);
float lane=Spray?saturate(dot(P.xy-EdgeCenter,Along)/EdgeWidth+.5):UV.x;
float travel=fmod(floor(packetClock),2)<.5?lane:1-lane;
float phase=Snapshot>=0?Snapshot:saturate((packet-.17*travel)/.83);
float envelope=smoothstep(.02,.28,phase)*(1-smoothstep(.53,.97,phase));
float water=H+(Control<0?SharedHeight:0);
float impact=saturate(Control<0?SharedStrength*saturate(Foam/.82):Control);
float contact=smoothstep(BOTTOM-10,BOTTOM+15,water);
float tideGain=lerp(.40,1,smoothstep(TOP-185,TOP-85,H));
float peak=lerp(7,clamp(CurlHeightCm,7,180),pow(impact,1.16))*tideGain;
float surge=smoothstep(.46,.92,impact)*smoothstep(TOP-155,TOP-45,H);
peak*=1+.46*surge;
float rise=peak*envelope;
if(Spray){
 float seed=(floor(UV.x*40)+.5)/40;
 float random=frac(sin(seed*217.9)*4375.1);
 float tipPeak=peak*sin(1.82);
 float releaseLip=TOP+clamp(CurlOvertopCm,0,90);
 float clearance=water+tipPeak-releaseLip;
 float required=saturate((releaseLip-water)/max(1,tipPeak));
 float crossing=.02+.26*(.5-sin(asin(1-2*required)/3));
 float release=min(.39,max(.09,crossing)+random*.055+surge*.13);
 float flightSeconds=(phase-release)*(.83/.78);
 float age=max(0,flightSeconds);
 float strength=smoothstep(2,36,clearance)*smoothstep(.28,.78,impact);
 float lifetime=clamp(CurlDropLifetimeSeconds,.08,.65);
 float opacity=contact*strength*smoothstep(0,.025,flightSeconds)*(1-smoothstep(lifetime*.5,lifetime,age));
 float normalSpeed=lerp(44,104,random)*lerp(.7,1.15,impact)*(1+.8*surge);
 float liftSpeed=lerp(100,182,random)*lerp(.75,1.05,impact)*(1+.48*surge);
 float releaseRise=smoothstep(.02,.28,release)*tipPeak;
 float releaseHeight=lerp(releaseLip,max(releaseLip,water+releaseRise),surge*.87);
 float z=releaseHeight+3+age*liftSpeed-age*age*470;
 return float4(N*(6+age*normalSpeed)+Along*(random-.5)*age*lerp(35,75,surge),z,opacity*(.62+.38*random));
}
float s=UV.y;
float curl=smoothstep(.29,.93,impact);
float lift=rise*sin(s*1.82);
float bend=lerp(21,-23*clamp(CurlTurnScale,0,2),curl)*pow(s,3.2);
float x=(1-s)*(23-9*impact)+bend+sin(lane*23+phase*6)*3.2*s;
float crestNoise=sin(lane*22+phase*7)*.038+sin(lane*47-phase*9)*.019;
float z=water+lift+crestNoise*rise*s*s;
x+=surge*rise*.23*sin(s*2.65)*(1-s*.58);
float fade=smoothstep(0,.11,lane)*(1-smoothstep(.89,1,lane))*smoothstep(0,.11,s)*contact;
// The surge shoulder stays outside the wall while only the lip curls over.
float shoulder=surge*rise*.16*sin(s*1.9);
x=lerp(max(x,4.5+shoulder),x,smoothstep(.67,.99,s)*smoothstep(TOP+5,TOP+30,z));
return float4(N*x,z-P.z,fade*saturate(impact*2.3)*envelope);
"""

SHEET_ALPHA = """
float rim=smoothstep(.65,.95,UV.y);
float body=smoothstep(.05,.32,UV.y)*(1-smoothstep(.74,1,UV.y));
float modulation=.82+.18*sin(UV.x*74+UV.y*7);
float breaks=smoothstep(-.58,.56,sin(UV.x*89+UV.y*9)+.45*sin(UV.x*173-UV.y*16));
return A*saturate(.14+.52*body+rim*lerp(.62,1.0,breaks))*modulation;
"""

SHEET_LIGHT = """// Tidal surge crest light
float streak=.66+.34*sin(UV.x*77+UV.y*18)*sin(UV.x*39-UV.y*11);
float lip=smoothstep(.58,.95,UV.y);
return float3(.81,.94,.96)*A*lip*streak;
"""

SPRAY_ALPHA = """
float id=floor(UV.x*40);
float elongation=lerp(.22,.30,frac(sin((id+.5)*19.19)*137.51));
float2 q=float2((frac(UV.x*40)-.5)/.29,(UV.y-.5)/elongation);
float r=dot(q,q);
return A*(1-smoothstep(.12,1,r));
"""


def _defer_impact_task(marker, action):
    def tick(dt):
        unreal.unregister_slate_post_tick_callback(handle)
        try:
            data = action()
            (FOLDER/marker).write_text(json.dumps(data), encoding='utf-8')
        except Exception:
            (FOLDER/'shared_impact_error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    handle = unreal.register_slate_post_tick_callback(tick)


def defer_impact_collection():
    _defer_impact_task('prepare_shared_impact.json', lambda: prepare_impact_collection().get_path_name())


def defer_shared_materials():
    _defer_impact_task('materials_shared_impact.json', update_existing_materials)
