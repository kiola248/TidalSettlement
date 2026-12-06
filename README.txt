《潮汐聚落》第二阶段：可编辑道路与入口高差

使用 UE 5.8.4 打开 TidalSettlement.uproject，关卡为 Content/TidalSettlement/Maps/L_Tidal_Blockout。

操作：
1. 在场景大纲选择 Tidal Road Controller。
2. 在详情面板组件树选择 RoadSpline，在视口点击控制点，按 W 拖动位置；可调整水平位置与高度。
3. 回到详情面板选择控制器自身，在 Default 分类点击 RebuildSettlement。等待数秒，道路、人行道、建筑、地台和入口台阶一起重建。
4. 保存关卡。修改控制点后需点击重建，拖动时不会持续重新生成。

Tidal Layout 参数单位为厘米：RoadWidth 道路宽度，SidewalkWidth 单侧人行道宽度，BuildingSpacing 建筑采样间距，EntranceSetback 入口退距，Seed 随机种子。
默认值依次为 520、110、800、400、42。入口退距需为台阶和平台保留足够空间。
重建使用关卡中的真实样条，不再从 Config/layout.json 覆盖已编辑控制点。

已实现：平滑可拖动样条；编辑器重建按钮；建筑保持竖直并沿路朝向；道路和建筑避让；抬高门槛、平台、台阶及实体地台；固定种子复现。
验证：实际拖动起点320厘米后重建成功，当前道路长9172.46厘米，生成20栋建筑；最大台阶高度18厘米，最小踏面深度37.5厘米，实测门槛与平台高度误差0厘米。100组曲线路径随机种子的避让与台阶规则检查通过。
最新运行结果见 Saved/spline_build_report.json。

重建实现为 Scripts/tidal_editor.py 与 Scripts/tidal_rules.py，由 BP_TidalRoad 调用。MCP 可设置控制器 RebuildRequested=true 来请求延迟重建，该标志会自动复位。
当前仅支持一个道路控制器。重建替换带生成标记的几何体，手工修改生成几何会在下次重建时被覆盖。重要改动前请另存关卡。
迁移前备份：L_Tidal_BeforeSpline。
不要运行旧 Scripts/build_scene.py：该脚本属于第一阶段，会重置关卡。

范围：当前为编辑器几何体原型，已在UE视口检查道路、建筑直立和入口连接；角色行走验收结果见第三阶段。正式建筑模块、PCG/Houdini、真实潮汐海水、场景美术和性能优化尚未完成。

第三阶段：第三人称通行验收（2026-11-17）
新增 UE 5.8 官方 Quinn 第三人称角色、动画、输入和跟随镜头；项目专用角色为 /Game/TidalSettlement/Player/BP_TidalCharacter，游戏模式为 BP_TidalGameMode，关卡已指定游戏模式和 Tidal Player Start。
点击UE播放后，WASD移动，鼠标转向，空格跳跃。入口台阶可直接走上，无需跳跃。
角色碰撞胶囊半径34cm、半高88cm；跨阶高度35cm、行走速度350cm/s、可行走坡度46度。台阶最大高度18cm。

UE运行模式实测64/64通过：道路中心正反向2项、两侧人行道2项、20栋入口上行20项、下行20项、正面墙体阻挡20项。测试通过实际CharacterMovement输入行走，不使用飞行和跳跃；仅在不同测试案例之间传送到起点，案例内部不传送。检测行走目标到达、终点脚底高度及落地状态，墙体检查胶囊停止位置。
当前路径未复现卡住、穿墙和无法上台阶；未为了绕过碰撞而给台阶添加隐藏坡道。当前建筑为实心占位，验收到门前平台，尚不支持开门进入室内。
完整结果：Saved/walk_collision_report.json。
复测方法：在非播放状态，用UE“工具 > 执行Python脚本”运行 Scripts/tidal_walk.py，再点击播放。自动测试会接管角色移动，结束后可正常控制角色。复测过程以该关卡当前样条重新生成测试路径，不会重建或修改建筑几何。
道路重建按钮仍为 RebuildSettlement，不会启动行走测试。样条或建筑布局改动后需重新验收。


第四阶段：潮位海水与退潮湿痕（2026-11-17）
新增 Tidal Water Controller（/Game/TidalSettlement/Tools/BP_TidalWater）。在关卡大纲选择该控制器，在 Tidal Water 分类调整参数，即时更新海水与地台材质，不需要点击道路重建按钮。
TideHeight：世界水位，单位厘米。已检查低潮-140、高潮100；不要通过控制器本体的Z位置调节水位，本体Z应保持0。
WetBandHeight：水面上方的湿润过渡高度，默认45cm。
WetHistoryHeight：最高湿润水位；涨潮时自动提高，退潮时保留。设置为当前潮位可重置历史水线。
ResidualWetness：退潮后的残留湿润程度，0至1，默认0.65；调到0可检查没有残留湿痕的状态。第五阶段已加入按离水时间自动干燥，详见后文。
WaveStrength：动态波纹法线强度，默认0.18。
AutoTide：开启后，播放时自动往返涨退潮；LowTide/HighTide分别为低潮和高潮，CycleSeconds为完整往返周期，默认40秒。编辑器中不开启自动播放时可直接修改TideHeight。

技术：Single Layer Water海水着色、三组叠加动态波纹法线、MPC_TidalState共享潮位、世界高度湿润遮罩、湿润颜色与粗糙度变化、轻微不规则水线与最高水位记忆。M_Stone直接供地台、人行道和台阶使用，重新生成道路与建筑后仍保留潮位联动。海面使用无碰撞的平面加统一潮位位移；当前不包含游泳、浮力或真实流体求解；第六阶段已加入Gerstner几何波浪。

UE检查：同机位验证低潮-140cm、高潮100cm、退潮回到-140cm（保留100cm历史湿痕）。在PIE用8秒加速周期采样，确认水位下降、回升、再次下降，最高湿润水位保留约99.55cm。播放预览后已恢复默认40秒周期并关闭AutoTide。当前保存状态为退潮湿痕。
截图：Saved/TideReview/01_LowTide.png、02_HighTide.png、03_EbbWetline.png。
验收记录：Saved/TideReview/tide_review.json。
生成脚本：Scripts/tidal_water.py。道路RebuildSettlement按钮已恢复正常，只重建道路与建筑，不重建水体材质。

第五阶段：动态接触泡沫与随时间干燥（2026-11-17）
海面新增沿建筑地台接触边界变化的泡沫：从地台实际中心、朝向、尺寸和上下高度计算矩形距离场，只有水位与地台相交时显示；泡沫叠加移动的泡孔、宽度扰动和明暗脉冲。当前覆盖20座地台，材质配置上限24座。道路重建后自动更新边界；超过上限会记录警告，需扩展容量并重建水体材质。
湿痕新增按高度记录离水时间的自动干燥：16个高度层覆盖-220至300cm，水接触时更新时间戳，离水后按DryingSeconds平滑减弱湿润颜色与光泽；较高位置先露出、先干燥，重新接触水面会再次湿润。仍在水面或湿润过渡带内的部分保持湿润。ResidualWetness现在是残留湿度上限，无需手动动画即可干燥。

新增参数（Tidal Water Controller / Tidal Water）：
FoamWidth：接触泡沫宽度，默认60cm。
FoamStrength：泡沫强度，默认0.85，调到0可禁用泡沫。
DryingSeconds：离水后的干燥时间，默认45秒，运行模式中自动计时。
DryPreviewSeconds：仅用于编辑器静态干燥预览；0显示刚退潮湿痕，设为DryingSeconds显示充分干燥状态。播放时从独立运行时计时器开始，按真实接触过程更新。
AutoTide/CycleSeconds仍控制自动涨退潮。当前恢复40秒循环、45秒干燥，AutoTide关闭。为了直观看完整干燥，可暂将循环设为60秒、干燥设为12秒再播放。

UE运行验收：用16秒加速涨退潮循环、8秒干燥时间，再保持低潮12秒；完成涨潮至约99.83cm、退回-140cm、离水区域逐渐干燥。实时采样MPC：高处LastWet09约9.75秒，低处LastWet05约14.39秒，证明不同高度分别记录离水时间；高度0与100cm的干燥权重最终均为0。水位以下区域由持续湿润遮罩覆盖。已检查五个阶段的真实PIE截图，最终日志无新增材质编译或运行错误。
截图及完整采样：Saved/FoamReview/，含01_Rising、02_HighTide、03_EbbWet、04_Drying、05_Dry和cycle_report.json。
生成逻辑：Scripts/tidal_foam.py；水体生成脚本已接入该模块。测试脚本：Scripts/tidal_tide_check.py（先按上述加速参数配置，在非播放状态执行该脚本，然后播放；测试会临时切换观察镜头并在一轮循环后保持低潮）。
当前依然是材质表现原型，不包含流体泡沫粒子、浮力或游泳。


第六阶段：Gerstner几何海浪（2026-11-17）
第一步已实现：海面改为连续的分级网格，聚落周围120×50米区域使用40cm网格间距，外围逐渐放宽至500cm，总范围300×260米，共67116顶点、133144三角形。加密区域固定在聚落附近，不是跟随摄像机的动态LOD。
使用六组方向不同的Gerstner波，波长18、11.5、7.2、4.8、3、1.9米，单组振幅20、12、8、4、2、1厘米。默认总垂直位移绝对值的理论上界47厘米，不代表平均浪高。顶点包含水平挤压与竖直位移，使用同一波形的解析偏导计算法线；远处随网格变粗平滑过滤短波，并计入过滤变化的导数。保留细波纹法线，加入像素尺度过滤与距离淡出。海面仍无碰撞，潮位控制继续有效。

新增参数（Tidal Water Controller / Ocean Waves）：
WaveAmplitudeScale：几何波振幅倍率，默认1；0回到平面海面，着色器限制在0至2。
WaveSpeedScale：几何波传播速度倍率，默认1；0暂停几何波，细波纹仍可继续运动；着色器限制在0至3。
WaveSteepness：水平挤压与浪峰尖锐程度，默认0.65；内部约束挤压预算，避免盲目提高参数造成翻折。
已有WaveStrength继续控制细波纹法线。当前已恢复正常默认值，关闭自动潮汐便于单独观察海浪。

验证：5000组位置、时间和振幅采样通过，600组有限差分对比的最大导数误差约8.7e-9，测试中最小XY雅可比约0.489。UE PIE完成平面海面、正常波浪、后续相位和两倍振幅四阶段截图；核对实际加载新网格以及运行时MPC振幅0→1→2→1。观察范围内未见明显自交或裂缝，最终材质/蓝图编译无错误。尚未做GPU性能专项测量。
UE截图：Saved/WavesReview/01_Flat.png、02_Gerstner.png、03_GerstnerLater.png、04_Stress.png。
记录：Saved/WavesReview/math_report.json、ue_wave_report.json。
生成脚本：Scripts/make_wave_grid.py、tidal_waves.py；海水生成脚本已接入。海水旧材质备份：M_TidalSea_BeforeGerstner。
本阶段仅完成真实几何起伏及对应法线。原有湿痕计时仍以平均潮位为依据，地台接触泡沫也尚未升级成完整局部浪高/速度驱动；这属于建议中的第二步联动。


第七阶段：局部浪高、泡沫与地台湿痕联动（2026-11-18整理）
第二步已完成。海面与接触系统共用Gerstner波参数和运行时WaveTime；固定世界位置通过4次Newton迭代反解水平位移，查询真实局部浪高。泡沫按位移后水面高度与地台相交，强度随波浪局部升速及迎浪方向变化。
建筑地台改用M_TidalPlinth，通过持久化Custom Primitive Data索引对应各自的湿润图块。双缓冲RT_WetAtlasA/B为576×384 RGBA32F，共24个96×96图块，当前绑定20座地台，记录最近湿润时间、局部浪高和渐变湿润强度；不同侧面独立被浪峰打湿、退水后独立干燥。台阶、人行道和底部地面仍保留原M_Stone方案，本次精细历史针对建筑地台。
新增Tidal Contact / AtlasUpdateInterval，默认0.05秒，最小0.033秒。原生蓝图负责播放中的图集绘制，常规运行不依赖Python或GPU回读；仅验收脚本进行GPU数据回读。显示精度受图块分辨率、插值和更新间隔影响，尚未进行GPU性能专项测量。
WetHistoryHeight用于播放开始时的初始预湿；运行历史由图集记录，重新播放会清空初始化。编辑器预览即时局部水线，完整逐面时间记录需播放。运行历史不永久保存到关卡。
验证：6000组反向查询检查通过；UE中72次纹素中心探针的最大浪高误差约0.000095厘米，此数值不代表整张图集的插值误差。高于平均潮位湿润带的探针被浪峰打湿；三个侧面的时间与强度记录不同。退水后的8秒干燥测试中，探针残留湿度最终均为0。已检查浪峰、浪谷、退水、干燥过程和干燥后五张PIE截图。道路重建后20座地台材质与索引全部正确，绑定更新已安排在关卡保存前。
截图与记录：Saved/ContactReview/，包含01_LocalCrest.png、02_LocalTrough.png、03_RetreatedWet.png、04_Drying.png、05_Dry.png，以及ue_contact_report.json、query_math_report.json、plinth_bindings.json。
源文件：Scripts/tidal_contact.py、tidal_contact_check.py、check_contact_query.py；水体、波浪、泡沫和道路生成脚本已同步更新。
当前保存：低潮-140厘米、初始预湿-140厘米、正常1倍波浪、45秒干燥，AutoTide关闭。开启AutoTide并播放可观察潮位和局部海浪共同作用。仍不包含绕流求解、浮力或游泳。

第八阶段：持久泡沫生成、漂移与消散（2026-11-18）
第三步已完成。泡沫分为地台即时接触泡沫、Gerstner水平雅可比压缩驱动的浪峰白沫，以及记录历史并随流漂移、逐渐消散的浮沫。浮沫加入随流移动的泡孔和团块破碎，避免连续光滑白带。
双缓冲RT_FoamA/B为768×384 RGBA16F，覆盖聚落160×80米固定世界区域。半拉格朗日回溯使用可调流向、流速及局部波浪水平速度；地台边界处近似切向滑移，实体内部清除密度。当前最多读取24座地台边界。这是近似流场平流，不是浅水或完整绕流求解。
新增Foam Motion参数：FoamLifetime默认8秒（指数衰减时间常数，并非8秒后突然消失）；FoamDriftSpeed默认45厘米/秒；FoamDriftAngle默认20度；FoamSourceScale默认1（设0停止持久泡沫及浪峰白沫生成，已有浮沫继续衰减）；FoamCrestThreshold默认0.78（压缩判定阈值）。原FoamStrength继续控制最终泡沫强度。
播放时由原生蓝图绘制图集，共用AtlasUpdateInterval默认0.05秒调度，每次执行两个半时间步；播放开始时清空浮沫历史。正式运行不依赖Python或GPU回读。编辑器显示即时预览，持久漂移需播放观察。既有地台湿润图集与道路重建功能保留。
验收：UE内8项检查全部通过，包含实际生成、离岸浪峰源、历史残留、实体内部无泡沫、随流漂移、停源后保留、寿命衰减和最终消散。受控诊断中，4.002秒漂移约168.50、64.12厘米，与预期位置误差约2.63厘米；密度总量剩余47.89%，指数预期51.32%，差异包含平流数值耗散与低密度截断。尚未进行GPU性能专项测量。
截图与记录：Saved/FoamMotionReview/。01_RealContactCrest.png和02_RealFloatingTrails.png是正常运行效果；03_DiagnosticAdvection.png、04_DiagnosticFading.png、05_DiagnosticDissipated.png使用人工高斯测试块，仅用于验证漂移及衰减，不代表正式海面外观。完整记录为foam_motion_report.json。
源文件：Scripts/tidal_foam_motion.py；验收脚本tidal_foam_motion_check.py。水体、波浪及泡沫构建脚本已接入。当前已退出测试，恢复正常道路重建按钮及编辑器后台节流，并保存低潮-140厘米、正常波浪、45秒干燥、AutoTide关闭和默认Foam Motion参数。


第九阶段：近地台反射浪与流向图绕流（2026-11-18）
第四步采用距离场＋Flow Map路线。由24座地台边界生成768×384 RGBA32F RT_BoundaryMap，覆盖与持久泡沫相同的160×80米区域，保存编码后的最近边界距离、法线及潮位有效性。RT_FlowMap为768×384 RGBA16F，保存编码流速；近墙流向转为切向，拐角法线自然改变分流方向，并加入小幅切向扰动，实体内部清零。泡沫平流读取这张实际流向图，并叠加受墙面约束的波浪轨道速度。
反射浪使用最近墙面的镜像波叠加入射Gerstner波，迎浪侧更强，按距离衰减并在影响范围末端平滑归零；反射贡献加入真实顶点高度、法线和局部浪高查询，因此泡沫与地台湿痕共享同一水面结果。反射不新增水平位移。拐角及最近地台切换处的法线属于近似；不是多次反射、严格遮挡或浅水求解，也不保证质量和动量守恒。
水体控制器新增Local Interaction：ReflectionStrength默认0.4，范围0至0.65；设0关闭反射。ReflectionRange默认650厘米，内部限制150至1200厘米。FlowDeflection默认1，控制切向增强和扰动的混合，设0仍保留防穿墙投影。流速与方向继续使用Foam Motion中的FoamDriftSpeed和FoamDriftAngle。
图集由原生蓝图在既有0.05秒更新流程中依次绘制，正式运行无Python和GPU回读依赖。使用平均潮位对地台有效边界作平滑启停；地台完全淹没后停止作为水面障碍，因而该过渡不是逐浪求解。道路重建刷新地台参数后同步刷新编辑器图集预览；播放时持续更新。
UE验收8项全部通过：开关关闭归零、实际反射高度存在、反射有界、离岸区域不变、迎流点分流、实体内零流速、地台完全淹没后停止反射、零振幅回归平面。正常振幅和0.4强度下，192×96诊断网格采样最大反射高度贡献12.21厘米；该数值为当前采样结果，并非整个场景理论上限。2109个迎流近墙点的最小法向速度约+2.55厘米/秒（朝外），11416个实体内部点流速均为零。无新增最终材质或运行编译错误，两个控制器蓝图均通过严格编译。未做GPU性能专项测量。
截图及记录：Saved/InteractionReview/，01_ReflectionOff和02_ReflectionOn使用相同几何波相位、关闭微法线，泡沫历史仍随时间累积，因此不应将全部画面差异归因于反射；03_ReflectionFlow、04_RetreatedInteraction和05_FinalInteraction显示正常运动及潮位恢复后的效果。interaction_report.json包含完整验收结果，flow_samples.json保存GPU流向图采样。
源文件：Scripts/tidal_interaction.py、tidal_interaction_check.py；水体、波浪、局部水面查询、泡沫及重建刷新已接入。修改前脚本保存在对应.before_interaction文件。
最终恢复：已退出PIE，恢复正常道路RebuildSettlement按钮及编辑器后台节流；低潮-140厘米，初始预湿-140厘米，正常1倍波浪、0.65陡度、45秒干燥、AutoTide关闭，反射强度0.4、范围650厘米、FlowDeflection为1。关卡、材质与控制器已保存。


第十阶段：水体光照、深浅水过渡与远景海面（2026-11-18）
第五步已完成。保留Single Layer Water，校准吸收、散射、表面权重与镜面反射：吸收RGB为0.0035、0.0011、0.00045；散射RGB为0.00018、0.00065、0.00085，使用UE世界厘米尺度。表面不透明权重由0.16降至0.045，泡沫仍可提高到1；Specular改为0.255，并去掉泡沫自发光。颜色来自实际光照、场景水深与介质参数，不再依靠整片统一青色。
海水实例MI_TidalSea_Optics提供WaterAbsorption和WaterScattering两个向量参数：增大吸收会更快衰减水下光线，散射改变水中回散贡献。效果同时受水深、光照及曝光影响，不能将参数颜色直接当作最终水色。参数可在内容浏览器TidalSettlement/Materials下打开实例调整。
细波纹由两组规则方向改为四个不同方向、速度与权重的频段，加入低频幅度调制、像素导数过滤和距离淡出；远处粗糙度由0.13渐增至0.29，抑制细碎高光。现有Gerstner几何波、反射浪及局部浪高查询保留。
海面改为同一连续分级网格SM_TidalSea_Horizon，覆盖20×20公里。源网格91770顶点、182284三角形；聚落附近保留40厘米网格，远区逐步粗化至1000米，远区短波由既有波长过滤抑制。该网格固定在聚落附近，不是摄像机跟随LOD，也不是无限海洋；本次未进行GPU性能专项测试。
新增平滑下沉的视觉海床SM_TidalSeabed和M_TidalSeabed，消除旧Ground底板形成的矩形深浅水分界。海床浅区约-250厘米，平滑降至约-4750厘米；视觉海床无碰撞，原Ground已隐藏显示但保留原碰撞，因此当前水下视觉海床与角色碰撞地面并不完全一致。道路、入口台阶及地台碰撞未改动，本阶段不新增游泳或水下行走玩法。
环境新增或统一命名为Tidal Sun、Tidal Sky Atmosphere、Tidal Sky Light、Tidal Sea Haze、Tidal Daylight Exposure。太阳60000lux并驱动大气，天空光强度1.2、启用实时环境捕捉。手动曝光ISO100、1/200秒、f/8、补偿1.3，避免视角变化导致自动曝光漂移；低密度海雾衔接远海。仍使用引擎现有反射路径，未新增平面反射或硬件光追模块。
UE验收：12项状态检查全部通过，覆盖20公里海面、实例绑定、海面无碰撞、大气太阳、实时天空反射、固定曝光、平滑海床、隐藏原底板并保留碰撞，以及低潮和高潮下泡沫/湿痕持续更新。低潮-140厘米与高潮100厘米均采样到有效历史；最终恢复低潮-140厘米、初始预湿-140厘米、AutoTide关闭、正常波浪和第四步默认交互参数。南向和西向低机位截图中未见原有限海面黑边。未将静态检查当作帧率、时间稳定性或全方向视觉质量测量。
截图及记录位于Saved/OpticsReview/：01_NearWaterLowTide、02_ShallowToDeepOverview、03_SeaLevelHorizonSouth、04_SeaLevelHorizonWest、05_HighTideOptics、06_RetreatedWetFoam、07_FinalOverview。optics_report.json为验收记录，build_report.json为构建记录。记录中的Beer-Lambert透射率仅为解析参考值，不是屏幕颜色测量。新旧画面存在光照、曝光及海床差异，不属于仅变更水材质的严格对照。
实现：Scripts/tidal_optics.py；验收：tidal_optics_check.py。tidal_water.py已接入材质校准与实例赋值，tidal_waves.py使用新远景网格。修改前脚本保存为.before_optics，旧水材质备份为M_TidalSea_BeforeOptics，旧海面网格保留。正常道路重建按钮与编辑器后台节流已恢复，两个控制器严格编译通过，关卡、网格和材质已保存。
参考：Epic Single Layer Water说明：https://dev.epicgames.com/documentation/en-us/unreal-engine/single-layer-water-shading-model-in-unreal-engine
Epic天空光实时捕捉说明：https://dev.epicgames.com/documentation/en-us/unreal-engine/sky-lights-in-unreal-engine


第十一阶段：双尺度GPU FFT频谱海浪（2026-11-18）
第六步已完成。使用确定性高斯Phillips谱种子、深水色散关系和共轭配对演化，在GPU执行真正的二维逆FFT。每层64×64，先位反转输入，执行6次横向与6次纵向蝶形变换；每次归一化1/2，最终归一化1/4096。不是增加几组正弦冒充FFT，也不是预烘焙波浪动画。
两层域尺寸为96米和27米，短波层坐标旋转37度。长波层种子波长32至90米，目标统计RMS16厘米；短波层3.2至14米，目标RMS5厘米。实际单次实现的RMS随相位变化。固定种子603和1603；生成谱的参考风向20度、风速9米/秒。初始谱用RGBA8存储两个16位复数分量，再在GPU解码；运行时频谱、FFT场及历史缓冲使用RGBA32F，不在运行时执行Python或CPU FFT。
每层A、B和Prev三张RT，共6张64×64 RGBA32F，原始纹理像素存储约384KiB，不含资源、材质和驱动开销。原生蓝图UpdateFFT每次执行两次历史复制、两次频谱演化和24次蝶形绘制，共28次绘制。共用AtlasUpdateInterval调度，默认0.05秒；以实际累计时间步更新。当前场和前一场做时间插值，约延迟一个更新步换取平滑显示。FFTStrength设0只关闭叠加，不停止FFT调度。
水体控制器新增FFT Ocean：FFTStrength默认1，内部限制0至2；设0回到此前的Gerstner＋近岸反射波。FFTNearBlend默认0.25，控制聚落中心附近的FFT混合比例，向外海平滑增至1；内部限制0至1。WaveAmplitudeScale继续控制整体几何波幅，设0时连同FFT一起回归平面；WaveSpeedScale仍控制波浪相位速度。风谱参数当前固定在种子生成阶段，修改tidal_fft_math.py后可调用tidal_fft.build(collection,force=True)重新生成。
FFT高度、有限差分梯度和时间差分速度进入共享表面查询，海面顶点、法线、泡沫接触及地台湿润图集读取同一套场；反解Gerstner水平位移的Newton迭代跳过FFT采样，因为此FFT层仅改变竖向高度。按网格尺度过滤不适合当前网格的频段，并计入混合权重的梯度。最远粗网格仍淡出几何波浪，20公里远景海面和第五步光照保留。编辑器仅显示最近一次FFT预览场；完整连续演化需播放，修改水体参数会刷新预览。
本阶段采用FFT＋Gerstner混合：FFT不新增水平挤压，浪尖压缩白沫判定及水平挤压仍由Gerstner层提供；第四步镜像反射近似保留，但不是对FFT场求解严格的障碍反射。谱域周期平铺仍存在；双域及旋转减少明显重复，不能视作无限或无重复海洋。尚未做GPU性能专项基准。
数值验证：独立递归CPU逆FFT与GPU蝶形结果对照，编辑器固定3.7秒两层最大高度误差约0.0000215及0.0000122厘米；PIE约7.002秒的最大误差约0.0000260及0.0000312厘米。该误差仅针对64×64纹素中心、已量化谱种子和当前采样时刻，不代表整个网格插值、法线、物理真实性或屏幕显示的误差。共轭配对后的GPU残余虚部约1e-5厘米，正负波高均被保留。
UE运行验收9项全部通过：关闭FFT恢复原波形、共享浪高中确有FFT贡献、GPU匹配独立CPU IFFT、结果为实数、保留正负高度、频谱随时间演化、零振幅平面、泡沫历史持续更新、湿痕历史持续更新。已检查近岸、外海两个时刻、高潮100厘米、退回-140厘米及总览画面。20座地台材质与索引仍正确。两个控制器严格编译通过，最终日志无新增材质编译或运行错误。
记录与截图：Saved/FFTReview/gpu_fft_reference.json、ue_fft_report.json，以及01_GerstnerBaseline、02_HybridNearshore、03_OffshoreFFT、04_OffshoreLater、05_HighTideHybrid、06_RetreatedHybrid、07_FinalHybridOverview。截图对应不同时间，不是同相位严格A/B；同相位FFT贡献由诊断材质数值查询确认。
实现：Scripts/tidal_fft.py，频谱生成及CPU参考tidal_fft_math.py，验收tidal_fft_check.py；水体构建、波浪、共享查询及旧交互验收脚本已接入。修改前源文件保留为.before_fft。已保存关卡、控制器及FFT材质/纹理，退出PIE并恢复正常道路重建和后台节流；默认FFTStrength=1、FFTNearBlend=0.25，低潮-140厘米，初始预湿-140厘米，AutoTide关闭，正常1倍波浪。
恢复记录：首次接入修复了材质保留字和变量名冲突；随后遇到UE5.8缓存HTTP线程断言，改用当前引擎提供的InstalledNoZenLocalFallback文件缓存模式后完成构建和验收。未修改全局缓存设置。若默认启动再次遇到相同缓存问题，可双击项目根目录Launch_Tidal_LocalCache.bat启动；该脚本使用本机UE5.8安装路径。
方法参考：Tessendorf相关频谱方法说明：https://people.computing.clemson.edu/~jtessen/reports/papers_files/Os2022_tessendorf_reinhardt_gao.pdf
GPU频谱海浪参考：https://developer.nvidia.com/waveworks
