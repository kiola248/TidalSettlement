import json
from pathlib import Path
from mcp_perf_client import Client
from tidal_waves import WAVES
import math

PROJECT = Path(__file__).resolve().parents[1]
FOLDER = PROJECT / 'Saved/CurlPrototype'
BP = 'editor_toolset.toolsets.blueprint.BlueprintTools'
ASSET = 'editor_toolset.toolsets.asset.AssetTools'
OBJ = 'editor_toolset.toolsets.object.ObjectTools'
WATER = '/Game/TidalSettlement/Tools/BP_TidalWater.BP_TidalWater'
ROAD = '/Game/TidalSettlement/Tools/BP_TidalRoad.BP_TidalRoad'
ROAD_INSTANCE = '/Game/TidalSettlement/Maps/L_Tidal_Blockout.L_Tidal_Blockout:PersistentLevel.BP_TidalRoad_C_0'
COLLECTION = '/Game/TidalSettlement/Materials/MPC_CurlImpact.MPC_CurlImpact'
UPDATE = 'UpdateCurlImpact'


def ref(path):
    return {'refPath': path}


def generated_graph(settings):
    center, normal = settings['center'], settings['normal']
    probe = tuple(c + 32 * n for c, n in zip(center, normal))
    lines = [
        '(fn SampleCurlImpact ()',
    ]

    def bind(name, expr):
        lines.append(f'      (bind {name} {expr})')

    bind('scale', '(|Math|Float|Clamp(Float)| (Variables|OceanWaves|GetWaveAmplitudeScale) 0.0 2.0)')
    bind('speed', '(|Math|Float|Clamp(Float)| (Variables|OceanWaves|GetWaveSpeedScale) 0.0 3.0)')
    bind('sharp', '(|Math|Float|Min(Float)| (|Math|Float|Clamp(Float)| (Variables|OceanWaves|GetWaveSteepness) 0.0 0.9) (/ 0.9 (|Math|Float|Max(Float)| scale 0.001)))')
    bind('launch', '(* speed (+ (/ (Math|Float|Floor (* (Variables|TidalWater|GetWetClock) 0.78)) 0.78) 0.14))')
    heights, velocities = [], []
    for i, (length, amplitude, degrees, offset) in enumerate(WAVES):
        radians = math.radians(degrees)
        direction = (math.cos(radians), math.sin(radians))
        k = math.tau / length
        omega = math.sqrt(980 * k)
        u = max(0, min(1, (40 - length / 8) / (length / 8)))
        lod = 1 - u*u*(3-2*u)
        phase = k * sum(a*b for a,b in zip(direction, probe)) + offset
        incoming = -sum(a*b for a,b in zip(direction, normal)) * lod * omega / (6*k)
        if not lod:
            continue
        bind(f'wave{i}', f'(|Math|Trig|Sin(Radians)| (- {phase:.10f} (* {omega:.10f} launch)))')
        heights.append(f'(* {amplitude*lod:.10f} wave{i})')
        velocities.append(f'(* {incoming:.10f} wave{i})')

    def total(parts):
        result = parts[0]
        for term in parts[1:]:
            result = f'(+ {result} {term})'
        return result

    bind('height', f'(* scale {total(heights)})')
    bind('incoming', f'(* (* (* scale sharp) speed) {total(velocities)})')
    bind('v', '(|Math|Float|Clamp(Float)| (/ (- incoming 1.0) 28.0) 0.0 1.0)')
    bind('h', '(|Math|Float|Clamp(Float)| (/ (+ height 13.0) 23.0) 0.0 1.0)')
    bind('hit', '(* (* (* v v) (- 3.0 (* 2.0 v))) (* (* h h) (- 3.0 (* 2.0 h))))')
    lines.extend([
        f'      (Rendering|Material|SetScalarParameterValue "{COLLECTION}" "CurlImpactHeight" height)',
        f'      (Rendering|Material|SetScalarParameterValue "{COLLECTION}" "CurlImpactStrength" (Math|Float|Power hit 0.65))',
        '  (Variables|CurlImpact|SetCurlPacketStamp (+ (Math|Float|Floor (* (Variables|TidalWater|GetWetClock) 0.78)) 1))',
        ')',
    ])
    return '\n'.join(lines)+'\n'


def main():
    import sys
    mode = sys.argv[1]
    c = Client()

    def call(tool, args, group=BP):
        response = c.call(group, tool, args)
        if response.get('isError'):
            raise RuntimeError(response)
        data = json.loads(response['content'][0]['text'])
        return data.get('returnValue', data)

    road_graph = ref(ROAD+':UserConstructionScript')
    original = json.loads((PROJECT/'Saved/PerformanceBaseline/original_graphs.json').read_text())['RoadCS']
    if mode in ('prepare', 'materials'):
        callback = 'defer_impact_collection' if mode == 'prepare' else 'defer_shared_materials'
        command = original.replace('tidal_editor','tidal_curl_prototype').replace('request_rebuild()',callback+'()')
        try:
            import time
            marker = FOLDER / (mode+'_shared_impact.json')
            for path in (marker, FOLDER/'shared_impact_error.txt'):
                path.unlink(missing_ok=True)
            call('write_graph_dsl', {'graph':road_graph,'code':command})
            print(call('set_properties', {'instance':ref(ROAD_INSTANCE),'values':'{"rebuildRequested":true}'}, OBJ))
            deadline = time.monotonic()+120
            while not marker.exists():
                failure = FOLDER/'shared_impact_error.txt'
                if failure.exists():
                    raise RuntimeError(failure.read_text())
                if time.monotonic() > deadline:
                    raise TimeoutError(mode)
                time.sleep(.5)
            print(marker.read_text())
        finally:
            call('write_graph_dsl',{'graph':road_graph,'code':original})
            call('save_assets',{'asset_paths':[ROAD]}, ASSET)
        return

    water = ref(WATER)
    graph = ref(WATER+':'+UPDATE)
    foam = ref(WATER+':UpdateFoamState')
    if mode == 'read':
        print(call('read_graph_dsl',{'graph':graph}))
        return
    if 'CurlPacketStamp' not in call('list_variables',{'blueprint':water}):
        call('add_variable',{'blueprint':water,'name':'CurlPacketStamp','type_name':'float'})
        call('set_variable_category',{'blueprint':water,'variable_name':'CurlPacketStamp','category':'CurlImpact'})
        call('add_function_graph',{'blueprint':water,'graph_name':UPDATE})
    sample = ref(WATER+':SampleCurlImpact')
    if not call('find_node_types', {'graph':graph,'type_id_filter':'CallFunction|SampleCurlImpact','context_pins':[]}):
        call('add_function_graph',{'blueprint':water,'graph_name':'SampleCurlImpact'})
    code = generated_graph(json.loads((FOLDER/'build.json').read_text()))
    for name in ('Math|Float|Clamp(Float)','Math|Float|Min(Float)','Math|Float|Max(Float)','Math|Trig|Sin(Radians)'):
        code = code.replace('|'+name+'|', name)
    print(call('write_graph_dsl',{'graph':sample,'code':code}))
    if 'CurlImpactStrength' not in call('read_graph_dsl',{'graph':sample}):
        raise RuntimeError('Missing impact data write')
    (FOLDER/'SampleCurlImpact.dsl').write_text(code,encoding='utf-8')
    code = '''(fn UpdateCurlImpact ()
  (bind packet (+ (Math|Float|Floor (* (Variables|TidalWater|GetWetClock) 0.78)) 1))
  (if (!= packet (Variables|CurlImpact|GetCurlPacketStamp))
    (CallFunction|SampleCurlImpact)))'''
    (FOLDER/'UpdateCurlImpact.dsl').write_text(code,encoding='utf-8')
    print(call('write_graph_dsl',{'graph':graph,'code':code}))
    graph_code = call('read_graph_dsl',{'graph':graph})
    if 'CallFunction|SampleCurlImpact' not in graph_code:
        raise RuntimeError(graph_code)
    foam_before = call('read_graph_dsl',{'graph':foam})
    if 'CallFunction|UpdateCurlImpact' not in foam_before:
        (FOLDER/'UpdateFoamState.before_impact.dsl').write_text(foam_before,encoding='utf-8')
        pos = foam_before.index('\n')+1
        print(call('write_graph_dsl',{'graph':foam,'code':foam_before[:pos]+'  (CallFunction|UpdateCurlImpact)\n'+foam_before[pos:]}))
    print(call('compile_blueprint',{'blueprint':water,'warnings_as_errors':True}))
    print(call('save_assets',{'asset_paths':[WATER]},ASSET))


if __name__ == '__main__':
    main()

