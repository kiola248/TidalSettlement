from tidal_water_details import tune
"""Batched ballistic spray along the seaward edges of tidal plinths."""
import math, random, json, traceback
from pathlib import Path
import unreal
from tidal_water import node,custom,output,material,vector,wire
from tidal_foam import cp

ROOT='/Game/TidalSettlement'
LABEL='Tidal_ShoreSplash'
HANDLE=None
FOLDER=Path(unreal.Paths.project_dir())/'Saved/ShoreSplash'
RIPPLE_SECTORS=8
RIPPLE_RADII=(.35,.68,1.)
RIPPLE_VERTICES=1+RIPPLE_SECTORS*len(RIPPLE_RADII)
RIPPLE_TRIANGLES=RIPPLE_SECTORS*(2*len(RIPPLE_RADII)-1)

def append_ripple_patch(obj,first,x,y,z,phase,direction):
    points=[(0.,0.)]+[(radius*math.cos(i*math.tau/RIPPLE_SECTORS),radius*math.sin(i*math.tau/RIPPLE_SECTORS)) for radius in RIPPLE_RADII for i in range(RIPPLE_SECTORS)]
    for u,v in points:
        obj.append(f'v {x+u} {y+v} {z}')
        obj.append(f'vt {phase+u*.0035} {1-direction-v*.0035}')
    def face(a,b,c):
        obj.append('f '+' '.join(f'{first+i}/{first+i}' for i in (a,b,c)))
    for i in range(RIPPLE_SECTORS):
        j=(i+1)%RIPPLE_SECTORS
        face(0,1+i,1+j)
        for ring in range(len(RIPPLE_RADII)-1):
            a=1+ring*RIPPLE_SECTORS
            b=a+RIPPLE_SECTORS
            face(a+i,b+i,b+j)
            face(a+i,b+j,a+j)

def build(landing=False):
    c=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    rng=random.Random(271)
    suffix='TidalSplashLanding' if landing else 'TidalShoreSplash'
    label='Tidal_SplashLanding' if landing else LABEL
    obj=['o SM_'+suffix]
    count=0
    frames=[]
    for a in sorted(actors.get_all_level_actors(),key=lambda a:a.get_actor_label()):
        if not a.get_actor_label().startswith('Terrace_'):continue
        p=a.get_actor_location();s=a.get_actor_scale3d();yaw=math.radians(a.get_actor_rotation().yaw)
        if len(frames)>=24:break
        plinth_index=len(frames)
        frames.append((math.cos(yaw),math.sin(yaw),p.z-abs(s.z)*50,p.z+abs(s.z)*50))
        for edge in range(4):
            for i in range(27):
                side=-1 if edge%2==0 else 1
                if edge<2:x=(rng.random()*2-1)*abs(s.x)*47;y=side*(abs(s.y)*50+5)
                else:x=side*(abs(s.x)*50+5);y=(rng.random()*2-1)*abs(s.y)*47
                px=p.x+x*math.cos(yaw)-y*math.sin(yaw)
                py=p.y+x*math.sin(yaw)+y*math.cos(yaw)

                layer=0 if i<9 else (1 if i<24 else 2)
                phase=(layer*32+rng.randrange(32)+.5)/96
                direction=(plinth_index*4+edge+.5)/96
                size=rng.uniform(1.6,3.8) if layer==0 else rng.uniform(.8,1.7)
                if landing and layer!=0:continue
                first=count*(RIPPLE_VERTICES if landing else 8)+1
                base=round((p.z-abs(s.z)*50)/20)*20
                if landing:
                    append_ripple_patch(obj,first,px,py,base,phase,direction)
                    count+=1
                    continue
                for axis in range(2):
                    for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                        xyz=(px+u*size*(axis==0),py+u*size*(axis==1),base+v*size)
                        obj.append('v '+' '.join(map(str,xyz)))
                        obj.append(f'vt {phase+u*.0035} {1-direction-v*.0035}')
                count+=1
                for k in ((0,) if landing or layer==2 else (0,4)):
                    for tri in [(0,1,2),(0,2,3)]:
                        obj.append('f '+' '.join(f'{first+k+j}/{first+k+j}' for j in tri))
    if not count:raise RuntimeError('No tidal plinths found')
    src=Path(unreal.Paths.project_dir())/('SourceAssets/SM_'+suffix+'.obj')
    src.write_text('\n'.join(obj)+'\n',encoding='ascii')
    opts=unreal.FbxImportUI()
    for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False,mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():opts.set_editor_property(k,v)
    for k,v in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():opts.static_mesh_import_data.set_editor_property(k,v)
    task=unreal.AssetImportTask()
    for k,v in dict(filename=str(src),destination_path=ROOT+'/Meshes',automated=True,replace_existing=True,save=True,options=opts,factory=unreal.FbxFactory()).items():task.set_editor_property(k,v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=unreal.load_asset(ROOT+'/Meshes/SM_'+suffix)
    if not mesh:raise RuntimeError('Spray mesh import failed')
    mat=material('M_'+suffix)
    mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',True)
    mat.set_editor_property('translucency_lighting_mode',unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mat.set_editor_property('translucency_pass',unreal.MaterialTranslucencyPass.MTP_AFTER_DOF if landing else unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    uv=node(mat,unreal.MaterialExpressionTextureCoordinate)
    import tidal_waves
    pos=node(mat,unreal.MaterialExpressionWorldPosition); pos.set_editor_property('world_position_shader_offset',next(getattr(unreal.WorldPositionIncludedOffsets,n) for n in dir(unreal.WorldPositionIncludedOffsets) if 'EXCLUDE' in n and 'CAMERA' not in n))
    args=dict(UV=uv,P=pos,T=tidal_waves.wave_time_node(mat,c),H=cp(mat,c,'TideHeight'),Strength=cp(mat,c,'FoamStrength'),Enabled=cp(mat,c,'FoamEnabled'))
    import tidal_contact,tidal_interaction
    args.update(tidal_contact.wave_inputs(mat,c,args['T']))
    # One inverse step finds the world-space contact without the full wet-atlas solve.
    surface=tidal_contact.sampler_hlsl().replace('j<4','j<1')
    frame_data='float4 frames[24]={'+','.join('float4('+','.join(f'{v:.7f}' for v in f)+')' for f in frames+[(1,0,1,-1)]*(24-len(frames)))+'};\n'
    args['Camera']=node(mat,unreal.MaterialExpressionCameraPositionWS)
    motion=custom(mat,tune('M_'+suffix,surface+frame_data+('static const bool Landing='+str(landing).lower()+';\n')+'''
float cell=floor(UV.x*96);
float layer=floor(cell/32);
float seed=(fmod(cell,32)+.5)/32;
float mist=step(1.5,layer);
float fine=step(.5,layer)*(1-mist);
float2 q=float2((frac(UV.x*96)-.5)/.336,(frac(UV.y*96)-.5)/.336);
float rate=lerp(1.18,.86,mist);
float clock=T*rate+seed*.82;
float age=frac(clock);
float pick=frac(sin(floor(clock)*71.9+seed*154.7+layer*17.3)*4375.1);
float density=saturate((Strength-.135)*lerp(1.04,.73,mist))*saturate(Enabled);
float sideId=clamp(floor(UV.y*96),0,95);
float side=fmod(sideId,2)*2-1;
float edge=fmod(sideId,4);
float4 face=frames[(int)(sideId/4)];
float2 direction=(edge<2?float2(-face.y,face.x):face.xy)*side;
float base=round(P.z/20)*20;
float2 origin=P.xy-q;
float3 collapsed=float3(origin-P.xy,base-P.z);
float distanceFade=1;
if(Landing){
    float2 distanceToCamera=origin-Camera.xy;
    float dist2=dot(distanceToCamera,distanceToCamera);
    [branch] if(dist2>2200*2200 || age<.20 || age>.99 || density<.025 || pick>density)
        return float4(collapsed,0);
    distanceFade=1-smoothstep(1600*1600,2200*2200,dist2);
}
float launch=max(0,T-age/rate);
float4 wave=surface.Sample((Landing?origin:P.xy)-direction*5,launch,Amp,Speed,Sharp WAVE_ARGS);
float water=H+wave.x;
float incoming=max(0,-dot(wave.yz,direction));
float wet=smoothstep(face.z-6,face.z+12,water)*(1-smoothstep(face.w,face.w+22,water));
float crest=smoothstep(-10,9,wave.x)*lerp(.82,1,smoothstep(-10,24,wave.w));
float impact=smoothstep(1,22,incoming)*wet*crest;
float live=step(pick,density*pow(impact,.32))*smoothstep(0,.09,age)*(1-smoothstep(.36,lerp(.59,.76,mist),age))*pow(impact,.45);
float kick=lerp(.48,1.20,impact);
float vertical=lerp(250,410,seed)*kick;
float landAge=(vertical+sqrt(vertical*vertical+4*650*7))/(2*650);
if(Landing){
    float elapsed=age-landAge;
    float alive=smoothstep(0,.035,elapsed)*(1-smoothstep(.12,.32,elapsed))*(1-smoothstep(.92,.99,age));
    [branch] if(alive<=.001 || impact<=.001 || pick>density*pow(impact,.32))
        return float4(collapsed,0);
    float2 center=origin+direction*landAge*lerp(48,130,seed)*kick;
    float progress=saturate(elapsed/.32);
    float radius=lerp(9,46,progress)*lerp(.80,1.20,impact);
    float2 xy=center+q*radius+wave.yz*(elapsed/rate)*.13;
    // The patch is small. One forward evaluation follows the surface without
    // paying for a second inverse lookup at every corner.
    float3 displacement, tangentX, tangentY, velocity;
    surface.Eval(xy,T,Amp,Speed,Sharp,displacement,tangentX,tangentY,velocity WAVE_ARGS);
    float level=H+displacement.z;
    float wetEdge=smoothstep(8,25,dot(xy-origin,direction));
    float opacity=step(pick,density*pow(impact,.32))*pow(impact,.45)*alive*wetEdge*distanceFade;
    float radial=length(q);
    float crestShape=cos((radial-.68)*18.48)*(1-smoothstep(.72,1,radial));
    float amplitude=lerp(1.6,6.0,impact)*smoothstep(0,.04,elapsed)*(1-smoothstep(.045,.32,elapsed));
    return float4(xy-P.xy,level-base+3.5+crestShape*amplitude,opacity);
}
if(layer<.5)live*=1-smoothstep(landAge-.04,landAge+.015,age);
float travel=age*(lerp(48,130,seed)+fine*65)*kick;
float z=water-base+7+age*lerp(250,410,seed)*kick-age*age*650;
z=lerp(z,water-base+11+age*48*kick+q.y*(9+age*25)*kick,mist);
float2 offset=direction*(travel+mist*(9+age*23))+float2(-direction.y,direction.x)*q.x*mist*(13+age*32)*kick;
return float4(offset,z,live);
'''.replace(' WAVE_ARGS',tidal_interaction.EXTRA)),args,4)
    output(custom(mat,'return M.xyz;',dict(M=motion),3),mat,unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    visibility=custom(mat,'return M.w;',dict(M=motion))
    interpolator=node(mat,unreal.MaterialExpressionVertexInterpolator)
    wire(visibility,interpolator,'')

    output(custom(mat,'float layer=floor(UV.x*32);float2 q=float2((frac(UV.x*96)-.5)/.336,(frac(UV.y*96)-.5)/.336);float r=dot(q,q);float soft=1-smoothstep(.16,1,r);float light=(layer<.5?1.6:(layer<1.5?2.1:.65));return float3(.76,.91,1)*light*soft*saturate(A);',dict(A=interpolator,UV=uv),3),mat,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    from tidal_water import scalar
    alpha=custom(mat,tune('M_'+suffix,'float2 q=float2((frac(UV.x*96)-.5)/.336,(frac(UV.y*96)-.5)/.336);float soft=1-smoothstep(.08,1,dot(q,q));return soft*saturate(A)*lerp(.78,.14,step(1.5,floor(UV.x*32)));'),dict(A=interpolator,UV=uv))
    if landing:
        mat.set_editor_property('tangent_space_normal',False)
        moving_pos=node(mat,unreal.MaterialExpressionWorldPosition)
        normal=custom(mat,'float3 n=normalize(cross(ddx(P),ddy(P)));return n*sign(n.z);',dict(P=moving_pos),3)
        output(normal,mat,unreal.MaterialProperty.MP_NORMAL)
        # A thin crest and irregular white flecks share the expanding surface patch.
        ring=custom(mat,tune('M_'+suffix,'''
float2 q=float2((frac(UV.x*96)-.5)/.336,(frac(UV.y*96)-.5)/.336);
float r=length(q);
float rim=1-smoothstep(.040,.105,abs(r-.68));
float secondary=1-smoothstep(.035,.095,abs(r-.34));
float cells=frac(sin(dot(floor(q*13),float2(12.9898,78.233)))*43758.54);
float flecks=smoothstep(.64,.90,cells)*max(rim,.55*secondary);
float body=.20*(1-smoothstep(.55,1,r));
return saturate(A)*saturate(body+.50*rim+.22*secondary+.53*flecks);
'''),dict(A=interpolator,UV=uv))
        alpha=ring
        output(custom(mat,'return float3(.48,.62,.64)*F;',dict(F=ring),3),mat,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    output(alpha,mat,unreal.MaterialProperty.MP_OPACITY)
    output(scalar(mat,.31),mat,unreal.MaterialProperty.MP_ROUGHNESS)
    output(vector(mat,(.68,.84,.88)),mat,unreal.MaterialProperty.MP_BASE_COLOR)

    if unreal.MaterialEditingLibrary.get_material_property_input_node(mat,unreal.MaterialProperty.MP_EMISSIVE_COLOR) is None:raise RuntimeError('Spray emissive input is disconnected')
    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    mesh.set_material(0,mat)
    mesh.set_editor_property('positive_bounds_extension',unreal.Vector(150,150,450))
    mesh.set_editor_property('negative_bounds_extension',unreal.Vector(150,150,350))
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    a=next((a for a in actors.get_all_level_actors() if a.get_actor_label()==label),None)
    if not a:a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector())
    a.set_actor_label(label)
    comp=a.static_mesh_component;comp.set_static_mesh(mesh);comp.set_material(0,mat)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    comp.set_cast_shadow(False)
    for prop in ('visible_in_ray_tracing','visible_in_reflection_captures','visible_in_real_time_sky_captures','affect_distance_field_lighting','affect_dynamic_indirect_lighting'):
        comp.set_editor_property(prop,False)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    (FOLDER/('landing_build.json' if landing else 'build.json')).write_text(json.dumps(dict(sites=count,triangles=count*RIPPLE_TRIANGLES if landing else count*4-count//9*2,sections=mesh.get_num_sections(0)),indent=2))

def defer(landing_only=False):
    global HANDLE
    FOLDER.mkdir(exist_ok=True)
    def tick(dt):
        unreal.unregister_slate_post_tick_callback(HANDLE)
        try:
            if not landing_only:build()
            build(landing=True)
        except Exception:(FOLDER/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    HANDLE=unreal.register_slate_post_tick_callback(tick)


















def defer_landing():
    defer(landing_only=True)



