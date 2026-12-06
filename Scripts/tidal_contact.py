from tidal_water_details import tune
"""One Gerstner surface query, plinth-face wet history atlas, and local contact foam."""
import unreal,os,json,traceback
ROOT='/Game/TidalSettlement';COLS=6;ROWS=4;TILE=96

def wave_inputs(m,collection,time):
    from tidal_foam import cp
    return dict(__import__('tidal_interaction').inputs(m,collection),T=time,Amp=cp(m,collection,'WaveAmplitudeScale'),Speed=cp(m,collection,'WaveSpeedScale'),Sharp=cp(m,collection,'WaveSteepness'))

def sampler_hlsl():
    import tidal_waves
    core=tidal_waves.shader_core()
    return '''
struct TidalSurface {
 void Eval(float2 XY,float T,float Amp,float Speed,float Sharp,out float3 D,out float3 Dx,out float3 Dy,out float3 V,SIGNATURE){
 float3 P=float3(XY,0);
 CORE
 D=offset;Dx=tx;Dy=ty;V=velocity;
 }
 float4 Sample(float2 XY,float T,float Amp,float Speed,float Sharp,SIGNATURE){
 float2 q=XY;float3 D,Dx,Dy,V;
 [loop]for(int j=0;j<4;j++){
  Eval(q,T,Amp,Speed,Sharp,D,Dx,Dy,V,INVERSE_EXTRA);
  float2 r=q+D.xy-XY;float det=max(Dx.x*Dy.y-Dy.x*Dx.y,.1);
  q-=float2(Dy.y*r.x-Dy.x*r.y,-Dx.y*r.x+Dx.x*r.y)/det;
 }
 Eval(q,T,Amp,Speed,Sharp,D,Dx,Dy,V,EXTRA);
 float3 n=normalize(cross(Dx,Dy));float2 gradient=-n.xy/max(n.z,.01);
 return float4(D.z,V.xy,V.z-dot(gradient,V.xy));
 }
};
TidalSurface surface;
'''.replace('CORE',core).replace(',SIGNATURE',__import__('tidal_interaction').SIGNATURE).replace(',INVERSE_EXTRA',__import__('tidal_interaction').EXTRA.replace(',FFTStrength,',',0,')).replace(',EXTRA',__import__('tidal_interaction').EXTRA)

def prepare(collection):
    from tidal_foam import scalar_defaults
    scalar_defaults(collection,dict(WaveTime=0,WaveRuntimeClock=0,WetAtlasInit=0))

def rt_asset(name):
    path=ROOT+'/Materials/'+name
    rt=unreal.load_asset(path)
    if not rt:rt=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT+'/Materials',unreal.TextureRenderTarget2D,unreal.TextureRenderTargetFactoryNew())
    rt.set_editor_property('render_target_format',unreal.TextureRenderTargetFormat.RTF_RGBA32F)
    rt.set_editor_property('size_x',COLS*TILE);rt.set_editor_property('size_y',ROWS*TILE)
    rt.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP);rt.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
    rt.set_editor_property('clear_color',unreal.LinearColor(0,1024,512,1))
    unreal.RenderingLibrary.resize_render_target2d(rt,COLS*TILE,ROWS*TILE)
    unreal.EditorAssetLibrary.save_loaded_asset(rt)
    return rt

def texture(m,name,tex):
    from tidal_water import node
    return node(m,unreal.MaterialExpressionTextureObjectParameter,parameter_name=name,texture=tex,sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

def arrays(m,collection):
    from tidal_foam import cp,CAPACITY
    inputs={'B%02d'%i:cp(m,collection,'FoamBounds%02d'%i) for i in range(CAPACITY)}
    inputs.update({'F%02d'%i:cp(m,collection,'FoamFrame%02d'%i) for i in range(CAPACITY)})
    code='float4 bounds[24]={%s};float4 frames[24]={%s};\n'%(','.join('B%02d'%i for i in range(24)),','.join('F%02d'%i for i in range(24)))
    return inputs,code

def build(collection):
    from tidal_water import material,node,custom,output
    from tidal_foam import cp
    import tidal_waves
    prepare(collection)
    a,b=rt_asset('RT_WetAtlasA'),rt_asset('RT_WetAtlasB')
    update=material('M_WetAtlasUpdate');update.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
    uv=node(update,unreal.MaterialExpressionTextureCoordinate,coordinate_index=0)
    time=tidal_waves.wave_time_node(update,collection)
    inputs,decl=arrays(update,collection)
    inputs.update(wave_inputs(update,collection,time));inputs.update(dict(UV=uv,Previous=texture(update,'Previous',b),H=cp(update,collection,'TideHeight'),History=cp(update,collection,'WetHistoryHeight'),Band=cp(update,collection,'WetBandHeight'),Clock=cp(update,collection,'WetClock'),Init=cp(update,collection,'WetAtlasInit'),Dry=cp(update,collection,'DryingSeconds')))
    code=sampler_hlsl()+decl+'''
float2 tile=floor(UV*float2(6,4));int id=clamp((int)(tile.x+tile.y*6),0,23);
float2 fuv=frac(UV*float2(6,4));float4 b=bounds[id];float4 f=frames[id];
float w=2*b.z;float d=2*b.w;float length=2*(w+d);float s=fuv.x*length;
float2 local;
if(s<w)local=float2(-b.z+s,-b.w);
else if(s<w+d)local=float2(b.z,-b.w+s-w);
else if(s<2*w+d)local=float2(b.z-(s-w-d),b.w);
else local=float2(-b.z,b.w-(s-2*w-d));
float2 xy=b.xy+float2(f.x*local.x-f.y*local.y,f.y*local.x+f.x*local.y);
float z=lerp(f.z,f.w,fuv.y);
float4 waveSample=surface.Sample(xy,T,Amp,Speed,Sharp,BoundaryMap,BoundaryMapSampler,BoundaryDomain,ReflectionStrength,ReflectionRange,FFTLong,FFTLongSampler,FFTLongPrev,FFTLongPrevSampler,FFTShort,FFTShortSampler,FFTShortPrev,FFTShortPrevSampler,FFTStamp,FFTDelta,FFTStrength,FFTNearBlend);
float level=H+waveSample.x;float3 prev=Texture2DSampleLevel(Previous,PreviousSampler,UV,0).rgb;
float stamp=prev.r;float strength=saturate(prev.b);
if(Init>.5){
 strength=1-smoothstep(0,max(Band,1),z-History);
 stamp=strength>.001?Clock+1:0;
}
float contact=1-smoothstep(0,max(Band,1),z-level);
if(contact>.001 && b.z>0){
 float age=max(0,Clock-(stamp-1));
 float fade=stamp>.5?1-smoothstep(0,max(Dry,1),age):0;
 strength=max(contact,strength*fade);
 stamp=Clock+1;
}
return float3(stamp,level+1024,strength);
'''
    draw=custom(update,code,inputs,3);output(draw,update,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    unreal.MaterialEditingLibrary.layout_material_expressions(update);unreal.MaterialEditingLibrary.recompile_material(update);unreal.EditorAssetLibrary.save_loaded_asset(update)
    for name,previous in [('MI_WetAtlasA',b),('MI_WetAtlasB',a)]:
        mi=unreal.load_asset(ROOT+'/Materials/'+name)
        if not mi:mi=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT+'/Materials',unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew())
        unreal.MaterialEditingLibrary.set_material_instance_parent(mi,update)
        unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi,'Previous',previous)
        unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
    plinth=material('M_TidalPlinth');pos=node(plinth,unreal.MaterialExpressionWorldPosition);time=tidal_waves.wave_time_node(plinth,collection)
    primitive=node(plinth,unreal.MaterialExpressionScalarParameter,parameter_name='PlinthIndex',default_value=0,use_custom_primitive_data=True,primitive_data_index=0)
    inputs,decl=arrays(plinth,collection);inputs.update(wave_inputs(plinth,collection,time))
    inputs.update(dict(P=pos,Id=primitive,Atlas=texture(plinth,'WetAtlas',b),H=cp(plinth,collection,'TideHeight'),History=cp(plinth,collection,'WetHistoryHeight'),Band=cp(plinth,collection,'WetBandHeight'),Residual=cp(plinth,collection,'ResidualWetness'),Clock=cp(plinth,collection,'WetClock'),Dry=cp(plinth,collection,'DryingSeconds'),Runtime=cp(plinth,collection,'WaveRuntimeClock')))
    code=sampler_hlsl()+decl+'''
int id=clamp((int)round(Id),0,23);float4 b=bounds[id];float4 f=frames[id];
float2 v=P.xy-b.xy;float2 local=float2(dot(v,float2(f.x,f.y)),dot(v,float2(-f.y,f.x)));
float w=b.z*2;float d=b.w*2;float s=0;
if(abs(abs(local.y)-b.w)<=abs(abs(local.x)-b.z)){
 if(local.y<0)s=clamp(local.x+b.z,0,w);else s=w+d+clamp(b.z-local.x,0,w);
}else{
 if(local.x>0)s=w+clamp(local.y+b.w,0,d);else s=2*w+d+clamp(b.w-local.y,0,d);
}
float2 fuv=float2(s/max(2*(w+d),1),saturate((P.z-f.z)/max(f.w-f.z,1)));
fuv=clamp(fuv,0.5/96,1-0.5/96);
float2 tile=float2(id%6,id/6);float2 uv=(tile+fuv)/float2(6,4);
float3 data=Texture2DSampleLevel(Atlas,AtlasSampler,uv,0).rgb;
float level,old;
if(Runtime>.5){
 level=data.g-1024;
 float age=max(0,Clock-(data.r-1));
 old=(data.r>.5)?saturate(Residual)*saturate(data.b)*(1-smoothstep(0,max(Dry,1),age)):0;
}else{
 level=H+surface.Sample(P.xy,T,Amp,Speed,Sharp,BoundaryMap,BoundaryMapSampler,BoundaryDomain,ReflectionStrength,ReflectionRange,FFTLong,FFTLongSampler,FFTLongPrev,FFTLongPrevSampler,FFTShort,FFTShortSampler,FFTShortPrev,FFTShortPrevSampler,FFTStamp,FFTDelta,FFTStrength,FFTNearBlend).x;
 old=(1-smoothstep(0,max(Band,1),P.z-History))*saturate(Residual)*(1-smoothstep(0,max(Dry,1),Clock));
}
float noise=sin(P.x*.027+sin(P.y*.021))*2.5+sin(P.y*.061+P.x*.043)*1.5;
float z=P.z-noise;float current=1-smoothstep(0,max(Band,1),z-level);
float rim=(1-smoothstep(1,7,abs(z-level-5)))*(1-smoothstep(0,5,level-P.z));
float grain=frac(sin(dot(floor(P*.11),float3(12.9898,78.233,37.719)))*43758.5453);
return float4(max(current,old),rim,grain,1);
'''
    mask=custom(plinth,tune('M_TidalPlinth',code),inputs,4)
    color=custom(plinth,tune('M_TidalPlinth','float3 dry=float3(.25,.29,.28)*(0.96+M.z*.08);float3 wet=float3(.048,.092,.078)*(0.94+M.z*.12);return lerp(lerp(dry,wet,M.x),float3(.32,.37,.28),M.y*.45);'),dict(M=mask),3)
    rough=custom(plinth,tune('M_TidalPlinth','return lerp(.86,.23,M.x);'),dict(M=mask))
    output(color,plinth,unreal.MaterialProperty.MP_BASE_COLOR);output(rough,plinth,unreal.MaterialProperty.MP_ROUGHNESS)
    unreal.MaterialEditingLibrary.layout_material_expressions(plinth);unreal.MaterialEditingLibrary.recompile_material(plinth);unreal.EditorAssetLibrary.save_loaded_asset(plinth)
    bind_plinths()

def bind_plinths():
    material=unreal.load_asset(ROOT+'/Materials/M_TidalPlinth')
    if not material:return
    es=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    terraces=sorted([a for a in es.get_all_level_actors() if a.get_actor_label().startswith('Terrace_')],key=lambda a:a.get_actor_label())
    records=[]
    for i,a in enumerate(terraces[:24]):
        c=a.static_mesh_component;c.modify();c.set_material(0,material);c.set_default_custom_primitive_data_float(0,float(i));c.set_custom_primitive_data_float(0,float(i))
        saved=list(c.get_editor_property('custom_primitive_data').get_editor_property('data'))
        records.append(dict(label=a.get_actor_label(),index=i,stored_index=saved[0],material=c.get_material(0).get_path_name()))
    folder=os.path.join(unreal.Paths.project_dir(),'Saved/ContactReview');os.makedirs(folder,exist_ok=True)
    with open(os.path.join(folder,'plinth_bindings.json'),'w') as f:json.dump(dict(count=len(records),all_indices_valid=all(r['index']==r['stored_index'] for r in records),bindings=records),f,indent=2)
    return len(terraces)



