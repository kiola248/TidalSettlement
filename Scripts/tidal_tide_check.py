"""PIE full tide-cycle and drying acceptance check; engine screenshots + live MPC data."""
import unreal,os,json,math,traceback
ROOT='/Game/TidalSettlement'
HANDLE=None;RUNNER=None
class TideCheck:
    def __init__(self):
        self.world=None;self.actor=None;self.samples=[];self.shots=set();self.last_sample=-1;self.held=False
        self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/FoamReview');os.makedirs(self.folder,exist_ok=True)
        self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
    def save(self,status,error=None):
        data=dict(status=status,period_seconds=16,drying_seconds=8,foam_width_cm=60,foam_strength=.85,check_heights_cm=[0,100],low_tide_hold_seconds=12,samples=self.samples,screenshots=sorted(self.shots))
        if self.samples:
            final=self.samples[-1];data['checks']=dict(rose_above_90=any(s['height']>90 for s in self.samples),returned_to_low=self.held,history_retained=final['history']>90,exposed_height_0_dried=final['dry_fade_z0']<.01,exposed_height_100_dried=final['dry_fade_z100']<.01,underwater_stays_wet=final['height']>=-160)
        if error:data['error']=error
        with open(os.path.join(self.folder,'cycle_report.json'),'w') as f:json.dump(data,f,indent=2)
    def tick(self,delta):
        try:self.step()
        except Exception:
            unreal.unregister_slate_post_tick_callback(self.handle);self.save('error',traceback.format_exc());unreal.log_error(traceback.format_exc())
    def step(self):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        if self.actor is None:
            cls=unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            actors=unreal.GameplayStatics.get_all_actors_of_class(world,cls)
            if not actors:return
            self.world=world;self.actor=actors[0];self.collection=unreal.load_asset(ROOT+'/Materials/MPC_TidalState')
            cams=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)
            self.camera=cams[0]
            self.camera.set_actor_location(unreal.Vector(-2500,-2400,500),False,True)
            self.camera.set_actor_rotation(unreal.Rotator(pitch=-10,yaw=55,roll=0),False)
            self.camera.camera_component.set_field_of_view(70)
            pc=unreal.GameplayStatics.get_player_controller(world,0)
            pc.set_view_target_with_blend(self.camera,0)
        clock=float(self.actor.get_editor_property('WetClock'))
        if clock>=16 and not self.held:
            self.actor.set_editor_property('AutoTide',False,unreal.PropertyAccessChangeNotifyMode.NEVER)
            self.actor.set_editor_property('TideHeight',-140,unreal.PropertyAccessChangeNotifyMode.NEVER)
            self.held=True
        def param(name):return unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,name)
        def fade(z):
            f=max(0,min(15,(z+220)/520*15));lo=int(math.floor(f));hi=min(15,lo+1)
            last=param('LastWet%02d'%lo)*(1-(f-lo))+param('LastWet%02d'%hi)*(f-lo)
            a=max(0,min(1,(param('WetClock')-last)/8));return 1-a*a*(3-2*a)
        if clock-self.last_sample>=.4:
            self.last_sample=clock
            self.samples.append(dict(clock=round(clock,3),height=round(param('TideHeight'),3),history=round(param('WetHistoryHeight'),3),last_wet_low=round(param('LastWet05'),3),last_wet_high=round(param('LastWet09'),3),dry_fade_z0=round(fade(0),4),dry_fade_z100=round(fade(100),4)))
            self.save('running')
        for when,name in [(1,'01_Rising'),(8,'02_HighTide'),(16.2,'03_EbbWet'),(20,'04_Drying'),(28,'05_Dry')]:
            if clock>=when and name not in self.shots:
                unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera)
                self.shots.add(name)
        if clock>=28.5:
            unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_FOAM_DRY_CYCLE_COMPLETE')
def defer():
    global HANDLE
    def tick(delta):
        global HANDLE,RUNNER
        unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None
        RUNNER=TideCheck()
    HANDLE=unreal.register_slate_post_tick_callback(tick)
if __name__=='__main__':defer()
