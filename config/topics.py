# 定义要生成的日报领域及对应的搜索关键词
# 采用 主体 + 子主题 + 方法 的组合策略
# 注意：列表中的每个元素都是一个包含 "OR" 逻辑的字符串
# 在构造最终查询时，请确保你的代码不要在这些字符串外层再强行加引号，否则会变成短语搜索。
TOPICS = {
    "生态水文": {
        "subjects": [
            # 核心领域词，涵盖生态水文及相关交叉学科
            '("Ecohydrology" OR "Hydro-ecology" OR "Eco-hydrology")',
            '("Critical Zone" OR "Earth Critical Zone" OR "Vadose zone")',
            '("Plant-water relations" OR "Plant hydraulics" OR "Soil-plant-atmosphere continuum" OR "SPAC")'
        ],
        "sub_topics": [
            # 水碳耦合
            '("Water-Carbon coupling" OR "Water use efficiency" OR "WUE" OR "Carbon-water flux")',
            # 蒸散发
            '("Evapotranspiration" OR "ET partitioning" OR "Transpiration" OR "Canopy conductance" OR "Sap flow")',
            # 日光诱导叶绿素荧光
            '("SIF" OR "Solar-induced fluorescence" OR "Solar-induced chlorophyll fluorescence" OR "Chlorophyll fluorescence")',
            # 总初级生产力
            '("GPP" OR "Gross Primary Production" OR "Photosynthesis" OR "Carbon uptake")',
            # 最适温度/热适应
            '("Optimal temperature" OR "Thermal optimality" OR "Temperature sensitivity" OR "Thermal acclimation" OR "Temperature response")'
        ],
        "methods": [
            # 遥感
            '("Remote Sensing" OR "Satellite" OR "MODIS" OR "Landsat" OR "Sentinel" OR "TROPOMI" OR "ECOSTRESS")',
            # 过程模型
            '("Hydrological Modeling" OR "Ecohydrological model" OR "Land surface model" OR "SWAT" OR "VIC" OR "Community Land Model")',
            # 机器学习/深度学习 (合并以提高命中率)
            '("Machine Learning" OR "Deep Learning" OR "Neural Network" OR "Random Forest" OR "Support Vector Machine" OR "LSTM")',
            # 涡度相关
            '("Eddy Covariance" OR "Flux tower" OR "FLUXNET" OR "AmeriFlux")'
        ]
    },
    
    "海洋化学": {
        "subjects": [
            '("Chemical Oceanography" OR "Marine Chemistry" OR "Ocean Chemistry")',
            '("Marine Biogeochemistry" OR "Biogeochemical cycles" OR "Ocean biogeochemistry")'
        ],
        "sub_topics": [
            # 海洋脱氧/缺氧
            '("Ocean Deoxygenation" OR "Hypoxia" OR "Anoxia" OR "Oxygen Minimum Zone" OR "OMZ" OR "Dissolved Oxygen")',
            # 海洋碳循环
            '("Marine Carbon Cycle" OR "Biological Pump" OR "Ocean Acidification" OR "Carbon sequestration" OR "Air-sea gas exchange")',
            # 痕量元素
            '("Trace Elements" OR "Trace metals" OR "Iron fertilization" OR "Dissolved iron" OR "GEOTRACES")',
            # 营养盐循环
            '("Nutrient Cycling" OR "Nitrogen cycle" OR "Phosphorus cycle" OR "Nitrification" OR "Denitrification")'
        ],
        "methods": [
            # 遥感 (水色)
            '("Remote Sensing" OR "Ocean Color" OR "Satellite Oceanography")',
            # 原位观测
            '("In-situ Sensors" OR "Argo floats" OR "Bio-Argo" OR "Underwater Gliders" OR "CTD")',
            # 只有模型
            '("Biogeochemical Modeling" OR "Ocean General Circulation Model" OR "Coupled model")',
            # 同位素
            '("Isotope Analysis" OR "Stable isotopes" OR "Radiocarbon" OR "Isotopic signature")'
        ]
    },
    
    "红树林生态系统": {
        "subjects": [
            # 红树林本身是强限定词，使用通配符覆盖 Mangrove, Mangroves
            '("Mangrove*" OR "Mangal" OR "Mangrove forest")'
        ],
        "sub_topics": [
            # 蓝碳
            '("Blue Carbon" OR "Carbon stock" OR "Soil organic carbon" OR "Sediment carbon" OR "Carbon burial")',
            # 生产力
            '("Gross Primary Production" OR "Biomass" OR "Carbon sequestration" OR "CO2 flux")',
            # 修复与保护
            '("Restoration" OR "Reforestation" OR "Afforestation" OR "Conservation" OR "Rehabilitation")',
            # 海平面上升适应
            '("Sea-level rise" OR "SLR" OR "Surface elevation change" OR "Coastal squeeze" OR "Inundation")',
            # 滨海防护
            '("Coastal Protection" OR "Wave attenuation" OR "Erosion control" OR "Storm surge")'
        ],
        "methods": [
            # 遥感与雷达
            '("Remote Sensing" OR "LiDAR" OR "Optical imagery" OR "Synthetic Aperture Radar" OR "UAV" OR "Drone")',
            # 传统调查
            '("Field Inventory" OR "Plot survey" OR "Allometric equations")',
            # 涡度相关
            '("Eddy Covariance" OR "Flux tower")',
            # 机器学习 (高频方法)
            '("Machine Learning" OR "Deep Learning" OR "Classification" OR "Semantic Segmentation" OR "Google Earth Engine")'
        ]
    },
    
    "北极冻土区河流CQ关系": {
        "subjects": [
            # 冻土与流域水文背景 (整合了冻土类型与流域概念)
            '("Permafrost hydrology" OR "Arctic river" OR "Tundra stream" OR "Cold region catchment" OR "Permafrost-affected river")',
            # C-Q 关系与水化学动态 (整合了C-Q、溶质动态与水化学)
            '("Concentration-discharge" OR "C-Q relationship" OR "Solute dynamics" OR "Riverine export" OR "Hydrochemistry")',
            # 关键溶质与水质 (整合了碳、氮、主要离子)
            '("Dissolved Organic Carbon" OR "DOC" OR "Inorganic Nitrogen" OR "Nutrient export" OR "Major ions" OR "Water quality")'
        ],
        "sub_topics": [
            # 冻土退化与季节性动态 (整合了活动层、解冻、季节性)
            '("Seasonal thaw" OR "Active layer dynamics" OR "Permafrost degradation" OR "Thermokarst" OR "Thaw depth")',
            # 水文事件与径流过程 (整合了融雪、暴雨、径流)
            '("Snowmelt" OR "Spring freshet" OR "Hydrological event" OR "Storm flow" OR "Runoff generation")',
            # 溶质运移机制 (整合了化学稳态、冲刷稀释、限制因素)
            '("Chemostasis" OR "Chemodynamic" OR "Source limitation" OR "Transport limitation" OR "Biogeochemical processing")',
            # 流域连通性与路径 (整合了连通性、停留时间、流径)
            '("Hydrological connectivity" OR "Flow pathways" OR "Residence time" OR "Subsurface flow" OR "Groundwater-surface water interaction")'
        ],
        "methods": [
            # 监测与采样 (整合了高频监测、传感器、传统采样)
            '("High-frequency monitoring" OR "Continuous monitoring" OR "In-situ sensor" OR "Water sampling" OR "Field observation")',
            # 数据分析与统计 (整合了GAM、时间序列、趋势分析)
            '("Statistical analysis" OR "Time series analysis" OR "Generalized additive models" OR "Trend analysis" OR "Data-driven analysis")',
            # 同位素与示踪 (整合了同位素、示踪剂)
            '("Isotope hydrology" OR "Stable isotopes" OR "Geochemical tracers" OR "Hydrograph separation" OR "Mixing model")',
            # 模型与遥感 (整合了水文模型、遥感、机器学习)
            '("Remote sensing" OR "Hydrological modeling" OR "Machine learning" OR "Spatial analysis" OR "Catchment modeling")'
        ]
    }
}
