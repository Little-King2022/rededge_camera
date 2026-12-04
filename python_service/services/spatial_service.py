"""
空间地理与数据集元数据解析服务
提供 WGS84<->GCJ02 坐标转换、TIF/EXIF/GeoTIFF 快速头解析、
数据集目录扫描、多边形射线法/距离匹配及栅格掩膜分区统计功能。
"""
import os
import re
import math
import shutil
import logging
import warnings
import datetime
from collections import Counter
import xml.etree.ElementTree as ET

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Krasovsky 1940 椭球参数 (GCJ-02 标准)
_PI = math.pi
_AXIS = 6378245.0
_EE = 0.00669342162296594323

_RAW_BAND_PATTERN = re.compile(r'^(.+?)_([1-5])\.(tif|tiff)$', re.IGNORECASE)
_FILENAME_DATE_PATTERN = re.compile(
    r'(?<!\d)(20\d{2})[-_]?([01]\d)[-_]?([0-3]\d)(?:[-_T]?([0-2]\d)([0-5]\d)([0-5]\d))?(?!\d)'
)


def _out_of_china(lng, lat):
    """判断经纬度是否位于中国境外（境外不做 GCJ-02 偏移）"""
    return not (72.004 <= lng <= 137.8347 and 0.8293 <= lat <= 55.8271)


def _transform_lat(x, y):
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * _PI) + 20.0 * math.sin(2.0 * x * _PI)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * _PI) + 40.0 * math.sin(y / 3.0 * _PI)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * _PI) + 320.0 * math.sin(y * _PI / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lng(x, y):
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * _PI) + 20.0 * math.sin(2.0 * x * _PI)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * _PI) + 40.0 * math.sin(x / 3.0 * _PI)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * _PI) + 300.0 * math.sin(x / 30.0 * _PI)) * 2.0 / 3.0
    return ret


def wgs84_to_gcj02(lng, lat):
    """
    WGS84 经纬度转 GCJ-02（高德/火星坐标系）。
    若位于中国境外则原样返回。

    Returns:
        tuple[float, float]: (gcj_lng, gcj_lat)
    """
    lng = float(lng)
    lat = float(lat)
    if _out_of_china(lng, lat):
        return (lng, lat)

    dlat = _transform_lat(lng - 105.0, lat - 35.0)
    dlng = _transform_lng(lng - 105.0, lat - 35.0)
    radlat = lat / 180.0 * _PI
    magic = math.sin(radlat)
    magic = 1.0 - _EE * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_AXIS * (1.0 - _EE)) / (magic * sqrtmagic) * _PI)
    dlng = (dlng * 180.0) / (_AXIS / sqrtmagic * math.cos(radlat) * _PI)
    return (lng + dlng, lat + dlat)


def gcj02_to_wgs84(lng, lat):
    """
    GCJ-02（高德/火星坐标系）精确反算 WGS84 经纬度（不动点迭代法，精度 < 1e-10 度）。
    若位于中国境外则原样返回。

    Returns:
        tuple[float, float]: (wgs_lng, wgs_lat)
    """
    lng = float(lng)
    lat = float(lat)
    if _out_of_china(lng, lat):
        return (lng, lat)

    wgs_lng, wgs_lat = lng, lat
    for _ in range(6):
        est_lng, est_lat = wgs84_to_gcj02(wgs_lng, wgs_lat)
        dlng = est_lng - lng
        dlat = est_lat - lat
        wgs_lng -= dlng
        wgs_lat -= dlat
        if abs(dlng) < 1e-11 and abs(dlat) < 1e-11:
            break
    return (wgs_lng, wgs_lat)


def _clean_str(val):
    """将标签值安全清理为字符串"""
    if val is None:
        return ''
    if isinstance(val, bytes):
        val = val.decode('utf-8', errors='ignore')
    return str(val).replace('\x00', '').strip()


def _rational_to_float(val):
    """将 EXIF 有理数（IFDRational、(num, den) 或数值）转换为 float"""
    if val is None:
        return None
    if isinstance(val, (int, float, np.number)):
        return float(val)
    if hasattr(val, 'numerator') and hasattr(val, 'denominator'):
        den = float(val.denominator)
        return float(val.numerator) / den if abs(den) > 1e-15 else 0.0
    if isinstance(val, (tuple, list)) and len(val) == 2:
        num, den = float(val[0]), float(val[1])
        return num / den if abs(den) > 1e-15 else 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _dms_to_decimal(dms_val, ref=''):
    """
    解析 EXIF GPS 坐标值为十进制度。
    兼容：
    - tifffile 6元组: (d_num, d_den, m_num, m_den, s_num, s_den)
    - PIL / 3元组: (deg, min, sec) 或 ((d_num, d_den), (m_num, m_den), (s_num, s_den))
    - 字符串或十进制浮点数
    """
    if dms_val is None:
        return None

    deg = None
    if isinstance(dms_val, (int, float, np.number)):
        deg = float(dms_val)
    elif isinstance(dms_val, (tuple, list)):
        if len(dms_val) == 6 and all(isinstance(x, (int, float, np.number)) for x in dms_val):
            d = float(dms_val[0]) / float(dms_val[1]) if float(dms_val[1]) != 0 else 0.0
            m = float(dms_val[2]) / float(dms_val[3]) if float(dms_val[3]) != 0 else 0.0
            s = float(dms_val[4]) / float(dms_val[5]) if float(dms_val[5]) != 0 else 0.0
            deg = d + m / 60.0 + s / 3600.0
        elif len(dms_val) == 3:
            d = _rational_to_float(dms_val[0])
            m = _rational_to_float(dms_val[1])
            s = _rational_to_float(dms_val[2])
            if d is not None and m is not None and s is not None:
                deg = d + m / 60.0 + s / 3600.0
        elif len(dms_val) == 2:
            deg = _rational_to_float(dms_val)
    elif isinstance(dms_val, (str, bytes)):
        text = _clean_str(dms_val)
        if not text:
            return None
        # 支持 XMP 格式如 "47,42.2168N" 或 "-122.1414"
        if text[-1].upper() in ('N', 'S', 'E', 'W') and not ref:
            ref = text[-1].upper()
            text = text[:-1].strip()
        parts = [p.strip() for p in re.split(r'[,;\s]+', text) if p.strip()]
        try:
            if len(parts) == 1:
                deg = float(parts[0])
            elif len(parts) == 2:
                deg = float(parts[0]) + float(parts[1]) / 60.0
            elif len(parts) >= 3:
                deg = float(parts[0]) + float(parts[1]) / 60.0 + float(parts[2]) / 3600.0
        except ValueError:
            return None

    if deg is None or not math.isfinite(deg):
        return None

    ref_clean = _clean_str(ref).upper()
    if ref_clean.startswith(('S', 'W')) and deg > 0:
        deg = -deg
    return deg


def _parse_datetime_string(raw_dt):
    """
    将 EXIF/ISO 日期字符串标准化为 (iso_timestamp, yyyy_mm_dd)
    """
    text = _clean_str(raw_dt)
    if not text:
        return None, None

    # EXIF 标准格式: "2022:04:06 18:50:25"
    m = re.match(
        r'^(\d{4})[:\-/](\d{2})[:\-/](\d{2})(?:[T\s]+(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+\-]\d{2}:?\d{2})?)?',
        text
    )
    if m:
        yyyy, mm, dd = m.group(1), m.group(2), m.group(3)
        date_str = f'{yyyy}-{mm}-{dd}'
        if m.group(4) is not None:
            iso_str = f'{date_str}T{m.group(4)}:{m.group(5)}:{m.group(6)}'
        else:
            iso_str = f'{date_str}T00:00:00'
        return iso_str, date_str

    try:
        dt = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
        return dt.isoformat(), dt.strftime('%Y-%m-%d')
    except ValueError:
        return None, None


def _parse_date_from_filename(tif_path):
    """从文件名解析日期（如 aligned_20260128_100908_Riiwya.tif）"""
    stem = os.path.splitext(os.path.basename(tif_path))[0]
    m = _FILENAME_DATE_PATTERN.search(stem)
    if not m:
        return None, None
    yyyy, mm, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mm <= 12 and 1 <= dd <= 31):
        return None, None
    date_str = f'{yyyy:04d}-{mm:02d}-{dd:02d}'
    if m.group(4) is not None:
        hh, mi, ss = int(m.group(4)), int(m.group(5)), int(m.group(6))
        if 0 <= hh <= 23 and 0 <= mi <= 59 and 0 <= ss <= 59:
            return f'{date_str}T{hh:02d}:{mi:02d}:{ss:02d}', date_str
    return f'{date_str}T00:00:00', date_str


def _parse_gdal_metadata_xml(xml_str):
    """解析 TIFF Tag 42112 (GDAL_METADATA) 中的数据集标签与波段描述"""
    meta = {}
    band_descs = {}
    if not xml_str:
        return meta, band_descs
    try:
        root = ET.fromstring(xml_str)
        for item in root.findall('.//Item'):
            name = item.attrib.get('name', '')
            sample = item.attrib.get('sample')
            role = item.attrib.get('role', '')
            val = (item.text or '').strip()
            if sample is not None and (role == 'description' or name.upper() == 'DESCRIPTION'):
                try:
                    band_descs[int(sample)] = val
                except ValueError:
                    pass
            elif sample is None and name:
                meta[name] = val
    except Exception:
        pass
    return meta, band_descs


def _parse_geokey_directory(geokey_values):
    """
    解析 GeoTIFF GeoKeyDirectoryTag (34735)
    Returns:
        dict: {'is_geographic': bool | None, 'epsg': int | None, 'model_type': int | None}
    """
    info = {'is_geographic': None, 'epsg': None, 'model_type': None}
    if not geokey_values or len(geokey_values) < 4:
        return info
    try:
        num_keys = int(geokey_values[3])
        idx = 4
        geo_epsg = None
        proj_epsg = None
        for _ in range(num_keys):
            if idx + 4 > len(geokey_values):
                break
            key_id = int(geokey_values[idx])
            tiff_tag_loc = int(geokey_values[idx + 1])
            value_offset = int(geokey_values[idx + 3])
            idx += 4

            if tiff_tag_loc != 0:
                continue
            if key_id == 1024:  # GTModelTypeGeoKey: 1=Projected, 2=Geographic, 3=Geocentric
                info['model_type'] = value_offset
                if value_offset == 2:
                    info['is_geographic'] = True
                elif value_offset == 1:
                    info['is_geographic'] = False
            elif key_id == 2048 and 1000 <= value_offset <= 32766:  # GeographicTypeGeoKey
                geo_epsg = value_offset
            elif key_id == 3072 and 1000 <= value_offset <= 32766:  # ProjectedCSTypeGeoKey
                proj_epsg = value_offset

        if proj_epsg:
            info['epsg'] = proj_epsg
            info['is_geographic'] = False
        elif geo_epsg:
            info['epsg'] = geo_epsg
            if info['is_geographic'] is None:
                info['is_geographic'] = True
    except Exception:
        pass
    return info


def _is_valid_geotransform(gt, has_crs=False):
    """判断 GeoTransform 是否为真实地理参考（排除默认恒等矩阵）"""
    if gt is None or len(gt) != 6:
        return False
    gt = tuple(float(v) for v in gt)
    if not all(math.isfinite(v) for v in gt):
        return False
    # 检查行列分辨率不能全为0
    det = gt[1] * gt[5] - gt[2] * gt[4]
    if abs(det) < 1e-24:
        return False
    # 排除未配准默认恒等矩阵 (0, 1, 0, 0, 0, 1) 或 (0, 1, 0, 0, 0, -1)
    if (
        abs(gt[0]) < 1e-9
        and abs(gt[1] - 1.0) < 1e-9
        and abs(gt[2]) < 1e-9
        and abs(gt[3]) < 1e-9
        and abs(gt[4]) < 1e-9
        and abs(abs(gt[5]) - 1.0) < 1e-9
        and not has_crs
    ):
        return False
    return True


def _transform_points_to_wgs84(xs, ys, projection_info):
    """
    将栅格坐标系下的点列表 (xs, ys) 转换为 WGS84 (lngs, lats)。
    支持地理坐标系直通，以及 osgeo.osr / pyproj / rasterio.warp 投影转换。
    """
    if not xs:
        return [], []

    proj = projection_info or {}
    is_geo = proj.get('is_geographic')
    epsg = proj.get('epsg')
    wkt = proj.get('wkt') or ''
    crs_str = f'EPSG:{epsg}' if epsg else wkt

    # 若明确为地理坐标系，或无投影定义且坐标在合理经纬度范围内
    in_lonlat_bounds = all(-180.0 <= x <= 180.0 and -90.0 <= y <= 90.0 for x, y in zip(xs, ys))
    if is_geo is True or (is_geo is None and not wkt and not epsg and in_lonlat_bounds):
        return [float(x) for x in xs], [float(y) for y in ys]

    if epsg in (4326, 4490):
        return [float(x) for x in xs], [float(y) for y in ys]

    # 1. 尝试 osgeo.osr
    try:
        from osgeo import osr
        src_srs = osr.SpatialReference()
        loaded = False
        if wkt:
            loaded = (src_srs.ImportFromWkt(wkt) == 0)
        if not loaded and epsg:
            loaded = (src_srs.ImportFromEPSG(int(epsg)) == 0)
        if loaded:
            if src_srs.IsGeographic():
                return [float(x) for x in xs], [float(y) for y in ys]
            dst_srs = osr.SpatialReference()
            dst_srs.ImportFromEPSG(4326)
            if hasattr(osr, 'OAMS_TRADITIONAL_GIS_ORDER'):
                src_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
                dst_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
            ct = osr.CoordinateTransformation(src_srs, dst_srs)
            out_lngs, out_lats = [], []
            for x, y in zip(xs, ys):
                tx, ty, _ = ct.TransformPoint(float(x), float(y))
                out_lngs.append(float(tx))
                out_lats.append(float(ty))
            return out_lngs, out_lats
    except Exception:
        pass

    # 2. 尝试 pyproj
    if crs_str:
        try:
            from pyproj import Transformer
            transformer = Transformer.from_crs(crs_str, 'EPSG:4326', always_xy=True)
            out_lngs, out_lats = transformer.transform(xs, ys)
            return [float(x) for x in out_lngs], [float(y) for y in out_lats]
        except Exception:
            pass

    # 3. 尝试 rasterio.warp
    if crs_str or proj.get('rasterio_crs'):
        try:
            from rasterio.warp import transform as rio_transform
            src_crs = proj.get('rasterio_crs') or crs_str
            out_lngs, out_lats = rio_transform(src_crs, 'EPSG:4326', list(xs), list(ys))
            return [float(x) for x in out_lngs], [float(y) for y in out_lats]
        except Exception:
            pass

    # 回退：若值本身就在经纬度范围内则直接返回
    if in_lonlat_bounds:
        return [float(x) for x in xs], [float(y) for y in ys]
    return None, None


def _transform_wgs84_to_raster_crs(lngs, lats, projection_info):
    """
    将 WGS84 (lngs, lats) 转换为目标栅格坐标系 (xs, ys)。
    """
    if not lngs:
        return [], []

    proj = projection_info or {}
    is_geo = proj.get('is_geographic')
    epsg = proj.get('epsg')
    wkt = proj.get('wkt') or ''
    crs_str = f'EPSG:{epsg}' if epsg else wkt

    if is_geo is True or epsg in (4326, 4490) or (is_geo is None and not wkt and not epsg):
        return [float(x) for x in lngs], [float(y) for y in lats]

    # 1. 尝试 osgeo.osr
    try:
        from osgeo import osr
        dst_srs = osr.SpatialReference()
        loaded = False
        if wkt:
            loaded = (dst_srs.ImportFromWkt(wkt) == 0)
        if not loaded and epsg:
            loaded = (dst_srs.ImportFromEPSG(int(epsg)) == 0)
        if loaded:
            if dst_srs.IsGeographic():
                return [float(x) for x in lngs], [float(y) for y in lats]
            src_srs = osr.SpatialReference()
            src_srs.ImportFromEPSG(4326)
            if hasattr(osr, 'OAMS_TRADITIONAL_GIS_ORDER'):
                src_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
                dst_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
            ct = osr.CoordinateTransformation(src_srs, dst_srs)
            out_xs, out_ys = [], []
            for lng, lat in zip(lngs, lats):
                tx, ty, _ = ct.TransformPoint(float(lng), float(lat))
                out_xs.append(float(tx))
                out_ys.append(float(ty))
            return out_xs, out_ys
    except Exception:
        pass

    # 2. 尝试 pyproj
    if crs_str:
        try:
            from pyproj import Transformer
            transformer = Transformer.from_crs('EPSG:4326', crs_str, always_xy=True)
            out_xs, out_ys = transformer.transform(lngs, lats)
            return [float(x) for x in out_xs], [float(y) for y in out_ys]
        except Exception:
            pass

    # 3. 尝试 rasterio.warp
    if crs_str or proj.get('rasterio_crs'):
        try:
            from rasterio.warp import transform as rio_transform
            dst_crs = proj.get('rasterio_crs') or crs_str
            out_xs, out_ys = rio_transform('EPSG:4326', dst_crs, list(lngs), list(lats))
            return [float(x) for x in out_xs], [float(y) for y in out_ys]
        except Exception:
            pass

    return None, None


def extract_tif_geo_and_exif(tif_path):
    """
    快速读取 TIF/GeoTIFF 头部、EXIF GPS/时间戳与地理参考边界（不读取全量像素）。
    严格保证在缺少 osgeo.gdal 或 exiftool 二进制的环境中也能正常运行。

    Returns:
        dict: 包含波段尺寸、相机型号、时间戳、WGS84/GCJ02 坐标、GeoTransform、角点范围等元数据
    """
    if not os.path.isfile(tif_path):
        raise FileNotFoundError(f'TIF file not found: {tif_path}')

    band_count = 0
    width = 0
    height = 0
    dtype_name = 'unknown'
    band_descriptions = []
    dataset_meta = {}
    geotransform = None
    projection_info = {
        'wkt': None,
        'epsg': None,
        'is_geographic': None,
        'rasterio_crs': None,
    }

    header_loaded = False

    # 1. 优先尝试 GDAL 读取地理参考与基础头信息
    try:
        from osgeo import gdal, osr
        ds = gdal.Open(tif_path, gdal.GA_ReadOnly)
        if ds is not None:
            try:
                band_count = int(ds.RasterCount)
                width = int(ds.RasterXSize)
                height = int(ds.RasterYSize)
                dataset_meta = dict(ds.GetMetadata() or {})
                if band_count > 0:
                    b1 = ds.GetRasterBand(1)
                    dtype_name = gdal.GetDataTypeName(b1.DataType) or 'unknown'
                    band_descriptions = [
                        ds.GetRasterBand(i + 1).GetDescription() or ''
                        for i in range(band_count)
                    ]
                wkt = ds.GetProjection() or ''
                if wkt:
                    projection_info['wkt'] = wkt
                    try:
                        srs = osr.SpatialReference()
                        if srs.ImportFromWkt(wkt) == 0:
                            projection_info['is_geographic'] = bool(srs.IsGeographic())
                            auth_code = srs.GetAuthorityCode(None)
                            if auth_code:
                                projection_info['epsg'] = int(auth_code)
                    except Exception:
                        pass
                gt = ds.GetGeoTransform(can_return_null=True)
                if _is_valid_geotransform(gt, has_crs=bool(wkt)):
                    geotransform = tuple(float(v) for v in gt)
                header_loaded = True
            finally:
                ds = None
    except ImportError:
        pass
    except Exception as e:
        logger.debug(f'GDAL header inspect skipped for {tif_path}: {e}')

    # 2. 回退尝试 rasterio 读取地理参考与基础头信息
    if not header_loaded:
        try:
            import rasterio
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                with rasterio.open(tif_path) as src:
                    band_count = int(src.count)
                    width = int(src.width)
                    height = int(src.height)
                    dtype_name = str(src.dtypes[0]) if src.dtypes else 'unknown'
                    dataset_meta = dict(src.tags() or {})
                    band_descriptions = [d or '' for d in (src.descriptions or [])]
                    if src.crs:
                        projection_info['rasterio_crs'] = src.crs
                        try:
                            projection_info['wkt'] = src.crs.to_wkt()
                        except Exception:
                            pass
                        try:
                            projection_info['is_geographic'] = bool(src.crs.is_geographic)
                        except Exception:
                            pass
                        try:
                            epsg_val = src.crs.to_epsg()
                            if epsg_val:
                                projection_info['epsg'] = int(epsg_val)
                        except Exception:
                            pass
                    if src.transform and not src.transform.is_identity:
                        t = src.transform
                        gt_candidate = (float(t.c), float(t.a), float(t.b), float(t.f), float(t.d), float(t.e))
                        if _is_valid_geotransform(gt_candidate, has_crs=bool(src.crs)):
                            geotransform = gt_candidate
                    header_loaded = True
        except ImportError:
            pass
        except Exception as e:
            logger.debug(f'rasterio header inspect skipped for {tif_path}: {e}')

    # 3. 使用 tifffile 解析 EXIF / GPS / XMP 标签（同时在无 GDAL/rasterio 时解析尺寸与 GeoTIFF 标签）
    exif_dt_str = None
    camera_model = dataset_meta.get('camera_model') or dataset_meta.get('EXIF_Model') or None
    wgs_lng = None
    wgs_lat = None
    altitude = None
    xmp_text = ''
    is_panel_image = str(dataset_meta.get('is_panel_image', '')).lower() == 'true'

    try:
        import tifffile
        with tifffile.TiffFile(tif_path) as tif:
            if not header_loaded:
                series = tif.series[0]
                shape = series.shape
                dtype_name = str(series.dtype)
                if len(shape) == 2:
                    band_count = 1
                    height, width = int(shape[0]), int(shape[1])
                elif len(shape) == 3:
                    if shape[0] <= 16:
                        band_count, height, width = int(shape[0]), int(shape[1]), int(shape[2])
                    else:
                        height, width, band_count = int(shape[0]), int(shape[1]), int(shape[2])
                header_loaded = True

            page0 = tif.pages[0]
            tags = page0.tags

            # GDAL_METADATA (42112)
            if 42112 in tags:
                gdal_meta, gdal_descs = _parse_gdal_metadata_xml(_clean_str(tags[42112].value))
                for k, v in gdal_meta.items():
                    dataset_meta.setdefault(k, v)
                if not band_descriptions and band_count > 0:
                    band_descriptions = [gdal_descs.get(i, '') for i in range(band_count)]
                if str(dataset_meta.get('is_panel_image', '')).lower() == 'true':
                    is_panel_image = True

            # 相机型号 Make(271) / Model(272)
            if not camera_model and 272 in tags:
                camera_model = _clean_str(tags[272].value) or None

            # DateTime (306) & ExifTag (34665)
            if 34665 in tags and isinstance(tags[34665].value, dict):
                exif_dict = tags[34665].value
                exif_dt_str = exif_dict.get('DateTimeOriginal') or exif_dict.get('DateTimeDigitized')
            if not exif_dt_str and 306 in tags:
                exif_dt_str = _clean_str(tags[306].value)

            # GPSTag (34853)
            if 34853 in tags and isinstance(tags[34853].value, dict):
                gps_dict = tags[34853].value
                lat_val = _dms_to_decimal(gps_dict.get('GPSLatitude'), gps_dict.get('GPSLatitudeRef', 'N'))
                lng_val = _dms_to_decimal(gps_dict.get('GPSLongitude'), gps_dict.get('GPSLongitudeRef', 'E'))
                if lat_val is not None and lng_val is not None:
                    if -90.0 <= lat_val <= 90.0 and -180.0 <= lng_val <= 180.0 and not (abs(lat_val) < 1e-7 and abs(lng_val) < 1e-7):
                        wgs_lat = lat_val
                        wgs_lng = lng_val
                alt_raw = _rational_to_float(gps_dict.get('GPSAltitude'))
                if alt_raw is not None:
                    altitude = float(alt_raw)

            # XMP (700)
            if 700 in tags:
                xmp_text = _clean_str(tags[700].value)
                if xmp_text:
                    if '<Camera:CalibrationPicture>' in xmp_text or 'PanelSerial' in xmp_text:
                        is_panel_image = True
                    if not band_descriptions and band_count == 1:
                        m_bn = re.search(r'BandName[>"=]+([^<"]+)', xmp_text)
                        if m_bn:
                            band_descriptions = [m_bn.group(1).strip()]
                    if not exif_dt_str:
                        m_dt = re.search(r'(?:DateTimeOriginal|CreateDate)[>"=]+([^<"]+)', xmp_text)
                        if m_dt:
                            exif_dt_str = m_dt.group(1).strip()

            # 纯 tifffile 地理参考解析（当未通过 GDAL/rasterio 获取到 geotransform 时）
            if geotransform is None:
                if 34735 in tags:
                    gk_info = _parse_geokey_directory(tags[34735].value)
                    if gk_info['epsg']:
                        projection_info['epsg'] = gk_info['epsg']
                    if gk_info['is_geographic'] is not None:
                        projection_info['is_geographic'] = gk_info['is_geographic']

                gt_candidate = None
                # ModelTransformationTag (34264): 4x4 矩阵
                if 34264 in tags:
                    mat = tags[34264].value
                    if mat and len(mat) >= 8:
                        gt_candidate = (
                            float(mat[3]), float(mat[0]), float(mat[1]),
                            float(mat[7]), float(mat[4]), float(mat[5])
                        )
                # ModelTiepointTag (33922) + ModelPixelScaleTag (33550)
                elif 33922 in tags and 33550 in tags:
                    tp = tags[33922].value
                    ps = tags[33550].value
                    if tp and len(tp) >= 6 and ps and len(ps) >= 2:
                        i0, j0, _, x0, y0, _ = [float(v) for v in tp[:6]]
                        sx, sy = float(ps[0]), float(ps[1])
                        if abs(sx) > 0 and abs(sy) > 0:
                            sy_signed = -abs(sy)
                            gt_candidate = (
                                x0 - i0 * sx,
                                sx,
                                0.0,
                                y0 - j0 * sy_signed,
                                0.0,
                                sy_signed,
                            )

                has_crs_tag = bool(projection_info['epsg'] or projection_info['is_geographic'] is not None)
                if _is_valid_geotransform(gt_candidate, has_crs=has_crs_tag):
                    geotransform = gt_candidate
    except Exception as e:
        logger.debug(f'tifffile inspect warning for {tif_path}: {e}')

    # 4. PIL EXIF 补充回退（若 tifffile 未解出 GPS 或时间）
    if (wgs_lng is None or exif_dt_str is None or camera_model is None):
        try:
            from PIL import Image
            with Image.open(tif_path) as im:
                if not header_loaded:
                    width, height = im.size
                    band_count = len(im.getbands())
                    header_loaded = True
                ex = im.getexif()
                if ex:
                    if not camera_model and 272 in ex:
                        camera_model = _clean_str(ex.get(272)) or None
                    if not exif_dt_str:
                        try:
                            exif_ifd = ex.get_ifd(34665)
                            if exif_ifd:
                                exif_dt_str = _clean_str(exif_ifd.get(36867) or exif_ifd.get(36868)) or None
                        except Exception:
                            pass
                        if not exif_dt_str and 306 in ex:
                            exif_dt_str = _clean_str(ex.get(306)) or None
                    if wgs_lng is None:
                        try:
                            gps_ifd = ex.get_ifd(34853)
                            if gps_ifd:
                                lat_val = _dms_to_decimal(gps_ifd.get(2), gps_ifd.get(1, 'N'))
                                lng_val = _dms_to_decimal(gps_ifd.get(4), gps_ifd.get(3, 'E'))
                                if lat_val is not None and lng_val is not None:
                                    if -90.0 <= lat_val <= 90.0 and -180.0 <= lng_val <= 180.0 and not (abs(lat_val) < 1e-7 and abs(lng_val) < 1e-7):
                                        wgs_lat = lat_val
                                        wgs_lng = lng_val
                                alt_val = _rational_to_float(gps_ifd.get(6))
                                if alt_val is not None and altitude is None:
                                    altitude = float(alt_val)
                        except Exception:
                            pass
        except Exception:
            pass

    # 5. 数据集自定义标签回退（如 CaptureService.save_as_geotiff 写入的 latitude/longitude/utc_time）
    if wgs_lng is None and 'latitude' in dataset_meta and 'longitude' in dataset_meta:
        try:
            lat_v = float(dataset_meta['latitude'])
            lng_v = float(dataset_meta['longitude'])
            if -90.0 <= lat_v <= 90.0 and -180.0 <= lng_v <= 180.0 and not (abs(lat_v) < 1e-7 and abs(lng_v) < 1e-7):
                wgs_lat = lat_v
                wgs_lng = lng_v
            if altitude is None and 'altitude' in dataset_meta:
                altitude = float(dataset_meta['altitude'])
        except (TypeError, ValueError):
            pass

    # 6. 可选 micasense Metadata 回退（仅在仍无 GPS 且 exiftool 可用时尝试，绝不因缺 exiftool 抛错）
    if wgs_lng is None and (os.environ.get('exiftoolpath') or shutil.which('exiftool')):
        try:
            from micasense.metadata import Metadata
            meta_ms = Metadata(tif_path)
            pos = meta_ms.position()
            if pos and len(pos) >= 2 and pos[0] is not None and pos[1] is not None:
                lat_v, lng_v = float(pos[0]), float(pos[1])
                if -90.0 <= lat_v <= 90.0 and -180.0 <= lng_v <= 180.0 and not (abs(lat_v) < 1e-7 and abs(lng_v) < 1e-7):
                    wgs_lat = lat_v
                    wgs_lng = lng_v
                    if len(pos) >= 3 and pos[2] is not None and altitude is None:
                        altitude = float(pos[2])
        except Exception:
            pass

    # 解析时间戳与采集日期
    iso_ts, acq_date = _parse_datetime_string(dataset_meta.get('utc_time') or exif_dt_str)
    if not acq_date:
        iso_ts, acq_date = _parse_date_from_filename(tif_path)

    # 计算 WGS84 / GCJ02 点坐标
    has_gps = (wgs_lng is not None and wgs_lat is not None)
    wgs84_pt = [round(float(wgs_lng), 8), round(float(wgs_lat), 8)] if has_gps else None
    gcj02_pt = None
    if has_gps:
        g_lng, g_lat = wgs84_to_gcj02(wgs_lng, wgs_lat)
        gcj02_pt = [round(g_lng, 8), round(g_lat, 8)]

    # 计算地理参考角点范围
    has_georef = geotransform is not None and width > 0 and height > 0
    geo_footprint_wgs84 = None
    geo_footprint_gcj02 = None
    geo_bounds_wgs84 = None
    geo_bounds_gcj02 = None

    if has_georef:
        gt0, gt1, gt2, gt3, gt4, gt5 = geotransform
        pixel_corners = [(0.0, 0.0), (float(width), 0.0), (float(width), float(height)), (0.0, float(height))]
        xs = [gt0 + col * gt1 + row * gt2 for col, row in pixel_corners]
        ys = [gt3 + col * gt4 + row * gt5 for col, row in pixel_corners]

        c_lngs, c_lats = _transform_points_to_wgs84(xs, ys, projection_info)
        if (
            c_lngs and c_lats and len(c_lngs) == 4
            and all(math.isfinite(x) and -180.0 <= x <= 180.0 for x in c_lngs)
            and all(math.isfinite(y) and -90.0 <= y <= 90.0 for y in c_lats)
        ):
            geo_footprint_wgs84 = [[round(x, 8), round(y, 8)] for x, y in zip(c_lngs, c_lats)]
            gcj_corners = [wgs84_to_gcj02(x, y) for x, y in zip(c_lngs, c_lats)]
            geo_footprint_gcj02 = [[round(gx, 8), round(gy, 8)] for gx, gy in gcj_corners]
            geo_bounds_wgs84 = [
                round(min(c_lngs), 8), round(min(c_lats), 8),
                round(max(c_lngs), 8), round(max(c_lats), 8),
            ]
            g_lngs = [p[0] for p in gcj_corners]
            g_lats = [p[1] for p in gcj_corners]
            geo_bounds_gcj02 = [
                round(min(g_lngs), 8), round(min(g_lats), 8),
                round(max(g_lngs), 8), round(max(g_lats), 8),
            ]
            # 若影像自身无 EXIF GPS，可用 GeoTIFF 中心点补充参考位置（不覆盖 has_gps 标记）
            if wgs84_pt is None:
                center_wgs = [round(sum(c_lngs) / 4.0, 8), round(sum(c_lats) / 4.0, 8)]
                center_gcj = list(wgs84_to_gcj02(center_wgs[0], center_wgs[1]))
                wgs84_pt = center_wgs
                gcj02_pt = [round(center_gcj[0], 8), round(center_gcj[1], 8)]
        else:
            # 若角点无法映射到有效经纬度且无投影库可转换，仍保留 geotransform 供同投影或检查
            pass

    return {
        'band_count': band_count,
        'width': width,
        'height': height,
        'dtype': dtype_name,
        'band_descriptions': band_descriptions,
        'camera_model': camera_model,
        'is_panel_image': is_panel_image,
        'timestamp': iso_ts,
        'acquisition_date': acq_date,
        'has_gps': has_gps,
        'wgs84': wgs84_pt,
        'gcj02': gcj02_pt,
        'altitude': altitude,
        'has_georef': has_georef,
        'geotransform': geotransform,
        'projection_info': projection_info,
        'geo_footprint_wgs84': geo_footprint_wgs84,
        'geo_footprint_gcj02': geo_footprint_gcj02,
        'geo_bounds_wgs84': geo_bounds_wgs84,
        'geo_bounds_gcj02': geo_bounds_gcj02,
    }


def _collect_tif_files_in_dir(root_dir):
    """
    扫描目录中的 TIF/TIFF 文件：
    优先扫描顶层目录；若顶层无 TIF，向下扫描最多 2 层子目录（兼容 RedEdge 0000SET/000 结构）。
    """
    def list_dir_tifs(d):
        out = []
        try:
            with os.scandir(d) as entries:
                for entry in entries:
                    if entry.is_file() and entry.name.lower().endswith(('.tif', '.tiff')):
                        out.append(entry.path)
        except OSError:
            pass
        return sorted(out)

    top_tifs = list_dir_tifs(root_dir)
    if top_tifs:
        return top_tifs

    # 顶层无 TIF，扫描最多 2 层子目录
    collected = []
    try:
        with os.scandir(root_dir) as level1:
            subdirs_1 = sorted([e.path for e in level1 if e.is_dir()], key=lambda p: p.lower())
    except OSError:
        subdirs_1 = []

    for d1 in subdirs_1:
        collected.extend(list_dir_tifs(d1))
        try:
            with os.scandir(d1) as level2:
                subdirs_2 = sorted([e.path for e in level2 if e.is_dir()], key=lambda p: p.lower())
        except OSError:
            subdirs_2 = []
        for d2 in subdirs_2:
            collected.extend(list_dir_tifs(d2))

    return collected


def inspect_dataset_path(target_path, max_items=500):
    """
    检查单个 TIF 文件或数据集目录，识别原始 5 波段相机拍摄组（raw_capture）、
    5 波段堆栈影像（stacked_tif）与正射影像（orthomosaic），汇总空间边界与元数据。

    Args:
        target_path: 单个 .tif/.tiff 路径或目录路径
        max_items: 返回 items 详细列表的最大数量（None 表示不截断）
    """
    if not target_path or not os.path.exists(target_path):
        raise FileNotFoundError(f'Dataset path not found: {target_path}')

    target_path = os.path.abspath(target_path)
    is_directory = os.path.isdir(target_path)

    if is_directory:
        tif_files = _collect_tif_files_in_dir(target_path)
    else:
        if not target_path.lower().endswith(('.tif', '.tiff')):
            raise ValueError(f'Unsupported file extension (expected .tif/.tiff): {target_path}')
        # 若用户单选了某个原始单波段文件（如 IMG_0001_1.tif），检查同目录是否存在完整 _1.._5 姊妹波段
        m_single = _RAW_BAND_PATTERN.match(os.path.basename(target_path))
        tif_files = [target_path]
        if m_single:
            parent_dir = os.path.dirname(target_path)
            prefix = m_single.group(1)
            ext = m_single.group(3)
            siblings = []
            for b in range(1, 6):
                cand = os.path.join(parent_dir, f'{prefix}_{b}.{ext}')
                if not os.path.isfile(cand):
                    # 大小写无关匹配
                    cand = None
                    try:
                        for fn in os.listdir(parent_dir):
                            if fn.lower() == f'{prefix}_{b}.{ext}'.lower():
                                cand = os.path.join(parent_dir, fn)
                                break
                    except OSError:
                        pass
                if cand and os.path.isfile(cand):
                    siblings.append(cand)
            if len(siblings) == 5:
                tif_files = siblings

    total_tif_files = len(tif_files)
    total_bytes = 0
    for fp in tif_files:
        try:
            total_bytes += os.path.getsize(fp)
        except OSError:
            pass

    if total_tif_files == 0:
        return {
            'target_path': target_path,
            'is_directory': is_directory,
            'dataset_kind': 'empty',
            'raw_capture_count': 0,
            'stacked_tif_count': 0,
            'orthomosaic_count': 0,
            'panel_capture_count': 0,
            'total_tif_files': 0,
            'total_bytes': 0,
            'acquisition_date': None,
            'camera_model': None,
            'has_georeference': False,
            'has_gps_exif': False,
            'gps_bounds_wgs84': None,
            'gps_bounds_gcj02': None,
            'geo_bounds_gcj02': None,
            'items': [],
        }

    # 按 (所在目录, 前缀小写) 聚合候选原始 5 波段组
    raw_groups = {}
    for fp in tif_files:
        m = _RAW_BAND_PATTERN.match(os.path.basename(fp))
        if m:
            dir_key = os.path.normcase(os.path.dirname(fp))
            prefix_orig = m.group(1)
            band_num = int(m.group(2))
            g_key = (dir_key, prefix_orig.lower())
            if g_key not in raw_groups:
                raw_groups[g_key] = {'prefix': prefix_orig, 'bands': {}}
            raw_groups[g_key]['bands'][band_num] = fp

    consumed_paths = set()
    all_items = []
    raw_capture_count = 0
    stacked_tif_count = 0
    orthomosaic_count = 0
    non_geo_stacked_count = 0
    panel_capture_count = 0

    dates_found = []
    models_found = []
    has_georeference = False
    has_gps_exif = False

    gps_wgs_lngs, gps_wgs_lats = [], []
    gps_gcj_lngs, gps_gcj_lats = [], []
    geo_gcj_min_lngs, geo_gcj_min_lats = [], []
    geo_gcj_max_lngs, geo_gcj_max_lats = [], []

    used_ids = set()

    def make_unique_id(base_id):
        uid = base_id
        seq = 2
        while uid in used_ids:
            uid = f'{base_id}_{seq}'
            seq += 1
        used_ids.add(uid)
        return uid

    # 1. 处理完整 5 波段原始拍摄组
    for g_key, grp in sorted(raw_groups.items(), key=lambda kv: kv[0]):
        bands_map = grp['bands']
        if len(bands_map) == 5 and all(b in bands_map for b in (1, 2, 3, 4, 5)):
            p1 = bands_map[1]
            try:
                info1 = extract_tif_geo_and_exif(p1)
            except Exception as e:
                logger.warning(f'Failed to inspect {p1}: {e}')
                continue

            # 仅当 _1.tif 为单波段影像时才视为原始分波段拍摄组（防止误把名为 xxx_1..5.tif 的5波段堆栈合并）
            if info1['band_count'] == 1:
                band_paths = [bands_map[b] for b in (1, 2, 3, 4, 5)]
                consumed_paths.update(band_paths)
                raw_capture_count += 1
                if info1.get('is_panel_image'):
                    panel_capture_count += 1

                grp_bytes = 0
                for bp in band_paths:
                    try:
                        grp_bytes += os.path.getsize(bp)
                    except OSError:
                        pass

                if info1.get('acquisition_date'):
                    dates_found.append(info1['acquisition_date'])
                if info1.get('camera_model'):
                    models_found.append(info1['camera_model'])
                if info1.get('has_gps') and info1.get('wgs84') and info1.get('gcj02'):
                    has_gps_exif = True
                    gps_wgs_lngs.append(info1['wgs84'][0])
                    gps_wgs_lats.append(info1['wgs84'][1])
                    gps_gcj_lngs.append(info1['gcj02'][0])
                    gps_gcj_lats.append(info1['gcj02'][1])
                if info1.get('has_georef'):
                    has_georeference = True
                    if info1.get('geo_bounds_gcj02'):
                        b = info1['geo_bounds_gcj02']
                        geo_gcj_min_lngs.append(b[0])
                        geo_gcj_min_lats.append(b[1])
                        geo_gcj_max_lngs.append(b[2])
                        geo_gcj_max_lats.append(b[3])

                all_items.append({
                    'id': make_unique_id(grp['prefix']),
                    'kind': 'raw_capture',
                    'primary_path': p1,
                    'band_paths': band_paths,
                    'band_count': 5,
                    'width': info1['width'],
                    'height': info1['height'],
                    'dtype': info1['dtype'],
                    'is_panel_image': bool(info1.get('is_panel_image', False)),
                    'timestamp': info1.get('timestamp'),
                    'acquisition_date': info1.get('acquisition_date'),
                    'wgs84': info1.get('wgs84'),
                    'gcj02': info1.get('gcj02'),
                    'has_georef': bool(info1.get('has_georef', False)),
                    'geo_footprint_gcj02': info1.get('geo_footprint_gcj02'),
                    'size_bytes': grp_bytes,
                })

    # 2. 处理其余独立的 TIF 文件（5波段堆栈 / 正射影像 / 独立单波段）
    for fp in tif_files:
        if fp in consumed_paths:
            continue
        try:
            info = extract_tif_geo_and_exif(fp)
        except Exception as e:
            logger.warning(f'Failed to inspect {fp}: {e}')
            continue

        try:
            f_bytes = os.path.getsize(fp)
        except OSError:
            f_bytes = 0

        stem = os.path.splitext(os.path.basename(fp))[0]
        b_cnt = info['band_count']

        if b_cnt == 5:
            stacked_tif_count += 1
            if info.get('has_georef'):
                kind = 'orthomosaic'
                orthomosaic_count += 1
            else:
                kind = 'stacked_tif'
                non_geo_stacked_count += 1
            if info.get('is_panel_image'):
                panel_capture_count += 1
        elif b_cnt > 1:
            kind = 'multiband_tif'
        else:
            kind = 'single_band_tif'

        if info.get('acquisition_date'):
            dates_found.append(info['acquisition_date'])
        if info.get('camera_model'):
            models_found.append(info['camera_model'])
        if info.get('has_gps') and info.get('wgs84') and info.get('gcj02'):
            has_gps_exif = True
            gps_wgs_lngs.append(info['wgs84'][0])
            gps_wgs_lats.append(info['wgs84'][1])
            gps_gcj_lngs.append(info['gcj02'][0])
            gps_gcj_lats.append(info['gcj02'][1])
        if info.get('has_georef'):
            has_georeference = True
            if info.get('geo_bounds_gcj02'):
                b = info['geo_bounds_gcj02']
                geo_gcj_min_lngs.append(b[0])
                geo_gcj_min_lats.append(b[1])
                geo_gcj_max_lngs.append(b[2])
                geo_gcj_max_lats.append(b[3])

        all_items.append({
            'id': make_unique_id(stem),
            'kind': kind,
            'primary_path': fp,
            'band_paths': [fp],
            'band_count': b_cnt,
            'width': info['width'],
            'height': info['height'],
            'dtype': info['dtype'],
            'is_panel_image': bool(info.get('is_panel_image', False)),
            'timestamp': info.get('timestamp'),
            'acquisition_date': info.get('acquisition_date'),
            'wgs84': info.get('wgs84'),
            'gcj02': info.get('gcj02'),
            'has_georef': bool(info.get('has_georef', False)),
            'geo_footprint_gcj02': info.get('geo_footprint_gcj02'),
            'size_bytes': f_bytes,
        })

    # 汇总 dataset_kind
    if raw_capture_count == 0 and stacked_tif_count == 0:
        dataset_kind = 'empty'
    elif raw_capture_count > 0 and stacked_tif_count > 0:
        dataset_kind = 'mixed'
    elif raw_capture_count > 0:
        dataset_kind = 'raw'
    else:
        if orthomosaic_count > 0 and non_geo_stacked_count == 0:
            dataset_kind = 'orthomosaic'
        elif non_geo_stacked_count > 0 and orthomosaic_count == 0:
            dataset_kind = 'stacked'
        else:
            dataset_kind = 'mixed'

    # 采集日期（取众数，若并列则取最早日期）与相机型号
    acquisition_date = None
    if dates_found:
        counts = Counter(dates_found)
        max_freq = max(counts.values())
        acquisition_date = sorted(d for d, c in counts.items() if c == max_freq)[0]

    camera_model = Counter(models_found).most_common(1)[0][0] if models_found else None

    gps_bounds_wgs84 = (
        [round(min(gps_wgs_lngs), 8), round(min(gps_wgs_lats), 8),
         round(max(gps_wgs_lngs), 8), round(max(gps_wgs_lats), 8)]
        if gps_wgs_lngs else None
    )
    gps_bounds_gcj02 = (
        [round(min(gps_gcj_lngs), 8), round(min(gps_gcj_lats), 8),
         round(max(gps_gcj_lngs), 8), round(max(gps_gcj_lats), 8)]
        if gps_gcj_lngs else None
    )
    geo_bounds_gcj02 = (
        [round(min(geo_gcj_min_lngs), 8), round(min(geo_gcj_min_lats), 8),
         round(max(geo_gcj_max_lngs), 8), round(max(geo_gcj_max_lats), 8)]
        if geo_gcj_min_lngs else None
    )

    items_out = all_items[:max_items] if max_items is not None else all_items

    return {
        'target_path': target_path,
        'is_directory': is_directory,
        'dataset_kind': dataset_kind,
        'raw_capture_count': raw_capture_count,
        'stacked_tif_count': stacked_tif_count,
        'orthomosaic_count': orthomosaic_count,
        'panel_capture_count': panel_capture_count,
        'total_tif_files': total_tif_files,
        'total_bytes': total_bytes,
        'acquisition_date': acquisition_date,
        'camera_model': camera_model,
        'has_georeference': has_georeference,
        'has_gps_exif': has_gps_exif,
        'gps_bounds_wgs84': gps_bounds_wgs84,
        'gps_bounds_gcj02': gps_bounds_gcj02,
        'geo_bounds_gcj02': geo_bounds_gcj02,
        'items': items_out,
    }


def _normalize_polygon_coords(polygon_coords):
    """
    将多边形坐标统一标准化为 [(lng, lat), ...] 列表。
    支持 [[lng, lat], ...]、GeoJSON [[[lng, lat], ...]] 以及 [{'lng', 'lat'}, ...] 等格式。
    """
    if not polygon_coords or not isinstance(polygon_coords, (list, tuple)):
        return []

    pts_raw = polygon_coords
    # 兼容 GeoJSON Polygon 外环 [[[lng, lat], ...]]
    if (
        len(pts_raw) >= 1
        and isinstance(pts_raw[0], (list, tuple))
        and len(pts_raw[0]) >= 3
        and isinstance(pts_raw[0][0], (list, tuple, dict))
    ):
        pts_raw = pts_raw[0]

    pts = []
    for item in pts_raw:
        try:
            if isinstance(item, dict):
                lng = item.get('lng', item.get('lon', item.get('longitude')))
                lat = item.get('lat', item.get('latitude'))
                if lng is not None and lat is not None:
                    pts.append((float(lng), float(lat)))
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                pts.append((float(item[0]), float(item[1])))
        except (TypeError, ValueError):
            continue

    # 若首尾闭合重复点，去掉末尾重复点便于统一边遍历
    if len(pts) >= 4 and abs(pts[0][0] - pts[-1][0]) < 1e-12 and abs(pts[0][1] - pts[-1][1]) < 1e-12:
        pts = pts[:-1]

    return pts if len(pts) >= 3 else []


def point_in_polygon(point_lng_lat, polygon_coords):
    """
    射线法判断点 (lng, lat) 是否在多边形内部（或边界上）。
    """
    if not point_lng_lat or len(point_lng_lat) < 2:
        return False
    poly = _normalize_polygon_coords(polygon_coords)
    if len(poly) < 3:
        return False

    px, py = float(point_lng_lat[0]), float(point_lng_lat[1])
    inside = False
    n = len(poly)

    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]

        # 检查是否恰好落在顶点或边上
        dx, dy = x2 - x1, y2 - y1
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq < 1e-24:
            if abs(px - x1) < 1e-10 and abs(py - y1) < 1e-10:
                return True
        else:
            t = ((px - x1) * dx + (py - y1) * dy) / seg_len_sq
            if 0.0 <= t <= 1.0:
                proj_x = x1 + t * dx
                proj_y = y1 + t * dy
                if (px - proj_x) ** 2 + (py - proj_y) ** 2 < 1e-20:
                    return True

        if (y1 > py) != (y2 > py):
            x_intersect = (x2 - x1) * (py - y1) / (y2 - y1 + 1e-30) + x1
            if px < x_intersect:
                inside = not inside

    return inside


def point_to_polygon_distance_meters(point_lng_lat, polygon_coords):
    """
    计算点到多边形的近似米级距离（若点在多边形内部则返回 0.0）。
    使用局部等距圆柱投影近似，适合米级农田 GPS 漂移容差匹配（如 <= 35m）。
    """
    if not point_lng_lat or len(point_lng_lat) < 2:
        return float('inf')
    poly = _normalize_polygon_coords(polygon_coords)
    if len(poly) < 3:
        return float('inf')

    if point_in_polygon(point_lng_lat, poly):
        return 0.0

    px, py = float(point_lng_lat[0]), float(point_lng_lat[1])
    m_per_lat = 111320.0
    m_per_lng = 111320.0 * max(abs(math.cos(math.radians(py))), 1e-6)

    min_dist_sq = float('inf')
    n = len(poly)
    for i in range(n):
        x1 = (poly[i][0] - px) * m_per_lng
        y1 = (poly[i][1] - py) * m_per_lat
        x2 = (poly[(i + 1) % n][0] - px) * m_per_lng
        y2 = (poly[(i + 1) % n][1] - py) * m_per_lat

        dx, dy = x2 - x1, y2 - y1
        seg_sq = dx * dx + dy * dy
        if seg_sq < 1e-12:
            d_sq = x1 * x1 + y1 * y1
        else:
            t = max(0.0, min(1.0, -(x1 * dx + y1 * dy) / seg_sq))
            nx = x1 + t * dx
            ny = y1 + t * dy
            d_sq = nx * nx + ny * ny

        if d_sq < min_dist_sq:
            min_dist_sq = d_sq

    return math.sqrt(min_dist_sq)


def compute_array_stats_and_histogram(arr, veg_threshold=None, bins_count=24, veg_mask_override=None):
    """
    针对二维或一维浮点数组计算完整农情统计指标与直方图分布。

    Args:
        arr: numpy 数组
        veg_threshold: 植被阈值（不为 None 时统计 >= veg_threshold 的像元百分比）
        bins_count: 直方图分箱数（默认 24）
        veg_mask_override: 可选布尔掩膜（例如针对 SPAD 使用 NDVI >= 0.25 判定植被像元）

    Returns:
        tuple[dict, dict]: (stats_dict, histogram_dict)
    """
    arr_np = np.asarray(arr, dtype=np.float32)
    total_pixels = int(arr_np.size)
    finite_mask = np.isfinite(arr_np)
    valid = arr_np[finite_mask]
    valid_pixels = int(valid.size)

    if valid_pixels == 0:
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
                'total_pixels': total_pixels,
            },
            {'bins': [], 'counts': []},
        )

    vmin = float(np.min(valid))
    vmax = float(np.max(valid))
    mean = float(np.mean(valid))
    std = float(np.std(valid))
    p10, median, p90 = [float(x) for x in np.percentile(valid, [10, 50, 90])]
    cv = float(abs(std / mean)) if abs(mean) > 1e-6 else 0.0

    veg_ratio = None
    if veg_mask_override is not None:
        vm = np.asarray(veg_mask_override, dtype=bool)
        if vm.shape == arr_np.shape:
            veg_count = int(np.count_nonzero(vm & finite_mask))
            veg_ratio = round(float(veg_count / valid_pixels * 100.0), 2)
    elif veg_threshold is not None:
        veg_count = int(np.count_nonzero(valid >= float(veg_threshold)))
        veg_ratio = round(float(veg_count / valid_pixels * 100.0), 2)

    counts_arr, bin_edges = np.histogram(valid, bins=int(bins_count))
    histogram = {
        'bins': [round(float(x), 6) for x in bin_edges.tolist()],
        'counts': [int(c) for c in counts_arr.tolist()],
    }

    stats = {
        'min': round(vmin, 6),
        'max': round(vmax, 6),
        'mean': round(mean, 6),
        'std': round(std, 6),
        'median': round(median, 6),
        'p10': round(p10, 6),
        'p90': round(p90, 6),
        'cv': round(cv, 6),
        'vegetation_ratio': veg_ratio,
        'valid_pixels': valid_pixels,
        'total_pixels': total_pixels,
    }
    return stats, histogram


def mask_geotiff_by_field_polygon(result_array, geotransform, projection_info, field_coords_gcj02):
    """
    使用地块 GCJ-02 多边形对带地理参考的结果栅格进行空间裁剪与掩膜提取。

    步骤：
    1. 将地块多边形从 GCJ-02 反算为 WGS84（若栅格为投影坐标系则进一步投影至栅格 CRS）；
    2. 利用逆仿射变换将地理坐标映射为栅格行列号 (col, row)；
    3. 检查外包框与栅格范围是否相交，利用 cv2.fillPoly 栅格化多边形掩膜；
    4. 若掩膜内有效非 NaN 像元数 > 0，返回掩膜、裁剪窗口数组与裁剪后的 GeoTransform。

    Returns:
        dict | None: 若无重叠或有效像元为 0 则返回 None
    """
    if result_array is None or geotransform is None or len(geotransform) != 6:
        return None

    poly_gcj = _normalize_polygon_coords(field_coords_gcj02)
    if len(poly_gcj) < 3:
        return None

    height, width = result_array.shape[:2]
    if height <= 0 or width <= 0:
        return None

    # 1. GCJ-02 -> WGS84 -> 栅格 CRS
    wgs_pts = [gcj02_to_wgs84(lng, lat) for lng, lat in poly_gcj]
    wgs_lngs = [p[0] for p in wgs_pts]
    wgs_lats = [p[1] for p in wgs_pts]

    xs_geo, ys_geo = _transform_wgs84_to_raster_crs(wgs_lngs, wgs_lats, projection_info)
    if not xs_geo or not ys_geo:
        return None

    # 2. 逆仿射变换 (x_geo, y_geo) -> (col, row)
    gt0, gt1, gt2, gt3, gt4, gt5 = [float(v) for v in geotransform]
    det = gt1 * gt5 - gt2 * gt4
    if abs(det) < 1e-24:
        return None

    cols = []
    rows = []
    for x, y in zip(xs_geo, ys_geo):
        dx = x - gt0
        dy = y - gt3
        col = (gt5 * dx - gt2 * dy) / det
        row = (-gt4 * dx + gt1 * dy) / det
        if not (math.isfinite(col) and math.isfinite(row)):
            return None
        cols.append(col)
        rows.append(row)

    # 3. 外包框快速相交检测
    if max(cols) < 0.0 or min(cols) >= float(width) or max(rows) < 0.0 or min(rows) >= float(height):
        return None

    # 防止超大坐标溢出 int32
    limit = float(max(width, height) * 8 + 10000)
    pts_px = np.array(
        [[max(-limit, min(limit, c)), max(-limit, min(limit, r))] for c, r in zip(cols, rows)],
        dtype=np.float64,
    )
    pts_i32 = np.round(pts_px).astype(np.int32)

    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(mask, [pts_i32], 1)

    # 若多边形面积很小（< 1 像元但中心落在像元内），补充中心像元兜底
    if not np.any(mask):
        cx = int(round(sum(cols) / len(cols)))
        cy = int(round(sum(rows) / len(rows)))
        if 0 <= cx < width and 0 <= cy < height:
            mask[cy, cx] = 1
        else:
            return None

    valid_mask = (mask > 0) & np.isfinite(result_array)
    valid_count = int(np.count_nonzero(valid_mask))
    if valid_count == 0:
        return None

    ys_idx, xs_idx = np.where(mask > 0)
    r0, r1 = int(ys_idx.min()), int(ys_idx.max()) + 1
    c0, c1 = int(xs_idx.min()), int(xs_idx.max()) + 1

    masked_full = np.where(mask > 0, result_array, np.nan).astype(np.float32)
    cropped_array = masked_full[r0:r1, c0:c1]

    cropped_gt = (
        gt0 + c0 * gt1 + r0 * gt2,
        gt1,
        gt2,
        gt3 + c0 * gt4 + r0 * gt5,
        gt4,
        gt5,
    )

    return {
        'mask': mask,
        'masked_array': masked_full,
        'cropped_array': cropped_array,
        'crop_bbox': (r0, r1, c0, c1),
        'cropped_geotransform': cropped_gt,
        'valid_pixels': valid_count,
        'mask_pixels': int(np.count_nonzero(mask > 0)),
    }
