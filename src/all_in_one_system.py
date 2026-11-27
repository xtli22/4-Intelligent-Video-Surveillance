# !/usr/bin/env python
# -*- coding: utf-8 -*-

"""
全功能视频监控系统 - 整合所有已开发模块的综合系统
结合了运动特征提取、危险行为识别、Web界面等功能
"""

import os
import sys
import time
import logging
import argparse
import cv2
import numpy as np
import threading
import json
from queue import Queue
from datetime import datetime
import traceback

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("all_in_one_system.log")
    ]
)
logger = logging.getLogger("AllInOneSystem")

# 导入运动特征提取模块
try:
    from models.motion.motion_manager import MotionFeatureManager

    logger.info("成功导入MotionFeatureManager")
except ImportError as e:
    logger.error(f"导入MotionFeatureManager失败: {str(e)}")
    sys.exit(1)

# 导入危险行为识别模块
try:
    from danger_recognizer import DangerRecognizer

    logger.info("成功导入DangerRecognizer")
except ImportError as e:
    logger.error(f"导入DangerRecognizer失败: {str(e)}")
    sys.exit(1)

# 尝试导入Web界面模块
try:
    from flask import Flask, render_template, Response, jsonify, request
    import threading

    HAS_FLASK = True
    logger.info("成功导入Flask Web模块")
except ImportError:
    HAS_FLASK = False
    logger.warning("未找到Flask，Web界面功能将被禁用")

# 尝试导入AI模块
try:
    import torch
    from ultralytics import YOLO

    HAS_AI = True
    logger.info("成功导入AI功能模块")
except ImportError:
    HAS_AI = False
    logger.warning("未找到必要的AI依赖，AI功能将被禁用")

# 尝试导入阶段1检测跟踪流水线
try:
    from detection.detection_pipeline import DetectionPipeline, parse_classes

    HAS_TRACKING = True
    logger.info("成功导入DetectionPipeline")
except ImportError as e:
    HAS_TRACKING = False
    logger.warning(f"检测跟踪流水线不可用: {str(e)}")

# 尝试导入阶段2五类事件规则引擎
try:
    from events.event_engine import EventEngine

    HAS_EVENTS = True
    logger.info("成功导入EventEngine")
except ImportError as e:
    HAS_EVENTS = False
    logger.warning(f"事件规则引擎不可用: {str(e)}")

# 尝试导入阶段3统一告警系统
try:
    from alerting.system import AlertManager
    from alerting.web import create_alert_blueprint

    HAS_ALERTS = True
    logger.info("成功导入AlertManager")
except ImportError as e:
    HAS_ALERTS = False
    logger.warning(f"统一告警系统不可用: {str(e)}")

# 尝试导入阶段4性能监控
try:
    from monitoring.performance_monitor import PerformanceMonitor
    from monitoring.resource_monitor import ResourceMonitor

    HAS_MONITORING = True
    logger.info("成功导入性能监控模块")
except ImportError as e:
    HAS_MONITORING = False
    logger.warning(f"性能监控模块不可用: {str(e)}")


def resolve_template_dir() -> str:
    """返回项目根目录下的 templates/ 绝对路径。

    Flask 的 ``template_folder`` 相对路径是按模块目录（src/）解析的，
    直接写 ``'templates'`` 会去找 ``src/templates``，导致首页 500。
    这里以本文件位置为基准，保证无论从哪个工作目录启动都能找到模板。
    """
    return os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'templates'))


class AllInOneSystem:
    """全功能视频监控系统 - 整合所有模块"""

    def __init__(self, args):
        """初始化系统"""
        self.args = args

        # 启用跟踪时自动开启 AI 检测与事件规则
        if getattr(args, 'enable_tracking', False):
            args.enable_ai = True
            args.enable_events = True

        # 创建输出目录
        os.makedirs(args.output, exist_ok=True)

        # 初始化状态
        self.running = False
        self.paused = False
        self.current_frame = None
        self.processed_frame = None
        self.last_frame_time = 0
        self.fps = 0
        self.frame_count = 0
        self.processed_count = 0
        self.alerts = []
        self.alert_count = 0
        self.events = []
        self.event_count = 0
        self.frames_dropped = 0
        self.video_fps = 0.0
        # 缓存上一次检测/告警结果，供 process_every>1 时跳过帧继续显示（避免框闪烁）
        self._last_object_detections = None
        self._last_danger_alerts = []
        self.start_time = time.time()
        # 采集线程是否已结束（无界面模式下用于让处理线程自然退出）
        self.capture_finished = False

        # 性能监控（阶段4）
        self.perf_monitor = None
        self.resource_monitor = None
        if HAS_MONITORING:
            self.perf_monitor = PerformanceMonitor()
            self.resource_monitor = ResourceMonitor()

        # 线程和队列设置
        self.frame_queue = Queue(maxsize=30)
        self.result_queue = Queue(maxsize=30)
        self.threads = []

        # 初始化运动特征管理器
        self.motion_manager = MotionFeatureManager(
            use_optical_flow=True,
            use_motion_history=args.use_motion_history,
            optical_flow_method='farneback',
            use_gpu=args.use_gpu
        )

        # 初始化危险行为识别器
        danger_config = {
            'feature_count_threshold': args.feature_threshold,
            'motion_area_threshold': args.area_threshold,
            'alert_cooldown': args.alert_cooldown,
            'save_alerts': args.save_alerts,
            'alert_dir': os.path.join(args.output, 'alerts'),
            'min_confidence': args.min_confidence
        }
        self.danger_recognizer = DangerRecognizer(danger_config)

        # 如果指定了警戒区域，添加它
        if args.alert_region:
            try:
                regions = eval(args.alert_region)
                if isinstance(regions, list) and len(regions) >= 3:
                    self.danger_recognizer.add_alert_region(regions, "警戒区")
            except Exception as e:
                logger.error(f"解析警戒区域失败: {str(e)}")

        # 初始化AI模块（如果可用）
        self.ai_model = None
        self.detection_pipeline = None
        if args.enable_ai and HAS_AI:
            # 优先初始化跟踪流水线（内部只加载一次 YOLO 模型）
            if getattr(args, 'enable_tracking', False):
                if HAS_TRACKING:
                    try:
                        self.detection_pipeline = DetectionPipeline(
                            model_path=args.vision_model + ".pt",
                            tracker_config=getattr(args, 'tracker', 'bytetrack.yaml'),
                            device=getattr(args, 'track_device', 'auto'),
                            conf=args.ai_confidence,
                            classes=parse_classes(getattr(args, 'track_classes', None)),
                        )
                        # 复用同一模型实例，避免重复加载
                        self.ai_model = self.detection_pipeline.model
                        logger.info(
                            f"多目标跟踪已启用: tracker={self.detection_pipeline.tracker.tracker_config}, "
                            f"device={self.detection_pipeline.device}"
                        )
                    except Exception as e:
                        logger.error(f"初始化跟踪流水线失败，回退到普通检测: {str(e)}")
                        self.detection_pipeline = None
                else:
                    logger.error("请求启用跟踪，但 DetectionPipeline 导入失败，回退到普通检测")

            # 未使用跟踪流水线时，保持原有 YOLO 加载逻辑
            if self.ai_model is None:
                try:
                    self.ai_model = YOLO(args.vision_model + ".pt")
                    logger.info(f"成功加载AI模型: {args.vision_model}")
                except Exception as e:
                    logger.error(f"加载AI模型失败: {str(e)}")
                    self.ai_model = None

        # 初始化五类事件规则引擎（阶段2）
        self.event_engine = None
        self.alert_manager = None
        if getattr(args, 'enable_events', False):
            if HAS_EVENTS:
                try:
                    self.event_engine = EventEngine(
                        config_path=getattr(args, 'event_rules', 'src/config/event_rules.yaml'))
                    logger.info(f"事件规则引擎已启用，规则: {self.event_engine.enabled_rule_types}")
                except Exception as e:
                    logger.error(f"初始化事件规则引擎失败: {str(e)}")
                    self.event_engine = None
            else:
                logger.warning("请求启用事件规则，但 EventEngine 导入失败")

            # 初始化统一告警系统（阶段3）
            if self.event_engine is not None and HAS_ALERTS:
                try:
                    self.alert_manager = AlertManager(
                        config_path=getattr(args, 'alert_config', 'src/config/alert_config.yaml'))
                    logger.info("统一告警系统已启用")
                except Exception as e:
                    logger.error(f"初始化告警系统失败: {str(e)}")
                    self.alert_manager = None

        # 初始化Web服务器（如果可用且启用）
        self.app = None
        if args.web_interface and HAS_FLASK:
            self.init_web_server()

        # 初始化视频录制器
        self.video_writer = None
        if args.record:
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            output_path = os.path.join(args.output, f"output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.avi")
            self.video_writer = cv2.VideoWriter(output_path, fourcc, 20.0, (args.width, args.height))
            logger.info(f"视频将录制到: {output_path}")

        logger.info("全功能视频监控系统初始化完成")

    def init_web_server(self):
        """初始化Web服务器"""
        self.app = Flask(__name__, template_folder=resolve_template_dir())
        # 注册告警 API（阶段3），不影响原有接口
        if HAS_ALERTS:
            try:
                self.app.register_blueprint(create_alert_blueprint(self.alert_manager))
                logger.info("告警 API Blueprint 已注册")
            except Exception as e:
                logger.error(f"注册告警 API 失败: {str(e)}")

        @self.app.route('/')
        def index():
            return render_template('index.html')

        @self.app.route('/video_feed')
        def video_feed():
            """视频流路由"""
            return Response(self.generate_frames(),
                            mimetype='multipart/x-mixed-replace; boundary=frame')

        @self.app.route('/stats')
        def stats():
            """统计信息API"""
            elapsed = time.time() - self.start_time
            unified_alert_count = 0
            alert_stats = None
            if self.alert_manager is not None:
                alert_stats = self.alert_manager.get_stats()
                unified_alert_count = alert_stats.get("alerts", {}).get("total", 0)
            payload = {
                'fps': self.fps,
                'frame_count': self.frame_count,
                'processed_count': self.processed_count,
                # 传统危险行为告警数；首页“告警数”= alert_count + unified_alert_count
                'alert_count': self.alert_count,
                'unified_alert_count': unified_alert_count,
                'running_time': f"{elapsed:.1f}秒",
                'status': 'Running' if self.running else 'Stopped'
            }
            if self.detection_pipeline is not None:
                payload['tracking'] = self.detection_pipeline.get_stats()
            if alert_stats is not None:
                payload['alerts'] = alert_stats
            return jsonify(payload)

        @self.app.route('/control', methods=['POST'])
        def control():
            """控制API"""
            action = request.json.get('action', '')
            if action == 'start':
                self.running = True
                return jsonify({'status': 'success', 'message': 'System started'})
            elif action == 'stop':
                self.running = False
                return jsonify({'status': 'success', 'message': 'System stopped'})
            elif action == 'pause':
                self.paused = not self.paused
                return jsonify({'status': 'success', 'message': f'System {"paused" if self.paused else "resumed"}'})
            return jsonify({'status': 'error', 'message': f'Unknown action: {action}'})

        def run_web_server():
            """在单独的线程中运行Web服务器"""
            self.app.run(host='0.0.0.0', port=self.args.web_port, debug=False, threaded=True)

        # 启动Web服务器线程
        web_thread = threading.Thread(target=run_web_server)
        web_thread.daemon = True
        web_thread.start()
        logger.info(f"Web服务器已启动，访问 http://localhost:{self.args.web_port}/")

    def generate_frames(self):
        """生成帧序列用于Web流"""
        while True:
            if self.processed_frame is not None:
                ret, buffer = cv2.imencode('.jpg', self.processed_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                frame = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            time.sleep(0.03)  # 约30 FPS

    def start(self):
        """启动系统"""
        self.running = True
        if self.perf_monitor is not None:
            self.perf_monitor.start()

        # 启动捕获线程
        capture_thread = threading.Thread(target=self.capture_thread_func)
        capture_thread.daemon = True
        capture_thread.start()
        self.threads.append(capture_thread)

        # 启动处理线程
        process_thread = threading.Thread(target=self.process_thread_func)
        process_thread.daemon = True
        process_thread.start()
        self.threads.append(process_thread)

        logger.info("全功能视频监控系统已启动")

        # 无界面模式：等待采集/处理线程自然结束，便于自动化测试与性能评估
        if getattr(self.args, 'headless', False):
            logger.info("无界面模式运行")
            try:
                while any(thread.is_alive() for thread in self.threads):
                    time.sleep(0.2)
            except KeyboardInterrupt:
                logger.info("用户中断")
            finally:
                self.stop()
        # 如果没有Web界面，则使用显示循环
        elif not (self.args.web_interface and HAS_FLASK):
            try:
                self.display_loop()
            except KeyboardInterrupt:
                logger.info("用户中断")
            finally:
                self.stop()
        else:
            # 使用Web界面时，主线程等待其他线程
            try:
                while self.running:
                    time.sleep(1.0)
            except KeyboardInterrupt:
                logger.info("用户中断")
            finally:
                self.stop()

    def stop(self):
        """停止系统"""
        self.running = False

        for thread in self.threads:
            if thread.is_alive():
                thread.join(timeout=1.0)

        if self.video_writer is not None:
            self.video_writer.release()

        # 关闭统一告警系统（排空队列）
        if self.alert_manager is not None:
            try:
                self.alert_manager.shutdown()
            except Exception as e:
                logger.error(f"关闭告警系统出错: {str(e)}")

        # 生成报告
        self.generate_report()

        logger.info("全功能视频监控系统已停止")

    def capture_thread_func(self):
        """视频捕获线程"""
        logger.info("开始视频捕获线程")

        # 打开视频源
        if self.args.source.isdigit():
            source = int(self.args.source)
        else:
            source = self.args.source

        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            logger.error(f"无法打开视频源: {source}")
            self.running = False
            return

        # 设置分辨率
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.args.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.args.height)

        # 获取实际分辨率
        actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        logger.info(f"视频分辨率: {actual_width}x{actual_height}")

        # 读取视频原始 FPS（用于把帧号换算成视频时间轴秒数，供事件时间戳/评估使用）
        raw_fps = cap.get(cv2.CAP_PROP_FPS)
        self.video_fps = float(raw_fps) if (raw_fps and raw_fps > 0) else 0.0
        logger.info(f"视频 FPS: {self.video_fps}")

        # 设置摄像头参数（仅用于本地摄像头）
        if source == 0 or (isinstance(source, int) and source >= 0):
            # 尝试设置MJPG格式（如果支持）
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
            # 尝试设置缓冲区大小最小
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # 计算最大帧率
        max_fps = self.args.max_fps
        min_frame_time = 1.0 / max_fps

        frame_count = 0
        last_time = time.time()

        try:
            while self.running:
                # 处理暂停状态
                if self.paused:
                    time.sleep(0.1)
                    continue

                # 限制帧率
                current_time = time.time()
                delta = current_time - last_time
                if delta < min_frame_time:
                    time.sleep(min_frame_time - delta)

                # 读取帧
                ret, frame = cap.read()
                if not ret:
                    if isinstance(source, str) and not source.isdigit():
                        # 视频文件结束
                        logger.info("视频文件播放完毕")
                        if self.args.loop_video:
                            # 重新开始视频
                            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            continue
                        else:
                            self.running = False
                            break
                    else:
                        # 摄像头出错，尝试重新连接
                        logger.warning("视频帧获取失败，尝试重新连接...")
                        time.sleep(0.5)
                        cap.release()
                        cap = cv2.VideoCapture(source)
                        if not cap.isOpened():
                            logger.error("重新连接失败")
                            self.running = False
                            break
                        continue

                # 更新时间和计数
                last_time = time.time()
                frame_count += 1
                self.frame_count = frame_count
                self.current_frame = frame
                if self.perf_monitor is not None:
                    self.perf_monitor.incr_captured()

                # 事件时间戳使用视频时间轴秒数；视频 FPS 未知时回退到系统时间
                if self.video_fps > 0:
                    frame_timestamp = frame_count / self.video_fps
                else:
                    frame_timestamp = last_time

                # 降低分辨率（如果启用）
                if self.args.process_scale < 1.0:
                    h, w = frame.shape[:2]
                    new_width = int(w * self.args.process_scale)
                    new_height = int(h * self.args.process_scale)
                    process_frame = cv2.resize(frame, (new_width, new_height))
                else:
                    process_frame = frame

                # 将帧放入队列
                if not self.frame_queue.full():
                    self.frame_queue.put(
                        (frame_count, process_frame, frame.copy() if process_frame is not frame else None, frame_timestamp))
                else:
                    # 如果队列满了，移除最旧的帧
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.put((frame_count, process_frame,
                                              frame.copy() if process_frame is not frame else None, frame_timestamp))
                    except:
                        pass

                # 达到最大帧数后停止采集（用于自动化测试 / 性能评估）
                max_frames = int(getattr(self.args, 'max_frames', 0) or 0)
                if max_frames > 0 and frame_count >= max_frames:
                    logger.info(f"已达到最大帧数 {max_frames}，停止采集")
                    break

        except Exception as e:
            logger.error(f"视频捕获线程出错: {str(e)}")
            logger.error(traceback.format_exc())
        finally:
            cap.release()
            self.capture_finished = True
            logger.info("视频捕获线程结束")

    def process_thread_func(self):
        """视频处理线程"""
        logger.info("开始视频处理线程")

        prev_frame = None
        processed_count = 0
        process_every = self.args.process_every  # 每N帧处理一次
        last_ai_frame = 0

        try:
            while self.running:
                # 处理暂停状态
                if self.paused:
                    time.sleep(0.1)
                    continue

                # 从队列中获取帧
                try:
                    frame_data = self.frame_queue.get(timeout=1.0)
                except:
                    # 采集已结束且没有待处理帧时，处理线程自然退出
                    if self.capture_finished:
                        logger.info("采集已结束且队列为空，处理线程退出")
                        break
                    continue

                frame_id, process_frame, original_frame, timestamp = frame_data

                # 仅处理每N帧
                if frame_id % process_every == 0:
                    processed_count += 1
                    self.processed_count = processed_count
                    if self.perf_monitor is not None:
                        self.perf_monitor.incr_processed()

                    # 提取运动特征
                    _motion_t0 = time.perf_counter()
                    features = self.motion_manager.extract_features(process_frame, prev_frame)
                    if self.perf_monitor is not None:
                        self.perf_monitor.add_sample("motion", (time.perf_counter() - _motion_t0) * 1000.0)

                    # AI对象检测/多目标跟踪（如果启用）
                    object_detections = None
                    detections = None
                    frame_scale = (1.0, 1.0)
                    if self.ai_model is not None and (frame_id - last_ai_frame) >= self._ai_interval():
                        try:
                            # 轨迹历史按原始视频坐标保存，供后续事件规则使用
                            if self.detection_pipeline is not None:
                                frame_scale = self._compute_frame_scale(process_frame, original_frame)
                            detections, object_detections = self._detect_and_track(
                                process_frame, timestamp=timestamp, frame_scale=frame_scale)
                            last_ai_frame = frame_id
                            # 跳过首帧预热样本，避免 CUDA/模型预热污染统计
                            if (self.perf_monitor is not None and self.detection_pipeline is not None
                                    and self.processed_count > 1):
                                self.perf_monitor.add_sample(
                                    "detection", self.detection_pipeline.tracker.last_detection_ms)
                                self.perf_monitor.add_sample(
                                    "tracking", self.detection_pipeline.tracker.last_total_ms)
                        except Exception as e:
                            logger.error(f"AI处理出错: {str(e)}")

                    # 五类事件规则（阶段2）：Detection/TrackHistory -> EventEngine -> 事件列表
                    if (self.event_engine is not None and self.detection_pipeline is not None
                            and detections is not None):
                        try:
                            frame_size = self._original_frame_size(original_frame, process_frame)
                            _ev_t0 = time.perf_counter()
                            frame_events = self.event_engine.process_frame(
                                self._scale_detections(detections, frame_scale),
                                history=self.detection_pipeline.history,
                                timestamp=timestamp,
                                frame_size=frame_size)
                            if self.perf_monitor is not None:
                                self.perf_monitor.add_sample("event", (time.perf_counter() - _ev_t0) * 1000.0)
                            if frame_events:
                                self.events.extend(frame_events)
                                self.event_count += len(frame_events)
                                for ev in frame_events:
                                    logger.info(f"[事件] {ev.description}")
                                    # 统一告警（阶段3）：Event -> AlertSystem
                                    if self.alert_manager is not None:
                                        try:
                                            _al_t0 = time.perf_counter()
                                            alert = self.alert_manager.submit_event(
                                                ev, original_frame if original_frame is not None else process_frame)
                                            if self.perf_monitor is not None:
                                                self.perf_monitor.add_sample("alert", (time.perf_counter() - _al_t0) * 1000.0)
                                            if alert is not None:
                                                logger.info(
                                                    f"[告警] {alert.severity}/{alert.event_type} "
                                                    f"{alert.alert_id}: {alert.description}")
                                        except Exception as e:
                                            logger.error(f"告警提交出错: {str(e)}")
                        except Exception as e:
                            logger.error(f"事件规则处理出错: {str(e)}")

                    # 检测危险行为
                    alerts = self.danger_recognizer.process_frame(process_frame, features, object_detections)

                    # 更新告警统计
                    if alerts:
                        self.alerts = alerts
                        self.alert_count += len(alerts)

                    # 缓存本次检测/告警结果，供跳过帧继续显示（避免框闪烁）
                    if object_detections is not None:
                        self._last_object_detections = object_detections
                    self._last_danger_alerts = alerts

                    # 可视化结果
                    vis_frame = self.visualize_frame(
                        original_frame if original_frame is not None else process_frame,
                        process_frame, features, alerts, object_detections)
                    prev_frame = process_frame.copy()
                else:
                    # 对于跳过处理的帧，仍显示上一次的检测框（避免框闪烁）
                    vis_frame = self.visualize_frame(
                        original_frame if original_frame is not None else process_frame, process_frame,
                        None, self._last_danger_alerts, self._last_object_detections)

                # 保存处理后的帧
                self.processed_frame = vis_frame

                # 计算FPS
                elapsed = time.time() - self.start_time
                self.fps = self.frame_count / elapsed if elapsed > 0 else 0

                # 录制视频
                if self.video_writer is not None:
                    # 确保尺寸匹配
                    if vis_frame.shape[1] != self.args.width or vis_frame.shape[0] != self.args.height:
                        vis_frame_resized = cv2.resize(vis_frame, (self.args.width, self.args.height))
                        self.video_writer.write(vis_frame_resized)
                    else:
                        self.video_writer.write(vis_frame)

                # 清理帧队列以保持低延迟
                while self.frame_queue.qsize() > 5:
                    try:
                        self.frame_queue.get_nowait()
                        self.frames_dropped += 1
                        if self.perf_monitor is not None:
                            self.perf_monitor.incr_dropped()
                    except:
                        break

        except Exception as e:
            logger.error(f"视频处理线程出错: {str(e)}")
            logger.error(traceback.format_exc())
        finally:
            logger.info("视频处理线程结束")

    def _ai_interval(self):
        """返回检测/跟踪间隔（以处理帧计）。

        跟踪模式下为跟踪保留的独立参数（默认每帧跟踪），
        非跟踪模式下沿用原有 `--ai_interval`。
        """
        if self.detection_pipeline is not None:
            return max(1, int(getattr(self.args, 'track_interval', 1)))
        return max(1, int(self.args.ai_interval))

    @staticmethod
    def _compute_frame_scale(process_frame, original_frame):
        """计算处理帧 -> 原始视频帧的坐标缩放比例 (sx, sy)。"""
        if original_frame is None:
            return 1.0, 1.0
        ph, pw = process_frame.shape[:2]
        oh, ow = original_frame.shape[:2]
        if pw <= 0 or ph <= 0:
            return 1.0, 1.0
        return ow / pw, oh / ph

    @staticmethod
    def _scale_detections(detections, frame_scale):
        """把 Detection 列表还原到原始视频帧坐标（与轨迹历史、YAML 配置一致）。"""
        sx, sy = frame_scale
        if (sx, sy) == (1.0, 1.0):
            return detections
        return [d.scale(sx, sy) for d in detections]

    @staticmethod
    def _original_frame_size(original_frame, process_frame):
        """返回原始视频帧 (width, height)。"""
        if original_frame is not None:
            return original_frame.shape[1], original_frame.shape[0]
        if process_frame is not None:
            return process_frame.shape[1], process_frame.shape[0]
        return None

    @staticmethod
    def _detections_to_legacy(detections):
        """把 Detection 列表转换为旧版检测字典，供原有告警/可视化逻辑复用。"""
        legacy = []
        for det in detections:
            legacy.append({
                'bbox': [int(round(v)) for v in det.bbox],
                'class': det.class_name,
                'confidence': float(det.confidence),
                'track_id': det.track_id,
            })
        return legacy

    def _detect_and_track(self, process_frame, timestamp=None, frame_scale=(1.0, 1.0)):
        """执行一帧检测/跟踪。

        Returns:
            (detections, legacy_detections)
            - detections: Detection 列表；未启用跟踪时为 None
            - legacy_detections: 旧版字典列表，供 DangerRecognizer/可视化使用
        """
        if self.detection_pipeline is not None:
            detections = self.detection_pipeline.process_frame(
                process_frame, timestamp=timestamp, frame_scale=frame_scale)
            return detections, self._detections_to_legacy(detections)

        results = self.ai_model(process_frame)
        return None, self._parse_ai_results(results)

    def _parse_ai_results(self, results):
        """解析AI检测结果"""
        detections = []
        for r in results:
            boxes = r.boxes
            for box in boxes:
                if box.conf.item() > self.args.ai_confidence:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    cls = int(box.cls.item())
                    conf = box.conf.item()
                    detections.append({
                        'bbox': [int(x1), int(y1), int(x2), int(y2)],
                        'class': r.names[cls],
                        'confidence': conf
                    })
        return detections

    def visualize_frame(self, original_frame, process_frame=None, features=None, alerts=None, detections=None):
        """可视化处理结果"""
        if original_frame is None:
            return np.zeros((480, 640, 3), dtype=np.uint8)

        vis_frame = original_frame.copy()

        # 如果启用简洁模式，则跳过复杂的可视化
        if self.args.minimal_ui:
            # 仅显示简单的状态信息
            self._add_minimal_info(vis_frame)
            return vis_frame

        # 可视化特征（如果有）
        if features and process_frame is not None:
            try:
                # 绘制特征
                vis_frame = self.motion_manager.visualize_features(vis_frame, features)
            except Exception as e:
                logger.error(f"可视化特征出错: {str(e)}")

        # 可视化AI检测/跟踪结果（如果有）
        if detections:
            # 检测框基于 process_frame，需按比例映射到当前显示帧（原图）
            vis_h, vis_w = vis_frame.shape[:2]
            if process_frame is not None:
                proc_h, proc_w = process_frame.shape[:2]
            else:
                proc_h, proc_w = vis_h, vis_w
            sx = vis_w / proc_w if proc_w > 0 else 1.0
            sy = vis_h / proc_h if proc_h > 0 else 1.0

            for det in detections:
                try:
                    x1, y1, x2, y2 = det['bbox']
                    if (sx, sy) != (1.0, 1.0):
                        x1, y1, x2, y2 = int(x1 * sx), int(y1 * sy), int(x2 * sx), int(y2 * sy)

                    cls = det['class']
                    conf = det['confidence']
                    track_id = det.get('track_id')

                    color = (0, 255, 0)  # 绿色
                    cv2.rectangle(vis_frame, (x1, y1), (x2, y2), color, 2)
                    label = f"{cls} {conf:.2f}"
                    if track_id is not None:
                        label += f" ID:{track_id}"
                    cv2.putText(vis_frame, label, (x1, max(12, y1 - 10)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                except Exception as e:
                    logger.error(f"可视化检测结果出错: {str(e)}")

        # 可视化危险行为告警（如果有）
        if alerts:
            try:
                # 使用危险识别器的可视化功能
                vis_frame = self.danger_recognizer.visualize(vis_frame, alerts, features)
            except Exception as e:
                logger.error(f"可视化告警出错: {str(e)}")

        # 添加系统状态信息
        self._add_system_info(vis_frame)

        return vis_frame

    def _add_system_info(self, frame):
        """添加系统状态信息到帧"""
        h, w = frame.shape[:2]

        # 绘制系统信息背景
        cv2.rectangle(frame, (w - 240, 0), (w, 200), (0, 0, 0, 0.5), -1)

        # 显示基本信息
        active_tracks = len(self.detection_pipeline.active_track_ids) if self.detection_pipeline is not None else 0
        info_items = [
            f"FPS: {self.fps:.1f}",
            f"Frames: {self.frame_count}",
            f"Processed: {self.processed_count}",
            f"Alerts: {self.alert_count}",
            f"Tracks: {active_tracks}",
            f"Runtime: {time.time() - self.start_time:.0f}s"
        ]

        for i, info in enumerate(info_items):
            cv2.putText(frame, info, (w - 230, 25 * (i + 1)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

        # 显示当前模式
        mode_text = "Mode: "
        if self.args.enable_ai and self.ai_model is not None:
            mode_text += "AI+"
        if self.detection_pipeline is not None:
            mode_text += "Track+"
        mode_text += "Motion"
        cv2.putText(frame, mode_text, (w - 230, 25 * (len(info_items) + 1)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 255, 100), 1)

    def _add_minimal_info(self, frame):
        """添加最小化的系统信息到帧"""
        h, w = frame.shape[:2]

        # 仅在左上角显示FPS和告警数
        cv2.putText(frame, f"FPS: {self.fps:.1f}", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1)

        # 如果有告警，显示红色警告
        if self.alert_count > 0:
            cv2.putText(frame, f"Alerts: {self.alert_count}", (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 1)

    def display_loop(self):
        """显示循环"""
        logger.info("开始显示循环")

        try:
            while self.running:
                # 显示处理后的帧
                if self.processed_frame is not None:
                    cv2.imshow("Video Surveillance System", self.processed_frame)

                # 检查键盘输入
                key = cv2.waitKey(1) & 0xFF
                if key == 27:  # Esc键退出
                    logger.info("用户按下Esc键，退出")
                    break
                elif key == ord('p'):  # 'p'键暂停/继续
                    self.paused = not self.paused
                    logger.info(f"系统{'暂停' if self.paused else '继续'}")
                elif key == ord('s'):  # 's'键保存当前帧
                    if self.processed_frame is not None:
                        save_path = os.path.join(self.args.output,
                                                 f"frame_{self.frame_count}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
                        cv2.imwrite(save_path, self.processed_frame)
                        logger.info(f"已保存当前帧: {save_path}")
                elif key == ord('r'):  # 'r'键重置统计
                    self.danger_recognizer.reset_stats()
                    self.alert_count = 0
                    logger.info("已重置统计信息")

                # 避免CPU占用过高
                time.sleep(0.01)

        except Exception as e:
            logger.error(f"显示循环出错: {str(e)}")
        finally:
            cv2.destroyAllWindows()
            logger.info("显示循环结束")

    def generate_report(self):
        """生成报告"""
        elapsed = time.time() - self.start_time
        avg_fps = self.frame_count / elapsed if elapsed > 0 else 0
        processed_ratio = self.processed_count / max(1, self.frame_count) * 100

        report = "\n==== 系统报告 ====\n"
        report += f"运行时间: {elapsed:.2f} 秒\n"
        report += f"总帧数: {self.frame_count}\n"
        report += f"处理帧数: {self.processed_count} ({processed_ratio:.1f}%)\n"
        report += f"平均帧率: {avg_fps:.2f} FPS\n"
        report += f"告警总数: {self.alert_count}\n"

        # 添加告警分类统计
        alert_stats = self.danger_recognizer.get_alert_stats()
        report += "\n告警分类统计:\n"
        for alert_type, count in alert_stats.items():
            if count > 0:
                report += f"  - {alert_type}: {count}\n"

        # 添加多目标跟踪统计
        if self.detection_pipeline is not None:
            stats = self.detection_pipeline.get_stats()
            report += "\n多目标跟踪统计:\n"
            report += f"  - 设备: {stats['device']}\n"
            report += f"  - 跟踪器: {stats['tracker']}\n"
            report += f"  - 跟踪帧数: {stats['frame_count']}\n"
            report += f"  - 当前活跃 Track: {stats['tracked_targets']} {stats['active_track_ids']}\n"
            report += f"  - 平均检测耗时: {stats['avg_detection_ms']} ms\n"
            report += f"  - 平均跟踪耗时: {stats['avg_tracking_ms']} ms\n"
            report += f"  - 平均总耗时: {stats['avg_total_ms']} ms\n"

        # 添加五类事件统计（阶段2）
        if self.event_engine is not None:
            event_stats = self.event_engine.get_stats()
            report += "\n事件规则统计:\n"
            report += f"  - 启用规则: {event_stats['enabled_rules']}\n"
            report += f"  - 事件总数: {self.event_count}\n"
            for event_type, count in event_stats['event_counts'].items():
                if count > 0:
                    report += f"  - {event_type}: {count}\n"
            recent = self.event_engine.recent_events(10)
            if recent:
                report += "  - 最近事件:\n"
                for ev in recent[-5:]:
                    report += f"      [{ev.event_type}] {ev.description}\n"

        # 添加统一告警统计（阶段3）
        if self.alert_manager is not None:
            alert_stats = self.alert_manager.get_stats()
            counters = alert_stats['counters']
            alert_summary = alert_stats['alerts']
            report += "\n统一告警统计:\n"
            report += f"  - 告警总数: {alert_summary['total']}\n"
            report += f"  - 新生成: {counters['created']}, 去重拦截: {counters['deduplicated']}\n"
            report += f"  - 截图成功: {counters['screenshot_saved']}, 失败: {counters['screenshot_failed']}\n"
            report += f"  - 持久化成功: {counters['persist_saved']}, 失败: {counters['persist_failed']}\n"
            if alert_summary['by_event_type']:
                report += f"  - 按类型: {alert_summary['by_event_type']}\n"
            if alert_summary['by_severity']:
                report += f"  - 按级别: {alert_summary['by_severity']}\n"

        # 添加性能统计（阶段4）
        if self.perf_monitor is not None:
            perf = self.perf_monitor.to_dict()
            report += "\n性能统计:\n"
            report += f"  - 采集帧数: {perf['frames_captured']}\n"
            report += f"  - 处理帧数: {perf['frames_processed']}\n"
            report += f"  - 丢弃帧数: {perf['frames_dropped']} (丢帧率 {perf['drop_ratio']*100:.1f}%)\n"
            report += f"  - 采集 FPS: {perf['capture_fps']}\n"
            report += f"  - 光流 FPS: {perf['motion_fps']}\n"
            report += f"  - 检测 FPS: {perf['detection_fps']}\n"
            report += f"  - 跟踪 FPS: {perf['tracking_fps']}\n"
            report += f"  - 事件 FPS: {perf['event_fps']}\n"
            report += f"  - 告警 FPS: {perf['alert_fps']}\n"
            report += f"  - 端到端 FPS: {perf['end_to_end_fps']}\n"
            lat = perf['latency']
            for stage, label in (("motion", "光流"), ("detection", "检测"),
                                 ("tracking", "跟踪"), ("event", "事件"), ("alert", "告警")):
                s = lat.get(stage, {})
                if s.get("count", 0) > 0:
                    report += f"  - {label}延迟: 均值 {s['mean_ms']}ms, P50 {s['p50_ms']}ms, "
                    report += f"P95 {s['p95_ms']}ms, 最大 {s['max_ms']}ms\n"
            if self.resource_monitor is not None:
                res = self.resource_monitor.sample()
                report += f"  - CPU: {res.get('cpu_percent')}%, 进程内存: {res.get('process_rss_mb')} MB\n"
                gpu = res.get('gpu') or {}
                if gpu.get('allocated_mb') is not None:
                    report += (f"  - GPU 显存: PyTorch 已分配 {gpu.get('allocated_mb')} MB"
                               f" (峰值 {gpu.get('peak_allocated_mb')} MB),"
                               f" 保留 {gpu.get('reserved_mb')} MB\n")
                if gpu.get('nvidia_smi_used_mb') is not None:
                    report += f"  - nvidia-smi 设备显存: {gpu.get('nvidia_smi_used_mb')} MB\n"

        # 添加系统配置信息
        report += "\n系统配置:\n"
        for arg, value in vars(self.args).items():
            report += f"  - {arg}: {value}\n"

        logger.info(report)

        # 保存机器可读的性能 JSON（供最终评估报告汇总）
        if self.perf_monitor is not None:
            try:
                perf_data = self.perf_monitor.to_dict()
                if self.resource_monitor is not None:
                    self.resource_monitor.sample()
                    perf_data["resources"] = self.resource_monitor.summary()
                perf_data["video_fps"] = self.video_fps
                perf_path = os.path.join(self.args.output, "performance.json")
                with open(perf_path, 'w', encoding='utf-8') as f:
                    json.dump(perf_data, f, ensure_ascii=False, indent=2)
                logger.info(f"性能报告已保存到: {perf_path}")
            except Exception as e:
                logger.error(f"保存性能报告失败: {str(e)}")

        # 保存报告到文件
        report_path = os.path.join(self.args.output, f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)

        logger.info(f"报告已保存到: {report_path}")


def build_arg_parser():
    """构建命令行参数解析器（供 main 与自动化测试复用）。"""
    parser = argparse.ArgumentParser(description='全功能视频监控系统')

    # 输入参数
    parser.add_argument('--source', type=str, default='0', help='视频源 (0表示摄像头, 或者是视频文件路径)')
    parser.add_argument('--width', type=int, default=640, help='视频宽度')
    parser.add_argument('--height', type=int, default=480, help='视频高度')
    parser.add_argument('--loop_video', action='store_true', help='循环播放视频文件')

    # 处理参数
    parser.add_argument('--process_every', type=int, default=3, help='每N帧处理一次')
    parser.add_argument('--process_scale', type=float, default=1.0, help='处理分辨率缩放比例 (0.5=半分辨率)')
    parser.add_argument('--max_fps', type=int, default=30, help='最大帧率')
    parser.add_argument('--use_gpu', action='store_true', help='使用GPU加速')
    parser.add_argument('--use_motion_history', action='store_true', help='使用运动历史')
    parser.add_argument('--minimal_ui', action='store_true', help='使用最小化界面')

    # 危险行为检测参数
    parser.add_argument('--feature_threshold', type=int, default=80, help='特征点数量阈值')
    parser.add_argument('--area_threshold', type=float, default=0.05, help='运动区域阈值')
    parser.add_argument('--alert_cooldown', type=int, default=10, help='告警冷却帧数')
    parser.add_argument('--min_confidence', type=float, default=0.5, help='最小置信度')
    parser.add_argument('--alert_region', type=str,
                        help='警戒区域, 格式为坐标点列表, 例如: "[(100,100), (300,100), (300,300), (100,300)]"')

    # AI参数
    parser.add_argument('--enable_ai', action='store_true', help='启用AI功能')
    parser.add_argument('--vision_model', type=str, default='yolov8n', help='使用的视觉模型')
    parser.add_argument('--ai_interval', type=int, default=20, help='AI处理间隔帧数')
    parser.add_argument('--ai_confidence', type=float, default=0.4, help='AI检测置信度阈值')

    # 多目标跟踪参数（阶段1）
    parser.add_argument('--enable_tracking', action='store_true',
                        help='启用 YOLOv8n + ByteTrack 多目标跟踪（自动开启 --enable_ai）')
    parser.add_argument('--tracker', type=str, default='bytetrack.yaml',
                        help='跟踪器配置（名称或 yaml 路径）')
    parser.add_argument('--track_device', type=str, default='auto',
                        help='跟踪推理设备: auto / cpu / 0')
    parser.add_argument('--track_interval', type=int, default=1,
                        help='跟踪间隔（以处理帧计，1 表示每个处理帧都跟踪）')
    parser.add_argument('--track_classes', type=str, default='',
                        help='只跟踪的类别ID或名称，逗号分隔，如 person,knife')

    # 五类事件规则参数（阶段2）
    parser.add_argument('--enable_events', action='store_true',
                        help='启用五类事件规则引擎（--enable_tracking 会自动开启）')
    parser.add_argument('--event_rules', type=str, default='src/config/event_rules.yaml',
                        help='事件规则配置文件路径')

    # 统一告警系统参数（阶段3）
    parser.add_argument('--alert_config', type=str, default='src/config/alert_config.yaml',
                        help='告警系统配置文件路径')

    # 自动化测试 / 性能评估
    parser.add_argument('--max_frames', type=int, default=0, help='最大处理帧数，0 表示不限制')
    parser.add_argument('--headless', action='store_true', help='无界面模式（不显示窗口）')

    # Web界面参数
    parser.add_argument('--web_interface', action='store_true', help='启用Web界面')
    parser.add_argument('--web_port', type=int, default=5000, help='Web服务器端口')

    # 输出参数
    parser.add_argument('--output', type=str, default='system_output', help='输出目录')
    parser.add_argument('--record', action='store_true', help='记录视频')
    parser.add_argument('--save_alerts', action='store_true', help='保存告警帧')

    return parser


def parse_args(argv=None):
    """解析命令行参数。"""
    return build_arg_parser().parse_args(argv)


def main():
    """主函数"""
    args = parse_args()
    system = AllInOneSystem(args)
    system.start()


if __name__ == "__main__":
    main()
