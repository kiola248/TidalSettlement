"""Native GPU 2D inverse FFT: two 64x64 cascades, 12 butterfly draws per cascade."""
import os,json
ROOT='/Game/TidalSettlement';N=64
EXTRA=',FFTLong,FFTLongSampler,FFTLongPrev,FFTLongPrevSampler,FFTShort,FFTShortSampler,FFTShortPrev,FFTShortPrevSampler,FFTStamp,FFTDelta,FFTStrength,FFTNearBlend'
SIGNATURE=',Texture2D FFTLong,SamplerState FFTLongSampler,Texture2D FFTLongPrev,SamplerState FFTLongPrevSampler,Texture2D FFTShort,SamplerState FFTShortSampler,Texture2D FFTShortPrev,SamplerState FFTShortPrevSampler,float FFTStamp,float FFTDelta,float FFTStrength,float FFTNearBlend'

def inputs(m,c):
 import unreal
 from tidal_contact import texture
 from tidal_foam import cp
 args={}
 for name,rt in [('FFTLong','RT_FFTLongA'),('FFTLongPrev','RT_FFTLongPrev'),('FFTShort','RT_FFTShortA'),('FFTShortPrev','RT_FFTShortPrev')]:args[name]=texture(m,name,unreal.load_asset(ROOT+'/Materials/'+rt))
 for name in ['FFTStamp','FFTDelta','FFTStrength','FFTNearBlend']:args[name]=cp(m,c,name)
 return args

def surface_hlsl():
 return r"""
[branch]if(FFTStrength*scale>.0001){
 float fftStep=max(FFTDelta,.001);float fftAlpha=saturate((T-FFTStamp)/fftStep);
 float2 rel=P.xy-float2(1800,0);float radius=length(rel*float2(1,1.3));
 float transition=smoothstep(2500,6500,radius);float nearMix=lerp(saturate(FFTNearBlend),1,transition);
 float farDistance=max(abs(rel.x)-15000,abs(rel.y)-13000);
 float fftCell=farDistance>0?min(100000,500+farDistance*.5):cell;
 float wLong=(1-smoothstep(400,800,fftCell))*nearMix;
 float wShort=(1-smoothstep(40,90,fftCell))*nearMix;
 float2 uvL=rel/9600+.5/64;
 float angle=.64577182324;float2 ux=float2(cos(angle),sin(angle));float2 uy=float2(-sin(angle),cos(angle));
 float2 uvS=float2(dot(rel,ux),dot(rel,uy))/2700+.5/64;
 float dl=1.0/64;float ds=1.0/64;
 float hL=Texture2DSampleLevel(FFTLong,FFTLongSampler,uvL,0).r;
 float pL=Texture2DSampleLevel(FFTLongPrev,FFTLongPrevSampler,uvL,0).r;
 float hS=Texture2DSampleLevel(FFTShort,FFTShortSampler,uvS,0).r;
 float pS=Texture2DSampleLevel(FFTShortPrev,FFTShortPrevSampler,uvS,0).r;
 float gxL=(lerp(Texture2DSampleLevel(FFTLongPrev,FFTLongPrevSampler,uvL+float2(dl,0),0).r,Texture2DSampleLevel(FFTLong,FFTLongSampler,uvL+float2(dl,0),0).r,fftAlpha)-lerp(Texture2DSampleLevel(FFTLongPrev,FFTLongPrevSampler,uvL-float2(dl,0),0).r,Texture2DSampleLevel(FFTLong,FFTLongSampler,uvL-float2(dl,0),0).r,fftAlpha))/(2*9600/64);
 float gyL=(lerp(Texture2DSampleLevel(FFTLongPrev,FFTLongPrevSampler,uvL+float2(0,dl),0).r,Texture2DSampleLevel(FFTLong,FFTLongSampler,uvL+float2(0,dl),0).r,fftAlpha)-lerp(Texture2DSampleLevel(FFTLongPrev,FFTLongPrevSampler,uvL-float2(0,dl),0).r,Texture2DSampleLevel(FFTLong,FFTLongSampler,uvL-float2(0,dl),0).r,fftAlpha))/(2*9600/64);
 float gxS=(lerp(Texture2DSampleLevel(FFTShortPrev,FFTShortPrevSampler,uvS+float2(ds,0),0).r,Texture2DSampleLevel(FFTShort,FFTShortSampler,uvS+float2(ds,0),0).r,fftAlpha)-lerp(Texture2DSampleLevel(FFTShortPrev,FFTShortPrevSampler,uvS-float2(ds,0),0).r,Texture2DSampleLevel(FFTShort,FFTShortSampler,uvS-float2(ds,0),0).r,fftAlpha))/(2*2700/64);
 float gyS=(lerp(Texture2DSampleLevel(FFTShortPrev,FFTShortPrevSampler,uvS+float2(0,ds),0).r,Texture2DSampleLevel(FFTShort,FFTShortSampler,uvS+float2(0,ds),0).r,fftAlpha)-lerp(Texture2DSampleLevel(FFTShortPrev,FFTShortPrevSampler,uvS-float2(0,ds),0).r,Texture2DSampleLevel(FFTShort,FFTShortSampler,uvS-float2(0,ds),0).r,fftAlpha))/(2*2700/64);
 float fftGain=clamp(FFTStrength,0,2)*scale;
 float heightL=lerp(pL,hL,fftAlpha);float heightS=lerp(pS,hS,fftAlpha);
 offset.z+=(heightL*wLong+heightS*wShort)*fftGain;
 float2 grad=(float2(gxL,gyL)*wLong+(ux*gxS+uy*gyS)*wShort)*fftGain;
 // Include the near-shore envelope derivative in normal and local vertical-speed queries.
 float q=saturate((radius-2500)/4000);float2 dr=radius>.001?rel*float2(1,1.69)/radius:0;
 float2 nearGrad=(1-saturate(FFTNearBlend))*6*q*(1-q)/4000*dr;
 grad+=nearGrad*(heightL*(1-smoothstep(400,800,fftCell))+heightS*(1-smoothstep(40,90,fftCell)))*fftGain;
 float2 meshCellGrad=cellGrad;
 if(farDistance>0){meshCellGrad=abs(rel.x)-15000>abs(rel.y)-13000?float2(sign(rel.x)*.5,0):float2(0,sign(rel.y)*.5);}
 float wl=saturate((fftCell-400)/400);float ws=saturate((fftCell-40)/50);
 grad+=fftGain*nearMix*(-heightL*6*wl*(1-wl)/400-heightS*6*ws*(1-ws)/50)*meshCellGrad;
 tx.z+=grad.x;ty.z+=grad.y;
 velocity.z+=((hL-pL)*wLong+(hS-pS)*wShort)/fftStep*fftGain;
}
"""

def rt_asset(name):
 import unreal
 rt=unreal.load_asset(ROOT+'/Materials/'+name)
 if not rt:rt=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT+'/Materials',unreal.TextureRenderTarget2D,unreal.TextureRenderTargetFactoryNew())
 for k,v in dict(render_target_format=unreal.TextureRenderTargetFormat.RTF_RGBA32F,size_x=N,size_y=N,address_x=unreal.TextureAddress.TA_WRAP,address_y=unreal.TextureAddress.TA_WRAP,filter=unreal.TextureFilter.TF_BILINEAR,clear_color=unreal.LinearColor(0,0,0,1)).items():rt.set_editor_property(k,v)
 unreal.RenderingLibrary.resize_render_target2d(rt,N,N);unreal.EditorAssetLibrary.save_loaded_asset(rt);return rt

def build(c,force=False):
 import unreal,tidal_waves
 from tidal_water import material,node,custom,output,scalar
 required=['M_FFTButterfly','M_FFTEvolveLong','M_FFTEvolveShort','M_FFTCopyLong','M_FFTCopyShort']+['RT_FFT'+n+s for n in ['Long','Short'] for s in ['A','B','Prev']]+['MI_FFT'+n+'_%02d'%i for n in ['Long','Short'] for i in range(12)]
 if not force and all(unreal.EditorAssetLibrary.does_asset_exist(ROOT+'/Materials/'+name) for name in required):
  run_preview(c);return
 from tidal_contact import texture
 from tidal_foam import cp,scalar_defaults
 from tidal_fft_math import write_assets
 from pathlib import Path
 manifest=write_assets(Path(unreal.Paths.project_dir())/'SourceAssets');scalar_defaults(c,dict(FFTStrength=1,FFTNearBlend=.25,FFTStamp=0,FFTDelta=.05));unreal.EditorAssetLibrary.save_loaded_asset(c)
 sets={cfg['name']:{suffix:rt_asset('RT_FFT'+cfg['name']+suffix) for suffix in ['A','B','Prev']} for cfg in manifest}
 for cfg in manifest:
  name=cfg['name'];task=unreal.AssetImportTask()
  for k,v in dict(filename=os.path.join(unreal.Paths.project_dir(),'SourceAssets/FFTSeed_'+name+'.tga'),destination_path=ROOT+'/Textures',destination_name='T_FFTSeed_'+name,automated=True,replace_existing=True,save=True).items():task.set_editor_property(k,v)
  unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);tex=unreal.load_asset(ROOT+'/Textures/T_FFTSeed_'+name)
  tex.set_editor_property('srgb',False);tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP);tex.set_editor_property('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS);tex.set_editor_property('filter',unreal.TextureFilter.TF_NEAREST);tex.set_editor_property('never_stream',True);unreal.EditorAssetLibrary.save_loaded_asset(tex)
  m=material('M_FFTEvolve'+name);m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);m.set_editor_property('allow_negative_emissive_color',True)
  uv=node(m,unreal.MaterialExpressionTextureCoordinate);time=tidal_waves.wave_time_node(m,c)
  args=dict(UV=uv,Seed=texture(m,'Seed',tex),T=time,Speed=cp(m,c,'WaveSpeedScale'),Scale=scalar(m,cfg['decode_scale']),Length=scalar(m,cfg['length']))
  code=r"""
int2 p=int2(floor(UV*64));int2 k=0;
[unroll]for(int bitIndex=0;bitIndex<6;bitIndex++){k.x|=((p.x>>bitIndex)&1)<<(5-bitIndex);k.y|=((p.y>>bitIndex)&1)<<(5-bitIndex);}
float4 a=floor(Texture2DSampleLevel(Seed,SeedSampler,(float2(k)+.5)/64,0)*255+.5);
int2 partner=(64-k)%64;
float4 b=floor(Texture2DSampleLevel(Seed,SeedSampler,(float2(partner)+.5)/64,0)*255+.5);
float2 h0=(float2(a.r*256+a.g,a.b*256+a.a)/65535*2-1)*Scale;
float2 hn=(float2(b.r*256+b.g,b.b*256+b.a)/65535*2-1)*Scale;hn.y=-hn.y;
float2 freq=float2(k.x<32?k.x:k.x-64,k.y<32?k.y:k.y-64)*6.28318530718/Length;
float phase=sqrt(980*length(freq))*T*clamp(Speed,0,3);float sn=sin(phase);float cs=cos(phase);
float2 result=float2(h0.x*cs-h0.y*sn,h0.x*sn+h0.y*cs)+float2(hn.x*cs+hn.y*sn,-hn.x*sn+hn.y*cs);
return float3(result,0);
"""
  # Seed uses linear color data, not sRGB or a packed normal-map sampler.
  color=custom(m,code,args,3);output(color,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
 # One butterfly material; immutable material-instance stage avoids changing shared uniforms between draws.
 m=material('M_FFTButterfly');m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);m.set_editor_property('allow_negative_emissive_color',True)
 uv=node(m,unreal.MaterialExpressionTextureCoordinate);stage=node(m,unreal.MaterialExpressionScalarParameter,parameter_name='Stage',default_value=0)
 args=dict(UV=uv,Previous=texture(m,'Previous',sets['Long']['A']),Stage=stage)
 code=r"""
int stage=(int)round(Stage);int axis=stage<6?0:1;int stagePass=stage%6;int width=1<<(stagePass+1);int halfWidth=width/2;
int2 p=int2(floor(UV*64));int index=axis==0?p.x:p.y;int j=index%width;int local=j%halfWidth;
int first=(index/width)*width+local;int second=first+halfWidth;
int2 a=axis==0?int2(first,p.y):int2(p.x,first);int2 b=axis==0?int2(second,p.y):int2(p.x,second);
float2 av=Texture2DSampleLevel(Previous,PreviousSampler,(float2(a)+.5)/64,0).rg;
float2 bv=Texture2DSampleLevel(Previous,PreviousSampler,(float2(b)+.5)/64,0).rg;
float phase=6.28318530718*local/width;float sn=sin(phase);float cs=cos(phase);
float2 twiddle=float2(bv.x*cs-bv.y*sn,bv.x*sn+bv.y*cs);
return float3((av+(j<halfWidth?1:-1)*twiddle)*.5,0);
"""
 color=custom(m,code,args,3);output(color,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
 for cfg in manifest:
  name=cfg['name']
  for stage in range(12):
   mi_name='MI_FFT'+name+'_%02d'%stage;mi=unreal.load_asset(ROOT+'/Materials/'+mi_name)
   if not mi:mi=unreal.AssetToolsHelpers.get_asset_tools().create_asset(mi_name,ROOT+'/Materials',unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew())
   unreal.MaterialEditingLibrary.set_material_instance_parent(mi,m);unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi,'Stage',stage);unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi,'Previous',sets[name]['A' if stage%2==0 else 'B']);unreal.MaterialEditingLibrary.update_material_instance(mi);unreal.EditorAssetLibrary.save_loaded_asset(mi)
  copy=material('M_FFTCopy'+name);copy.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);copy.set_editor_property('allow_negative_emissive_color',True)
  uv=node(copy,unreal.MaterialExpressionTextureCoordinate);v=custom(copy,'return Texture2DSampleLevel(Source,SourceSampler,UV,0).rgb;',dict(UV=uv,Source=texture(copy,'Source',sets[name]['A'])),3);output(v,copy,unreal.MaterialProperty.MP_EMISSIVE_COLOR);unreal.MaterialEditingLibrary.recompile_material(copy);unreal.EditorAssetLibrary.save_loaded_asset(copy)
 world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 for cfg in manifest:
  name=cfg['name'];unreal.RenderingLibrary.draw_material_to_render_target(world,sets[name]['A'],unreal.load_asset(ROOT+'/Materials/M_FFTEvolve'+name))
  for stage in range(12):unreal.RenderingLibrary.draw_material_to_render_target(world,sets[name]['B' if stage%2==0 else 'A'],unreal.load_asset(ROOT+'/Materials/MI_FFT'+name+'_%02d'%stage))
  unreal.RenderingLibrary.draw_material_to_render_target(world,sets[name]['Prev'],unreal.load_asset(ROOT+'/Materials/M_FFTCopy'+name))

def run_preview(c):
 import unreal
 world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
 for name in ['Long','Short']:
  unreal.RenderingLibrary.draw_material_to_render_target(world,unreal.load_asset(ROOT+'/Materials/RT_FFT'+name+'A'),unreal.load_asset(ROOT+'/Materials/M_FFTEvolve'+name))
  for stage in range(12):unreal.RenderingLibrary.draw_material_to_render_target(world,unreal.load_asset(ROOT+'/Materials/RT_FFT'+name+('B' if stage%2==0 else 'A')),unreal.load_asset(ROOT+'/Materials/MI_FFT'+name+'_%02d'%stage))
  unreal.RenderingLibrary.draw_material_to_render_target(world,unreal.load_asset(ROOT+'/Materials/RT_FFT'+name+'Prev'),unreal.load_asset(ROOT+'/Materials/M_FFTCopy'+name))
