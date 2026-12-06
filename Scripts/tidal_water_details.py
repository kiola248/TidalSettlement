"""Tuning shared by the saved materials and their rebuild scripts."""
import json
import traceback
from pathlib import Path

TUNING = {
    'M_MainRippleUpdate': (
        ('float2 q0=(p-float2(-72,40))/13;', 'float2 q0=(p-float2(-72,40))/15;'),
        ('float2 q1=(p-float2(72,69))/13;', 'float2 q1=(p-float2(72,69))/11;'),
        ('h.y+.19*(l+r+d+u-4*h.x)+forcing*.16)*.965',
         'h.y+.23*(l+r+d+u-4*h.x)+forcing*.17)*.947'),
        ('float absorb=lerp(.72,1,smoothstep(0,.11,min(min(UV.x,1-UV.x),1-UV.y)));',
         'float edge=min(min(UV.x,1-UV.x),min(1-UV.y,UV.y-.083333));\nfloat absorb=lerp(.70,1,smoothstep(0,.10,edge));'),
    ),
    'M_TidalShoreSplash': (
        ('smoothstep(1,22,incoming)*wet*crest', 'smoothstep(2,24,incoming)*wet*crest'),
        ('step(pick,density*pow(impact,.32))', 'smoothstep(-.045,.045,density*pow(impact,.42)-pick)'),
        ('(1-smoothstep(.36,lerp(.59,.76,mist),age))',
         '(1-smoothstep(lerp(.31,.18,mist),lerp(.58,.80,mist),age))'),
        ('mist*(9+age*23)', 'mist*(7+age*34)'),
        ('return soft*saturate(A)*lerp(.78,.14,step(1.5,floor(UV.x*32)));',
         'float mist=step(1.5,floor(UV.x*32));return lerp(soft,soft*soft,mist)*saturate(A)*lerp(.78,.11,mist);'),
    ),
    'M_TidalSplashLanding': (
        ('smoothstep(1,22,incoming)*wet*crest', 'smoothstep(2,24,incoming)*wet*crest'),
        ('step(pick,density*pow(impact,.32))', 'smoothstep(-.045,.045,density*pow(impact,.42)-pick)'),
        ('float progress=saturate(elapsed/.32);', 'float progress=1-pow(1-saturate(elapsed/.32),1.25);'),
        ('float body=.20*(1-smoothstep(.55,1,r));', 'float body=.12*(1-smoothstep(.55,1,r));'),
        ('smoothstep(.64,.90,cells)*max(rim,.55*secondary)',
         'smoothstep(.59,.93,cells)*max(rim,.36*secondary)'),
    ),
    'M_TidalPlinth': (
        ('float z=P.z-noise;float current=1-smoothstep(0,max(Band,1),z-level);',
         'float z=P.z-noise;float current=1-smoothstep(0,max(Band*.78,1),z-level);'),
        ('float rim=(1-smoothstep(1,7,abs(z-level-5)))*(1-smoothstep(0,5,level-P.z));',
         'float rimWidth=clamp(Band*.15,3,10);\nfloat rim=(1-smoothstep(1,rimWidth,abs(z-level-3)))*(1-smoothstep(0,5,level-P.z));'),
        ('return float4(max(current,old),rim,grain,1);',
         'return float4(max(current,old*lerp(.86,1,grain)),rim*lerp(.76,1,grain),grain,1);'),
        ('float3(.32,.37,.28),M.y*.45', 'float3(.18,.27,.25),M.y*.32'),
        ('return lerp(.86,.23,M.x);', 'return lerp(.86,.28,saturate(M.x+M.y*.12));'),
    ),
}


# Migrate previously saved experimental shaders back to the original stencil.
STENCIL = """float2 texel=1.0/128;
float2 lo=float2(texel.x*.5,11.5/128.0);
float2 hi=1-texel*.5;
float2 h=Texture2DSampleLevel(Prev,PrevSampler,UV,0).rg-.5;
float l=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV-float2(texel.x,0),lo,hi),0).r-.5;
float r=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV+float2(texel.x,0),lo,hi),0).r-.5;
float d=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV-float2(0,texel.y),lo,hi),0).r-.5;
float u=Texture2DSampleLevel(Prev,PrevSampler,clamp(UV+float2(0,texel.y),lo,hi),0).r-.5;"""
GATHER_STENCIL = """float2 texel=1.0/128;
float2 center=(floor(UV*128)+.5)*texel;
float2 h=Texture2DSampleLevel(Prev,PrevSampler,center,0).rg-.5;
float4 southwest=Prev.GatherRed(PrevSampler,center-texel*.5);
float4 northeast=Prev.GatherRed(PrevSampler,center+texel*.5);
float l=southwest.x-.5;
float r=northeast.z-.5;
float d=center.y<12.0/128.0?h.x:southwest.z-.5;
float u=northeast.x-.5;"""
GATE_SPLASH = """if(!Landing){
    float endAge=lerp(.59,.76,mist);
    // Upper bound: impact is at most one, so these candidates have zero opacity.
    [branch] if(density<=0 || age<=0 || age>=endAge || pick>=density+.045)
        return float4(collapsed,0);
}
float launch=max(0,T-age/rate);"""
TUNING['M_MainRippleUpdate'] += ((
    'float forcing=(fire0*exp(-dot(q0,q0))+fire1*exp(-dot(q1,q1)))*lerp(smoothstep(.16,1.1,Foam),1,saturate(Preview));',
    """float forcing=0;
[branch] if(fire0+fire1>0)
    forcing=(fire0*exp(-dot(q0,q0))+fire1*exp(-dot(q1,q1)))*lerp(smoothstep(.16,1.1,Foam),1,saturate(Preview));""",
),)
OLD_GATE_SPLASH = GATE_SPLASH
GATE_SPLASH = GATE_SPLASH.replace('float4(collapsed,0)', 'float4(0,0,0,0)')
ZERO_GATE_SPLASH = GATE_SPLASH
GATE_SPLASH = GATE_SPLASH.replace('float4(0,0,0,0)', 'float4(0,0,round(P.z/20)*20-P.z,0)')
TUNING['M_TidalShoreSplash'] += (('float launch=max(0,T-age/rate);', GATE_SPLASH),)


def tune(name, code):
    if name == 'M_TidalShoreSplash':
        code = code.replace(OLD_GATE_SPLASH, GATE_SPLASH).replace(ZERO_GATE_SPLASH, GATE_SPLASH)
    elif name == 'M_MainRippleUpdate':
        code = code.replace(GATHER_STENCIL, STENCIL)
    for before, after in TUNING.get(name, ()):
        if after not in code:
            code = code.replace(before, after)
    return code


def defer():
    import unreal
    folder = Path(unreal.Paths.project_dir())/'Saved/WaterDetailReview'

    def tick(dt):
        unreal.unregister_slate_post_tick_callback(handle)
        folder.mkdir(exist_ok=True)
        try:
            library = unreal.MaterialEditingLibrary
            plans = []
            for name, rules in TUNING.items():
                mat = unreal.load_asset('/Game/TidalSettlement/Materials/'+name)
                nodes = [node for node in library.get_material_expressions(mat)
                         if isinstance(node, unreal.MaterialExpressionCustom)]
                sources = [node.get_editor_property('code') for node in nodes]
                missing = [before for before, after in rules
                           if not any(before in code or after in code for code in sources)]
                if missing:
                    raise RuntimeError(f'{name} material graph differs: {missing}')
                replacements = [(node, tune(name, code)) for node, code in zip(nodes, sources)
                                if tune(name, code) != code]
                plans.append((name, mat, replacements))
            results = {}
            for name, mat, replacements in plans:
                for node, code in replacements:
                    node.set_editor_property('code', code)
                if replacements:
                    library.recompile_material(mat)
                    if not unreal.EditorAssetLibrary.save_loaded_asset(mat, False):
                        raise RuntimeError('Unable to save '+name)
                results[name] = len(replacements)
            (folder/'materials.json').write_text(json.dumps(results, indent=2))
        except Exception:
            (folder/'error.txt').write_text(traceback.format_exc())

    handle = unreal.register_slate_post_tick_callback(tick)


def defer_review():
    import time
    import unreal

    folder = Path(unreal.Paths.project_dir())/'Saved/WaterDetailReview'
    geometry = json.loads((folder.parent/'CurlPrototype/build.json').read_text())
    root = '/Game/TidalSettlement'
    stages = [('high_a',100.,2),('high_b',100.,4),('high_c',100.,6),
              ('ebb',-60.,9),('drying',-60.,20),('dry',-60.,59)]
    state = dict(samples=[])

    def tick(dt):
        try:
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if not world:
                return
            if 'actor' not in state:
                cls = unreal.load_class(None,root+'/Tools/BP_TidalWater.BP_TidalWater_C')
                water = unreal.GameplayStatics.get_all_actors_of_class(world,cls)[0]
                mode = unreal.PropertyAccessChangeNotifyMode.NEVER
                water.set_editor_property('AutoTide',False,mode)
                water.set_editor_property('TideHeight',100.,mode)
                cam = unreal.GameplayStatics.get_all_actors_of_class(world,unreal.CameraActor)[0]
                x,y = geometry['center']
                nx,ny = geometry['normal']
                tx,ty = geometry['tangent']
                eye = unreal.Vector(x+nx*560+tx*245,y+ny*560+ty*245,geometry['top']+190)
                target = unreal.Vector(x,y,geometry['top']-65)
                cam.set_actor_location(eye,False,True)
                cam.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye,target),False)
                unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
                unreal.GameplayStatics.set_global_time_dilation(world,3.)
                state.update(actor=water,start=water.get_editor_property('WetClock'),last=0.)
                return
            water = state['actor']
            elapsed = water.get_editor_property('WetClock')-state['start']
            i = len(state['samples'])
            name, tide, at = stages[i]
            if i == 3 and elapsed >= 7:
                water.set_editor_property('TideHeight',tide,unreal.PropertyAccessChangeNotifyMode.NEVER)
            now=time.perf_counter()
            if elapsed < at or now-state['last'] < .65:
                return
            shot=folder/(name+'.png')
            unreal.SystemLibrary.execute_console_command(world,f'HighResShot 1280x720 filename="{shot}"')
            state['samples'].append(dict(image=shot.name, tide=water.get_editor_property('TideHeight'),
                                         wet_clock=elapsed, drying_seconds=water.get_editor_property('DryingSeconds')))
            state['last']=now
            if len(state['samples']) == len(stages):
                unreal.GameplayStatics.set_global_time_dilation(world,1.)
                (folder/'review.json').write_text(json.dumps(state['samples'],indent=2))
                unreal.unregister_slate_post_tick_callback(handle)
        except Exception:
            (folder/'review_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(handle)

    handle = unreal.register_slate_post_tick_callback(tick)

