"""World-space persistent foam: contact and crest sources, advection, decay."""
import unreal
ROOT='/Game/TidalSettlement'
WIDTH=768;HEIGHT=384
DOMAIN=(1800,0,8000,4000)
DEFAULTS=dict(FoamLifetime=8,FoamDriftSpeed=45,FoamDriftAngle=20,FoamSourceScale=1,FoamCrestThreshold=.78,FoamDelta=.025)

def prepare(collection):
    from tidal_foam import scalar_defaults
    scalar_defaults(collection,DEFAULTS)
    values=list(collection.get_editor_property('vector_parameters'))
    if not any(str(v.get_editor_property('parameter_name'))=='FoamDomain' for v in values):
        p=unreal.CollectionVectorParameter();p.set_editor_property('parameter_name','FoamDomain');p.set_editor_property('default_value',unreal.LinearColor(*DOMAIN));values.append(p);collection.set_editor_property('vector_parameters',values)
    unreal.EditorAssetLibrary.save_loaded_asset(collection)

def rt_asset(name):
    rt=unreal.load_asset(ROOT+'/Materials/'+name)
    if not rt:rt=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT+'/Materials',unreal.TextureRenderTarget2D,unreal.TextureRenderTargetFactoryNew())
    rt.set_editor_property('render_target_format',unreal.TextureRenderTargetFormat.RTF_RGBA16F)
    rt.set_editor_property('size_x',WIDTH);rt.set_editor_property('size_y',HEIGHT)
    rt.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP);rt.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
    rt.set_editor_property('filter',unreal.TextureFilter.TF_BILINEAR)
    rt.set_editor_property('clear_color',unreal.LinearColor(0,0,0,1))
    unreal.RenderingLibrary.resize_render_target2d(rt,WIDTH,HEIGHT);unreal.EditorAssetLibrary.save_loaded_asset(rt)
    return rt

def foam_sampler():
    from tidal_contact import sampler_hlsl
    return sampler_hlsl().replace('float4 Sample(', 'float4 FoamSample(').replace('return float4(D.z,V.xy,V.z-dot(gradient,V.xy));','return float4(D.z,V.xy,Dx.x*Dy.y-Dy.x*Dx.y);')

def build(collection):
    import tidal_waves
    from tidal_water import material,node,custom,output
    from tidal_contact import texture,arrays,wave_inputs
    from tidal_foam import cp
    prepare(collection);a=rt_asset('RT_FoamA');b=rt_asset('RT_FoamB')
    update=material('M_FoamUpdate');update.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
    uv=node(update,unreal.MaterialExpressionTextureCoordinate,coordinate_index=0);time=tidal_waves.wave_time_node(update,collection)
    inputs,decl=arrays(update,collection);inputs['FlowMap']=texture(update,'FlowMap',unreal.load_asset(ROOT+'/Materials/RT_FlowMap'));inputs.update(wave_inputs(update,collection,time))
    inputs.update(dict(UV=uv,Previous=texture(update,'Previous',b),Domain=cp(update,collection,'FoamDomain'),H=cp(update,collection,'TideHeight'),Width=cp(update,collection,'FoamWidth'),Strength=cp(update,collection,'FoamStrength'),Deflection=cp(update,collection,'FlowDeflection')))
    for key in DEFAULTS:inputs[key]=cp(update,collection,key)
    code=foam_sampler()+decl+'''
float2 xy=Domain.xy+(UV*2-1)*Domain.zw;
float4 wave=surface.FoamSample(xy,T,Amp,Speed,Sharp,BoundaryMap,BoundaryMapSampler,BoundaryDomain,ReflectionStrength,ReflectionRange,FFTLong,FFTLongSampler,FFTLongPrev,FFTLongPrevSampler,FFTShort,FFTShortSampler,FFTShortPrev,FFTShortPrevSampler,FFTStamp,FFTDelta,FFTStrength,FFTNearBlend);
float level=H+wave.x;float dist=100000;float2 outward=float2(1,0);bool solid=false;
[unroll]for(int i=0;i<24;i++){
 float4 b=bounds[i];float4 f=frames[i];
 if(b.z<=0 || level<f.z || level>f.w)continue;
 float2 v=xy-b.xy;float2 local=float2(dot(v,float2(f.x,f.y)),dot(v,float2(-f.y,f.x)));
 float2 q=abs(local)-b.zw;float sd=length(max(q,0))+min(max(q.x,q.y),0);
 if(sd<0)solid=true;
 if(sd<dist){
  dist=sd;float2 diff=local-clamp(local,-b.zw,b.zw);
  float2 nl=length(diff)>.01?normalize(diff):(q.x>q.y?float2(sign(local.x),0):float2(0,sign(local.y)));
  outward=float2(f.x*nl.x-f.y*nl.y,f.y*nl.x+f.x*nl.y);
 }
}
if(solid)return float3(0,0,1);
float angle=FoamDriftAngle*.01745329252;
float2 drift=float2(cos(angle),sin(angle))*clamp(FoamDriftSpeed,0,200);
float2 flow=Texture2DSampleLevel(FlowMap,FlowMapSampler,UV,0).rg-256;
float nearWall=1-smoothstep(0,240,max(dist,0));
float2 orbital=wave.yz*.2;orbital-=outward*dot(orbital,outward)*nearWall;
flow+=orbital;
flow-=outward*min(dot(flow,outward),0)*nearWall;
float dt=clamp(FoamDelta,0,.25);
float2 prevUV=UV-flow*dt/(2*Domain.zw);
float old=Texture2DSampleLevel(Previous,PreviousSampler,saturate(prevUV),0).r;
float2 pattern=xy-drift*T;
float grain=.5+.5*sin(pattern.x*.017+sin(pattern.y*.013)*1.7)*sin(pattern.y*.021+pattern.x*.007);
float clump=smoothstep(.18,.8,grain);
float contact=(1-smoothstep(0,max(Width,8),max(dist,0)))*clump*(.3+.7*saturate(-dot(wave.yz,outward)/60));
float crest=saturate((clamp(FoamCrestThreshold,.45,.95)-wave.w)/.18)*clump;
float source=(contact*1.8+crest*1.2)*clamp(FoamSourceScale,0,4)*saturate(Strength);
float value=saturate(old*exp(-dt/max(FoamLifetime,.2))+(1-old)*source*dt);
float edge=1-smoothstep(.91,.99,max(abs(UV.x*2-1),abs(UV.y*2-1)));
value*=edge;if(value<.0004)value=0;
return float3(value,source,0);
'''
    code=code.replace('FLOW_CODE',__import__('tidal_interaction').flow_hlsl())
    color=custom(update,code,inputs,3);output(color,update,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    unreal.MaterialEditingLibrary.layout_material_expressions(update);unreal.MaterialEditingLibrary.recompile_material(update);unreal.EditorAssetLibrary.save_loaded_asset(update)
    for name,previous in [('MI_FoamA',b),('MI_FoamB',a)]:
        mi=unreal.load_asset(ROOT+'/Materials/'+name)
        if not mi:mi=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT+'/Materials',unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew())
        unreal.MaterialEditingLibrary.set_material_instance_parent(mi,update);unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi,'Previous',previous);unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
    seed=material('M_FoamTestSeed');seed.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
    uv=node(seed,unreal.MaterialExpressionTextureCoordinate,coordinate_index=0)
    patch=custom(seed,'float2 q=(UV-float2(.14,.18))/.016;return float3(.7*exp(-dot(q,q)),0,0);',dict(UV=uv),3)
    output(patch,seed,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(seed);unreal.EditorAssetLibrary.save_loaded_asset(seed)

def composite(m,contact,pos,time,state,collection):
    from tidal_water import custom
    from tidal_contact import texture
    from tidal_foam import cp
    inputs=dict(P=pos,T=time,State=state,Contact=contact,History=texture(m,'FoamHistory',unreal.load_asset(ROOT+'/Materials/RT_FoamB')),Domain=cp(m,collection,'FoamDomain'),DriftSpeed=cp(m,collection,'FoamDriftSpeed'),DriftAngle=cp(m,collection,'FoamDriftAngle'),Runtime=cp(m,collection,'WaveRuntimeClock'),Threshold=cp(m,collection,'FoamCrestThreshold'),SourceScale=cp(m,collection,'FoamSourceScale'),Strength=cp(m,collection,'FoamStrength'))
    return custom(m,'''
float2 uv=(P.xy-Domain.xy)/(2*Domain.zw)+.5;
float inside=step(0,uv.x)*step(uv.x,1)*step(0,uv.y)*step(uv.y,1);
float density=Texture2DSampleLevel(History,HistorySampler,saturate(uv),0).r*inside;
float angle=DriftAngle*.01745329252;
float2 advected=P.xy-float2(cos(angle),sin(angle))*DriftSpeed*T;
float2 q=advected*.075;float2 cell=floor(q);
float random=frac(sin(dot(cell,float2(127.1,311.7)))*43758.5453);
float2 center=.3+frac(float2(random,random*7.13))*.4;
float radius=.08+random*.17;float radial=length(frac(q)-center);
float aa=clamp(fwidth(radial),.015,.18);
float pores=lerp(.25,1,smoothstep(radius-aa,radius+aa,radial));
float clumps=smoothstep(.15,.85,.5+.5*sin(advected.x*.018)*sin(advected.y*.015+advected.x*.006));
float breakup=pores*lerp(.5,1,clumps);
float floating=smoothstep(.025,.45,saturate(density))*breakup*(Runtime>.5?1:0);
float crest=saturate((clamp(Threshold,.45,.95)-State.z)/.18)*.45*saturate(SourceScale)*breakup;
return saturate(max(Contact,(floating+crest)*saturate(Strength)));
''',inputs)

