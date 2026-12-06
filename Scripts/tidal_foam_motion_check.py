"""PIE persistent foam acceptance: real sources, then an isolated advection/decay probe."""
import unreal,os,json,math,traceback
ROOT='/Game/TidalSettlement';HANDLE=None;RUNNER=None
class FoamMotionCheck:
    def __init__(self):
        self.actor=None;self.stats=[];self.shots=set();self.seed_time=None;self.last=-1
        self.folder=os.path.join(unreal.Paths.project_dir(),'Saved/FoamMotionReview');os.makedirs(self.folder,exist_ok=True)
        self.handle=unreal.register_slate_post_tick_callback(self.tick);self.save('armed')
    def set(self,name,value):self.actor.set_editor_property(name,value,unreal.PropertyAccessChangeNotifyMode.NEVER)
    def capture(self,name):
        unreal.AutomationLibrary.take_high_res_screenshot(1600,900,os.path.join(self.folder,name+'.png'),camera=self.camera);self.shots.add(name)
    def measure(self,world,clock,label):
        data=unreal.RenderingLibrary.read_render_target_raw(world,self.rt,normalize=False)
        total=0;cx=0;cy=0;source=0;residual=0;leak=0;crest_roi=0
        for i,c in enumerate(data):
            d=max(c.r,0);x=i%768;y=i//768;total+=d;cx+=d*(-6200+(x+.5)*16000/768);cy+=d*(-4000+(y+.5)*8000/384)
            if c.g>.001:source+=1
            if d>.015 and c.g<.001:residual+=1
            if c.b>.5 and d>.001:leak+=1
            if x<154 and y<106 and c.g>.001:crest_roi+=1
        value=dict(label=label,clock=round(clock,4),mass=total,centroid=[cx/max(total,1e-10),cy/max(total,1e-10)],source_pixels=source,residual_pixels_without_source=residual,solid_leak_pixels=leak,crest_source_pixels_offshore=crest_roi)
        self.stats.append(value);self.save('running');return value
    def save(self,status,error=None):
        report=dict(status=status,diagnostic_note='Frames 01/02 show real foam. Later frames use an isolated Gaussian test patch with generation disabled.',stats=self.stats,screenshots=sorted(self.shots))
        if len(self.stats)>=2:
            real=[s for s in self.stats if s['label'].startswith('real')];seed=next((s for s in self.stats if s['label']=='seed'),None);adv=next((s for s in self.stats if s['label']=='advected'),None);last=next((s for s in self.stats if s['label']=='decayed'),None)
            checks=dict(real_foam_generated=any(s['mass']>5 for s in real),crest_foam_offshore=any(s['crest_source_pixels_offshore']>0 for s in real),history_remains_without_instant_source=any(s['residual_pixels_without_source']>10 for s in real),no_foam_inside_plinths=all(s['solid_leak_pixels']==0 for s in real))
            if seed and adv:
                dt=adv['clock']-seed['clock'];dx=adv['centroid'][0]-seed['centroid'][0];dy=adv['centroid'][1]-seed['centroid'][1];expected=[45*math.cos(math.radians(20))*dt,45*math.sin(math.radians(20))*dt]
                report['advection']=dict(elapsed=dt,observed_delta_cm=[dx,dy],expected_delta_cm=expected,error_cm=math.hypot(dx-expected[0],dy-expected[1]),mass_ratio=adv['mass']/seed['mass'],expected_mass_ratio=math.exp(-dt/6))
                checks['drifts_with_current']=report['advection']['error_cm']<45
                checks['source_disabled_but_foam_persists']=adv['source_pixels']==0 and adv['mass']>0
                checks['decay_matches_lifetime']=abs(report['advection']['mass_ratio']-report['advection']['expected_mass_ratio'])<.08
            if seed and last:checks['foam_dissipates']=last['mass']<seed['mass']*.08
            report['checks']=checks
        if error:report['error']=error
        with open(os.path.join(self.folder,'foam_motion_report.json'),'w') as f:json.dump(report,f,indent=2)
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
            self.actor=actors[0];self.collection=unreal.load_asset(ROOT+'/Materials/MPC_TidalState');self.rt=unreal.load_asset(ROOT+'/Materials/RT_FoamB')
            self.camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
            self.camera.set_actor_location(unreal.Vector(-2500,-2400,500),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=-10,yaw=55,roll=0),False);self.camera.camera_component.set_field_of_view(70)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(self.camera,0)
        clock=unreal.MaterialLibrary.get_scalar_parameter_value(world,self.collection,'WetClock')
        if clock>=3 and '01_RealContactCrest' not in self.shots:
            self.capture('01_RealContactCrest');self.measure(world,clock,'real_early')
        if clock>=8 and '02_RealFloatingTrails' not in self.shots:
            self.capture('02_RealFloatingTrails');self.measure(world,clock,'real_accumulated')
        if clock>=9 and self.seed_time is None:
            self.set('FoamSourceScale',0);self.set('WaveAmplitudeScale',0);self.set('FoamLifetime',6);self.set('FoamDriftSpeed',45);self.set('FoamDriftAngle',20)
            seed=unreal.load_asset(ROOT+'/Materials/M_FoamTestSeed')
            for name in ['RT_FoamA','RT_FoamB']:unreal.RenderingLibrary.draw_material_to_render_target(world,unreal.load_asset(ROOT+'/Materials/'+name),seed)
            self.seed_time=clock;self.measure(world,clock,'seed')
            self.camera.set_actor_location(unreal.Vector(-4800,-3800,1600),False,True);self.camera.set_actor_rotation(unreal.Rotator(pitch=-48,yaw=58,roll=0),False)
        if self.seed_time is not None:
            age=clock-self.seed_time
            if age>=4 and '03_DiagnosticAdvection' not in self.shots:self.capture('03_DiagnosticAdvection');self.measure(world,clock,'advected')
            if age>=12 and '04_DiagnosticFading' not in self.shots:self.capture('04_DiagnosticFading');self.measure(world,clock,'fading')
            if age>=20 and '05_DiagnosticDissipated' not in self.shots:self.capture('05_DiagnosticDissipated');self.measure(world,clock,'decayed')
            if age>=21:
                unreal.unregister_slate_post_tick_callback(self.handle);self.save('complete');unreal.log('TIDAL_FOAM_MOTION_COMPLETE')
def defer():
    global HANDLE
    def tick(delta):
        global HANDLE,RUNNER
        unreal.unregister_slate_post_tick_callback(HANDLE);HANDLE=None;RUNNER=FoamMotionCheck()
    HANDLE=unreal.register_slate_post_tick_callback(tick)
if __name__=='__main__':defer()
