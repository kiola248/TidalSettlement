"""Build tide-driven water and world-height wet stone materials in UE."""
import unreal,os,json,traceback
ROOT='/Game/TidalSettlement';L=unreal.MaterialEditingLibrary
ES=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
AT=unreal.AssetToolsHelpers.get_asset_tools()
HANDLE=None

def log(data):
    with open(os.path.join(unreal.Paths.project_dir(),'Saved/tide_build_report.json'),'w') as f:json.dump(data,f,indent=2)
    unreal.log('TIDAL_WATER '+str(data))

def material(name):
    m=unreal.load_asset(ROOT+'/Materials/'+name)
    if m:
        for expr in list(L.get_material_expressions(m)):L.delete_material_expression(m,expr)
    else:m=AT.create_asset(name,ROOT+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    return m

def struct(cls,**props):
    value=cls()
    for k,v in props.items():value.set_editor_property(k,v)
    return value

def node(m,cls,**props):
    n=L.create_material_expression(m,cls)
    for k,v in props.items():n.set_editor_property(k,v)
    return n

def scalar(m,v):return node(m,unreal.MaterialExpressionConstant,r=v)
def vector(m,v):return node(m,unreal.MaterialExpressionConstant3Vector,constant=unreal.LinearColor(*v,1))
def wire(a,b,name,out=''):
    if not L.connect_material_expressions(a,out,b,name):raise RuntimeError('Cannot connect '+name)
def output(a,m,prop):L.connect_material_property(a,'',prop)

def custom(m,code,inputs,size=1):
    types={1:unreal.CustomMaterialOutputType.CMOT_FLOAT1,3:unreal.CustomMaterialOutputType.CMOT_FLOAT3,4:unreal.CustomMaterialOutputType.CMOT_FLOAT4}
    n=node(m,unreal.MaterialExpressionCustom,code=code,output_type=types[size],description='Tidal analytic shading',inputs=[struct(unreal.CustomInput,input_name=k) for k in inputs])
    for k,v in inputs.items():wire(v,n,k)
    return n

def build():
    path=ROOT+'/Materials/MPC_TidalState'
    collection=unreal.load_asset(path)
    if not collection:
        collection=AT.create_asset('MPC_TidalState',ROOT+'/Materials',unreal.MaterialParameterCollection,unreal.MaterialParameterCollectionFactoryNew())
    if not collection.get_editor_property('scalar_parameters'):
        collection.set_editor_property('scalar_parameters',[struct(unreal.CollectionScalarParameter,parameter_name=k,default_value=v) for k,v in dict(TideHeight=-140,WetHistoryHeight=-140,WetBandHeight=45,ResidualWetness=.65,WaveStrength=.18).items()])
    unreal.EditorAssetLibrary.save_loaded_asset(collection)
    import tidal_foam,importlib
    importlib.reload(tidal_foam);tidal_foam.prepare(collection)
    import tidal_waves
    importlib.reload(tidal_waves);tidal_waves.prepare(collection)
    import tidal_contact
    importlib.reload(tidal_contact);tidal_contact.prepare(collection)
    import tidal_fft
    importlib.reload(tidal_fft);tidal_fft.build(collection)
    import tidal_interaction
    importlib.reload(tidal_interaction);tidal_interaction.build(collection)
    import tidal_foam_motion
    importlib.reload(tidal_foam_motion);tidal_foam_motion.build(collection)
    def params(m):return {k:node(m,unreal.MaterialExpressionCollectionParameter,collection=collection,parameter_name=k) for k in ['TideHeight','WetHistoryHeight','WetBandHeight','ResidualWetness','WaveStrength']}
    # World-space mask does not require mesh UVs, so it survives road rebuilding.
    stone=material('M_Stone');p=params(stone);pos=node(stone,unreal.MaterialExpressionWorldPosition)
    mask=tidal_foam.wet_mask(stone,p,pos,collection)
    color=custom(stone,'float3 dry=float3(.25,.29,.28)*(0.96+M.z*.08); float3 wet=float3(.048,.092,.078)*(0.94+M.z*.12); return lerp(lerp(dry,wet,M.x),float3(.32,.37,.28),M.y*.45);',dict(M=mask),3)
    rough=custom(stone,'return lerp(.86,.23,M.x);',dict(M=mask))
    output(color,stone,unreal.MaterialProperty.MP_BASE_COLOR);output(rough,stone,unreal.MaterialProperty.MP_ROUGHNESS)
    output(scalar(stone,.3),stone,unreal.MaterialProperty.MP_SPECULAR)
    L.layout_material_expressions(stone);L.recompile_material(stone);unreal.EditorAssetLibrary.save_loaded_asset(stone)
    sea=material('M_TidalSea');p=params(sea);pos=node(sea,unreal.MaterialExpressionWorldPosition);t=tidal_waves.wave_time_node(sea,collection)
    sea.set_editor_property('shading_model',next(getattr(unreal.MaterialShadingModel,n) for n in dir(unreal.MaterialShadingModel) if 'SINGLE' in n))
    sea.set_editor_property('tangent_space_normal',False)
    sea.set_editor_property('two_sided',True)
    normal,wpo,wave_state=tidal_waves.surface_nodes(sea,p,t,collection)
    output(normal,sea,unreal.MaterialProperty.MP_NORMAL);output(wpo,sea,unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    output(vector(sea,(.014,.055,.065)),sea,unreal.MaterialProperty.MP_BASE_COLOR)
    output(scalar(sea,.18),sea,unreal.MaterialProperty.MP_ROUGHNESS)
    output(scalar(sea,.5),sea,unreal.MaterialProperty.MP_SPECULAR)
    output(scalar(sea,.16),sea,unreal.MaterialProperty.MP_OPACITY)
    water=node(sea,unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
    wire(vector(sea,(.002,.006,.006)),water,'ScatteringCoefficients')
    wire(vector(sea,(.018,.006,.003)),water,'AbsorptionCoefficients')
    wire(scalar(sea,.25),water,'PhaseG');wire(vector(sea,(1,1,1)),water,'ColorScaleBehindWater')
    tidal_foam.add_contact_foam(sea,p,pos,t,collection,wave_state)
    import tidal_optics
    importlib.reload(tidal_optics);tidal_optics.apply_material(sea)
    L.layout_material_expressions(sea);L.recompile_material(sea);unreal.EditorAssetLibrary.save_loaded_asset(sea)
    tidal_contact.build(collection)
    mesh=tidal_waves.ensure_grid()
    cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
    cdo=unreal.get_default_object(cls)
    comp=cdo.get_component_by_class(unreal.StaticMeshComponent)
    if not comp:raise RuntimeError('Tide controller must inherit StaticMeshActor')
    comp.set_static_mesh(mesh);comp.set_material(0,sea);comp.set_mobility(unreal.ComponentMobility.MOVABLE);comp.set_collision_profile_name('NoCollision')
    for k,v in dict(TideHeight=-140,WetHistoryHeight=-140,WetBandHeight=45,ResidualWetness=.65,WaveStrength=.18).items():cdo.set_editor_property(k,v)
    for k,v in tidal_interaction.DEFAULTS.items():cdo.set_editor_property(k,v)
    existing=[a for a in ES.get_all_level_actors() if a.get_class()==cls]
    actor=existing[0] if existing else ES.spawn_actor_from_class(cls,unreal.Vector(1800,0,0))
    actor.set_actor_label('Tidal Water Controller');actor.set_folder_path('Tidal Environment')
    actor.set_actor_scale3d(unreal.Vector(1,1,1))
    # Update existing instances too, and retire the first-stage sea cube.
    actor.static_mesh_component.set_static_mesh(mesh);actor.static_mesh_component.set_material(0,sea);actor.static_mesh_component.set_collision_profile_name('NoCollision')
    for a in ES.get_all_level_actors():
        if a.get_actor_label()=='Sea':ES.destroy_actor(a)
    tidal_optics.finish()
    unreal.EditorAssetLibrary.save_asset(ROOT+'/Tools/BP_TidalWater');unreal.EditorLevelLibrary.save_current_level()
    log(dict(status='built',controller=actor.get_path_name(),stone=stone.get_path_name(),sea=sea.get_path_name(),collection=collection.get_path_name(),sea_collision='NoCollision'))

def defer():
    global HANDLE
    def tick(delta):
        global HANDLE
        unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
        try:build()
        except Exception:log(dict(status='error',traceback=traceback.format_exc()))
    HANDLE=unreal.register_slate_post_tick_callback(tick)
if __name__=='__main__':defer()










