"""Split the existing landing mesh into cullable groups, preserving patch vertices and UVs."""
import json, math, traceback
from pathlib import Path
import unreal
from tidal_shore_splash import ROOT,FOLDER,RIPPLE_VERTICES,RIPPLE_TRIANGLES
HANDLE=None
BASE='Tidal_SplashLanding'
PREFIX=BASE+'_Plinth_'

def build():
    directory=Path(unreal.Paths.project_dir())/'SourceAssets'
    source=directory/'SM_TidalSplashLanding.obj'
    lines=source.read_text(encoding='ascii').splitlines()
    vertices=[line for line in lines if line.startswith('v ')]
    uvs=[line for line in lines if line.startswith('vt ')]
    faces=[line for line in lines if line.startswith('f ')]
    vertices_per_plinth=RIPPLE_VERTICES*4*9
    faces_per_plinth=RIPPLE_TRIANGLES*4*9
    if len(vertices)%vertices_per_plinth or len(vertices)!=len(uvs) or len(faces)!=(len(vertices)//vertices_per_plinth)*faces_per_plinth:
        raise RuntimeError('Unexpected landing mesh layout')
    mat=unreal.load_asset(ROOT+'/Materials/M_TidalSplashLanding')
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    by_label={a.get_actor_label():a for a in actors.get_all_level_actors()}
    tasks=[]
    descriptions=[]
    for index,start in enumerate(range(0,len(vertices),vertices_per_plinth)):
        name=f'SM_TidalSplashLanding_Plith{index:02d}'.replace('Plith','Plinth')
        output=directory/(name+'.obj')
        chunk=vertices[start:start+vertices_per_plinth]
        uv=uvs[start:start+vertices_per_plinth]
        polygons=[]
        for line in faces[index*faces_per_plinth:(index+1)*faces_per_plinth]:
            ids=[int(entry.split('/')[0])-start for entry in line.split()[1:]]
            if not all(1<=i<=vertices_per_plinth for i in ids):raise RuntimeError('Cross-group face')
            polygons.append('f '+' '.join(f'{i}/{i}' for i in ids))
        output.write_text('\n'.join(['o '+name,*chunk,*uv,*polygons])+'\n',encoding='ascii')
        points=[tuple(map(float,line.split()[1:])) for line in chunk]
        dx=max(v[0] for v in points)-min(v[0] for v in points)
        dy=max(v[1] for v in points)-min(v[1] for v in points)
        # Cull from the bounds center. Leave enough room for every patch's 22 m
        # fade and the elevation of a normal third-person camera.
        distance=math.hypot(2200+.5*math.hypot(dx,dy)+35,900)
        descriptions.append((index,name,distance))
        options=unreal.FbxImportUI()
        for key,value in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,automated_import_should_detect_type=False,mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():options.set_editor_property(key,value)
        for key,value in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False).items():options.static_mesh_import_data.set_editor_property(key,value)
        task=unreal.AssetImportTask()
        for key,value in dict(filename=str(output),destination_path=ROOT+'/Meshes/LandingGroups',automated=True,replace_existing=True,save=True,options=options,factory=unreal.FbxFactory()).items():task.set_editor_property(key,value)
        tasks.append(task)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    report=[]
    for index,name,distance in descriptions:
        mesh=unreal.load_asset(ROOT+'/Meshes/LandingGroups/'+name)
        if not mesh:raise RuntimeError('Missing mesh '+name)
        mesh.set_editor_property('positive_bounds_extension',unreal.Vector(190,190,450))
        mesh.set_editor_property('negative_bounds_extension',unreal.Vector(190,190,350))
        mesh.set_material(0,mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        label=f'{PREFIX}{index:02d}'
        actor=by_label.get(label) or actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector())
        actor.set_actor_label(label)
        comp=actor.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_material(0,mat)
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        comp.set_cast_shadow(False)
        for prop in ('visible_in_ray_tracing','visible_in_reflection_captures','visible_in_real_time_sky_captures','affect_distance_field_lighting','affect_dynamic_indirect_lighting','allow_cull_distance_volume'):
            comp.set_editor_property(prop,False)
        comp.set_cull_distance(distance)
        report.append(dict(group=label,desired_cm=distance,cached_cm=comp.get_editor_property('cached_max_draw_distance'),triangles=faces_per_plinth))
    baseline=by_label[BASE]
    baseline.set_actor_hidden_in_game(True)
    baseline.set_is_temporarily_hidden_in_editor(True)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    (FOLDER/'landing_groups_build.json').write_text(json.dumps(report,indent=2))
def defer():
    global HANDLE
    def tick(dt):
        unreal.unregister_slate_post_tick_callback(HANDLE)
        try:build()
        except Exception:(FOLDER/'landing_groups_error.txt').write_text(traceback.format_exc())
    HANDLE=unreal.register_slate_post_tick_callback(tick)

