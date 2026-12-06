"""PIE local contact acceptance: GPU atlas readback versus inverse Gerstner reference."""
import unreal,os,json,traceback,math
from check_contact_query import sample_world
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
class ContactCheck:
    def __init__(self):
        self.actor=None;self.rows=[];self.shots=set();self.held=False;self.last=-1
        self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/ContactReview');os.makedirs(self.folder,exist_ok=True)
        self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
    def save(self,status,error=None):
        d=dict(status=status,atlas_size=[576,384],probe_rows=self.rows,screenshots=sorted(self.shots))
        if self.rows:
            final=self.rows[-1];probes=[p for row in self.rows for p in row['probes']]
            above=[p for p in probes if p['probe_z']>5 and p['wet_stamp']>0 and p['clock']<12]
            d['checks']=dict(gpu_query_height_error_below_1cm=max(p['height_error_cm'] for p in probes)<1,wave_wet_above_mean_band=bool(above),spatial_history_differs=any(max(p['wet_stamp'] for p in row['probes'])-min(p['wet_stamp'] for p in row['probes'])>.3 for row in self.rows if row['clock']<12),retreated=self.held,probes_dried=all(p['dry_fade']<.01 for p in final['probes']) if final['clock']>22 else False)
        if error:d['error']=error
        with open(os.path.join(self.folder,'ue_contact_report.json'),'w') as f:json.dump(d,f,indent=2)
    def set(self,name,value):self.actor.set_editor_property(name,value,unreal.PropertyAccessChangeNotifyMode.NEVER)
    def capture(self,name):
        unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera);self.shots.add(name)
    def tick(self,delta):
        try:self.step()
        except Exception:
            unreal.unregister_slate_post_tick_callback(self.handle);self.save('error',traceback.format_exc());unreal.log_error(traceback.format_exc())
    def step(self):
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:return
        if self.actor is None:
            actors=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C'))
            if not actors:return
            self.actor=actors[0];self.collection=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.rt=unreal.load_asset(ROOT+'/Materials/RT_WetAtlasB')
            b=unreal.MaterialLibrary.get_vector_parameter_value(world,self.collection,'FoamBounds00');f=unreal.MaterialLibrary.get_vector_parameter_value(world,self.collection,'FoamFrame00');self.b=[b.r,b.g,b.b,b.a];self.f=[f.r,f.g,f.b,f.a]
            self.camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            self.camera.set_actor_location(unreal.Vector(-2500,-2400,500),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=-10,yaw=55,roll=0),False);self.camera.camera_component.set_field_of_view(70)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(self.camera,0)
        clock=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'WetClock')
        if clock>=12 and not self.held:
            self.set('TideHeight',-140);self.set('WaveAmplitudeScale',0);self.held=True
        if clock-self.last>=1:
            self.last=clock;probes=[]
            b,f=self.b,self.f;w,d=2*b[2],2*b[3]
            probe_row=max(0,min(95,int((15-f[2])/(f[3]-f[2])*96)))
            for column in [14,47,78]:
                u=(column+.5)/96;s=u*2*(w+d)
                if s<w:lx,ly=-b[2]+s,-b[3]
                elif s<w+d:lx,ly=b[2],-b[3]+s-w
                elif s<2*w+d:lx,ly=b[2]-(s-w-d),b[3]
                else:lx,ly=-b[2],b[3]-(s-2*w-d)
                xy=[b[0]+f[0]*lx-f[1]*ly,b[1]+f[1]*lx+f[0]*ly]
                bottom=unreal.RenderingLibrary.read_render_target_raw_pixel(world,self.rt,column,0,normalize=False)
                wet=unreal.RenderingLibrary.read_render_target_raw_pixel(world,self.rt,column,probe_row,normalize=False)
                sample_time=max(0,bottom.r-1)
                amp=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'WaveAmplitudeScale');tide=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'TideHeight')
                # Reads immediately after a state change may still represent the previous draw.
                if self.held and sample_time<12.1:continue
                expected=tide+sample_world(xy[0],xy[1],sample_time,amp,1,.65)[0][2]
                z=f[2]+(probe_row+.5)/96*(f[3]-f[2]);age=max(0,clock-(wet.r-1));a=max(0,min(1,age/8));fade=1-a*a*(3-2*a) if wet.r>.5 else 0
                probes.append(dict(clock=round(clock,3),column=column,xy=xy,probe_z=z,sample_time=sample_time,gpu_height=bottom.g-1024,expected_height=expected,height_error_cm=abs(bottom.g-1024-expected),wet_stamp=wet.r,wet_strength=wet.b,memory_wetness=round(.65*wet.b*fade,4),dry_fade=round(fade,4)))
            if probes:self.rows.append(dict(clock=round(clock,3),probes=probes));self.save('running')
        for when,name in [(3,'01_LocalCrest'),(8,'02_LocalTrough'),(12.6,'03_RetreatedWet'),(17,'04_Drying'),(24,'05_Dry')]:
            if clock>=when and name not in self.shots:self.capture(name)
        if clock>=24.5:
            unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_LOCAL_CONTACT_CHECK_COMPLETE')
def defer():
    global HANDLE
    def tick(delta):
        global HANDLE,RUNNER
        unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=ContactCheck()
    HANDLE=unreal.register_slate_post_tick_callback(tick)
if __name__=='__main__':defer()

