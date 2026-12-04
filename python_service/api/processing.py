"""
批处理API
提供批量反射率校正等接口
"""
import os
import uuid
import time
import logging
import threading
from flask import Blueprint, request, jsonify

from services.capture_service import CaptureService
from services.alignment_service import AlignmentService

logger = logging.getLogger(__name__)

processing_bp = Blueprint('processing', __name__)

# 存储正在运行的任务
_running_jobs = {}
_job_lock = threading.Lock()


def _get_option(options, snake_key, camel_key, default):
    """兼容前端 camelCase 与后端 snake_case 选项键名"""
    if snake_key in options:
        return options[snake_key]
    if camel_key in options:
        return options[camel_key]
    return default


def _find_band_index(band_names, target_names, default):
    for idx, name in enumerate(band_names or []):
        low = str(name).strip().lower()
        if low in target_names:
            return idx
    return default


@processing_bp.route('/start', methods=['POST'])
def start_processing():
    """
    启动批量处理任务

    Request Body:
        input_directory: str
        output_directory: str
        panel_image_paths: [str, ...] (可选，定标板图像路径)
        panel_reflectances: [float, ...] (可选，面板反射率)
        panel_irradiance: [float, ...] (可选，已保存的定标记录照度值)
        warp_matrices_path: str (可选，配准矩阵路径)
        options: {
            use_dls: bool,
            generate_thumbnails: bool,
            output_format: "tiff" | "geotiff",
            apply_alignment: bool,
            generate_rgb_preview: bool,
            generate_ndvi: bool
        }

    Returns:
        {
            success: bool,
            job_id: str,
            status: "pending",
            total_captures: int
        }
    """
    try:
        data = request.get_json() or {}

        # 验证必要参数
        if not data.get('input_directory'):
            return jsonify({'success': False, 'error': 'Missing input_directory'}), 400
        if not data.get('output_directory'):
            return jsonify({'success': False, 'error': 'Missing output_directory'}), 400

        input_directory = data['input_directory']
        output_directory = data['output_directory']
        options = data.get('options') or {}

        # 验证目录存在
        if not os.path.isdir(input_directory):
            return jsonify({'success': False, 'error': 'Input directory not found'}), 400

        # 确定照度列表：优先使用传入的定标板图像重新计算，其次使用定标记录中已保存的 panel_irradiance
        irradiance_list = None
        panel_image_paths = data.get('panel_image_paths')
        if panel_image_paths:
            panel_capture = CaptureService.load_capture(panel_image_paths)
            reflectances = data.get('panel_reflectances')
            irradiance_list = CaptureService.calculate_panel_irradiance(panel_capture, reflectances)
        else:
            raw_irr = data.get('panel_irradiance') or data.get('irradiance_list')
            if isinstance(raw_irr, list) and len(raw_irr) >= 5:
                irradiance_list = [float(v) for v in raw_irr[:5]]

        # 加载配准矩阵（如果提供）
        warp_matrices = None
        apply_alignment = _get_option(options, 'apply_alignment', 'applyAlignment', False)
        if data.get('warp_matrices_path') and apply_alignment:
            warp_matrices = AlignmentService.load_warp_matrices(data['warp_matrices_path'])

        # 扫描capture
        captures = _scan_captures(input_directory)
        total_captures = len(captures)

        if total_captures == 0:
            return jsonify({'success': False, 'error': 'No captures found in input directory'}), 400

        # 创建任务
        job_id = str(uuid.uuid4())

        job_info = {
            'id': job_id,
            'status': 'pending',
            'input_directory': input_directory,
            'output_directory': output_directory,
            'irradiance_list': irradiance_list,
            'warp_matrices': warp_matrices,
            'options': options,
            'captures': captures,
            'total_captures': total_captures,
            'processed_captures': 0,
            'succeeded_captures': 0,
            'failed_captures': 0,
            'current_capture': None,
            'error_message': None,
            'errors': [],
            'started_at': None,
            'completed_at': None
        }

        with _job_lock:
            _running_jobs[job_id] = job_info

        # 启动后台线程处理
        thread = threading.Thread(target=_process_job, args=(job_id,))
        thread.daemon = True
        thread.start()

        return jsonify({
            'success': True,
            'job_id': job_id,
            'status': 'pending',
            'total_captures': total_captures
        })

    except Exception as e:
        logger.exception('Error in start_processing')
        return jsonify({'success': False, 'error': str(e)}), 500


@processing_bp.route('/status/<job_id>', methods=['GET'])
def get_status(job_id):
    """获取任务状态"""
    with _job_lock:
        job = _running_jobs.get(job_id)
        if job is None:
            return jsonify({'success': False, 'error': 'Job not found'}), 404
        snapshot = {
            'success': True,
            'job_id': job['id'],
            'status': job['status'],
            'total_captures': job['total_captures'],
            'processed_captures': job['processed_captures'],
            'succeeded_captures': job.get('succeeded_captures', 0),
            'failed_captures': job.get('failed_captures', 0),
            'current_capture': job['current_capture'],
            'error_message': job['error_message'],
            'errors': list(job.get('errors', [])[-10:]),
            'started_at': job['started_at'],
            'completed_at': job['completed_at'],
            'progress': job['processed_captures'] / job['total_captures'] * 100 if job['total_captures'] > 0 else 0
        }

    return jsonify(snapshot)


@processing_bp.route('/cancel/<job_id>', methods=['POST'])
def cancel_job(job_id):
    """取消任务"""
    with _job_lock:
        job = _running_jobs.get(job_id)
        if job:
            job['status'] = 'cancelled'

    return jsonify({'success': True})


@processing_bp.route('/list-jobs', methods=['GET'])
def list_jobs():
    """列出所有任务"""
    with _job_lock:
        jobs = []
        for job_id, job in _running_jobs.items():
            jobs.append({
                'job_id': job['id'],
                'status': job['status'],
                'total_captures': job['total_captures'],
                'processed_captures': job['processed_captures'],
                'started_at': job['started_at'],
                'completed_at': job['completed_at']
            })

    return jsonify({
        'success': True,
        'jobs': jobs
    })


def _scan_captures(directory):
    """扫描目录中的capture（按capture_id分组）"""
    from collections import defaultdict
    import re

    captures = defaultdict(list)

    for filename in sorted(os.listdir(directory)):
        lower_name = filename.lower()
        if not (lower_name.endswith('.tif') or lower_name.endswith('.tiff')):
            continue

        full_path = os.path.join(directory, filename)
        if not os.path.isfile(full_path):
            continue

        # 解析文件名: IMG_XXXX_N.tif / .tiff
        match = re.match(r'^(.+)_(\d+)\.tiff?$', filename, re.IGNORECASE)
        if match:
            capture_id = match.group(1)
            band_index = int(match.group(2))
            captures[capture_id].append({
                'band_index': band_index,
                'path': full_path
            })

    # 只保留有5个波段的capture
    valid_captures = []
    for capture_id, bands in captures.items():
        if len(bands) >= 5:
            # 按波段索引排序
            bands.sort(key=lambda x: x['band_index'])
            valid_captures.append({
                'capture_id': capture_id,
                'image_paths': [b['path'] for b in bands[:5]]
            })

    valid_captures.sort(key=lambda x: x['capture_id'])
    return valid_captures


def _process_job(job_id):
    """后台处理任务"""
    with _job_lock:
        job = _running_jobs.get(job_id)
        if not job:
            return

        job['status'] = 'running'
        job['started_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ')

    try:
        output_directory = job['output_directory']
        irradiance_list = job['irradiance_list']
        warp_matrices = job['warp_matrices']
        options = job['options'] or {}

        apply_alignment = _get_option(options, 'apply_alignment', 'applyAlignment', False)
        use_dls = _get_option(options, 'use_dls', 'useDls', False)
        generate_rgb = _get_option(options, 'generate_rgb_preview', 'generateRgbPreview', False)
        generate_ndvi = _get_option(options, 'generate_ndvi', 'generateNdvi', False)
        generate_thumbnails = _get_option(options, 'generate_thumbnails', 'generateThumbnails', False)

        os.makedirs(output_directory, exist_ok=True)
        succeeded_count = 0
        failed_count = 0
        last_error = None

        for capture_info in job['captures']:
            # 检查是否取消
            with _job_lock:
                if job['status'] == 'cancelled':
                    return

            capture_id = capture_info['capture_id']
            image_paths = capture_info['image_paths']

            with _job_lock:
                job['current_capture'] = capture_id

            try:
                # 加载capture
                capture = CaptureService.load_capture(image_paths)
                logger.info(f'Loaded capture {capture_id} with {len(capture.images)} images')

                # 确定当前 capture 使用的照度
                effective_irradiance = irradiance_list
                if effective_irradiance is None and use_dls and hasattr(capture, 'dls_present') and capture.dls_present():
                    dls_irr = capture.dls_irradiance()
                    if dls_irr and all(v is not None and v > 0 for v in dls_irr):
                        effective_irradiance = list(dls_irr)

                # 转换为反射率或辐射亮度（同步做镜头去畸变，提升后续波段配准精度）
                if effective_irradiance is not None:
                    reflectance_images = CaptureService.convert_to_reflectance(capture, effective_irradiance, undistort=True)
                    logger.info(f'Converted to undistorted reflectance: {len(reflectance_images)} images')
                else:
                    reflectance_images = [
                        img.undistorted_radiance() if hasattr(img, 'undistorted_radiance') else img.radiance()
                        for img in capture.images
                    ]
                    logger.info(f'No irradiance provided, using undistorted radiance: {len(reflectance_images)} images')

                band_names = [img.band_name for img in capture.images]
                wavelengths = [img.center_wavelength for img in capture.images]

                # 应用配准
                if warp_matrices is not None and apply_alignment:
                    reference_band = options.get('reference_band', 1)
                    cropped_dimensions = AlignmentService._calculate_crop_dimensions(
                        capture, warp_matrices, reference_band
                    )

                    aligned_stack = AlignmentService.apply_alignment(
                        capture,
                        warp_matrices,
                        cropped_dimensions=cropped_dimensions,
                        reference_band=reference_band,
                        img_type='reflectance' if effective_irradiance else 'radiance',
                        irradiance_list=effective_irradiance
                    )
                    output_images = [aligned_stack[:, :, i] for i in range(aligned_stack.shape[2])]
                    logger.info(f'Applied alignment: {len(output_images)} output images')
                else:
                    output_images = reflectance_images
                    logger.info(f'No alignment: {len(output_images)} output images')

                # 保存结果
                output_path = os.path.join(output_directory, f'{capture_id}.tif')
                CaptureService.save_as_geotiff(
                    output_images,
                    output_path,
                    capture=capture,
                    wavelengths=wavelengths,
                    band_names=band_names
                )

                # 生成RGB预览
                if generate_rgb and len(output_images) >= 3:
                    import numpy as np
                    stack = np.stack(output_images, axis=-1)
                    red_idx = _find_band_index(band_names, {'red'}, 2)
                    green_idx = _find_band_index(band_names, {'green'}, 1)
                    blue_idx = _find_band_index(band_names, {'blue'}, 0)
                    rgb_path = os.path.join(output_directory, f'{capture_id}_rgb.jpg')
                    AlignmentService.generate_rgb_preview(stack, rgb_path, bands=(red_idx, green_idx, blue_idx))

                # 生成NDVI
                if generate_ndvi and len(output_images) >= 5:
                    import numpy as np
                    stack = np.stack(output_images, axis=-1)
                    nir_idx = _find_band_index(band_names, {'nir'}, 3)
                    red_idx = _find_band_index(band_names, {'red'}, 2)
                    ndvi_path = os.path.join(output_directory, f'{capture_id}_ndvi.jpg')
                    ndvi = AlignmentService.calculate_ndvi(stack, nir_band=nir_idx, red_band=red_idx)
                    AlignmentService.save_ndvi(ndvi, ndvi_path)

                # 生成缩略图
                if generate_thumbnails:
                    _generate_thumbnail(output_images[0], output_directory, capture_id)

                succeeded_count += 1

            except Exception as e:
                failed_count += 1
                last_error = str(e)
                logger.warning(f'Failed to process capture {capture_id}: {e}')
                with _job_lock:
                    job['errors'].append({
                        'capture_id': capture_id,
                        'error': str(e)
                    })

            with _job_lock:
                job['processed_captures'] += 1
                job['succeeded_captures'] = succeeded_count
                job['failed_captures'] = failed_count

        with _job_lock:
            if succeeded_count == 0 and failed_count > 0:
                job['status'] = 'failed'
                job['error_message'] = last_error or 'All captures failed to process'
            else:
                job['status'] = 'completed'
            job['completed_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ')
            job['current_capture'] = None

    except Exception as e:
        logger.exception(f'Error processing job {job_id}')
        with _job_lock:
            job['status'] = 'failed'
            job['error_message'] = str(e)


def _generate_thumbnail(image, output_directory, capture_id, max_size=256):
    """生成缩略图（兼容中文路径）"""
    import cv2
    import numpy as np

    # 归一化
    img = np.nan_to_num(image, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    if img.max() > 1.5:
        p99 = float(np.percentile(img, 99.0))
        if p99 > 0:
            img = img / p99
    img = np.clip(img, 0, 1)
    img = (img * 255).astype(np.uint8)

    # 缩放
    h, w = img.shape[:2]
    scale = max_size / max(h, w)
    new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
    thumbnail = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

    # 保存（支持中文路径）
    thumb_path = os.path.join(output_directory, 'thumbnails', f'{capture_id}_thumb.jpg')
    AlignmentService._save_image_unicode(thumb_path, thumbnail)

    return thumb_path
