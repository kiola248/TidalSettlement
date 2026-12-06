"""Local reflected waves and obstacle-aware flow, not a shallow-water solver."""
import unreal
ROOT='/Game/TidalSettlement'
DEFAULTS=dict(ReflectionStrength=.4,ReflectionRange=650,FlowDeflection=1)
EXTRA=',BoundaryMap,BoundaryMapSampler,BoundaryDomain,ReflectionStrength,ReflectionRange'+__import__('tidal_fft').EXTRA
SIGNATURE=',Texture2D BoundaryMap,SamplerState BoundaryMapSampler,float4 BoundaryDomain,float ReflectionStrength,float ReflectionRange'+__import__('tidal_fft').SIGNATURE

def inputs(m,c):
 from tidal_contact import texture
 from tidal_foam import cp
 return dict(__import__('tidal_fft').inputs(m,c),BoundaryMap=texture(m,'BoundaryMap',unreal.load_asset(ROOT+'/Materials/RT_BoundaryMap')),BoundaryDomain=cp(m,c,'FoamDomain'),ReflectionStrength=cp(m,c,'ReflectionStrength'),ReflectionRange=cp(m,c,'ReflectionRange'))

def reflection_hlsl():
 return r"""
float2 buv=(P.xy-BoundaryDomain.xy)/(2*BoundaryDomain.zw)+.5;
float4 wall=Texture2DSampleLevel(BoundaryMap,BoundaryMapSampler,saturate(buv),0);wall.rgb=float3(wall.r-2048,(wall.gb-.5)*2);
float inside=step(0,buv.x)*step(buv.x,1)*step(0,buv.y)*step(buv.y,1);
float2 wn=wall.gb/max(length(wall.gb),.001);
float distance=max(wall.r,0);float range=clamp(ReflectionRange,150,1200);
float reflectedFade=1-smoothstep(range*.75,range,distance);
float uref=saturate((distance-range*.75)/(range*.25));
float dFade=-6*uref*(1-uref)/(range*.25);
float atten=exp(-distance/(range*.65));
float envelope=atten*reflectedFade;
float derivative=atten*(dFade-reflectedFade/(range*.65));
float valid=inside*saturate(length(wall.gb))*step(-20,wall.r)*clamp(ReflectionStrength,0,.65);
[unroll]for(int r=0;r<6;r++){
 float4 w=waves[r];float k=6.28318530718/w.x;
 float2 incident=float2(cos(w.z),sin(w.z));float incidence=dot(incident,wn);
 float facing=saturate(-incidence);facing*=facing;
 float2 reflected=incident-2*incidence*wn;
 float2 mirrored=P.xy-2*distance*wn;
 float phase=k*dot(incident,mirrored)-sqrt(980*k)*T*clamp(Speed,0,3)+w.w;
 float a=w.y*scale*valid*facing;
 float sn=sin(phase);float cs=cos(phase);
 offset.z+=a*envelope*sn;
 float2 grad=a*(derivative*wn*sn+envelope*cs*k*reflected);
 tx.z+=grad.x;ty.z+=grad.y;
 velocity.z-=a*envelope*cs*sqrt(980*k)*clamp(Speed,0,3);
}
"""

def flow_hlsl():
 return r"""
float nearWall=1-smoothstep(0,240,max(dist,0));
float2 tangent=float2(-outward.y,outward.x);
float along=dot(flow,tangent);
float2 diverted=tangent*along*(1+.45*nearWall);
float wake=sin(T*1.3+dot(xy,tangent)*.013)*min(length(drift)*.12,8)*nearWall;
diverted+=tangent*wake;
flow=lerp(flow,diverted,nearWall*saturate(Deflection));
flow-=outward*min(dot(flow,outward),0)*nearWall;
flow+=outward*nearWall*3;
"""

def build(c):
 from tidal_water import material,node,custom,output
 from tidal_contact import arrays
 from tidal_foam import scalar_defaults,cp
 from tidal_foam_motion import rt_asset
 scalar_defaults(c,DEFAULTS);unreal.EditorAssetLibrary.save_loaded_asset(c)
 rt=rt_asset('RT_BoundaryMap');rt.set_editor_property('render_target_format',unreal.TextureRenderTargetFormat.RTF_RGBA32F)
 rt.set_editor_property('clear_color',unreal.LinearColor(100000,0,0,0));unreal.EditorAssetLibrary.save_loaded_asset(rt)
 m=material('M_BoundaryMap');m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
 uv=node(m,unreal.MaterialExpressionTextureCoordinate);args,decl=arrays(m,c)
 args.update(UV=uv,Domain=cp(m,c,'FoamDomain'),H=cp(m,c,'TideHeight'))
 code=decl+r"""
float2 xy=Domain.xy+(UV*2-1)*Domain.zw;
float dist=100000;float2 normal=0;float active=0;
[unroll]for(int i=0;i<24;i++){
 float4 b=bounds[i];float4 f=frames[i];if(b.z<=0)continue;
 float wet=smoothstep(f.z-50,f.z+10,H)*(1-smoothstep(f.w-10,f.w+50,H));
 if(wet<=.001)continue;
 float2 v=xy-b.xy;float2 local=float2(dot(v,float2(f.x,f.y)),dot(v,float2(-f.y,f.x)));
 float2 q=abs(local)-b.zw;float sd=length(max(q,0))+min(max(q.x,q.y),0);
 if(sd<dist){
 dist=sd;float2 delta=local-clamp(local,-b.zw,b.zw);
 float2 nl=length(delta)>.01?normalize(delta):(q.x>q.y?float2(sign(local.x),0):float2(0,sign(local.y)));
 normal=float2(f.x*nl.x-f.y*nl.y,f.y*nl.x+f.x*nl.y);active=wet;
 }
}
return float4(dist,normal,active);
"""
 data=custom(m,code,args,4)
 # Encode signed distance and normals into positive RGB; opacity is unused.
 packed=custom(m,'return float3(D.r+2048,D.g*D.a*.5+.5,D.b*D.a*.5+.5);',dict(D=data),3)
 output(packed,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
 unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
 world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 unreal.RenderingLibrary.draw_material_to_render_target(world,rt,m)

 # Explicit world-space flow map, generated with the boundary map on the native BP schedule.
 flowrt=rt_asset('RT_FlowMap');fm=material('M_FlowMap');fm.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
 from tidal_contact import texture
 import tidal_waves
 time=tidal_waves.wave_time_node(fm,c);uv=node(fm,unreal.MaterialExpressionTextureCoordinate)
 args=dict(UV=uv,T=time,Domain=cp(fm,c,'FoamDomain'),Boundary=texture(fm,'Boundary',rt),Speed=cp(fm,c,'FoamDriftSpeed'),Angle=cp(fm,c,'FoamDriftAngle'),Deflection=cp(fm,c,'FlowDeflection'))
 code=r"""
 float2 xy=Domain.xy+(UV*2-1)*Domain.zw;
 float4 wall=Texture2DSampleLevel(Boundary,BoundarySampler,UV,0);
 float dist=wall.r-2048;float2 outward=(wall.gb-.5)*2;float active=saturate(length(outward));outward/=max(length(outward),.001);
 float angle=Angle*.01745329252;float2 drift=float2(cos(angle),sin(angle))*clamp(Speed,0,200);float2 flow=drift;
 FLOW
 flow=lerp(drift,flow,active);if(dist<0 && active>.5)flow=0;
 return float3(flow+256,active*step(dist,0));
 """.replace('FLOW',flow_hlsl())
 draw=custom(fm,code,args,3);output(draw,fm,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
 unreal.MaterialEditingLibrary.recompile_material(fm);unreal.EditorAssetLibrary.save_loaded_asset(fm)
 unreal.RenderingLibrary.draw_material_to_render_target(world,flowrt,fm)

def refresh_maps():
 """Refresh editor preview after road/plinth rebuild without rebuilding materials."""
 world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 for target,material in [('RT_BoundaryMap','M_BoundaryMap'),('RT_FlowMap','M_FlowMap')]:
  rt=unreal.load_asset(ROOT+'/Materials/'+target);m=unreal.load_asset(ROOT+'/Materials/'+material)
  if rt and m:unreal.RenderingLibrary.draw_material_to_render_target(world,rt,m)
