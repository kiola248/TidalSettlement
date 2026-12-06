import unreal, json, math, sys, os
folder=os.path.dirname(__file__);sys.path.insert(0,folder)
from layout import generate,validate
cfg=json.load(open(os.path.join(folder,'../Config/layout.json'),encoding='utf-8'))
data=generate(cfg);errors=validate(cfg,data)
if errors:raise RuntimeError(str(errors))
ROOT='/Game/TidalSettlement'
lib=unreal.MaterialEditingLibrary
assets=unreal.AssetToolsHelpers.get_asset_tools()
unreal.EditorLevelLibrary.new_level(ROOT+'/Maps/L_Tidal_Blockout')
def material(name,rgb):
    path=ROOT+'/Materials/'+name
    m=unreal.load_asset(path)
    if m:return m
    m=assets.create_asset(name,ROOT+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    c=lib.create_material_expression(m,unreal.MaterialExpressionConstant3Vector,0,0)
    c.set_editor_property('constant',unreal.LinearColor(*rgb,1))
    lib.connect_material_property(c,'',unreal.MaterialProperty.MP_BASE_COLOR)
    lib.recompile_material(m);unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m
mats={k:material('M_'+k,c) for k,c in dict(Plaster=(.72,.59,.40),Stone=(.25,.29,.28),Roof=(.25,.10,.055),Timber=(.12,.07,.035),Glass=(.08,.24,.28),Road=(.38,.36,.29),Water=(.035,.23,.28),Salt=(.76,.77,.66),Blue=(.18,.34,.40)).items()}
cube=unreal.load_asset('/Engine/BasicShapes/Cube')
def box(label,loc,size,mat,yaw=0,pitch=0):
    actor=unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(*loc),unreal.Rotator(pitch,yaw,0))
    actor.set_actor_label(label);actor.static_mesh_component.set_static_mesh(cube)
    actor.static_mesh_component.set_material(0,mats[mat]);actor.set_actor_scale3d(unreal.Vector(*(s/100 for s in size)))
    actor.set_folder_path('Generated/'+label.split('_')[0])
    return actor
for i,(p,q) in enumerate(zip(cfg['road'],cfg['road'][1:])):
    dx=q[0]-p[0];dy=q[1]-p[1];dz=q[2]-p[2];length=math.hypot(dx,dy)
    a=math.degrees(math.atan2(dy,dx));pitch=math.degrees(math.atan2(dz,length))
    cx=(p[0]+q[0])/2;cy=(p[1]+q[1])/2;cz=(p[2]+q[2])/2
    box('Road_'+str(i),(cx,cy,cz-25),(math.sqrt(length*length+dz*dz)+25,cfg['road_width'],50),'Road',a,pitch)
    for side in [-1,1]:
        off=(cfg['road_width']+cfg['sidewalk'])/2
        box('Walk_'+str(i),(cx-math.sin(math.radians(a))*off*side,cy+math.cos(math.radians(a))*off*side,cz-16),(length+30,cfg['sidewalk'],35),'Stone',a,pitch)
for b in data['buildings']:
    x,y,z=b['x'],b['y'],b['z'];w,d,h=b['width'],b['depth'],b['height'];a=b['angle'];yaw=math.degrees(a);side=b['side']
    def local(label,lx,ly,lz,sx,sy,sz,mat,pitch=0):
        return box(label,(x+math.cos(a)*lx-math.sin(a)*ly,y+math.sin(a)*lx+math.cos(a)*ly,z+lz),(sx,sy,sz),mat,yaw,pitch)
    prefix=str(b['id']).zfill(2)
    local('Base_'+prefix,0,0,-110,w+80,d+80,220,'Stone')
    local('House_'+prefix,0,0,h/2,w,d,h,'Blue' if b['id']%4==0 else 'Plaster')
    local('Cornice_'+prefix,0,0,h-20,w+28,d+28,32,'Salt')
    # Two sloping roof panels; ridge runs along local Y.
    rise=130;half=w/2+35;rooflen=math.hypot(half,rise)
    for s in [-1,1]:
        local('Roof_'+prefix,s*half/2,0,h+rise/2+12,rooflen,d+70,30,'Roof',-s*math.degrees(math.atan2(rise,half)))
    face=-side*(d/2+5)
    local('Door_'+prefix,0,face,115,105,12,230,'Timber')
    # Door corridor reaches the public sidewalk; remains free of scatter.
    local('Entry_'+prefix,0,-side*(d/2+50),-5,130,110,20,'Stone')
    floors=1 if h<700 else 2
    for f in range(floors):
        for wx in [-w*.29,w*.29]:
            zz=200+f*300
            local('Frame_'+prefix,wx,face,zz,100,18,140,'Timber')
            local('Window_'+prefix,wx,face-side*11,zz,78,6,115,'Glass')
    # Retaining platform down to shared base level.
    bottom=-230
    thickness=max(50,z-bottom-220)
    box('Terrace_'+prefix,(x,y,bottom+thickness/2),(w+110,d+110,thickness),'Stone',yaw)
box('Sea',(1500,-4800,-170),(18000,6500,30),'Water')
box('Ground',(1700,1000,-290),(18000,10000,140),'Stone')
sun=unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight,unreal.Vector(0,0,2500),unreal.Rotator(-38,-35,0))
sun.light_component.set_editor_property('intensity',4.0)
sky=unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight,unreal.Vector(0,0,2000))
sky.light_component.set_editor_property('intensity',1.0)
unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyAtmosphere,unreal.Vector(0,0,0))
camloc=unreal.Vector(-4200,-5700,3800); target=unreal.Vector(1900,200,300)
rot=unreal.MathLibrary.find_look_at_rotation(camloc,target)
cam=unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.CameraActor,camloc,rot)
cam.set_actor_label('Camera_SettlementOverview')
cam.camera_component.set_editor_property('field_of_view',55)
unreal.EditorLevelLibrary.set_level_viewport_camera_info(camloc,rot)
unreal.EditorLevelLibrary.save_current_level();unreal.EditorAssetLibrary.save_directory(ROOT)
report=dict(preset=cfg['name'],seed=cfg['seed'],buildings=len(data['buildings']),rejected=data['rejected'],validation_errors=errors,stage='editor-generated blockout; PCG and Houdini integration pending')
json.dump(report,open(os.path.join(folder,'../Saved/layout_report.json'),'w'),indent=2)
unreal.log('TIDAL_BUILD_COMPLETE '+str(report))
