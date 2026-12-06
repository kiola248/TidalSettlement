"""PIE A/B captures: flat water, moving Gerstner mesh, amplitude stress."""
import unreal,os,json,traceback
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
class WaveCheck:
    def __init__(self):
        self.actor=None;self.stages=set();self.samples=[];self.last_sample=-1
        self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/WavesReview');os.makedirs(self.folder,exist_ok=True)
        self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
    def save(self,status,error=None):
        d=dict(status=status,stages=sorted(self.stages),samples=self.samples)
        if error:d['error']=error
        with open(os.path.join(self.folder,'ue_wave_report.json'),'w') as f:json.dump(d,f,indent=2)
    def set_value(self,name,value):self.actor.set_editor_property(name,value,unreal.PropertyAccessChangeNotifyMode.NEVER)
    def capture(self,name):
        unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera);self.stages.add(name)
    def tick(self,delta):
        try:self.step()
        except Exception:
            unreal.unregister_slate_post_tick_callback(self.handle);self.save('error',traceback.format_exc())
    def step(self):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        if self.actor is None:
            actors=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))
            if not actors:return
            self.actor=actors[0];self.collection=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.begin=unreal.GameplayStatics.get_time_seconds(world)
            self.camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            self.camera.set_actor_location(unreal.Vector(-3300,-3300,200),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=-4,yaw=48,roll=0),False);self.camera.camera_component.set_field_of_view(70)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(self.camera,0)
            self.set_value('WaveAmplitudeScale',0);self.set_value('WaveSpeedScale',1)
            mesh=self.actor.static_mesh_component.get_editor_property('static_mesh');self.mesh=mesh.get_path_name();b=mesh.get_bounds();self.bounds=[b.box_extent.x,b.box_extent.y,b.box_extent.z]
        elapsed=unreal.GameplayStatics.get_time_seconds(world)-self.begin
        if elapsed>=1.5 and '01_Flat' not in self.stages:self.capture('01_Flat')
        if elapsed>=2.5 and 'enable' not in self.stages:self.set_value('WaveAmplitudeScale',1);self.stages.add('enable')
        if elapsed>=6 and '02_Gerstner' not in self.stages:self.capture('02_Gerstner')
        if elapsed>=10 and '03_GerstnerLater' not in self.stages:self.capture('03_GerstnerLater')
        if elapsed>=11 and 'stress' not in self.stages:self.set_value('WaveAmplitudeScale',2);self.set_value('WaveSteepness',.9);self.stages.add('stress')
        if elapsed>=14 and '04_Stress' not in self.stages:self.capture('04_Stress')
        if elapsed>=15 and 'restore' not in self.stages:self.set_value('WaveAmplitudeScale',1);self.set_value('WaveSteepness',.65);self.stages.add('restore')
        if elapsed-self.last_sample>=.5:
            self.last_sample=elapsed
            self.samples.append(dict(time=round(elapsed,3),amplitude=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'WaveAmplitudeScale'),speed=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'WaveSpeedScale'),steepness=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'WaveSteepness'),mesh=self.mesh,bounds_cm=self.bounds));self.save('running')
        if elapsed>=16:
            unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_GERSTNER_AB_COMPLETE')
def defer():
    global HANDLE
    def tick(delta):
        global HANDLE,RUNNER
        unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=WaveCheck()
    HANDLE=unreal.register_slate_post_tick_callback(tick)
if __name__=='__main__':defer()
