"""
影像分析API
提供预设光谱指数、自定义波段运算、本地农情反演模型、数据集元数据扫描、
批量影像分析及地块级空间关联（GeoTIFF多边形裁剪 + EXIF GPS匹配）功能
"""
import os
import re
import uuid
import time
import logging
import warnings
import threading
import numpy as np
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.colorbar import ColorbarBase
from flask import Blueprint, request, jsonify

from services.spatial_service import (
    extract_tif_geo_and_exif,
    inspect_dataset_path,
    point_in_polygon,
    point_to_polygon_distance_meters,
    compute_array_stats_and_histogram,
    mask_geotiff_by_field_polygon,
)

# 全局配置 Matplotlib 中文字体回退与负号正常显示，消除缺字告警
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

logger = logging.getLogger(__name__)

analysis_bp = Blueprint('analysis', __name__)

# 存储正在运行的任务
_running_jobs = {}
_job_lock = threading.Lock()

# EXIF GPS 漂移最大容差距离（米）
_GPS_FIELD_TOLERANCE_METERS = 35.0
_RAW_BAND_FILE_RE = re.compile(r'^(.+?)_([1-5])\.(tif|tiff)$', re.IGNORECASE)

# RedEdge-M 5波段定义（波段索引从0开始）
BAND_NAMES = {
    'blue': 0,      # Band 1: ~475nm
    'green': 1,     # Band 2: ~560nm
    'red': 2,       # Band 3: ~668nm
    'rededge': 3,   # Band 4: ~717nm
    'nir': 4        # Band 5: ~840nm
}

# 预设光谱指数
PRESET_INDICES = {
    'ndvi': {
        'name': 'NDVI',
        'description': '归一化植被指数',
        'formula_display': '(NIR - Red) / (NIR + Red)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.3,
        'unit': '',
    },
    'ndre': {
        'name': 'NDRE',
        'description': '归一化红边指数',
        'formula_display': '(NIR - RedEdge) / (NIR + RedEdge)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.2,
        'unit': '',
    },
    'gndvi': {
        'name': 'GNDVI',
        'description': '绿光归一化植被指数',
        'formula_display': '(NIR - Green) / (NIR + Green)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.3,
        'unit': '',
    },
    'evi': {
        'name': 'EVI',
        'description': '增强植被指数',
        'formula_display': '2.5×(NIR-Red)/(NIR+6×Red-7.5×Blue+1)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.3,
        'unit': '',
    },
    'savi': {
        'name': 'SAVI',
        'description': '土壤调节植被指数',
        'formula_display': '1.5×(NIR-Red)/(NIR+Red+0.5)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.3,
        'unit': '',
    },
    'osavi': {
        'name': 'OSAVI',
        'description': '优化土壤调节植被指数',
        'formula_display': '1.16×(NIR-Red)/(NIR+Red+0.16)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.3,
        'unit': '',
    },
    'cire': {
        'name': 'CIre',
        'description': '红边叶绿素指数',
        'formula_display': '(NIR / RedEdge) - 1',
        'vmin': 0.0,
        'vmax': 10.0,
        'colormap': 'YlGn',
        'veg_threshold': 0.5,
        'unit': '',
    },
    'mcari': {
        'name': 'MCARI',
        'description': '改进叶绿素吸收比值指数',
        'formula_display': '((RedEdge-Red)-0.2×(RedEdge-Green))×(RedEdge/Red)',
        'vmin': 0.0,
        'vmax': 1.5,
        'colormap': 'YlGn',
        'veg_threshold': 0.1,
        'unit': '',
    },
    'ndwi': {
        'name': 'NDWI',
        'description': '归一化水体/水分指数',
        'formula_display': '(Green - NIR) / (Green + NIR)',
        'vmin': -1.0,
        'vmax': 1.0,
        'colormap': 'Spectral',
        'veg_threshold': None,
        'unit': '',
    },
    'exg': {
        'name': 'ExG',
        'description': '超绿指数',
        'formula_display': '2×Green - Red - Blue',
        'vmin': -1.0,
        'vmax': 2.0,
        'colormap': 'Greens',
        'veg_threshold': 0.05,
        'unit': '',
    },
    'ccci': {
        'name': 'CCCI',
        'description': '冠层叶绿素含量指数',
        'formula_display': 'NDRE / NDVI',
        'vmin': 0.0,
        'vmax': 2.0,
        'colormap': 'YlOrRd',
        'veg_threshold': 0.4,
        'unit': '',
    },
}

# 本地可运行的农情监测反演模型
AGRI_MODELS = {
    'spad': {
        'name': 'SPAD',
        'description': '叶绿素相对含量估算',
        'formula_display': '18.5 + 92.0 × clip(NDRE, 0, 0.65)',
        'unit': 'SPAD',
        'vmin': 10.0,
        'vmax': 65.0,
        'colormap': 'YlGn',
        'veg_threshold': 30.0,
    },
    'lai': {
        'name': 'LAI',
        'description': '叶面积指数估算',
        'formula_display': '3.618 × EVI - 0.118',
        'unit': 'm²/m²',
        'vmin': 0.0,
        'vmax': 6.5,
        'colormap': 'Greens',
        'veg_threshold': 0.5,
    },
    'fvc': {
        'name': 'FVC',
        'description': '植被覆盖度估算',
        'formula_display': '(NDVI - NDVI_soil) / (NDVI_veg - NDVI_soil) × 100%',
        'unit': '%',
        'vmin': 0.0,
        'vmax': 100.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 30.0,
    },
    'nni': {
        'name': 'NNI',
        'description': '氮素营养指数诊断',
        'formula_display': '0.35 + 1.15 × clip(NDRE / max(NDVI, 0.15), 0, 1.5)',
        'unit': 'NNI',
        'vmin': 0.4,
        'vmax': 1.6,
        'colormap': 'RdYlGn',
        'veg_threshold': 0.85,
    },
    'vigor_zone': {
        'name': '长势分级',
        'description': '五级作物长势分区 (1=弱苗/低值 ~ 5=旺长/高值)',
        'formula_display': 'Quantile5(0.6 × NDVI + 0.4 × NDRE)',
        'unit': '等级(1-5)',
        'vmin': 1.0,
        'vmax': 5.0,
        'colormap': 'RdYlGn',
        'veg_threshold': 3.0,
    },
}


class _PixelStatsAccumulator:
    """
    流式像元统计累加器：支持多张影像合并计算精确均值/标准差/极值/植被占比，
    并通过有界采样计算整体分位数（median/p10/p90）与分布直方图，避免批量分析内存暴涨。
    """

    def __init__(self, max_sample_per_item=60000):
        self.max_sample_per_item = max_sample_per_item
        self.total_pixels = 0
        self.valid_pixels = 0
        self.vmin = float('inf')
        self.vmax = float('-inf')
        self.sum_val = 0.0
        self.sum_sq = 0.0
        self.veg_pixels = 0
        self.has_veg_metric = False
        self.samples = []
        self.exact_all_kept = True

    def add_array(self, arr, veg_threshold=None, veg_mask_override=None):
        arr_np = np.asarray(arr, dtype=np.float32)
        self.total_pixels += int(arr_np.size)
        finite_mask = np.isfinite(arr_np)
        valid = arr_np[finite_mask]
        n_valid = int(valid.size)
        if n_valid == 0:
            return

        self.valid_pixels += n_valid
        cur_min = float(np.min(valid))
        cur_max = float(np.max(valid))
        if cur_min < self.vmin:
            self.vmin = cur_min
        if cur_max > self.vmax:
            self.vmax = cur_max

        valid64 = valid.astype(np.float64)
        self.sum_val += float(np.sum(valid64))
        self.sum_sq += float(np.sum(valid64 * valid64))

        if veg_mask_override is not None:
            vm = np.asarray(veg_mask_override, dtype=bool)
            if vm.shape == arr_np.shape:
                self.veg_pixels += int(np.count_nonzero(vm & finite_mask))
                self.has_veg_metric = True
        elif veg_threshold is not None:
            self.veg_pixels += int(np.count_nonzero(valid >= float(veg_threshold)))
            self.has_veg_metric = True

        if n_valid <= self.max_sample_per_item:
            self.samples.append(valid)
        else:
            self.exact_all_kept = False
            step = max(1, n_valid // self.max_sample_per_item)
            self.samples.append(valid[::step][:self.max_sample_per_item])

    def finalize(self, bins_count=24):
        if self.valid_pixels == 0 or not self.samples:
            return (
                {
                    'min': 0.0,
                    'max': 0.0,
                    'mean': 0.0,
                    'std': 0.0,
                    'median': 0.0,
                    'p10': 0.0,
                    'p90': 0.0,
                    'cv': 0.0,
                    'vegetation_ratio': None,
                    'valid_pixels': 0,
                    'total_pixels': self.total_pixels,
                },
                {'bins': [], 'counts': []},
            )

        mean = self.sum_val / self.valid_pixels
        var = max(0.0, (self.sum_sq / self.valid_pixels) - (mean * mean))
        std = float(np.sqrt(var))
        cv = float(abs(std / mean)) if abs(mean) > 1e-6 else 0.0

        merged_samples = np.concatenate(self.samples)
        p10, median, p90 = [float(x) for x in np.percentile(merged_samples, [10, 50, 90])]

        counts_arr, bin_edges = np.histogram(
            merged_samples,
            bins=int(bins_count),
            range=(self.vmin, self.vmax) if self.vmin < self.vmax else None,
        )
        if not self.exact_all_kept and merged_samples.size > 0:
            scale = float(self.valid_pixels) / float(merged_samples.size)
            counts_list = [int(round(c * scale)) for c in counts_arr.tolist()]
        else:
            counts_list = [int(c) for c in counts_arr.tolist()]

        veg_ratio = (
            round(float(self.veg_pixels / self.valid_pixels * 100.0), 2)
            if self.has_veg_metric else None
        )

        stats = {
            'min': round(float(self.vmin), 6),
            'max': round(float(self.vmax), 6),
            'mean': round(float(mean), 6),
            'std': round(float(std), 6),
            'median': round(float(median), 6),
            'p10': round(float(p10), 6),
            'p90': round(float(p90), 6),
            'cv': round(float(cv), 6),
            'vegetation_ratio': veg_ratio,
            'valid_pixels': int(self.valid_pixels),
            'total_pixels': int(self.total_pixels),
        }
        histogram = {
            'bins': [round(float(x), 6) for x in bin_edges.tolist()],
            'counts': counts_list,
        }
        return stats, histogram


def _canonical_band_key(raw_desc):
    """将波段名称或波长描述归一化为标准键 ('blue'|'green'|'red'|'rededge'|'nir')"""
    if not raw_desc:
        return None
    low = str(raw_desc).strip().lower()
    alias = {
        'blue': 'blue',
        'green': 'green',
        'red': 'red',
        'red edge': 'rededge',
        'rededge': 'rededge',
        'red_edge': 'rededge',
        'red-edge': 'rededge',
        'nir': 'nir',
        'near infrared': 'nir',
    }
    if low in alias:
        return alias[low]
    for k, v in alias.items():
        if re.search(rf'\b{re.escape(k)}\b', low):
            return v
    # 按波长数字匹配
    m_wl = re.search(r'(\d{3})\s*nm', low)
    if m_wl:
        wl = int(m_wl.group(1))
        if 440 <= wl <= 510:
            return 'blue'
        if 520 <= wl <= 590:
            return 'green'
        if 630 <= wl <= 690:
            return 'red'
        if 700 <= wl <= 750:
            return 'rededge'
        if 780 <= wl <= 900:
            return 'nir'
    return None


def _clean_nodata_band(arr):
    """将常见遥感无效值（如 -9999 / -32768 / 非有限数）转为 NaN"""
    out = np.array(arr, dtype=np.float32, copy=True)
    invalid = (~np.isfinite(out)) | (out <= -999.0)
    if np.any(invalid):
        out[invalid] = np.nan
    return out


def _read_single_band_file(file_path):
    """读取单波段 TIF 数组与波段描述（用于 5 张原始分波段相机图像堆叠）"""
    desc = ''
    arr = None

    try:
        import tifffile
        with tifffile.TiffFile(file_path) as tif:
            arr = tif.asarray()
            tags = tif.pages[0].tags
            if 700 in tags:
                xmp = tags[700].value
                if isinstance(xmp, bytes):
                    xmp = xmp.decode('utf-8', errors='ignore')
                m_bn = re.search(r'BandName[>"=]+([^<"]+)', str(xmp))
                if m_bn:
                    desc = m_bn.group(1).strip()
                else:
                    m_cw = re.search(r'CentralWavelength[>"=]+(\d+)', str(xmp))
                    if m_cw:
                        desc = f'{m_cw.group(1)}nm'
    except Exception:
        pass

    if arr is None:
        import rasterio
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with rasterio.open(file_path) as src:
                arr = src.read(1)
                if src.descriptions and src.descriptions[0]:
                    desc = src.descriptions[0]

    if arr.ndim == 3:
        arr = arr[0] if arr.shape[0] <= arr.shape[2] else arr[:, :, 0]
    return _clean_nodata_band(arr), desc


def _load_raw_capture_bands(band_paths):
    """
    加载一组 5 张单波段原始相机图像（如 IMG_0001_1.tif .. IMG_0001_5.tif），
    优先根据 XMP BandName / 中心波长识别，回退按 RedEdge 标准原始编号：
    _1=Blue, _2=Green, _3=Red, _4=NIR, _5=RedEdge。
    """
    if len(band_paths) != 5:
        raise ValueError(f'Expected 5 single-band TIF files for raw capture, got {len(band_paths)}')

    loaded = []
    for bp in band_paths:
        arr, desc = _read_single_band_file(bp)
        m = _RAW_BAND_FILE_RE.match(os.path.basename(bp))
        file_idx = int(m.group(2)) if m else (len(loaded) + 1)
        loaded.append((file_idx, arr, desc, bp))

    # 统一尺寸（以第一张为准）
    target_h, target_w = loaded[0][1].shape[:2]
    norm_loaded = []
    for file_idx, arr, desc, bp in loaded:
        if arr.shape[:2] != (target_h, target_w):
            arr = cv2.resize(arr, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
        norm_loaded.append((file_idx, arr, desc, bp))

    by_name = {}
    for _, arr, desc, _ in norm_loaded:
        key = _canonical_band_key(desc)
        if key and key not in by_name:
            by_name[key] = arr

    if len(by_name) == 5:
        return by_name

    # 回退按 RedEdge 原始文件编号 (_1=Blue, _2=Green, _3=Red, _4=NIR, _5=RedEdge)
    norm_loaded.sort(key=lambda item: item[0])
    return {
        'blue': norm_loaded[0][1],
        'green': norm_loaded[1][1],
        'red': norm_loaded[2][1],
        'nir': norm_loaded[3][1],
        'rededge': norm_loaded[4][1],
    }


def _load_bands(tif_source):
    """
    加载5波段影像并返回各波段 float32 数组字典。
    支持：
    - 单个 5 波段堆栈 TIF 路径 (str)
    - 5 个单波段原始拍摄文件路径列表 (list[str])

    Returns:
        dict: {'blue', 'green', 'red', 'rededge', 'nir'} -> numpy array (H, W)
    """
    if isinstance(tif_source, (list, tuple)):
        if len(tif_source) == 5:
            return _load_raw_capture_bands(tif_source)
        elif len(tif_source) == 1:
            tif_path = tif_source[0]
        else:
            raise ValueError(f'Expected 1 stacked TIF or 5 raw band TIFs, got {len(tif_source)} paths')
    else:
        tif_path = tif_source

    band_descriptions = []
    img = None
    nodata_vals = []

    try:
        from osgeo import gdal
        ds = gdal.Open(tif_path, gdal.GA_ReadOnly)
        if ds is not None:
            try:
                bands_count = ds.RasterCount
                img = np.stack([ds.GetRasterBand(i + 1).ReadAsArray() for i in range(bands_count)], axis=0)
                band_descriptions = [ds.GetRasterBand(i + 1).GetDescription() or '' for i in range(bands_count)]
                nodata_vals = [ds.GetRasterBand(i + 1).GetNoDataValue() for i in range(bands_count)]
            finally:
                ds = None
    except ImportError:
        pass

    if img is None:
        try:
            import rasterio
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                with rasterio.open(tif_path) as src:
                    img = src.read()
                    band_descriptions = [d or '' for d in (src.descriptions or [])]
                    nodata_vals = list(src.nodatavals or [])
        except ImportError:
            pass

    if img is None:
        import tifffile
        img = tifffile.imread(tif_path)

    img = np.array(img, dtype=np.float32)

    # 处理不同形状：(H, W, C) 或 (C, H, W)
    if img.ndim == 2:
        raise ValueError('Input TIF must have 5 bands, got 1 band (grayscale image)')
    elif img.ndim == 3:
        if img.shape[0] == 5:
            pass
        elif img.shape[2] == 5:
            img = np.transpose(img, (2, 0, 1))
        else:
            raise ValueError(f'Expected 5-band TIF, got shape {img.shape}')
    else:
        raise ValueError(f'Unexpected TIF shape: {img.shape}')

    # 清理 NoData 与非有限值
    cleaned = []
    for b_idx in range(5):
        band_arr = _clean_nodata_band(img[b_idx])
        if b_idx < len(nodata_vals) and nodata_vals[b_idx] is not None and np.isfinite(nodata_vals[b_idx]):
            nd = float(nodata_vals[b_idx])
            # 仅当 nodata 为负数或极端填充值时屏蔽，避免将合法 0 值误判（除非整行全为0边框）
            if nd < 0 or nd >= 65535:
                band_arr[np.isclose(band_arr, nd)] = np.nan
        cleaned.append(band_arr)

    # 优先按波段描述匹配波段名（兼容 [B,G,R,RE,NIR] 和相机原序 [B,G,R,NIR,RE]）
    name_map = {}
    for idx, desc in enumerate(band_descriptions[:5]):
        key = _canonical_band_key(desc)
        if key and key not in name_map:
            name_map[key] = idx

    if len(name_map) == 5:
        return {k: cleaned[v] for k, v in name_map.items()}

    return {
        'blue': cleaned[0],
        'green': cleaned[1],
        'red': cleaned[2],
        'rededge': cleaned[3],
        'nir': cleaned[4],
    }


def _normalize_bands_to_reflectance(bands):
    """
    自适应将多光谱波段数值归一化至 [0, 1] 反射率量纲：
    - 若本身已在 ~[0, 1.5] 反射率范围（如定标后 aligned TIF，p98 <= 2.0），保持原比例；
    - 若在 (2.0, 100.0]（百分比反射率），除以 100.0；
    - 若在 (100.0, 255.0]（8bit DN），除以 255.0；
    - 若 > 255.0（16bit 原始 DN，如 uint16 0..65535），除以 65535.0（或最大量程）。
    """
    sample_chunks = []
    max_observed = 0.0
    for key in ('blue', 'green', 'red', 'rededge', 'nir'):
        arr = bands[key]
        flat = arr.ravel()
        step = max(1, flat.size // 25000)
        sub = flat[::step]
        sub_valid = sub[np.isfinite(sub)]
        if sub_valid.size > 0:
            sample_chunks.append(sub_valid)
            cur_max = float(np.max(sub_valid))
            if cur_max > max_observed:
                max_observed = cur_max

    if not sample_chunks:
        return {k: bands[k].astype(np.float32) for k in ('blue', 'green', 'red', 'rededge', 'nir')}, 1.0

    merged = np.concatenate(sample_chunks)
    p98 = float(np.percentile(merged, 98))

    if p98 <= 2.0:
        scale = 1.0
    elif p98 <= 100.0:
        scale = 100.0
    elif p98 <= 255.0:
        scale = 255.0
    else:
        scale = 65535.0 if max_observed <= 65535.0 else float(max_observed)

    if scale == 1.0:
        return {k: bands[k].astype(np.float32) for k in ('blue', 'green', 'red', 'rededge', 'nir')}, 1.0

    norm_bands = {}
    for k in ('blue', 'green', 'red', 'rededge', 'nir'):
        norm_bands[k] = (bands[k].astype(np.float32) / scale).astype(np.float32)
    return norm_bands, scale


def _compute_index(index_type, bands, custom_formula=None):
    """
    计算预设或自定义光谱指数。
    对于带加性常数或量纲敏感的指数（EVI/SAVI/OSAVI/MCARI/ExG），在输入为原始 uint16 DN 时自动缩放至反射率范围。

    Returns:
        tuple: (result_array (H, W), info dict)
    """
    b = bands['blue'].astype(np.float32)
    g = bands['green'].astype(np.float32)
    r = bands['red'].astype(np.float32)
    re_band = bands['rededge'].astype(np.float32)
    nir = bands['nir'].astype(np.float32)

    eps = 1e-10

    if index_type == 'ndvi':
        result = (nir - r) / (nir + r + eps)
        info = PRESET_INDICES['ndvi']

    elif index_type == 'ndre':
        result = (nir - re_band) / (nir + re_band + eps)
        info = PRESET_INDICES['ndre']

    elif index_type == 'gndvi':
        result = (nir - g) / (nir + g + eps)
        info = PRESET_INDICES['gndvi']

    elif index_type == 'ndwi':
        result = (g - nir) / (g + nir + eps)
        info = PRESET_INDICES['ndwi']

    elif index_type == 'cire':
        result = (nir / (re_band + eps)) - 1.0
        info = PRESET_INDICES['cire']

    elif index_type in ('evi', 'savi', 'osavi', 'mcari', 'exg'):
        ref_bands, _ = _normalize_bands_to_reflectance(bands)
        b_ref = ref_bands['blue']
        g_ref = ref_bands['green']
        r_ref = ref_bands['red']
        re_ref = ref_bands['rededge']
        nir_ref = ref_bands['nir']

        if index_type == 'evi':
            denom = nir_ref + 6.0 * r_ref - 7.5 * b_ref + 1.0
            result = np.where(np.abs(denom) > 1e-6, 2.5 * (nir_ref - r_ref) / (denom + eps), np.nan)
            info = PRESET_INDICES['evi']
        elif index_type == 'savi':
            result = 1.5 * (nir_ref - r_ref) / (nir_ref + r_ref + 0.5 + eps)
            info = PRESET_INDICES['savi']
        elif index_type == 'osavi':
            result = 1.16 * (nir_ref - r_ref) / (nir_ref + r_ref + 0.16 + eps)
            info = PRESET_INDICES['osavi']
        elif index_type == 'mcari':
            r_safe = np.where(r_ref > 1e-5, r_ref, np.nan)
            result = ((re_ref - r_ref) - 0.2 * (re_ref - g_ref)) * (re_ref / (r_safe + eps))
            info = PRESET_INDICES['mcari']
        else:  # exg
            result = 2.0 * g_ref - r_ref - b_ref
            info = PRESET_INDICES['exg']

    elif index_type == 'ccci':
        ndvi = (nir - r) / (nir + r + eps)
        ndre = (nir - re_band) / (nir + re_band + eps)
        result = np.where(np.abs(ndvi) > 1e-4, ndre / (ndvi + eps), 0.0)
        info = PRESET_INDICES['ccci']

    elif index_type == 'custom':
        if not custom_formula:
            raise ValueError('Custom formula is required when index_type is "custom"')
        result = _eval_custom_formula(custom_formula, b, g, r, re_band, nir)
        valid_custom = result[np.isfinite(result)]
        c_vmin = float(np.percentile(valid_custom, 2)) if valid_custom.size > 0 else -1.0
        c_vmax = float(np.percentile(valid_custom, 98)) if valid_custom.size > 0 else 1.0
        info = {
            'name': 'Custom',
            'description': '自定义光谱公式',
            'formula_display': custom_formula,
            'vmin': c_vmin,
            'vmax': c_vmax,
            'colormap': 'RdYlGn',
            'veg_threshold': None,
            'unit': '',
        }
    else:
        raise ValueError(f'Unknown index type: {index_type}')

    result = np.where(np.isfinite(result), result, np.nan).astype(np.float32)
    return result, dict(info)


def _compute_agrimodel(model_key, bands):
    """
    运行本地农情反演估算模型（SPAD / LAI / FVC / NNI / 长势五级分区）。

    Returns:
        tuple: (result_array (H, W) float32, info dict, aux_veg_mask (H, W) bool | None)
    """
    if model_key not in AGRI_MODELS:
        raise ValueError(f'Unknown agricultural model: {model_key}')

    ref_bands, _ = _normalize_bands_to_reflectance(bands)
    b_ref = ref_bands['blue']
    r_ref = ref_bands['red']
    re_ref = ref_bands['rededge']
    nir_ref = ref_bands['nir']

    eps = 1e-10
    valid_in = (
        np.isfinite(b_ref)
        & np.isfinite(r_ref)
        & np.isfinite(re_ref)
        & np.isfinite(nir_ref)
    )

    ndvi = np.where(valid_in, (nir_ref - r_ref) / (nir_ref + r_ref + eps), np.nan)
    ndre = np.where(valid_in, (nir_ref - re_ref) / (nir_ref + re_ref + eps), np.nan)

    info = dict(AGRI_MODELS[model_key])
    aux_veg_mask = None

    if model_key == 'spad':
        # 保留全部有效像元以便低生物量地块仍有统计值，同时提供 ndvi >= 0.25 掩膜统计植被占比
        spad = 18.5 + 92.0 * np.clip(ndre, 0.0, 0.65)
        result = np.where(valid_in, np.clip(spad, 5.0, 70.0), np.nan)
        aux_veg_mask = valid_in & (ndvi >= 0.25)

    elif model_key == 'lai':
        denom = nir_ref + 6.0 * r_ref - 7.5 * b_ref + 1.0
        evi = np.where(valid_in & (np.abs(denom) > 1e-6), 2.5 * (nir_ref - r_ref) / (denom + eps), np.nan)
        lai = 3.618 * evi - 0.118
        result = np.where(np.isfinite(evi), np.clip(lai, 0.0, 8.0), np.nan)

    elif model_key == 'fvc':
        valid_ndvi = ndvi[np.isfinite(ndvi)]
        if valid_ndvi.size > 0:
            p5 = float(np.percentile(valid_ndvi, 5))
            p95 = float(np.percentile(valid_ndvi, 95))
        else:
            p5, p95 = 0.10, 0.85
        ndvi_soil = max(0.05, min(0.20, p5))
        ndvi_veg = min(0.92, max(0.65, p95))
        fvc = (ndvi - ndvi_soil) / (ndvi_veg - ndvi_soil + eps) * 100.0
        result = np.where(valid_in, np.clip(fvc, 0.0, 100.0), np.nan)

    elif model_key == 'nni':
        ccci = np.clip(ndre / (np.maximum(ndvi, 0.15) + eps), 0.0, 1.5)
        nni = 0.35 + 1.15 * ccci
        result = np.where(valid_in, np.clip(nni, 0.3, 1.8), np.nan)
        aux_veg_mask = valid_in & (ndvi >= 0.25)

    elif model_key == 'vigor_zone':
        score = 0.6 * ndvi + 0.4 * ndre
        valid_score = score[np.isfinite(score)]
        result = np.full(score.shape, np.nan, dtype=np.float32)
        if valid_score.size > 0:
            q20, q40, q60, q80 = [float(x) for x in np.percentile(valid_score, [20, 40, 60, 80])]
            if (q80 - q20) < 1e-5:
                thresholds = [0.15, 0.30, 0.45, 0.60]
            else:
                thresholds = [q20, q40, q60, q80]
            finite_sc = np.isfinite(score)
            classes = (np.digitize(score[finite_sc], thresholds) + 1).astype(np.float32)
            result[finite_sc] = np.clip(classes, 1.0, 5.0)
    else:
        raise ValueError(f'Unsupported model key: {model_key}')

    result = np.where(np.isfinite(result), result, np.nan).astype(np.float32)
    return result, info, aux_veg_mask


def _eval_custom_formula(formula, blue, green, red, rededge, nir):
    """
    安全地执行用户自定义公式，仅允许 numpy 数学运算。
    支持变量名：blue, green, red, rededge, nir (大小写均可)
    """
    allowed_names = {
        'blue': blue, 'Blue': blue, 'BLUE': blue,
        'green': green, 'Green': green, 'GREEN': green,
        'red': red, 'Red': red, 'RED': red,
        'rededge': rededge, 'RedEdge': rededge, 'REDEDGE': rededge, 're': rededge,
        'nir': nir, 'NIR': nir, 'Nir': nir,
        'np': np,
        'abs': np.abs,
        'sqrt': np.sqrt,
        'log': np.log,
        'exp': np.exp,
        'nan': np.nan,
        'pi': np.pi,
    }

    forbidden = ['import', 'exec', 'eval', 'open', 'os', 'sys', '__']
    formula_lower = formula.lower()
    for f in forbidden:
        if f in formula_lower:
            raise ValueError(f'Formula contains forbidden keyword: {f}')

    try:
        result = eval(formula, {"__builtins__": {}}, allowed_names)  # noqa: S307
        return np.array(result, dtype=np.float32)
    except Exception as e:
        raise ValueError(f'Formula evaluation failed: {e}')


def _save_result_tif(result_array, output_path, source_tif_path=None, override_geotransform=None):
    """
    保存计算结果为单波段 GeoTIFF（支持复制源影像投影或写入裁剪后的 override_geotransform）。
    """
    import tifffile

    save_array = np.where(np.isnan(result_array), -9999.0, result_array).astype(np.float32)

    saved_with_geo = False
    if source_tif_path and os.path.exists(source_tif_path):
        try:
            from osgeo import gdal
            src_ds = gdal.Open(source_tif_path, gdal.GA_ReadOnly)
            if src_ds is not None:
                driver = gdal.GetDriverByName('GTiff')
                dst_ds = driver.Create(
                    output_path,
                    save_array.shape[1], save_array.shape[0],
                    1, gdal.GDT_Float32,
                    ['COMPRESS=DEFLATE']
                )
                proj_wkt = src_ds.GetProjection()
                gt = override_geotransform if override_geotransform is not None else src_ds.GetGeoTransform(can_return_null=True)
                if gt is not None:
                    dst_ds.SetGeoTransform(gt)
                if proj_wkt:
                    dst_ds.SetProjection(proj_wkt)
                band = dst_ds.GetRasterBand(1)
                band.WriteArray(save_array)
                band.SetNoDataValue(-9999.0)
                dst_ds.FlushCache()
                dst_ds = None
                src_ds = None
                saved_with_geo = True
        except Exception as e:
            logger.debug(f'GDAL save skipped/failed, trying rasterio fallback: {e}')

    if not saved_with_geo:
        try:
            import rasterio
            from rasterio.transform import Affine
            profile = {
                'driver': 'GTiff',
                'height': save_array.shape[0],
                'width': save_array.shape[1],
                'count': 1,
                'dtype': 'float32',
                'nodata': -9999.0,
                'compress': 'deflate',
            }
            if source_tif_path and os.path.exists(source_tif_path):
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore')
                    with rasterio.open(source_tif_path) as src:
                        if src.crs:
                            profile['crs'] = src.crs
                        if override_geotransform is not None:
                            gt = override_geotransform
                            profile['transform'] = Affine(gt[1], gt[2], gt[0], gt[4], gt[5], gt[3])
                        elif src.transform and not src.transform.is_identity:
                            profile['transform'] = src.transform
            elif override_geotransform is not None:
                gt = override_geotransform
                profile['transform'] = Affine(gt[1], gt[2], gt[0], gt[4], gt[5], gt[3])

            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                with rasterio.open(output_path, 'w', **profile) as dst:
                    dst.write(save_array, 1)
            saved_with_geo = True
        except Exception as e:
            logger.debug(f'rasterio save skipped/failed, using tifffile fallback: {e}')

    if not saved_with_geo:
        tifffile.imwrite(output_path, save_array)


def _save_result_png(result_array, output_path, title, index_info, stats_override=None):
    """
    生成带中文标题、单位色标与农情统计卡片的 PNG 可视化预览图
    """
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    colormap = index_info.get('colormap', 'RdYlGn')
    vmin = index_info.get('vmin', -1.0)
    vmax = index_info.get('vmax', 1.0)
    unit = index_info.get('unit', '')
    is_discrete_vigor = (
        index_info.get('unit') == '等级(1-5)'
        and float(vmin) == 1.0
        and float(vmax) == 5.0
    )

    valid = result_array[np.isfinite(result_array)]
    if not is_discrete_vigor and len(valid) > 0:
        data_min = float(np.percentile(valid, 2))
        data_max = float(np.percentile(valid, 98))
        vmin = max(vmin, data_min) if data_min > vmin else vmin
        vmax = min(vmax, data_max) if data_max < vmax else vmax
    if not np.isfinite(vmin):
        vmin = -1.0
    if not np.isfinite(vmax):
        vmax = 1.0
    if vmin >= vmax:
        vmax = vmin + 1e-6

    fig, axes = plt.subplots(
        1, 2, figsize=(12, 6),
        gridspec_kw={'width_ratios': [20, 1]}
    )

    ax_img = axes[0]
    ax_cbar = axes[1]

    cmap = plt.get_cmap(colormap, 5 if is_discrete_vigor else 256).copy()
    cmap.set_bad(color='#888888')

    ax_img.imshow(
        result_array, cmap=cmap, vmin=vmin, vmax=vmax,
        interpolation='nearest'
    )

    ax_img.set_title(title, fontsize=13, fontweight='bold', pad=10)
    ax_img.set_xlabel('Pixel X')
    ax_img.set_ylabel('Pixel Y')

    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    cb = ColorbarBase(ax_cbar, cmap=cmap, norm=norm, orientation='vertical')
    label_str = index_info.get('name', 'Value')
    if unit:
        label_str = f'{label_str} ({unit})'
    cb.set_label(label_str, fontsize=11)

    if len(valid) > 0:
        st = stats_override or {}
        s_min = st.get('min', float(np.min(valid)))
        s_max = st.get('max', float(np.max(valid)))
        s_mean = st.get('mean', float(np.mean(valid)))
        s_std = st.get('std', float(np.std(valid)))
        lines = [
            f'Min: {s_min:.4f}',
            f'Max: {s_max:.4f}',
            f'Mean: {s_mean:.4f}',
            f'Std: {s_std:.4f}',
        ]
        if st.get('vegetation_ratio') is not None:
            lines.append(f"Veg%: {st['vegetation_ratio']:.1f}%")
        stats_text = '\n'.join(lines)
        ax_img.text(
            0.02, 0.02, stats_text, transform=ax_img.transAxes,
            fontsize=9, verticalalignment='bottom',
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.85)
        )

    formula_display = index_info.get('formula_display', '')
    if formula_display:
        ax_img.text(
            0.98, 0.02, f'Formula: {formula_display}',
            transform=ax_img.transAxes, fontsize=8,
            horizontalalignment='right', verticalalignment='bottom',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.85)
        )

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close(fig)


def _save_field_batch_summary_png(
    rep_array, output_path, field_label, index_info, field_stats, field_histogram, item_means
):
    """
    当批量任务中多景影像关联到同一地块时，生成地块级农情专题汇总图（空间代表图 + 频数直方图与统计指标）。
    """
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    colormap = index_info.get('colormap', 'RdYlGn')
    vmin = index_info.get('vmin', -1.0)
    vmax = index_info.get('vmax', 1.0)
    unit = index_info.get('unit', '')
    index_name = index_info.get('name', 'Value')

    valid = rep_array[np.isfinite(rep_array)] if rep_array is not None else np.array([], dtype=np.float32)
    if len(valid) > 0:
        dmin, dmax = float(np.percentile(valid, 2)), float(np.percentile(valid, 98))
        vmin = max(vmin, dmin) if dmin > vmin else vmin
        vmax = min(vmax, dmax) if dmax < vmax else vmax
    if vmin >= vmax:
        vmax = vmin + 1e-6

    fig, (ax_map, ax_hist) = plt.subplots(1, 2, figsize=(13, 5.5), gridspec_kw={'width_ratios': [1.35, 1.0]})

    cmap = plt.get_cmap(colormap).copy()
    cmap.set_bad(color='#888888')
    if rep_array is not None and rep_array.size > 0:
        im = ax_map.imshow(rep_array, cmap=cmap, vmin=vmin, vmax=vmax, interpolation='nearest')
        cb = fig.colorbar(im, ax=ax_map, fraction=0.046, pad=0.04)
        cb.set_label(f'{index_name} ({unit})' if unit else index_name)
    ax_map.set_title(f'{field_label} - {index_name} 代表空间分布 (共 {len(item_means)} 景)', fontsize=12, fontweight='bold')
    ax_map.set_xlabel('Pixel X')
    ax_map.set_ylabel('Pixel Y')

    bins = field_histogram.get('bins') or []
    counts = field_histogram.get('counts') or []
    if len(bins) >= 2 and len(counts) >= 1:
        centers = [0.5 * (bins[i] + bins[i + 1]) for i in range(len(counts))]
        widths = [(bins[i + 1] - bins[i]) * 0.88 for i in range(len(counts))]
        ax_hist.bar(centers, counts, width=widths, color='#2ca25f', alpha=0.8, edgecolor='#1b7837')
        ax_hist.axvline(field_stats.get('mean', 0.0), color='#d95f02', linestyle='--', linewidth=1.6, label='均值 Mean')
        ax_hist.axvline(field_stats.get('median', 0.0), color='#1f78b4', linestyle=':', linewidth=1.6, label='中位数 Median')
        ax_hist.legend(loc='upper right', fontsize=9)

    ax_hist.set_title(f'{field_label} 像元值分布与农情统计', fontsize=12, fontweight='bold')
    ax_hist.set_xlabel(f'{index_name} ({unit})' if unit else index_name)
    ax_hist.set_ylabel('像元数 (Pixels)')
    ax_hist.grid(axis='y', linestyle='--', alpha=0.35)

    unit_suffix = f' {unit}' if unit else ''
    summary_lines = [
        f"均值 Mean: {field_stats.get('mean', 0.0):.4f}{unit_suffix}",
        f"中位数 Median: {field_stats.get('median', 0.0):.4f}{unit_suffix}",
        f"区间 P10~P90: {field_stats.get('p10', 0.0):.3f} ~ {field_stats.get('p90', 0.0):.3f}",
        f"变异系数 CV: {field_stats.get('cv', 0.0):.4f}",
    ]
    if field_stats.get('vegetation_ratio') is not None:
        summary_lines.append(f"植被占比: {field_stats['vegetation_ratio']:.1f}%")
    ax_hist.text(
        0.03, 0.96, '\n'.join(summary_lines),
        transform=ax_hist.transAxes, fontsize=9, verticalalignment='top',
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.88)
    )

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close(fig)


def _sanitize_filename_part(name):
    """将任意标识清理为安全文件名片段"""
    cleaned = re.sub(r'[<>:"/\\|?*\s]+', '_', str(name or '').strip())
    return cleaned[:64] or 'item'


def _resolve_work_items(tif_path, tif_paths, input_directory, exclude_panel_images=False):
    """
    将用户提交的输入源（tif_path / tif_paths / input_directory）统一解析为标准待处理列表。
    每个元素格式: {'id': str, 'kind': 'stacked_tif'|'orthomosaic'|'raw_capture', 'primary_path': str, 'band_paths': list[str], 'is_panel_image': bool}
    """
    work_items = []

    if input_directory:
        if not os.path.isdir(input_directory):
            raise FileNotFoundError(f'Input directory not found: {input_directory}')
        summary = inspect_dataset_path(input_directory, max_items=None)
        stacked_items = [
            it for it in summary['items']
            if it['kind'] in ('stacked_tif', 'orthomosaic')
        ]
        raw_items = [
            it for it in summary['items']
            if it['kind'] == 'raw_capture'
        ]
        chosen = stacked_items if stacked_items else raw_items
        if exclude_panel_images:
            non_panel = [it for it in chosen if not it.get('is_panel_image')]
            if non_panel:
                chosen = non_panel
        work_items.extend(chosen)

    elif tif_paths and isinstance(tif_paths, (list, tuple)) and len(tif_paths) > 0:
        for p in tif_paths:
            if not os.path.isfile(p):
                raise FileNotFoundError(f'TIF file not found: {p}')

        # 自动区分列表中的原始分波段组 (_1.._5.tif) 与独立 5 波段堆栈 TIF
        raw_groups = {}
        for p in tif_paths:
            m = _RAW_BAND_FILE_RE.match(os.path.basename(p))
            if m:
                d_key = os.path.normcase(os.path.dirname(p))
                prefix = m.group(1)
                b_num = int(m.group(2))
                gk = (d_key, prefix.lower())
                raw_groups.setdefault(gk, {'prefix': prefix, 'bands': {}})['bands'][b_num] = p

        consumed = set()
        for _, grp in sorted(raw_groups.items(), key=lambda kv: kv[0]):
            bmap = grp['bands']
            if len(bmap) == 5 and all(b in bmap for b in (1, 2, 3, 4, 5)):
                info1 = extract_tif_geo_and_exif(bmap[1])
                if info1['band_count'] == 1:
                    bps = [bmap[b] for b in (1, 2, 3, 4, 5)]
                    consumed.update(bps)
                    work_items.append({
                        'id': grp['prefix'],
                        'kind': 'raw_capture',
                        'primary_path': bmap[1],
                        'band_paths': bps,
                        'is_panel_image': bool(info1.get('is_panel_image', False)),
                    })

        for p in tif_paths:
            if p in consumed:
                continue
            info = extract_tif_geo_and_exif(p)
            if info['band_count'] != 5:
                raise ValueError(f'Expected 5-band TIF file, got {info["band_count"]} band(s): {p}')
            work_items.append({
                'id': os.path.splitext(os.path.basename(p))[0],
                'kind': 'orthomosaic' if info.get('has_georef') else 'stacked_tif',
                'primary_path': p,
                'band_paths': [p],
                'is_panel_image': bool(info.get('is_panel_image', False)),
            })

    elif tif_path:
        if not os.path.isfile(tif_path):
            raise FileNotFoundError(f'TIF file not found: {tif_path}')
        summary = inspect_dataset_path(tif_path, max_items=10)
        valid_items = [
            it for it in summary['items']
            if it['kind'] in ('stacked_tif', 'orthomosaic', 'raw_capture')
        ]
        if not valid_items:
            info = extract_tif_geo_and_exif(tif_path)
            raise ValueError(
                f'Expected a 5-band TIF file or complete 5-band capture, got {info["band_count"]} band(s)'
            )
        work_items.append(valid_items[0])

    return work_items


def _find_field_by_id(fields, target_field_id):
    """按 ID（兼容数字与字符串）查找目标地块"""
    if target_field_id is None or target_field_id == '':
        return None
    target_str = str(target_field_id)
    for f in (fields or []):
        if str(f.get('id')) == target_str:
            return f
    return None


def _match_gps_to_fields(gcj02_pt, fields, tolerance_meters=_GPS_FIELD_TOLERANCE_METERS):
    """
    基于 EXIF GPS (GCJ-02) 匹配所属地块：
    1. 若点落在地块多边形内部，全部返回（通常地块互不重叠，返回1个）；
    2. 若因轻微 GPS 漂移未严格落入内部，选择距离边界 <= tolerance_meters (35m) 的最近地块。

    Returns:
        list[tuple[dict, float]]: [(field_obj, distance_meters), ...]
    """
    if not gcj02_pt or not fields:
        return []

    inside_matches = []
    near_candidates = []

    for f in fields:
        coords = f.get('coordinates')
        if not coords:
            continue
        if point_in_polygon(gcj02_pt, coords):
            inside_matches.append((f, 0.0))
        else:
            dist = point_to_polygon_distance_meters(gcj02_pt, coords)
            if dist <= tolerance_meters:
                near_candidates.append((f, dist))

    if inside_matches:
        return inside_matches
    if near_candidates:
        near_candidates.sort(key=lambda pair: pair[1])
        return [near_candidates[0]]
    return []


def _format_field_label(field_obj):
    """构造友好的地块显示标题"""
    name = (field_obj.get('name') or '').strip()
    num = (field_obj.get('fieldNumber') or field_obj.get('field_number') or '').strip()
    if name and num and num not in name:
        return f'{name} ({num})'
    return name or num or f"地块#{field_obj.get('id')}"


def _process_analysis_job(
    job_id,
    work_items,
    analysis_mode,
    index_type,
    custom_formula,
    output_dir,
    output_basename,
    colormap_override,
    fields,
    field_match_mode,
    target_field_id,
    vegetation_threshold_override,
):
    """在后台线程中执行单景或批量多光谱/农情模型分析与地块关联任务"""

    def update_job(updates):
        with _job_lock:
            if job_id in _running_jobs:
                _running_jobs[job_id].update(updates)

    def is_cancelled():
        with _job_lock:
            job = _running_jobs.get(job_id)
            return bool(job and (job.get('status') == 'cancelled' or job.get('cancel_requested')))

    try:
        total_items = len(work_items)
        is_batch = total_items > 1

        update_job({
            'status': 'running',
            'progress': 5,
            'message': f'开始处理（共 {total_items} 景影像）' if is_batch else '加载影像波段',
            'started_at': time.time(),
        })

        os.makedirs(output_dir, exist_ok=True)

        overall_acc = _PixelStatsAccumulator()
        items_results = []
        dates_collected = []
        used_item_basenames = set()

        # 按 field_id 聚合批量地块统计
        field_aggregators = {}

        def get_or_create_field_agg(field_obj, match_method):
            fid_key = str(field_obj.get('id'))
            if fid_key not in field_aggregators:
                field_aggregators[fid_key] = {
                    'field_obj': field_obj,
                    'match_methods': [],
                    'distances': [],
                    'dates': [],
                    'acc': _PixelStatsAccumulator(),
                    'item_means': [],
                    'rep_array': None,
                    'rep_valid_pixels': -1,
                    'single_tif_path': None,
                    'single_png_path': None,
                }
            agg = field_aggregators[fid_key]
            agg['match_methods'].append(match_method)
            return agg

        final_index_info = None

        for idx, item in enumerate(work_items):
            if is_cancelled():
                update_job({'status': 'cancelled', 'message': '已取消', 'completed_at': time.time()})
                return

            primary_path = item['primary_path']
            band_paths = item.get('band_paths') or [primary_path]
            item_id = item.get('id') or os.path.splitext(os.path.basename(primary_path))[0]

            if is_batch:
                pct = 5 + int(80.0 * idx / max(1, total_items))
                update_job({
                    'progress': pct,
                    'message': f'正在分析 ({idx + 1}/{total_items}): {item_id}',
                })

            meta = extract_tif_geo_and_exif(primary_path)
            if meta.get('acquisition_date'):
                dates_collected.append(meta['acquisition_date'])

            # 1. 加载波段
            bands = _load_bands(band_paths if len(band_paths) == 5 else primary_path)
            if not is_batch:
                update_job({'progress': 30, 'message': '计算农情模型' if analysis_mode == 'agrimodel' else '计算光谱指数'})

            # 2. 计算光谱指数或农情模型
            aux_veg_mask = None
            if analysis_mode == 'agrimodel':
                result_array, index_info, aux_veg_mask = _compute_agrimodel(index_type, bands)
            else:
                result_array, index_info = _compute_index(index_type, bands, custom_formula)

            if colormap_override:
                index_info = dict(index_info)
                index_info['colormap'] = colormap_override

            final_index_info = index_info
            index_name = index_info.get('name', index_type.upper())
            unit = index_info.get('unit', '')

            # 确定有效植被阈值
            if vegetation_threshold_override is not None:
                eff_veg_thresh = float(vegetation_threshold_override)
                eff_veg_mask = None
            else:
                eff_veg_thresh = index_info.get('veg_threshold')
                eff_veg_mask = aux_veg_mask

            # 3. 确定输出文件路径并保存 TIF & PNG
            if not is_batch:
                item_out_base = output_basename
                update_job({'progress': 55, 'message': '保存结果TIF'})
            else:
                safe_stem = _sanitize_filename_part(item_id)
                cand_base = f'{output_basename}_{safe_stem}'
                if cand_base in used_item_basenames:
                    cand_base = f'{cand_base}_{idx + 1}'
                used_item_basenames.add(cand_base)
                item_out_base = cand_base

            item_tif_output = os.path.join(output_dir, f'{item_out_base}.tif')
            _save_result_tif(
                result_array,
                item_tif_output,
                source_tif_path=primary_path if meta.get('has_georef') else None,
            )

            item_stats, item_hist = compute_array_stats_and_histogram(
                result_array,
                veg_threshold=eff_veg_thresh,
                veg_mask_override=eff_veg_mask,
            )
            overall_acc.add_array(
                result_array,
                veg_threshold=eff_veg_thresh,
                veg_mask_override=eff_veg_mask,
            )

            if not is_batch:
                update_job({'progress': 75, 'message': '生成PNG预览图'})

            item_png_output = os.path.join(output_dir, f'{item_out_base}.png')
            display_src_name = item_id if item.get('kind') == 'raw_capture' else os.path.basename(primary_path)
            item_title = f'{index_name} - {display_src_name}'
            _save_result_png(result_array, item_png_output, item_title, index_info, stats_override=item_stats)

            # 4. 地块空间关联与分区统计
            matched_field_ids = []
            if fields and field_match_mode != 'none':
                if field_match_mode == 'manual':
                    target_field = _find_field_by_id(fields, target_field_id)
                    if target_field is not None:
                        fid = target_field.get('id')
                        fid_safe = _sanitize_filename_part(fid)
                        field_label = _format_field_label(target_field)
                        masked = None
                        if meta.get('has_georef') and meta.get('geotransform') and target_field.get('coordinates'):
                            masked = mask_geotiff_by_field_polygon(
                                result_array,
                                meta['geotransform'],
                                meta.get('projection_info'),
                                target_field.get('coordinates'),
                            )

                        if masked is not None:
                            matched_field_ids.append(fid)
                            r0, r1, c0, c1 = masked['crop_bbox']
                            sub_veg_mask = None
                            if eff_veg_mask is not None:
                                sub_veg_mask = (eff_veg_mask & (masked['mask'] > 0))[r0:r1, c0:c1]

                            agg = get_or_create_field_agg(target_field, 'geotiff_mask')
                            agg['acc'].add_array(
                                masked['cropped_array'],
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=sub_veg_mask,
                            )
                            agg['distances'].append(0.0)
                            if meta.get('acquisition_date'):
                                agg['dates'].append(meta['acquisition_date'])

                            f_stats, _ = compute_array_stats_and_histogram(
                                masked['cropped_array'],
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=sub_veg_mask,
                            )
                            agg['item_means'].append(f_stats['mean'])
                            if masked['valid_pixels'] > agg['rep_valid_pixels']:
                                agg['rep_array'] = masked['cropped_array']
                                agg['rep_valid_pixels'] = masked['valid_pixels']

                            if not is_batch:
                                f_tif = os.path.join(output_dir, f'{output_basename}_field_{fid_safe}.tif')
                                f_png = os.path.join(output_dir, f'{output_basename}_field_{fid_safe}.png')
                                _save_result_tif(
                                    masked['cropped_array'],
                                    f_tif,
                                    source_tif_path=primary_path,
                                    override_geotransform=masked['cropped_geotransform'],
                                )
                                _save_result_png(
                                    masked['cropped_array'],
                                    f_png,
                                    f'{index_name} - {field_label}',
                                    index_info,
                                    stats_override=f_stats,
                                )
                                agg['single_tif_path'] = f_tif
                                agg['single_png_path'] = f_png
                        else:
                            # 无地理参考或未与指定地块相交时，手动绑定整幅统计与预览
                            matched_field_ids.append(fid)
                            agg = get_or_create_field_agg(target_field, 'manual')
                            agg['acc'].add_array(
                                result_array,
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=eff_veg_mask,
                            )
                            if meta.get('acquisition_date'):
                                agg['dates'].append(meta['acquisition_date'])
                            agg['item_means'].append(item_stats['mean'])
                            if item_stats['valid_pixels'] > agg['rep_valid_pixels']:
                                agg['rep_array'] = result_array
                                agg['rep_valid_pixels'] = item_stats['valid_pixels']
                            agg['single_tif_path'] = item_tif_output
                            agg['single_png_path'] = item_png_output

                elif field_match_mode == 'auto':
                    matched_this_item = False

                    # (1) 优先尝试 GeoTIFF 地理多边形掩膜裁剪
                    if meta.get('has_georef') and meta.get('geotransform'):
                        for f_obj in fields:
                            if not f_obj.get('coordinates'):
                                continue
                            masked = mask_geotiff_by_field_polygon(
                                result_array,
                                meta['geotransform'],
                                meta.get('projection_info'),
                                f_obj.get('coordinates'),
                            )
                            if masked is None:
                                continue

                            matched_this_item = True
                            fid = f_obj.get('id')
                            fid_safe = _sanitize_filename_part(fid)
                            field_label = _format_field_label(f_obj)
                            matched_field_ids.append(fid)

                            r0, r1, c0, c1 = masked['crop_bbox']
                            sub_veg_mask = None
                            if eff_veg_mask is not None:
                                sub_veg_mask = (eff_veg_mask & (masked['mask'] > 0))[r0:r1, c0:c1]

                            agg = get_or_create_field_agg(f_obj, 'geotiff_mask')
                            agg['acc'].add_array(
                                masked['cropped_array'],
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=sub_veg_mask,
                            )
                            agg['distances'].append(0.0)
                            if meta.get('acquisition_date'):
                                agg['dates'].append(meta['acquisition_date'])

                            f_stats, _ = compute_array_stats_and_histogram(
                                masked['cropped_array'],
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=sub_veg_mask,
                            )
                            agg['item_means'].append(f_stats['mean'])
                            if masked['valid_pixels'] > agg['rep_valid_pixels']:
                                agg['rep_array'] = masked['cropped_array']
                                agg['rep_valid_pixels'] = masked['valid_pixels']

                            f_tif = os.path.join(output_dir, f'{item_out_base}_field_{fid_safe}.tif')
                            f_png = os.path.join(output_dir, f'{item_out_base}_field_{fid_safe}.png')
                            _save_result_tif(
                                masked['cropped_array'],
                                f_tif,
                                source_tif_path=primary_path,
                                override_geotransform=masked['cropped_geotransform'],
                            )
                            _save_result_png(
                                masked['cropped_array'],
                                f_png,
                                f'{index_name} - {field_label}',
                                index_info,
                                stats_override=f_stats,
                            )
                            agg['single_tif_path'] = f_tif
                            agg['single_png_path'] = f_png

                    # (2) 回退使用 EXIF GPS 点落入多边形（或 <=35m 边界容差）匹配
                    if not matched_this_item and meta.get('gcj02'):
                        gps_matches = _match_gps_to_fields(meta['gcj02'], fields)
                        for f_obj, dist_m in gps_matches:
                            matched_this_item = True
                            fid = f_obj.get('id')
                            matched_field_ids.append(fid)
                            agg = get_or_create_field_agg(f_obj, 'exif_gps')
                            agg['acc'].add_array(
                                result_array,
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=eff_veg_mask,
                            )
                            agg['distances'].append(round(float(dist_m), 2))
                            if meta.get('acquisition_date'):
                                agg['dates'].append(meta['acquisition_date'])
                            agg['item_means'].append(item_stats['mean'])
                            if item_stats['valid_pixels'] > agg['rep_valid_pixels']:
                                agg['rep_array'] = result_array
                                agg['rep_valid_pixels'] = item_stats['valid_pixels']
                            agg['single_tif_path'] = item_tif_output
                            agg['single_png_path'] = item_png_output

                    # (3) 兜底：若同时提供了 target_field_id 则手动绑定
                    if not matched_this_item and target_field_id is not None and target_field_id != '':
                        target_field = _find_field_by_id(fields, target_field_id)
                        if target_field is not None:
                            fid = target_field.get('id')
                            matched_field_ids.append(fid)
                            agg = get_or_create_field_agg(target_field, 'manual')
                            agg['acc'].add_array(
                                result_array,
                                veg_threshold=eff_veg_thresh,
                                veg_mask_override=eff_veg_mask,
                            )
                            if meta.get('acquisition_date'):
                                agg['dates'].append(meta['acquisition_date'])
                            agg['item_means'].append(item_stats['mean'])
                            if item_stats['valid_pixels'] > agg['rep_valid_pixels']:
                                agg['rep_array'] = result_array
                                agg['rep_valid_pixels'] = item_stats['valid_pixels']
                            agg['single_tif_path'] = item_tif_output
                            agg['single_png_path'] = item_png_output

            items_results.append({
                'id': item_id,
                'kind': item.get('kind', 'stacked_tif'),
                'is_panel_image': bool(item.get('is_panel_image') or meta.get('is_panel_image')),
                'source_path': primary_path,
                'tif_path': item_tif_output,
                'png_path': item_png_output,
                'timestamp': meta.get('timestamp'),
                'acquisition_date': meta.get('acquisition_date'),
                'wgs84': meta.get('wgs84'),
                'gcj02': meta.get('gcj02'),
                'has_georef': bool(meta.get('has_georef', False)),
                'stats': item_stats,
                'matched_field_ids': matched_field_ids,
            })

        update_job({'progress': 92, 'message': '汇总统计与地块农情结果'})

        overall_stats, overall_histogram = overall_acc.finalize()
        index_name = final_index_info.get('name', index_type.upper()) if final_index_info else index_type.upper()
        unit = final_index_info.get('unit', '') if final_index_info else ''
        formula_display = final_index_info.get('formula_display', '') if final_index_info else ''

        # 选择顶层代表性预览图与 TIF（优先非定标板且有效像元最多的影像，保证现有单图 UI 预览 100% 兼容）
        rep_item = items_results[0]
        non_panel_items = [it for it in items_results if not it.get('is_panel_image')]
        candidates = non_panel_items if non_panel_items else items_results
        rep_item = max(candidates, key=lambda it: it['stats'].get('valid_pixels', 0))

        # 汇总地块级结果
        field_results = []
        for _, agg in field_aggregators.items():
            f_obj = agg['field_obj']
            fid = f_obj.get('id')
            fid_safe = _sanitize_filename_part(fid)
            field_label = _format_field_label(f_obj)
            f_stats, f_hist = agg['acc'].finalize()
            capture_count = len(agg['item_means'])

            # 选择主导匹配方式优先级：geotiff_mask > exif_gps > manual
            methods_set = set(agg['match_methods'])
            if 'geotiff_mask' in methods_set:
                dom_method = 'geotiff_mask'
            elif 'exif_gps' in methods_set:
                dom_method = 'exif_gps'
            else:
                dom_method = 'manual'

            f_tif_path = agg['single_tif_path']
            f_png_path = agg['single_png_path']

            # 当多景影像映射到同一地块时，生成干净的地块汇总 PNG
            if capture_count > 1 and final_index_info is not None:
                summary_png = os.path.join(output_dir, f'{output_basename}_field_{fid_safe}_summary.png')
                _save_field_batch_summary_png(
                    agg['rep_array'],
                    summary_png,
                    field_label,
                    final_index_info,
                    f_stats,
                    f_hist,
                    agg['item_means'],
                )
                f_png_path = summary_png

            f_acq_date = sorted(agg['dates'])[0] if agg['dates'] else (sorted(dates_collected)[0] if dates_collected else None)
            min_dist = min(agg['distances']) if agg['distances'] else None

            field_results.append({
                'field_id': fid,
                'field_name': f_obj.get('name') or '',
                'field_number': f_obj.get('fieldNumber') or f_obj.get('field_number') or '',
                'match_method': dom_method,
                'capture_count': capture_count,
                'sample_count': capture_count,
                'acquisition_date': f_acq_date,
                'index_type': index_type,
                'index_name': index_name,
                'analysis_mode': analysis_mode,
                'unit': unit,
                'tif_path': f_tif_path,
                'png_path': f_png_path,
                'stats': f_stats,
                'histogram': f_hist,
                'distance_meters': min_dist,
            })

        overall_acq_date = sorted(dates_collected)[0] if dates_collected else None

        update_job({
            'status': 'completed',
            'progress': 100,
            'message': '处理完成',
            'completed_at': time.time(),
            'result': {
                'tif_path': rep_item['tif_path'],
                'png_path': rep_item['png_path'],
                'analysis_mode': analysis_mode,
                'index_type': index_type,
                'index_name': index_name,
                'unit': unit,
                'formula_display': formula_display,
                'acquisition_date': overall_acq_date,
                'is_batch': is_batch,
                'batch_count': len(items_results),
                'item_count': total_items,
                'processed_count': len(items_results),
                'stats': overall_stats,
                'histogram': overall_histogram,
                'field_results': field_results,
                'items': items_results,
            },
        })

    except Exception as e:
        logger.exception(f'Analysis job {job_id} failed')
        update_job({
            'status': 'failed',
            'progress': 100,
            'message': '处理失败',
            'error_message': str(e),
            'completed_at': time.time(),
        })


@analysis_bp.route('/presets', methods=['GET'])
def get_presets():
    """获取所有预设光谱指数与本地农情反演模型元数据"""
    return jsonify({
        'success': True,
        'presets': PRESET_INDICES,
        'agri_models': AGRI_MODELS,
    })


@analysis_bp.route('/inspect-dataset', methods=['POST'])
def inspect_dataset():
    """
    扫描单张 TIF 或数据集目录，提取波段形式、采集时间、相机型号、GPS 与 GeoTIFF 范围
    """
    try:
        data = request.get_json(silent=True) or {}
        target_path = (data.get('path') or data.get('target_path') or '').strip()
        if not target_path:
            return jsonify({'success': False, 'error': 'Missing path'}), 400
        if not os.path.exists(target_path):
            return jsonify({'success': False, 'error': f'Path not found: {target_path}'}), 400

        summary = inspect_dataset_path(target_path, max_items=500)
        return jsonify({'success': True, **summary})
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        logger.exception('Error in inspect_dataset')
        return jsonify({'success': False, 'error': str(e)}), 500


@analysis_bp.route('/submit', methods=['POST'])
def submit_job():
    """
    提交光谱指数分析或农情反演模型任务（异步，100% 兼容旧版单文件请求，同时支持多文件/目录批量与地块空间关联）
    """
    try:
        data = request.get_json(silent=True) or {}

        tif_path = (data.get('tif_path') or '').strip()
        tif_paths = data.get('tif_paths')
        input_directory = (data.get('input_directory') or '').strip()

        has_tif_paths = isinstance(tif_paths, (list, tuple)) and len(tif_paths) > 0
        if not tif_path and not has_tif_paths and not input_directory:
            return jsonify({'success': False, 'error': 'Missing tif_path, tif_paths, or input_directory'}), 400

        raw_index_type = (data.get('index_type') or '').strip().lower()
        if not raw_index_type:
            return jsonify({'success': False, 'error': 'Missing index_type'}), 400

        output_dir = (data.get('output_dir') or '').strip()
        if not output_dir:
            return jsonify({'success': False, 'error': 'Missing output_dir'}), 400

        # 自动识别或校验 analysis_mode
        req_mode = (data.get('analysis_mode') or '').strip().lower()
        if raw_index_type in AGRI_MODELS:
            analysis_mode = 'agrimodel'
        elif req_mode in ('spectral', 'agrimodel'):
            analysis_mode = req_mode
        else:
            analysis_mode = 'spectral'

        valid_spectral = list(PRESET_INDICES.keys()) + ['custom']
        if analysis_mode == 'agrimodel':
            if raw_index_type not in AGRI_MODELS:
                return jsonify({'success': False, 'error': f'Unknown agricultural model: {raw_index_type}'}), 400
        else:
            if raw_index_type not in valid_spectral:
                return jsonify({'success': False, 'error': f'Unknown index type: {raw_index_type}'}), 400

        custom_formula = (data.get('custom_formula') or '').strip()
        if raw_index_type == 'custom' and not custom_formula:
            return jsonify({'success': False, 'error': 'custom_formula is required for custom index'}), 400

        output_basename = (data.get('output_basename') or '').strip() or f'{raw_index_type}_{int(time.time())}'
        colormap_override = (data.get('colormap') or '').strip()

        fields = data.get('fields') if isinstance(data.get('fields'), list) else []
        target_field_id = data.get('target_field_id')
        raw_match_mode = (data.get('field_match_mode') or '').strip().lower()
        if raw_match_mode in ('auto', 'manual', 'none'):
            field_match_mode = raw_match_mode
        elif fields:
            field_match_mode = 'auto'
        else:
            field_match_mode = 'none'

        veg_thresh_raw = data.get('vegetation_threshold')
        vegetation_threshold_override = None
        if veg_thresh_raw is not None and veg_thresh_raw != '':
            try:
                vegetation_threshold_override = float(veg_thresh_raw)
            except (TypeError, ValueError):
                return jsonify({'success': False, 'error': f'Invalid vegetation_threshold: {veg_thresh_raw}'}), 400

        exclude_panel_images = bool(data.get('exclude_panel_images', False))

        try:
            work_items = _resolve_work_items(
                tif_path=tif_path,
                tif_paths=tif_paths if has_tif_paths else None,
                input_directory=input_directory,
                exclude_panel_images=exclude_panel_images,
            )
        except (FileNotFoundError, ValueError) as e:
            return jsonify({'success': False, 'error': str(e)}), 400

        if not work_items:
            return jsonify({
                'success': False,
                'error': 'No valid 5-band TIF files or complete 5-band raw captures found in input',
            }), 400

        job_id = str(uuid.uuid4())
        job_info = {
            'id': job_id,
            'status': 'pending',
            'progress': 0,
            'message': '排队等待',
            'result': None,
            'error_message': None,
            'cancel_requested': False,
            'started_at': None,
            'completed_at': None,
            'created_at': time.time(),
        }

        with _job_lock:
            _running_jobs[job_id] = job_info

        thread = threading.Thread(
            target=_process_analysis_job,
            args=(
                job_id,
                work_items,
                analysis_mode,
                raw_index_type,
                custom_formula,
                output_dir,
                output_basename,
                colormap_override,
                fields,
                field_match_mode,
                target_field_id,
                vegetation_threshold_override,
            ),
            daemon=True,
        )
        thread.start()

        return jsonify({
            'success': True,
            'job_id': job_id,
            'status': 'pending',
            'item_count': len(work_items),
        })

    except Exception as e:
        logger.exception('Error in submit_job')
        return jsonify({'success': False, 'error': str(e)}), 500


@analysis_bp.route('/status/<job_id>', methods=['GET'])
def get_job_status(job_id):
    """获取分析任务状态"""
    with _job_lock:
        job = _running_jobs.get(job_id)
        if not job:
            return jsonify({'success': False, 'error': 'Job not found'}), 404
        snapshot = dict(job)
        snapshot.pop('cancel_requested', None)

    return jsonify({'success': True, **snapshot})


@analysis_bp.route('/cancel/<job_id>', methods=['POST'])
def cancel_job(job_id):
    """取消分析任务（排队中立即取消，运行中批量任务在下一景前安全中断）"""
    with _job_lock:
        job = _running_jobs.get(job_id)
        if not job:
            return jsonify({'success': False, 'error': 'Job not found'}), 404
        if job['status'] == 'pending':
            job['status'] = 'cancelled'
            job['message'] = '已取消'
            job['completed_at'] = time.time()
        elif job['status'] == 'running':
            job['cancel_requested'] = True

    return jsonify({'success': True, 'message': 'Cancel requested'})
