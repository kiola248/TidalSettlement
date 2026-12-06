import importlib,traceback
import unreal
import tidal_shore_splash
import tidal_landing_groups
def defer():
    handle=None
    def tick(dt):
        unreal.unregister_slate_post_tick_callback(handle)
        try:
            importlib.reload(tidal_shore_splash).build(landing=True)
            importlib.reload(tidal_landing_groups).build()
        except Exception:
            (tidal_shore_splash.FOLDER/'surface_ripple_build_error.txt').write_text(traceback.format_exc())
    handle=unreal.register_slate_post_tick_callback(tick)
