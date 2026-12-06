"""Six directional Gerstner waves with matching analytic surface normals."""
import math,os,json
ROOT='/Game/TidalSettlement'
# wavelength cm, amplitude cm, direction degrees, phase radians
WAVES=[(1800,20,20,0),(1150,12,47,1.31),(720,8,-12,3.07),(480,4,65,4.22),(300,2,5,2.18),(190,1,-35,5.1)]

def prepare(collection):
    import tidal_foam
    tidal_foam.scalar_defaults(collection,dict(WaveAmplitudeScale=1,WaveSpeedScale=1,WaveSteepness=.65))

def shader_core():
    entries=','.join('float4(%.9f,%.9f,%.9f,%.9f)'%(length,amp,math.radians(angle),phase) for length,amp,angle,phase in WAVES)
    return '''
float4 waves[6]={ENTRIES};
float scale=clamp(Amp,0,2);
float sharp=min(clamp(Sharp,0,.9),.9/max(scale,.001));
float3 velocity=0;float3 offset=0;float3 tx=float3(1,0,0);float3 ty=float3(0,1,0);
float2 outside=abs(P.xy-float2(1800,0))-float2(6000,2500);
float offshore=max(max(outside.x,outside.y),0);
float cell=min(500,40+offshore*.18);
float2 cellGrad=0;
if(offshore>0 && cell<500){
 if(outside.x>outside.y)cellGrad=float2(sign(P.x-1800)*.18,0);
 else cellGrad=float2(0,sign(P.y)*.18);
}
[unroll] for(int i=0;i<6;i++){
 float4 w=waves[i];float k=6.28318530718/w.x;
 float2 dir=float2(cos(w.z),sin(w.z));
 float u=saturate((cell-w.x/8)/(w.x/8));
 float lodWeight=1-u*u*(3-2*u);
 float2 gradWeight=-6*u*(1-u)/(w.x/8)*cellGrad;
 float amp=w.y*scale*lodWeight;float qa=scale*sharp/(6*k)*lodWeight;
 float2 gradAmp=w.y*scale*gradWeight;float2 gradQa=scale*sharp/(6*k)*gradWeight;
 float phase=k*dot(dir,P.xy)-sqrt(980*k)*T*clamp(Speed,0,3)+w.w;
 float sn=sin(phase);float cs=cos(phase);
 offset.xy+=qa*dir*cs;offset.z+=amp*sn;
 float omega=sqrt(980*k)*clamp(Speed,0,3);
 velocity+=float3(qa*dir*sn*omega,-amp*cs*omega);
 tx+=float3(gradQa.x*dir.x*cs-qa*k*dir.x*dir.x*sn,gradQa.x*dir.y*cs-qa*k*dir.x*dir.y*sn,gradAmp.x*sn+amp*k*dir.x*cs);
 ty+=float3(gradQa.y*dir.x*cs-qa*k*dir.x*dir.y*sn,gradQa.y*dir.y*cs-qa*k*dir.y*dir.y*sn,gradAmp.y*sn+amp*k*dir.y*cs);
}
'''.replace('ENTRIES',entries)+__import__('tidal_interaction').reflection_hlsl()+__import__('tidal_fft').surface_hlsl()

def surface_nodes(m,p,time,collection):
    import unreal
    from tidal_water import node,custom
    from tidal_foam import cp
    base=node(m,unreal.MaterialExpressionWorldPosition)
    enum=unreal.WorldPositionIncludedOffsets
    base.set_editor_property('world_position_shader_offset',next(getattr(enum,n) for n in dir(enum) if 'EXCLUDE' in n and 'CAMERA' not in n))
    camera=node(m,unreal.MaterialExpressionCameraPositionWS)
    inputs=dict(P=base,T=time,Amp=cp(m,collection,'WaveAmplitudeScale'),Speed=cp(m,collection,'WaveSpeedScale'),Sharp=cp(m,collection,'WaveSteepness'))
    inputs.update(__import__('tidal_interaction').inputs(m,collection))
    wpo=custom(m,shader_core()+'return offset+float3(0,0,H);',dict(inputs,H=p['TideHeight']),3)
    normal=custom(m,shader_core()+'''
float3 n=normalize(cross(tx,ty));
float fade=1-smoothstep(3500,14000,length(Camera-P));
float a=dot(P.xy,float2(.13,.09))+T*1.15;
float b=dot(P.xy,float2(-.075,.19))-T*.85;
float aa=1-smoothstep(.6,2.5,fwidth(a));
float ab=1-smoothstep(.6,2.5,fwidth(b));
float2 detail=float2(cos(a)*aa,cos(b)*ab)*Micro*.25*fade;
return normalize(n+float3(detail,0));
''',dict(inputs,Camera=camera,Micro=p['WaveStrength']),3)
    state=custom(m,shader_core()+'float3 n=normalize(cross(tx,ty));float2 gradient=-n.xy/max(n.z,.01);return float4(velocity.xy,tx.x*ty.y-ty.x*tx.y,velocity.z-dot(gradient,velocity.xy));',inputs,4)
    return normal,wpo,state

def ensure_grid():
    import unreal
    config_path=os.path.join(unreal.Paths.project_dir(),'Config/surface_render.json')
    if os.path.exists(config_path) and json.load(open(config_path)).get('mode')=='shading_lod':
        selected=unreal.load_asset(ROOT+'/Meshes/SM_TidalSea_ShadingLOD')
        if selected:return selected
    path=ROOT+'/Meshes/SM_TidalSea_Horizon'
    mesh=unreal.load_asset(path)
    if mesh and mesh.get_bounds().box_extent.z<1000 and mesh.get_bounds().box_extent.y>10000:return mesh
    source=os.path.join(unreal.Paths.project_dir(),'SourceAssets/TidalSea_Horizon.obj')
    if not os.path.isfile(source):raise RuntimeError('Generate SourceAssets/TidalSea_Horizon.obj first')
    options=unreal.FbxImportUI()
    for name,value in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False).items():options.set_editor_property(name,value)
    options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_STATIC_MESH)
    data=options.get_editor_property('static_mesh_import_data')
    for name,value in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():data.set_editor_property(name,value)
    task=unreal.AssetImportTask();task.set_editor_property('filename',source);task.set_editor_property('destination_path',ROOT+'/Meshes');task.set_editor_property('destination_name','SM_TidalSea_Horizon');task.set_editor_property('automated',True);task.set_editor_property('replace_existing',True);task.set_editor_property('replace_existing_settings',True);task.set_editor_property('save',True);task.set_editor_property('options',options);task.set_editor_property('factory',unreal.FbxFactory())
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=unreal.load_asset(path)
    if not mesh:raise RuntimeError('Ocean grid import failed: '+str(task.get_editor_property('imported_object_paths')))
    bounds=mesh.get_bounds()
    if bounds.box_extent.z>1:raise RuntimeError('Ocean grid imported with wrong up-axis: '+str(bounds))
    mesh.set_editor_property('positive_bounds_extension',unreal.Vector(150,150,600));mesh.set_editor_property('negative_bounds_extension',unreal.Vector(150,150,400))
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    return mesh



def wave_time_node(m,collection):
    import unreal
    from tidal_water import node,custom
    from tidal_foam import cp
    t=node(m,unreal.MaterialExpressionTime)
    return custom(m,'return Runtime>.5?Clock:EditorTime;',dict(Runtime=cp(m,collection,'WaveRuntimeClock'),Clock=cp(m,collection,'WaveTime'),EditorTime=t))

