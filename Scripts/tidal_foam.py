"""Analytic plinth contact foam and height-banded exposure drying."""
import unreal,math
ROOT='/Game/TidalSettlement'
CAPACITY=24
ZONES=[-220+i*520/15 for i in range(16)]

def scalar_defaults(collection,defaults):
    values=list(collection.get_editor_property('scalar_parameters'))
    names={str(v.get_editor_property('parameter_name')) for v in values}
    for k,value in defaults.items():
        if k not in names:
            p=unreal.CollectionScalarParameter();p.set_editor_property('parameter_name',k);p.set_editor_property('default_value',value);values.append(p)
    collection.set_editor_property('scalar_parameters',values)

def refresh_footprints(collection=None):
    collection=collection or unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
    if not collection:return
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    terraces=sorted([a for a in actors if a.get_actor_label().startswith('Terrace_')],key=lambda a:a.get_actor_label())
    if len(terraces)>CAPACITY:unreal.log_warning('Tidal foam covers first %d plinths; increase capacity and rebuild water materials'%CAPACITY)
    values=list(collection.get_editor_property('vector_parameters'))
    by_name={str(v.get_editor_property('parameter_name')):v for v in values}
    for i in range(CAPACITY):
        bounds=(0,0,0,0);frame=(1,0,1,-1)
        if i<len(terraces):
            a=terraces[i];p=a.get_actor_location();s=a.get_actor_scale3d();angle=math.radians(a.get_actor_rotation().yaw)
            bounds=(p.x,p.y,abs(s.x)*50,abs(s.y)*50)
            frame=(math.cos(angle),math.sin(angle),p.z-abs(s.z)*50,p.z+abs(s.z)*50)
        for name,data in [('FoamBounds%02d'%i,bounds),('FoamFrame%02d'%i,frame)]:
            param=by_name.get(name)
            if param is None:
                param=unreal.CollectionVectorParameter();param.set_editor_property('parameter_name',name);values.append(param)
            param.set_editor_property('default_value',unreal.LinearColor(*data))
    collection.set_editor_property('vector_parameters',values)
    unreal.EditorAssetLibrary.save_loaded_asset(collection)
    import tidal_contact
    tidal_contact.bind_plinths()
    import tidal_interaction
    tidal_interaction.refresh_maps()
    import tidal_surface_opt
    tidal_surface_opt.refresh_shore_safety(collection)
    return len(terraces)

def prepare(collection):
    scalar_defaults(collection,dict(FoamWidth=60,FoamStrength=.85,FoamEnabled=1,FoamPulseSpeed=1,FoamPulseAmount=.45,FoamBubbleScale=.8,WetClock=0,DryingSeconds=45,**{'LastWet%02d'%i:0 for i in range(16)}))
    return refresh_footprints(collection)

def cp(m,collection,name):
    from tidal_water import node
    return node(m,unreal.MaterialExpressionCollectionParameter,collection=collection,parameter_name=name)

def wet_mask(m,p,pos,collection):
    from tidal_water import custom
    inputs=dict(P=pos,H=p['TideHeight'],History=p['WetHistoryHeight'],Band=p['WetBandHeight'],Residual=p['ResidualWetness'],Clock=cp(m,collection,'WetClock'),Dry=cp(m,collection,'DryingSeconds'))
    inputs.update({'L%02d'%i:cp(m,collection,'LastWet%02d'%i) for i in range(16)})
    times=','.join('L%02d'%i for i in range(16))
    code='''
float n=sin(P.x*.027+sin(P.y*.021))*2.5+sin(P.y*.061+P.x*.043)*1.5;
float z=P.z-n;
float current=1-smoothstep(0,max(Band,1),z-H);
float lastWet[16]={TIMES};
float zone=clamp((z+220)/520*15,0,15);
int lo=(int)floor(zone); int hi=min(lo+1,15);
float exposure=max(0,Clock-lerp(lastWet[lo],lastWet[hi],frac(zone)));
float dryFade=1-smoothstep(0,max(Dry,1),exposure);
float old=(1-smoothstep(0,max(Band,1),z-max(History,H)))*saturate(Residual)*dryFade;
float wet=max(current,old);
float rim=(1-smoothstep(1,7,abs(z-H-5)))*(1-smoothstep(0,5,H-P.z));
float grain=frac(sin(dot(floor(P*.11),float3(12.9898,78.233,37.719)))*43758.5453);
return float4(wet,rim,grain,1);
'''.replace('TIMES',times)
    return custom(m,code,inputs,4)

def add_contact_foam(m,p,pos,time,collection,state):
    from tidal_water import custom,output
    inputs=dict(P=pos,T=time,H=custom(m,'return P.z;',dict(P=pos)),State=state,Width=cp(m,collection,'FoamWidth'),Strength=cp(m,collection,'FoamStrength'))
    inputs.update({'B%02d'%i:cp(m,collection,'FoamBounds%02d'%i) for i in range(CAPACITY)})
    inputs.update({'F%02d'%i:cp(m,collection,'FoamFrame%02d'%i) for i in range(CAPACITY)})
    bounds=','.join('B%02d'%i for i in range(CAPACITY));frames=','.join('F%02d'%i for i in range(CAPACITY))
    code='''
float4 bounds[COUNT]={BOUNDS}; float4 frames[COUNT]={FRAMES};
float dist=100000;float2 outward=float2(1,0);
[unroll] for(int i=0;i<COUNT;i++){
 float4 b=bounds[i];float4 f=frames[i];float2 v=P.xy-b.xy;
 float2 local=float2(dot(v,float2(f.x,f.y)),dot(v,float2(-f.y,f.x)));
 float2 q=abs(local)-b.zw;
 float d=length(max(q,0))+min(max(q.x,q.y),0);
  if(H>=f.z && H<=f.w && b.z>0 && max(d,0)<dist){
  dist=max(d,0);float2 delta=local-clamp(local,-b.zw,b.zw);
  float2 nl=length(delta)>.01?normalize(delta):(q.x>q.y?float2(sign(local.x),0):float2(0,sign(local.y)));
  outward=float2(f.x*nl.x-f.y*nl.y,f.y*nl.x+f.x*nl.y);
 }
}
float wobble=sin(P.x*.031+T*1.7)*6+sin(P.y*.043-T*1.3)*5;
float band=1-smoothstep(5,max(Width,8),dist+wobble);
float2 uv=P.xy*.045+float2(T*.11,-T*.075);
float2 cell=frac(uv)-.5;
float bubble=1-smoothstep(.16,.28,length(cell));
float pulse=.68+.32*sin(dist*.18-T*2.7+sin(P.x*.025+P.y*.018));
float broken=saturate(.28+bubble*.62+pulse*.5);
float impact=.5+.5*saturate(max(State.w,0)/35);
float incoming=.6+.4*saturate(-dot(State.xy,outward)/60);
return saturate(band*broken*Strength*impact*incoming);
'''.replace('COUNT',str(CAPACITY)).replace('BOUNDS',bounds).replace('FRAMES',frames)
    foam=custom(m,code,inputs)
    import tidal_foam_motion
    foam=tidal_foam_motion.composite(m,foam,pos,time,state,collection)
    color=custom(m,'return lerp(float3(.014,.055,.065),float3(.70,.80,.72),F);',dict(F=foam),3)
    rough=custom(m,'return lerp(.18,.78,F);',dict(F=foam))
    opacity=custom(m,'return lerp(.16,1.0,F);',dict(F=foam))
    glow=custom(m,'return float3(.045,.055,.045)*F;',dict(F=foam),3)
    output(color,m,unreal.MaterialProperty.MP_BASE_COLOR);output(rough,m,unreal.MaterialProperty.MP_ROUGHNESS);output(opacity,m,unreal.MaterialProperty.MP_OPACITY);output(glow,m,unreal.MaterialProperty.MP_EMISSIVE_COLOR)



