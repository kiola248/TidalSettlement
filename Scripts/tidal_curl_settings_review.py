"""Controlled PIE comparison for the single-plinth curl settings."""
import json
import time
import traceback
import unreal
from tidal_curl_prototype import CURL_CONTROLS, FOLDER, LABELS, ROOT


def defer():
    (FOLDER/'curl_controls_review_error.txt').unlink(missing_ok=True)
    geometry = json.loads((FOLDER/'build.json').read_text())
    collection = unreal.load_asset(ROOT+'/Materials/MPC_CurlImpact')
    profiles = [
        ('default', {}),
        ('height', {'CurlHeightCm': 48.}),
        ('turn', {'CurlTurnScale': 0.}),
        ('threshold', {'CurlOvertopCm': 90.}),
        ('lifetime', {'CurlDropLifetimeSeconds': .10}),
    ]
    state = dict(index=-1, records=[])
    access = unreal.PropertyAccessChangeNotifyMode.NEVER
    library = unreal.MaterialLibrary

    def advance(world, now):
        state['index'] += 1
        if state['index'] == len(profiles):
            (FOLDER/'curl_controls_review.json').write_text(json.dumps(state['records'], indent=2))
            unreal.unregister_slate_post_tick_callback(handle)
            return
        name, overrides = profiles[state['index']]
        expected = dict(CURL_CONTROLS, **overrides)
        for key, value in expected.items():
            library.set_scalar_parameter_value(world, collection, key, value)
        actual = {key: library.get_scalar_parameter_value(world, collection, key) for key in expected}
        assert all(abs(actual[key]-value) < .001 for key, value in expected.items())
        state['records'].append(dict(image=f'curl_controls_{name}.png', parameters=actual,
                                     tide=geometry['top']-55, phase=.39, impact=1.0,
                                     collision=state['collision']))
        state.update(start=now, captured=False)

    def step():
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:
            return
        now = time.perf_counter()
        if state['index'] == -1:
            meshes = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
            labels = {actor.get_actor_label(): actor for actor in meshes}
            for label, actor in labels.items():
                if label.startswith('Tidal_SplashLanding') or label == 'Tidal_ShoreSplash':
                    actor.set_actor_hidden_in_game(True)
            fx = [labels[label].static_mesh_component for label in LABELS]
            platform = labels[geometry['plinth']].static_mesh_component
            pawn = platform.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)
            state['collision'] = {label: str(comp.get_collision_enabled()) for label, comp in zip(LABELS, fx)}
            state['collision'][geometry['plinth']] = dict(enabled=str(platform.get_collision_enabled()), pawn=str(pawn))
            for comp in fx:
                instance = comp.create_dynamic_material_instance(0)
                instance.set_scalar_parameter_value('ImpactPreview', 1.)
                instance.set_scalar_parameter_value('PreviewPhase', .39)
            water_class = unreal.load_class(None, ROOT+'/Tools/BP_TidalWater.BP_TidalWater_C')
            water = unreal.GameplayStatics.get_all_actors_of_class(world, water_class)[0]
            water.set_editor_property('AutoTide', False, access)
            water.set_editor_property('TideHeight', geometry['top']-55, access)
            cam = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)[0]
            x,y = geometry['center']
            nx,ny = geometry['normal']
            tx,ty = geometry['tangent']
            top = geometry['top']
            eye = unreal.Vector(x+nx*510+tx*180,y+ny*510+ty*180,top+155)
            look = unreal.Vector(x,y,top)
            cam.set_actor_location(eye, False, True)
            cam.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye,look), False)
            cam.camera_component.set_field_of_view(58.)
            unreal.GameplayStatics.get_player_controller(world,0).set_view_target_with_blend(cam,0)
            advance(world, now)
            return
        elapsed = now-state['start']
        if elapsed > 1 and not state['captured']:
            target = FOLDER/state['records'][-1]['image']
            unreal.SystemLibrary.execute_console_command(world, f'HighResShot 1280x720 filename="{target}"')
            state['captured'] = True
        if elapsed > 2 and state['captured']:
            advance(world, now)

    def tick(dt):
        try:
            step()
        except Exception:
            (FOLDER/'curl_controls_review_error.txt').write_text(traceback.format_exc())
            unreal.unregister_slate_post_tick_callback(handle)

    handle = unreal.register_slate_post_tick_callback(tick)

