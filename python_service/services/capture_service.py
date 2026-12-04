"""
图像处理服务
提供多波段图像加载、辐射定标、反射率转换等功能
"""
import os
import logging
import numpy as np

logger = logging.getLogger(__name__)

# 尝试导入micasense库
try:
    from micasense.capture import Capture
    from micasense.image import Image
    from micasense.panel import Panel
    MICASENSE_AVAILABLE = True
except ImportError as e:
    MICASENSE_AVAILABLE = False
    logger.warning(f'micasense library not available: {e}')


class CaptureService:
    """图像处理服务类"""

    @staticmethod
    def check_micasense():
        """检查micasense库是否可用"""
        if not MICASENSE_AVAILABLE:
            raise RuntimeError('micasense library not available')

    @staticmethod
    def inspect_tif_file(file_path):
        """
        检查单个 TIF 文件的波段数、尺寸、数据类型和是否疑似已定标多波段影像

        Args:
            file_path: TIF 文件路径

        Returns:
            dict: {success, band_count, is_multiband, is_calibrated, width, height, dtype}
        """
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f'File not found: {file_path}')

        band_count = 0
        width = 0
        height = 0
        dtype_name = 'unknown'
        metadata = {}

        try:
            from osgeo import gdal
            dataset = gdal.Open(file_path, gdal.GA_ReadOnly)
            if dataset is None:
                raise ValueError(f'Failed to open TIF file: {file_path}')
            try:
                band_count = int(dataset.RasterCount)
                width = int(dataset.RasterXSize)
                height = int(dataset.RasterYSize)
                metadata = dataset.GetMetadata() or {}
                if band_count > 0:
                    band1 = dataset.GetRasterBand(1)
                    dtype_name = gdal.GetDataTypeName(band1.DataType) or 'unknown'
            finally:
                dataset = None
        except ImportError:
            try:
                import rasterio
                with rasterio.open(file_path) as src:
                    band_count = int(src.count)
                    width = int(src.width)
                    height = int(src.height)
                    metadata = dict(src.tags() or {})
                    dtype_name = str(src.dtypes[0]) if src.dtypes else 'unknown'
            except ImportError:
                import tifffile
                with tifffile.TiffFile(file_path) as tif:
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

        dtype_lower = dtype_name.lower()
        is_float = 'float' in dtype_lower
        is_calibrated = (
            str(metadata.get('calibrated', '')).lower() == 'true'
            or (band_count >= 5 and is_float)
        )

        is_aligned = str(metadata.get('aligned', '')).lower() == 'true'
        is_panel_image = str(metadata.get('is_panel_image', '')).lower() == 'true'

        return {
            'success': True,
            'band_count': band_count,
            'is_multiband': band_count > 1,
            'is_calibrated': is_calibrated,
            'is_aligned': is_aligned,
            'is_panel_image': is_panel_image,
            'width': width,
            'height': height,
            'dtype': dtype_name
        }

    @staticmethod
    def load_capture(image_paths):
        """
        加载多波段图像组

        Args:
            image_paths: 5个单波段TIF文件路径列表，或1个5波段堆栈TIF文件路径列表

        Returns:
            Capture对象 或 MultiBandImage对象
        """
        if not image_paths:
            raise ValueError('Expected 1 five-band TIF file or 5 single-band TIF files')

        # 验证文件存在
        for path in image_paths:
            if not os.path.exists(path):
                raise FileNotFoundError(f'Image file not found: {path}')

        # 支持单个 5 波段堆栈 TIF 文件（例如辐射定标后输出的反射率 GeoTIFF）
        if len(image_paths) == 1:
            info = CaptureService.inspect_tif_file(image_paths[0])
            if info['band_count'] == 5:
                logger.info(
                    'Loading single 5-band stacked TIF file: %s (%dx%d, %s)',
                    image_paths[0], info['width'], info['height'], info['dtype']
                )
                from services.multiband_image import MultiBandImage
                return MultiBandImage(image_paths[0])
            raise ValueError(
                f"Expected 1 five-band TIF file or 5 single-band TIF files, got 1 file with {info['band_count']} band(s)"
            )

        if len(image_paths) != 5:
            raise ValueError('Expected 1 five-band TIF file or 5 single-band TIF files')

        CaptureService.check_micasense()

        # 创建Capture对象（多个单波段文件）
        capture = Capture.from_filelist(image_paths)
        return capture

    @staticmethod
    def get_capture_info(capture):
        """
        获取Capture的元数据信息

        Args:
            capture: Capture对象

        Returns:
            dict: 元数据信息
        """
        images = capture.images

        # 基础信息
        is_panel_image = bool(getattr(capture, 'is_panel_image', False)) or any(
            bool(getattr(img, 'auto_calibration_image', False)) for img in images
        )
        info = {
            'num_bands': len(images),
            'camera_model': capture.camera_model if hasattr(capture, 'camera_model') else None,
            'camera_serial': capture.camera_serial if hasattr(capture, 'camera_serial') else None,
            'capture_id': capture.uuid if hasattr(capture, 'uuid') else None,
            'is_panel_image': is_panel_image,
        }

        # 波段信息
        bands = []
        for i, img in enumerate(images):
            band_info = {
                'index': i,
                'name': img.band_name if hasattr(img, 'band_name') else f'Band_{i+1}',
                'wavelength': img.center_wavelength if hasattr(img, 'center_wavelength') else None,
            }

            # 图像尺寸
            if hasattr(img, 'raw'):
                raw = img.raw()
                band_info['width'] = raw.shape[1]
                band_info['height'] = raw.shape[0]

            bands.append(band_info)

        info['bands'] = bands

        # GPS信息
        if hasattr(capture, 'location') and capture.location():
            lat, lon, alt = capture.location()
            info['location'] = {
                'latitude': lat,
                'longitude': lon,
                'altitude': alt
            }

        # 时间信息
        if hasattr(capture, 'utc_time') and capture.utc_time():
            info['utc_time'] = capture.utc_time().isoformat()

        return info

    @staticmethod
    def detect_panel(capture):
        """
        在Capture中检测定标板

        Args:
            capture: Capture对象

        Returns:
            dict: 检测结果
        """
        CaptureService.check_micasense()

        # 检测面板
        capture.detect_panels()

        # 检查是否检测到
        if not capture.panels_in_all_expected_images():
            return {
                'success': False,
                'error': 'Panel not detected in all bands'
            }

        # 获取面板信息（从第一个panel获取）
        panel = capture.panels[0]
        result = {
            'success': True,
            'serial': panel.serial if hasattr(panel, 'serial') else None,
            'panel_version': panel.panel_version if hasattr(panel, 'panel_version') else None,
        }

        # 获取面板反射率（从序列号解析或预设）
        try:
            albedos = capture.panel_albedo()
            result['panel_albedo'] = [float(v) for v in albedos] if albedos is not None else None
        except Exception as e:
            logger.warning(f'Failed to get panel albedo: {e}')
            result['panel_albedo'] = None

        return result

    @staticmethod
    def calculate_panel_irradiance(capture, reflectances=None):
        """
        计算定标板各波段的照度

        Args:
            capture: Capture对象
            reflectances: 面板反射率列表（可选，如果不提供则从面板自动获取）

        Returns:
            list: 各波段照度
        """
        CaptureService.check_micasense()

        # 如果没有提供反射率，从面板获取
        if reflectances is None:
            capture.detect_panels()
            reflectances = capture.panel_albedo()
            if reflectances is None:
                raise ValueError('Cannot determine panel reflectance')

        # 计算照度
        irradiances = capture.panel_irradiance(reflectances)
        return [float(v) for v in irradiances]

    @staticmethod
    def convert_to_reflectance(capture, irradiances, undistort=True):
        """
        将Capture转换为反射率图像

        Args:
            capture: Capture对象
            irradiances: 各波段照度列表
            undistort: 是否在转换反射率时同步做镜头去畸变（默认 True，利于后续波段配准精度）

        Returns:
            list: 各波段反射率图像
        """
        CaptureService.check_micasense()

        reflectance_images = []
        for i, img in enumerate(capture.images):
            if undistort and hasattr(img, 'undistorted_reflectance'):
                refl = img.undistorted_reflectance(irradiances[i])
            else:
                refl = img.reflectance(irradiances[i])
            reflectance_images.append(refl)

        return reflectance_images

    @staticmethod
    def get_radiance_mean_in_region(image, region_bounds):
        """
        计算指定区域的平均辐射亮度

        Args:
            image: Image对象
            region_bounds: 区域边界点列表

        Returns:
            float: 平均辐射亮度
        """
        import cv2

        radiance = image.radiance()

        # 创建掩膜
        pts = np.array(region_bounds, dtype=np.int32)
        mask = np.zeros(radiance.shape[:2], dtype=np.uint8)
        cv2.fillConvexPoly(mask, pts, 255)

        # 计算均值
        mean = cv2.mean(radiance, mask=mask)[0]
        return mean

    @staticmethod
    def save_as_geotiff(images, output_path, capture=None, wavelengths=None, band_names=None, metadata=None):
        """
        将多波段图像保存为GeoTIFF

        Args:
            images: 图像列表，每个元素是一个2D数组 (height, width)
            output_path: 输出路径
            capture: Capture或MultiBandImage对象（可选，用于获取地理和相机元数据）
            wavelengths: 波长列表（可选）
            band_names: 波段名称列表（可选）
            metadata: 额外数据集元数据字典（可选）
        """
        # 获取图像尺寸
        if len(images) == 0:
            raise ValueError("No images to save")

        rows, cols = images[0].shape
        bands = len(images)

        # 检查每个图像的形状
        for i, img in enumerate(images):
            logger.info(f'Band {i}: shape={img.shape}, dtype={img.dtype}')

        # 组装数据集元数据
        dataset_meta = {}
        if capture is not None:
            if getattr(capture, 'camera_model', None):
                dataset_meta['camera_model'] = str(capture.camera_model)
            if getattr(capture, 'camera_serial', None):
                dataset_meta['camera_serial'] = str(capture.camera_serial)
            if getattr(capture, 'uuid', None):
                dataset_meta['capture_id'] = str(capture.uuid)
            try:
                utc = capture.utc_time() if hasattr(capture, 'utc_time') else None
                if utc is not None:
                    dataset_meta['utc_time'] = utc.isoformat()
            except Exception:
                pass
            try:
                loc = capture.location() if hasattr(capture, 'location') else None
                if loc is not None:
                    dataset_meta['latitude'] = str(loc[0])
                    dataset_meta['longitude'] = str(loc[1])
                    dataset_meta['altitude'] = str(loc[2])
            except Exception:
                pass
            dataset_meta['calibrated'] = 'true'
            is_panel = bool(getattr(capture, 'is_panel_image', False)) or any(
                bool(getattr(img, 'auto_calibration_image', False)) for img in getattr(capture, 'images', [])
            )
            if is_panel:
                dataset_meta['is_panel_image'] = 'true'
        if metadata:
            for k, v in metadata.items():
                if v is not None:
                    dataset_meta[str(k)] = str(v)

        try:
            from osgeo import gdal, osr
            from osgeo.gdal import GetDriverByName, GDT_Float32
            use_gdal = True
        except ImportError:
            use_gdal = False

        if not use_gdal:
            # 无 GDAL 环境回退：使用 rasterio 或 tifffile
            try:
                import math
                import rasterio
                from rasterio.transform import from_origin
                from rasterio.crs import CRS

                crs_obj = None
                transform_obj = None
                if capture is not None:
                    try:
                        loc = capture.location() if hasattr(capture, 'location') else None
                        if loc is not None and all(v is not None for v in loc):
                            lat, lon, alt = float(loc[0]), float(loc[1]), float(loc[2])
                            if hasattr(capture.images[0], 'focal_length') and capture.images[0].focal_length and alt > 0:
                                gsd = (4.8 * alt) / (float(capture.images[0].focal_length) * cols)
                            else:
                                gsd = 0.08
                            meters_per_degree_lat = 111320.0
                            cos_lat = max(abs(math.cos(math.radians(lat))), 1e-6)
                            meters_per_degree_lon = 111320.0 * cos_lat
                            pixel_size_lat = gsd / meters_per_degree_lat
                            pixel_size_lon = gsd / meters_per_degree_lon
                            top_left_lon = lon - (cols / 2.0) * pixel_size_lon
                            top_left_lat = lat + (rows / 2.0) * pixel_size_lat
                            crs_obj = CRS.from_epsg(4326)
                            transform_obj = from_origin(top_left_lon, top_left_lat, pixel_size_lon, pixel_size_lat)
                    except Exception as geo_err:
                        logger.warning(f'Failed to compute georeference in rasterio fallback: {geo_err}')

                stack = np.stack([img.astype(np.float32) for img in images], axis=0)
                profile = {
                    'driver': 'GTiff',
                    'height': rows,
                    'width': cols,
                    'count': bands,
                    'dtype': 'float32',
                    'compress': 'deflate',
                    'interleave': 'band',
                }
                if crs_obj is not None and transform_obj is not None:
                    profile['crs'] = crs_obj
                    profile['transform'] = transform_obj

                with rasterio.open(output_path, 'w', **profile) as dst:
                    if dataset_meta:
                        dst.update_tags(**dataset_meta)
                    for band_idx in range(bands):
                        dst.write(stack[band_idx], band_idx + 1)
                        b_name = None
                        b_wl = None
                        if band_names and band_idx < len(band_names):
                            b_name = band_names[band_idx]
                        elif capture and band_idx < len(capture.images):
                            b_name = getattr(capture.images[band_idx], 'band_name', None)
                        if wavelengths and band_idx < len(wavelengths):
                            b_wl = wavelengths[band_idx]
                        elif capture and band_idx < len(capture.images):
                            b_wl = getattr(capture.images[band_idx], 'center_wavelength', None)
                        desc = b_name or (f'Band_{band_idx+1}_{b_wl}nm' if b_wl else f'Band_{band_idx+1}')
                        dst.set_band_description(band_idx + 1, str(desc))
                        b_tags = {}
                        if b_name:
                            b_tags['band_name'] = str(b_name)
                        if b_wl:
                            b_tags['wavelength'] = str(b_wl)
                        if b_tags:
                            dst.update_tags(band_idx + 1, **b_tags)
                logger.info(f'Saved GeoTIFF (rasterio fallback): {output_path}')
                return output_path
            except ImportError:
                import tifffile
                stack = np.stack([img.astype(np.float32) for img in images], axis=0)
                tifffile.imwrite(output_path, stack)
                logger.info(f'Saved TIFF (tifffile fallback): {output_path}')
                return output_path

        gdal.UseExceptions()

        logger.info(f'Saving GeoTIFF with {len(images)} bands using GDAL')
        logger.info(f'Creating GeoTIFF: {cols}x{rows} pixels, {bands} bands')

        # 创建 GeoTIFF
        driver = GetDriverByName('GTiff')
        outRaster = driver.Create(
            output_path,
            cols,
            rows,
            bands,
            GDT_Float32,
            options=['INTERLEAVE=BAND', 'COMPRESS=DEFLATE', 'PHOTOMETRIC=MINISBLACK']
        )

        try:
            if outRaster is None:
                raise IOError("Could not create GeoTIFF file")

            if dataset_meta:
                outRaster.SetMetadata(dataset_meta)

            # 设置地理参考信息
            if capture is not None:
                try:
                    # 获取GPS位置
                    location = capture.location() if hasattr(capture, 'location') else None
                    if location is not None:
                        lat, lon, alt = location
                        logger.info(f'Setting georeference: lat={lat}, lon={lon}, alt={alt}')

                        # 创建WGS84坐标系统
                        srs = osr.SpatialReference()
                        srs.ImportFromEPSG(4326)  # WGS84
                        outRaster.SetProjection(srs.ExportToWkt())

                        # 计算地理变换参数
                        # 假设图像中心在GPS位置
                        # 需要估算像素分辨率（米/像素）
                        # 对于RedEdge相机，典型的GSD（地面采样距离）约为8cm @ 120m高度
                        if hasattr(capture.images[0], 'focal_length') and capture.images[0].focal_length:
                            focal_length = capture.images[0].focal_length  # mm
                            sensor_width = 4.8  # mm (RedEdge sensor width)
                            image_width = cols

                            # 计算地面分辨率 (GSD)
                            # GSD = (sensor_width * altitude) / (focal_length * image_width)
                            gsd = (sensor_width * alt) / (focal_length * image_width)
                            logger.info(f'Calculated GSD: {gsd} meters/pixel')
                        else:
                            # 默认分辨率（如果无法计算）
                            gsd = 0.08  # 8cm/pixel
                            logger.warning(f'Using default GSD: {gsd} meters/pixel')

                        # 将GSD转换为度（近似）
                        # 1度纬度 ≈ 111,320米
                        # 1度经度 ≈ 111,320 * cos(latitude)米
                        import math
                        meters_per_degree_lat = 111320.0
                        meters_per_degree_lon = 111320.0 * math.cos(math.radians(lat))

                        pixel_size_lat = gsd / meters_per_degree_lat
                        pixel_size_lon = gsd / meters_per_degree_lon

                        # 计算左上角坐标（图像中心在GPS位置）
                        center_lon = lon
                        center_lat = lat
                        top_left_lon = center_lon - (cols / 2.0) * pixel_size_lon
                        top_left_lat = center_lat + (rows / 2.0) * pixel_size_lat

                        # 设置地理变换
                        # [左上角X, 像素宽度, 旋转, 左上角Y, 旋转, 像素高度(负值)]
                        geotransform = [
                            top_left_lon,
                            pixel_size_lon,
                            0,
                            top_left_lat,
                            0,
                            -pixel_size_lat  # 负值因为Y轴向下
                        ]
                        outRaster.SetGeoTransform(geotransform)
                        logger.info(f'Set geotransform: {geotransform}')
                    elif getattr(capture, 'geotransform', None) and getattr(capture, 'projection', None):
                        outRaster.SetProjection(capture.projection)
                        outRaster.SetGeoTransform(capture.geotransform)

                except Exception as e:
                    logger.warning(f'Failed to set georeference: {e}')

            # 写入每个波段
            for band_idx, img in enumerate(images):
                outband = outRaster.GetRasterBand(band_idx + 1)
                outband.WriteArray(img.astype(np.float32))

                b_name = None
                b_wl = None
                if band_names and band_idx < len(band_names):
                    b_name = band_names[band_idx]
                elif capture and band_idx < len(capture.images):
                    b_name = getattr(capture.images[band_idx], 'band_name', None)

                if wavelengths and band_idx < len(wavelengths):
                    b_wl = wavelengths[band_idx]
                elif capture and band_idx < len(capture.images):
                    b_wl = getattr(capture.images[band_idx], 'center_wavelength', None)

                # 设置波段描述
                if b_name:
                    outband.SetDescription(str(b_name))
                elif b_wl:
                    outband.SetDescription(f'Band_{band_idx+1}_{b_wl}nm')
                else:
                    outband.SetDescription(f'Band_{band_idx+1}')

                band_meta = {}
                if b_name:
                    band_meta['band_name'] = str(b_name)
                if b_wl:
                    band_meta['wavelength'] = str(b_wl)
                if band_meta:
                    outband.SetMetadata(band_meta)

                outband.FlushCache()
                logger.info(f'Wrote band {band_idx + 1}')

        finally:
            outRaster = None  # 关闭文件

        logger.info(f'Saved GeoTIFF: {output_path}')
        return output_path
