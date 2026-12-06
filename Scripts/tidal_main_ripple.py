from tidal_water_details import tune
"""Local height-field ripple simulation sampled by the existing near-water surface."""
import json,traceback
from pathlib import Path
import unreal
from tidal_water import node,material,custom,wire,output
from tidal_foam import cp,scalar_defaults
from tidal_contact import texture

ROOT='/Game/TidalSettlement'
FOLDER=Path(unreal.Paths.project_dir())/'Saved/MainRipple'
MAT=ROOT+'/Materials/'
HANDLE=None

def rt(name):
    path=MAT+name
    asset=unreal.load_asset(path)
    if not asset:
        asset=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,MAT.rstrip('/'),unreal.TextureRenderTarget2D,unreal.TextureRenderTargetFactoryNew())
    asset.set_editor_property('render_target_format',unreal.TextureRenderTargetFormat.RTF_RGBA16F)
    asset.set_editor_property('size_x',128)
    asset.set_editor_property('size_y',128)
    asset.set_editor_property('clear_color',unreal.LinearColor(.5,.5,0,1))
    asset.set_editor_property('filter',unreal.TextureFilter.TF_BILINEAR)
    asset.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP)
    asset.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
    unreal.RenderingLibrary.resize_render_target2d(asset,128,128)
    unreal.EditorAssetLibrary.save_loaded_asset(asset)
    return asset

def build(update_only=False):
    project=Path(unreal.Paths.project_dir())
    data=json.loads((project/'Saved/CurlPrototype/build.json').read_text())
    x,y=data['center']; tx,ty=data['tangent']; nx,ny=data['normal']
    collection=unreal.load_asset(MAT+'MPC_TidalState')
    scalar_defaults(collection,dict(MainRippleEnabled=1.,MainRipplePreview=0.))
    unreal.EditorAssetLibrary.save_loaded_asset(collection)
    a,b=rt('RT_MainRippleA'),rt('RT_MainRippleB')
    update=material('M_MainRippleUpdate')
    update.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
    args=dict(UV=node(update,unreal.MaterialExpressionTextureCoordinate),Prev=texture(update,'Previous',b),
              T=cp(update,collection,'WaveTime'),Step=cp(update,collection,'FoamDelta'),
              Foam=cp(update,collection,'FoamStrength'),Enabled=cp(update,collection,'MainRippleEnabled'),
              Preview=cp(update,collection,'MainRipplePreview'),
              Offset=node(update,unreal.MaterialExpressionScalarParameter,parameter_name='SubstepOffset',default_value=0.))
    code='''
float dt=clamp(Step,.002,.1);
float clock=T-dt*Offset;
if(T<.62 || Enabled<.5 || UV.y<.083333)return float3(.5,.5,0);
float2 texel=1.0/128;
float2 lo=float2(texel.x*.5,11.5/128.0);
float2 hi=1-texel*.5;
float2 h=Texture2DSampleLevel(Prev,PrevSampler,UV,0).rg-.5;
float l=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV-float2(texel.x,0),lo,hi),0).r-.5;
float r=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV+float2(texel.x,0),lo,hi),0).r-.5;
float d=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV-float2(0,texel.y),lo,hi),0).r-.5;
float u=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV+float2(0,texel.y),lo,hi),0).r-.5;
float2 p=(UV-float2(.5,.083333))*float2(960,720);
float cycle=3.25;
float fire0=step(.5,floor((clock-.72)/cycle)-floor((clock-dt-.72)/cycle));
float fire1=step(.5,floor((clock-1.02)/cycle)-floor((clock-dt-1.02)/cycle));
float2 q0=(p-float2(-72,40))/13;
float2 q1=(p-float2(72,69))/13;
float forcing=(fire0*exp(-dot(q0,q0))+fire1*exp(-dot(q1,q1)))*lerp(smoothstep(.16,1.1,Foam),1,saturate(Preview));
float v=(h.y+.19*(l+r+d+u-4*h.x)+forcing*.16)*.965;
if(abs(v)<.0016)v=0;
float absorb=lerp(.72,1,smoothstep(0,.11,min(min(UV.x,1-UV.x),1-UV.y)));
float height=(h.x+v)*.988*absorb;
if(abs(height)<.0016)height=0;
return float3(.5+clamp(height,-.45,.45),.5+clamp(v*absorb,-.45,.45),0);
'''
    output(custom(update,tune('M_MainRippleUpdate',code),args,3),update,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    unreal.MaterialEditingLibrary.recompile_material(update)
    unreal.EditorAssetLibrary.save_loaded_asset(update)
    for name,previous,offset in [('MI_MainRippleA',b,1.),('MI_MainRippleB',a,0.)]:
        mi=unreal.load_asset(MAT+name)
        if not mi:mi=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,MAT.rstrip('/'),unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew())
        unreal.MaterialEditingLibrary.set_material_instance_parent(mi,update)
        unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi,'Previous',previous)
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi,'SubstepOffset',offset)
        unreal.MaterialEditingLibrary.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_loaded_asset(mi)
    if update_only:
        (FOLDER/'stability.json').write_text(json.dumps({'saved':True}))
        return
    sea=unreal.load_asset(MAT+'M_TidalSea')
    L=unreal.MaterialEditingLibrary
    backup=ROOT+'/Review/Transparency/M_Near_BeforeMainRipple'
    if not unreal.EditorAssetLibrary.does_asset_exist(backup):
        old=unreal.EditorAssetLibrary.duplicate_asset(MAT+'M_TidalSea',backup)
        unreal.EditorAssetLibrary.save_loaded_asset(old)
    position=node(sea,unreal.MaterialExpressionWorldPosition)
    position.set_editor_property('world_position_shader_offset',next(getattr(unreal.WorldPositionIncludedOffsets,k) for k in dir(unreal.WorldPositionIncludedOffsets) if 'EXCLUDE' in k and 'CAMERA' not in k))
    shared=dict(P=position,History=texture(sea,'MainRippleHeight',b),Enabled=cp(sea,collection,'MainRippleEnabled'),Runtime=cp(sea,collection,'WaveRuntimeClock'))
    transform=f'''
float2 local=P.xy-float2({x:.8f},{y:.8f});
float2 tangent=float2({tx:.8f},{ty:.8f});
float2 outward=float2({nx:.8f},{ny:.8f});
float2 uv=float2(dot(local,tangent)/960+.5,dot(local,outward)/720+.083333);
[branch] if(Enabled<.5 || Runtime<.5 || uv.y<.083333 || uv.y>1 || uv.x<0 || uv.x>1)return Base;
'''
    for prop,name,fn in [
        (unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET,'offset','float h=Texture2DSampleLevel(History,HistorySampler,uv,0).r-.5;return Base+float3(0,0,h*15);'),
        (unreal.MaterialProperty.MP_NORMAL,'normal','''
float2 s=1.0/128;
float dx=Texture2DSampleLevel(History,HistorySampler,uv+float2(s.x,0),0).r-Texture2DSampleLevel(History,HistorySampler,uv-float2(s.x,0),0).r;
float dy=Texture2DSampleLevel(History,HistorySampler,uv+float2(0,s.y),0).r-Texture2DSampleLevel(History,HistorySampler,float2(uv.x,max(11.5/128.0,uv.y-s.y)),0).r;
return normalize(Base+float3(-tangent*dx-outward*dy*1.333,0)*.95);
''')]:
        current=L.get_material_property_input_node(sea,prop)
        if isinstance(current,unreal.MaterialExpressionCustom) and 'MainRipple '+name in current.get_editor_property('code'):continue
        output(custom(sea,'// MainRipple '+name+'\n'+transform+fn,dict(Base=current,**shared),3),sea,prop)
    L.recompile_material(sea)
    unreal.EditorAssetLibrary.save_loaded_asset(sea)
    (FOLDER/'build.json').write_text(json.dumps(data,indent=2))

def defer(update_only=False):
    global HANDLE
    FOLDER.mkdir(exist_ok=True)
    def tick(dt):
        unreal.unregister_slate_post_tick_callback(HANDLE)
        try:build(update_only=update_only)
        except Exception:(FOLDER/'build_error.txt').write_text(traceback.format_exc())
    HANDLE=unreal.register_slate_post_tick_callback(tick)

def defer_update():
    defer(update_only=True)

