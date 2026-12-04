"""
MultiBandImage - 单个多波段TIF文件的包装类
用于处理辐射定标后输出的5波段堆栈TIF文件，提供与 MicaSense Capture 兼容的接口
"""
import datetime
import logging
import os
import re
import cv2
import numpy as np

logger = logging.getLogger(__name__)

# RedEdge 标准 5 波段默认名称与中心波长（相机原始波段顺序: Blue, Green, Red, NIR, Red edge）
DEFAULT_BAND_NAMES = ['Blue', 'Green', 'Red', 'NIR', 'Red edge']
DEFAULT_WAVELENGTHS = [475.0, 560.0, 668.0, 842.0, 717.0]

BAND_NAME_TO_WAVELENGTH = {
    'blue': 475.0,
    'green': 560.0,
    'red': 668.0,
    'red edge': 717.0,
    'rededge': 717.0,
    'red_edge': 717.0,
    'red-edge': 717.0,
    'nir': 842.0,
}


def _infer_band_name(band_index_zero, band_desc, band_metadata):
    """根据波段元数据或描述推断波段名称"""
    meta_name = (band_metadata or {}).get('band_name')
    if meta_name:
        return str(meta_name).strip()

    if band_desc:
        desc = str(band_desc).strip()
        if desc and not re.match(r'^Band_\d+$', desc, re.IGNORECASE):
            # 去掉类似 Band_1_475nm 的前缀（如果有纯波段名则保留）
            return desc

    if 0 <= band_index_zero < len(DEFAULT_BAND_NAMES):
        return DEFAULT_BAND_NAMES[band_index_zero]
    return f'Band_{band_index_zero + 1}'


def _infer_wavelength(band_index_zero, band_name, band_desc, band_metadata):
    """根据波段元数据、描述或波段名称推断中心波长 (nm)"""
    # 1. 优先从元数据读取
    if band_metadata and 'wavelength' in band_metadata:
        try:
            val = float(band_metadata['wavelength'])
            if val > 0:
                return val
        except (TypeError, ValueError):
            pass

    # 2. 从波段描述解析例如 "Band_1_475nm" 或 "475 nm"
    if band_desc:
        match = re.search(r'(\d+(?:\.\d+)?)\s*nm', str(band_desc), re.IGNORECASE)
        if match:
            try:
                val = float(match.group(1))
                if val > 0:
                    return val
            except ValueError:
                pass

    # 3. 根据波段名称映射标准波长
    if band_name:
        normalized = str(band_name).strip().lower()
        if normalized in BAND_NAME_TO_WAVELENGTH:
            return BAND_NAME_TO_WAVELENGTH[normalized]

    # 4. 按默认波段顺序回退
    if 0 <= band_index_zero < len(DEFAULT_WAVELENGTHS):
        return DEFAULT_WAVELENGTHS[band_index_zero]
    return 0.0


def _read_multiband_tif(file_path):
    """
    读取多波段 TIF 文件的像素数组与元数据。
    优先使用 GDAL，若环境中未安装 GDAL 则回退到 rasterio / tifffile。
    """
    try:
        from osgeo import gdal
        dataset = gdal.Open(file_path, gdal.GA_ReadOnly)
        if dataset is None:
            raise ValueError(f'Failed to open TIF file: {file_path}')
        try:
            band_count = dataset.RasterCount
            width = dataset.RasterXSize
            height = dataset.RasterYSize
            metadata = dataset.GetMetadata() or {}
            geotransform = dataset.GetGeoTransform(can_return_null=True)
            projection = dataset.GetProjection() or None

            bands_data = []
            for idx in range(1, band_count + 1):
                band = dataset.GetRasterBand(idx)
                arr = band.ReadAsArray().astype(np.float32)
                bands_data.append({
                    'array': arr,
                    'description': band.GetDescription() or '',
                    'metadata': band.GetMetadata() or {},
                })
        finally:
            dataset = None

        return {
            'band_count': band_count,
            'width': width,
            'height': height,
            'metadata': metadata,
            'geotransform': geotransform,
            'projection': projection,
            'bands': bands_data,
        }
    except ImportError:
        pass

    # 回退：尝试使用 rasterio（可保留波段描述与标签）
    try:
        import rasterio
        with rasterio.open(file_path) as src:
            band_count = src.count
            width = src.width
            height = src.height
            metadata = dict(src.tags() or {})
            geotransform = None
            if src.transform and not src.transform.is_identity:
                t = src.transform
                geotransform = (t.c, t.a, t.b, t.f, t.d, t.e)
            projection = src.crs.to_wkt() if src.crs else None

            bands_data = []
            for idx in range(1, band_count + 1):
                arr = src.read(idx).astype(np.float32)
                desc = src.descriptions[idx - 1] if src.descriptions and idx - 1 < len(src.descriptions) else ''
                bands_data.append({
                    'array': arr,
                    'description': desc or '',
                    'metadata': dict(src.tags(idx) or {}),
                })

        return {
            'band_count': band_count,
            'width': width,
            'height': height,
            'metadata': metadata,
            'geotransform': geotransform,
            'projection': projection,
            'bands': bands_data,
        }
    except ImportError:
        pass

    # 最终回退：tifffile
    import tifffile
    data = tifffile.imread(file_path)
    if data.ndim == 2:
        data = data[np.newaxis, :, :]
    elif data.ndim == 3 and data.shape[0] != 5 and data.shape[2] == 5:
        data = np.transpose(data, (2, 0, 1))

    band_count, height, width = data.shape
    bands_data = [
        {
            'array': data[i].astype(np.float32),
            'description': '',
            'metadata': {},
        }
        for i in range(band_count)
    ]

    return {
        'band_count': band_count,
        'width': width,
        'height': height,
        'metadata': {},
        'geotransform': None,
        'projection': None,
        'bands': bands_data,
    }


class PseudoImage:
    """
    伪 Image 对象，用于兼容 MicaSense Image / imageutils 接口
    """

    def __init__(self, parent, band_index_zero, array, band_desc='', band_metadata=None):
        """
        Args:
            parent: MultiBandImage 父对象
            band_index_zero: 0-based 波段索引 (0..4)
            array: 2D float32 numpy 数组 (height, width)
            band_desc: 波段描述字符串
            band_metadata: 波段元数据字典
        """
        self.parent = parent
        self.band_index = band_index_zero
        self._data = np.ascontiguousarray(array, dtype=np.float32)
        self.band_name = _infer_band_name(band_index_zero, band_desc, band_metadata)
        self.center_wavelength = _infer_wavelength(
            band_index_zero, self.band_name, band_desc, band_metadata
        )
        self.width = int(self._data.shape[1])
        self.height = int(self._data.shape[0])
        self.rig_relatives = None
        self.focal_length = None

    def size(self):
        """返回 (width, height)，与 micasense.image.Image.size() 一致"""
        return (self.width, self.height)

    def raw(self):
        """返回图像数据 (height, width) float32"""
        return self._data

    def radiance(self, force_recompute=False):
        """对于已定标的多波段影像，直接返回定标后的像素数据"""
        return self._data

    def reflectance(self, irradiance=None, force_recompute=False):
        """对于已定标的多波段影像，直接返回反射率数据"""
        return self._data

    def undistorted(self, image_data):
        """对于已定标的多波段堆栈影像，直接返回输入图像"""
        return image_data

    def undistorted_radiance(self, force_recompute=False):
        """返回用于配准的图像数据"""
        return self._data

    def undistorted_reflectance(self, irradiance=None, force_recompute=False):
        """返回用于配准的反射率数据"""
        return self._data

    def cv2_distortion_coeff(self):
        """返回零畸变系数，确保 imageutils.find_crop_bounds 正常计算重叠裁剪框"""
        return np.zeros(5, dtype=np.float64)

    def cv2_camera_matrix(self):
        """返回标准针孔相机内参矩阵，与零畸变系数配合在 find_crop_bounds 中保持像素坐标恒等"""
        f = float(max(self.width, self.height))
        return np.array(
            [
                [f, 0.0, self.width / 2.0],
                [0.0, f, self.height / 2.0],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )


class MultiBandImage:
    """
    包装单个多波段 TIF 文件，提供与 MicaSense Capture 兼容的接口
    """

    def __init__(self, file_path):
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f'Image file not found: {file_path}')

        self.file_path = file_path
        info = _read_multiband_tif(file_path)

        self.band_count = info['band_count']
        self.width = info['width']
        self.height = info['height']
        self.metadata = info['metadata']
        self.geotransform = info['geotransform']
        self.projection = info['projection']
        self.is_calibrated = True

        if self.band_count < 5:
            raise ValueError(
                f'Expected a 5-band TIF file, got {self.band_count} band(s): {file_path}'
            )

        self.images = []
        for idx in range(5):
            band_info = info['bands'][idx]
            self.images.append(
                PseudoImage(
                    self,
                    band_index_zero=idx,
                    array=band_info['array'],
                    band_desc=band_info['description'],
                    band_metadata=band_info['metadata'],
                )
            )
        self.num_bands = len(self.images)

        stem = os.path.splitext(os.path.basename(file_path))[0]
        self.camera_model = self.metadata.get('camera_model') or 'Unknown'
        self.camera_serial = self.metadata.get('camera_serial') or 'Unknown'
        self.uuid = self.metadata.get('capture_id') or stem
        self.is_panel_image = str(self.metadata.get('is_panel_image', '')).lower() == 'true'
        self.is_aligned = str(self.metadata.get('aligned', '')).lower() == 'true'

    def location(self):
        """返回 GPS 位置 (lat, lon, alt)，若无有效元数据则返回 None"""
        if all(k in self.metadata for k in ('latitude', 'longitude', 'altitude')):
            try:
                return (
                    float(self.metadata['latitude']),
                    float(self.metadata['longitude']),
                    float(self.metadata['altitude']),
                )
            except (TypeError, ValueError):
                return None
        return None

    def utc_time(self):
        """返回 UTC 时间，若无则返回 None"""
        utc_str = self.metadata.get('utc_time', '')
        if utc_str:
            try:
                return datetime.datetime.fromisoformat(utc_str)
            except ValueError:
                return None
        return None

    def center_wavelengths(self):
        return [img.center_wavelength for img in self.images]

    def band_names(self):
        return [img.band_name for img in self.images]

    def has_rig_relatives(self):
        """多波段堆栈文件不含原始 EXIF rig_relatives，使用单位矩阵初始化"""
        return False

    def get_warp_matrices(self, ref_index=None):
        """返回初始单位变换矩阵列表"""
        return [np.eye(3, dtype=np.float32) for _ in self.images]

    def compute_undistorted_radiance(self):
        """已定标多波段数据无需重新计算"""
        return None

    def compute_undistorted_reflectance(self, irradiance_list=None, force_recompute=True):
        """已定标多波段反射率数据无需重新计算"""
        return None

    @staticmethod
    def _to_uint8_for_sift(arr):
        """将浮点波段图像归一化到 uint8，供 SIFT 特征提取使用"""
        valid = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
        p_low, p_high = np.percentile(valid, (1.0, 99.0))
        if p_high > p_low:
            norm = np.clip((valid - p_low) / (p_high - p_low), 0.0, 1.0)
        else:
            vmin, vmax = float(valid.min()), float(valid.max())
            norm = np.clip((valid - vmin) / (vmax - vmin), 0.0, 1.0) if vmax > vmin else np.zeros_like(valid)
        return (norm * 255.0).astype(np.uint8)

    def SIFT_align_capture(self, ref=1, min_matches=10, **kwargs):
        """
        使用 OpenCV SIFT + RANSAC 计算各波段到参考波段的单应性变换矩阵。
        返回的 warp_matrices[i] 将参考波段坐标映射到第 i 波段坐标（与 cv2.WARP_INVERSE_MAP 一致）。
        """
        sift = cv2.SIFT_create()
        bf = cv2.BFMatcher(cv2.NORM_L2)

        ref_u8 = self._to_uint8_for_sift(self.images[ref].raw())
        kp_ref, des_ref = sift.detectAndCompute(ref_u8, None)

        warp_matrices = [np.eye(3, dtype=np.float32) for _ in self.images]
        if des_ref is None or len(kp_ref) < min_matches:
            logger.warning('SIFT found too few keypoints in reference band %d', ref)
            return warp_matrices

        for idx, img in enumerate(self.images):
            if idx == ref:
                continue

            band_u8 = self._to_uint8_for_sift(img.raw())
            kp_img, des_img = sift.detectAndCompute(band_u8, None)
            if des_img is None or len(kp_img) < min_matches:
                logger.warning('SIFT found too few keypoints in band %d; keeping identity', idx)
                continue

            knn_matches = bf.knnMatch(des_ref, des_img, k=2)
            good = []
            for pair in knn_matches:
                if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance:
                    good.append(pair[0])

            if len(good) < min_matches:
                logger.warning(
                    'SIFT matched only %d points (< %d) for band %d; keeping identity',
                    len(good), min_matches, idx
                )
                continue

            pts_ref = np.float32([kp_ref[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
            pts_img = np.float32([kp_img[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)

            H, mask = cv2.findHomography(pts_ref, pts_img, cv2.RANSAC, 3.0)
            inliers = int(mask.sum()) if mask is not None else 0
            if H is not None and H.shape == (3, 3) and abs(H[2, 2]) > 1e-8 and inliers >= min_matches:
                H_norm = (H / H[2, 2]).astype(np.float32)
                det = float(np.linalg.det(H_norm[:2, :2]))
                # 基本几何合理性校验：避免退化矩阵导致图像撕裂或裁剪为空
                if 0.5 <= det <= 2.0 and abs(float(H_norm[0, 2])) < self.width * 0.35 and abs(float(H_norm[1, 2])) < self.height * 0.35:
                    warp_matrices[idx] = H_norm
                else:
                    logger.warning(
                        'SIFT homography for band %d failed sanity check (det=%.3f, tx=%.1f, ty=%.1f); keeping identity',
                        idx, det, float(H_norm[0, 2]), float(H_norm[1, 2])
                    )
            else:
                logger.warning(
                    'SIFT findHomography failed for band %d (inliers=%d < %d); keeping identity',
                    idx, inliers, min_matches
                )

        return warp_matrices
