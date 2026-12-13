import re
import threading
import time
from pathlib import Path
from typing import Any, List, Dict, Tuple, Optional

from apscheduler.triggers.interval import IntervalTrigger

from app.sdk.cache import cached
from app.sdk.classification import classify_media
from app.sdk.config import settings
from app.sdk.events import eventmanager, Event
from app.sdk.media import MediaInfo, MetaInfoPath
from app.sdk.services import MediaServerHelper
from app.sdk.logging import logger
from app.plugins import _PluginBase
from app.schemas import WebhookEventInfo, ServiceInfo, MediaServerItem, TransferInfo, RefreshMediaItem
from app.schemas.types import EventType, MediaSource, MediaType, MediaImageType, NotificationType
from app.sdk.media import resolve_media_identity
from app.sdk.network import WebUtils


class MediaServerSuite(_PluginBase):
    """
    媒体库通知与刷新插件（合并自 jxxghp/MoviePilot-Plugins 的 MediaServerMsg 与 MediaServerRefresh）

    功能：
    1. 监听 Emby/Jellyfin/Plex 等媒体服务器的 Webhook 事件并发送通知（支持 TV 剧集入库聚合）
    2. 在媒体入库完成后自动按延迟防抖刷新 Emby/Jellyfin/Plex 海报墙
    """

    # 常量定义
    DEFAULT_EXPIRATION_TIME = 600                  # 默认过期时间（秒）
    DEFAULT_AGGREGATE_TIME = 15                   # 默认聚合时间（秒）
    DEDUPE_EXPIRATION_TIME = 30                    # 去重缓存过期时间（秒）
    SHUTDOWN_TIMEOUT = 3.0                        # 生命周期收敛总预算（秒）

    # 插件基本信息
    plugin_name = "媒体库通知与刷新"
    # 插件描述
    plugin_desc = "发送 Emby/Jellyfin/Plex 服务器的播放、入库通知，并在入库后自动刷新海报墙。"
    # 插件图标
    plugin_icon = "mediaplay.png"
    # 插件版本
    plugin_version = "3.0.2"
    # 插件作者
    plugin_author = "marvin"
    # 作者主页
    author_url = "https://github.com/marvin-ke"
    # 插件配置项ID前缀
    plugin_config_prefix = "mediaserversuite_"
    # 加载顺序
    plugin_order = 14
    # 可使用的用户级别
    auth_level = 1

    # 插件运行时状态配置
    _enabled = False                           # 插件是否启用
    _notify_enabled = True                     # 是否启用 Webhook 通知
    _refresh_enabled = True                    # 是否启用入库自动刷新
    _refresh_delay = 0                         # 刷新延迟（秒）
    _meta_refresh_enabled = False              # 是否启用定时元数据刷新
    _meta_refresh_mode = "missing"             # 元数据刷新模式：missing/full
    _meta_refresh_interval = 24                # 元数据定时刷新间隔（小时）
    _meta_refresh_libraries = ""               # 指定刷新媒体库（逗号分隔）
    _image_type = "auto"                       # 通知图片类型：auto/poster/backdrop
    _add_play_link = False                     # 是否添加播放链接
    _mediaservers = None                       # 媒体服务器列表
    _types = []                                # 启用的消息类型
    _webhook_msg_keys = {}                     # Webhook消息去重缓存
    _aggregate_enabled = True                   # 是否启用TV剧集聚合功能

    # TV剧集消息聚合配置
    _aggregate_time = DEFAULT_AGGREGATE_TIME   # 聚合时间窗口（秒）
    # 待聚合的消息 {series_key: [event_info, ...]}
    _pending_messages = {}
    _aggregate_timers = {}                     # 聚合定时器 {series_key: timer}

    # Webhook事件映射配置
    _webhook_actions = {
        "library.new": "新入库",
        "ItemAdded": "新入库",
        "library.deleted": "已删除",
        "ItemDeleted": "已删除",
        "system.notificationtest": "测试",
        "playback.start": "开始播放",
        "playback.stop": "停止播放",
        "user.authenticated": "登录成功",
        "user.authenticationfailed": "登录失败",
        "media.play": "开始播放",
        "media.stop": "停止播放",
        "PlaybackStart": "开始播放",
        "PlaybackStop": "停止播放",
        "item.rate": "标记了"
    }

    # Jellyfin Webhook 新增/删除媒体事件映射
    _webhook_event_aliases = {
        "ItemAdded": "library.new",
        "ItemDeleted": "library.deleted",
    }

    # 媒体服务器默认图标
    _webhook_images = {
        "emby": "https://emby.media/notificationicon.png",
        "plex": "https://www.plex.tv/wp-content/uploads/2022/04/new-logo-process-lines-gray.png",
        "jellyfin": "https://play-lh.googleusercontent.com/SCsUK3hCCRqkJbmLDctNYCfehLxsS4ggD1ZPHIFrrAN1Tn9yhjmGMPep2D9lMaaa9eQi"
    }

    def __init__(self):
        """初始化插件依赖及聚合 Timer 的实例级生命周期状态。"""
        super().__init__()
        self._initialize_lifecycle_state()
        logger.debug("媒体服务器消息插件初始化完成")

    def _initialize_lifecycle_state(self) -> None:
        """建立 admission、活动操作计数和 Timer owner 容器。"""
        self._lifecycle_condition = threading.Condition(threading.RLock())
        self._accepting_events = False
        self._active_operations = 0
        self._ignore_usernames = []
        self._pending_messages = {}
        self._aggregate_timers = {}
        self._owned_timers = set()
        self._in_delay = False
        self._pending_items = []
        self._end_time = 0.0
        self._refresh_lock = threading.Lock()

    def init_plugin(self, config: dict = None):
        """
        初始化插件配置

        Args:
            config (dict, optional): 插件配置参数
        """
        if not self._quiesce():
            logger.error("媒体服务器通知聚合任务尚未退出，跳过本次重新初始化")
            return

        with self._lifecycle_condition:
            if config:
                self._enabled = config.get("enabled")
                self._notify_enabled = config.get("notify_enabled", True)
                self._refresh_enabled = config.get("refresh_enabled", True)
                self._refresh_delay = config.get("refresh_delay") or 0
                self._meta_refresh_enabled = bool(config.get("meta_refresh_enabled", False))
                self._meta_refresh_mode = str(config.get("meta_refresh_mode") or "missing")
                self._meta_refresh_interval = int(config.get("meta_refresh_interval") or 0)
                self._meta_refresh_libraries = str(config.get("meta_refresh_libraries") or "")
                self._image_type = str(config.get("image_type") or "auto")
                self._types = config.get("types") or []
                self._mediaservers = config.get("mediaservers") or []
                self._add_play_link = config.get("add_play_link", False)
                self._aggregate_enabled = config.get("aggregate_enabled", False)
                usernames = config.get("ignore_usernames")
                self._ignore_usernames = [
                    name for name in usernames if isinstance(name, str) and name
                ] if isinstance(usernames, list) else []
                self._aggregate_time = int(config.get(
                    "aggregate_time", self.DEFAULT_AGGREGATE_TIME))
                if self._enabled and bool(config.get("meta_refresh_run_once", False)):
                    cfg_copy = dict(config)
                    cfg_copy["meta_refresh_run_once"] = False
                    self.update_config(cfg_copy)
                    threading.Thread(target=self.run_meta_refresh, daemon=True).start()
            self._pending_messages = {}
            self._aggregate_timers = {}
            self._owned_timers = set()
            self._accepting_events = True

    def _begin_operation(self) -> bool:
        """在 admission 开放时登记一个必须由关闭流程等待的活动操作。"""
        with self._lifecycle_condition:
            if not self._accepting_events:
                return False
            self._active_operations += 1
            return True

    def _finish_operation(self) -> None:
        """释放活动操作计数，并唤醒正在等待收敛的关闭流程。"""
        with self._lifecycle_condition:
            self._active_operations -= 1
            self._lifecycle_condition.notify_all()

    def _reap_finished_timers_locked(self) -> None:
        """移除已经终止的 Timer；调用方必须持有生命周期条件锁。"""
        self._owned_timers = {
            timer for timer in self._owned_timers if timer.is_alive()
        }
        for series_id, timer in list(self._aggregate_timers.items()):
            if not timer.is_alive():
                self._aggregate_timers.pop(series_id, None)

    def service_infos(self, type_filter: Optional[str] = None) -> Optional[Dict[str, ServiceInfo]]:
        """
        获取媒体服务器信息服务信息

        Args:
            type_filter (str, optional): 媒体服务器类型过滤器

        Returns:
            Dict[str, ServiceInfo]: 活跃的媒体服务器服务信息字典
        """
        if not self._mediaservers:
            logger.warning("尚未配置媒体服务器，请检查配置")
            return None

        services = MediaServerHelper().get_services(
            type_filter=type_filter, name_filters=self._mediaservers)
        if not services:
            logger.warning("获取媒体服务器实例失败，请检查配置")
            return None

        active_services = {}
        for service_name, service_info in services.items():
            if service_info.instance.is_inactive():
                logger.warning(f"媒体服务器 {service_name} 未连接，请检查配置")
            else:
                active_services[service_name] = service_info

        if not active_services:
            logger.warning("没有已连接的媒体服务器，请检查配置")
            return None

        return active_services

    def service_info(self, name: str) -> Optional[ServiceInfo]:
        """
        根据名称获取特定媒体服务器服务信息

        Args:
            name (str): 媒体服务器名称

        Returns:
            ServiceInfo: 媒体服务器服务信息
        """
        service_infos = self.service_infos() or {}
        return service_infos.get(name)

    def get_state(self) -> bool:
        """
        获取插件状态

        Returns:
            bool: 插件是否启用
        """
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        """
        获取插件命令
        （当前未实现）

        Returns:
            List[Dict[str, Any]]: 空列表
        """
        pass

    def get_service(self) -> List[Dict[str, Any]]:
        services: List[Dict[str, Any]] = []
        if self._enabled and self._meta_refresh_enabled and self._meta_refresh_interval > 0:
            services.append({
                "id": "MediaServerSuiteMetaRefresh",
                "name": "媒体库元数据定时刷新",
                "trigger": IntervalTrigger(hours=max(1, int(self._meta_refresh_interval))),
                "func": self.run_meta_refresh,
                "kwargs": {},
            })
        return services

    def get_api(self) -> List[Dict[str, Any]]:
        """
        获取插件API
        （当前未实现）

        Returns:
            List[Dict[str, Any]]: 空列表
        """
        pass

    def _get_user_options(self) -> List[dict]:
        """读取 Emby、Jellyfin、Plex 的用户名，失败时保留已选用户。"""
        names = dict.fromkeys(self._ignore_usernames or [])
        try:
            services = MediaServerHelper().get_services()
        except Exception:
            logger.warning("获取媒体服务器列表失败，保留已选忽略用户")
            services = {}
        for service in services.values():
            if service.type not in ("emby", "jellyfin", "plex"):
                continue
            response = None
            try:
                if service.type == "plex":
                    response = service.instance.get_data(endpoint="/accounts")
                else:
                    response = service.instance.get_data(url="[HOST]Users?api_key=[APIKEY]")
                if response is None or response.status_code != 200:
                    logger.warning("获取媒体服务器用户列表失败，请检查连接与用户管理权限")
                    continue
                users = response.json()
                if service.type == "plex":
                    container = users.get("MediaContainer") if isinstance(users, dict) else None
                    users = container.get("Account", []) if isinstance(container, dict) else None
                if not isinstance(users, list):
                    logger.warning("媒体服务器用户列表格式异常，保留已选忽略用户")
                    continue
                for user in users:
                    field = "name" if service.type == "plex" else "Name"
                    name = user.get(field) if isinstance(user, dict) else None
                    if isinstance(name, str) and name:
                        names[name] = None
            except Exception:
                logger.warning("获取媒体服务器用户列表失败，保留已选忽略用户")
            finally:
                if response is not None:
                    response.close()
        return [{"title": name, "value": name} for name in names]

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        """
        拼装插件配置页面，需要返回两块数据：1、页面配置；2、数据结构
        """
        types_options = [
            {"title": "新入库", "value": "library.new|ItemAdded"},
            {"title": "删除媒体", "value": "library.deleted|ItemDeleted"},
            {"title": "开始播放", "value": "playback.start|media.play|PlaybackStart"},
            {"title": "停止播放", "value": "playback.stop|media.stop|PlaybackStop"},
            {"title": "用户标记", "value": "item.rate"},
            {"title": "测试", "value": "system.notificationtest"},
            {"title": "登录成功", "value": "user.authenticated"},
            {"title": "登录失败", "value": "user.authenticationfailed"},
        ]
        server_items = [{"title": config.name, "value": config.name}
                        for config in MediaServerHelper().get_configs().values()]

        notify_tab = [
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 4},
                        'content': [{'component': 'VSwitch', 'props': {'model': 'notify_enabled', 'label': '启用服务器通知', 'color': 'primary'}}]
                    },
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 4},
                        'content': [{'component': 'VSwitch', 'props': {'model': 'add_play_link', 'label': '添加播放链接', 'color': 'primary'}}]
                    },
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 4},
                        'content': [{'component': 'VSwitch', 'props': {'model': 'aggregate_enabled', 'label': '启用TV剧集入库聚合', 'color': 'primary'}}]
                    },
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [
                            {
                                'component': 'VSelect',
                                'props': {
                                    'model': 'image_type',
                                    'label': '通知图片类型',
                                    'items': [
                                        {'title': '跟随默认（剧集横图/电影海报）', 'value': 'auto'},
                                        {'title': '优先竖版海报 (Primary)', 'value': 'poster'},
                                        {'title': '优先横版背景 (Backdrop)', 'value': 'backdrop'},
                                    ],
                                    'hint': 'Emby/Jellyfin 播放、入库或删除通知可强制优先使用竖版海报或横版背景图',
                                    'persistent-hint': True
                                }
                            }
                        ]
                    },
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'show': '{{aggregate_enabled}}',
                        'content': [
                            {
                                'component': 'VTextField',
                                'props': {
                                    'model': 'aggregate_time',
                                    'label': 'TV剧集入库聚合时间（秒）',
                                    'placeholder': '15'
                                }
                            }
                        ]
                    },
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VSelect',
                                'props': {
                                    'chips': True,
                                    'multiple': True,
                                    'model': 'types',
                                    'label': '消息类型（支持播放、入库、删除媒体等）',
                                    'items': types_options
                                }
                            }
                        ]
                    }
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VSelect',
                                'props': {
                                    'model': 'ignore_usernames',
                                    'label': '忽略通知的用户',
                                    'multiple': True,
                                    'chips': True,
                                    'clearable': True,
                                    'items': self._get_user_options(),
                                    'hint': '勾选的用户不会发送通知',
                                    'persistent-hint': True
                                }
                            }
                        ]
                    }
                ]
            },
            {
                'component': 'VRow',
                'props': {'show': '{{aggregate_enabled}}'},
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VAlert',
                                'props': {
                                    'type': 'warning',
                                    'variant': 'tonal',
                                    'text': '请在整理刮削设置中写入媒体数据源（media_source）和媒体ID（media_id），以保证聚合准确性。'
                                }
                            }
                        ]
                    }
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VAlert',
                                'props': {
                                    'type': 'info',
                                    'variant': 'tonal',
                                    'text': '需要设置媒体服务器Webhook，回调相对路径为 /api/v1/webhook?token=API_TOKEN&source=媒体服务器名（3001端口），其中 API_TOKEN 为设置的 API_TOKEN。'
                                }
                            }
                        ]
                    }
                ]
            },
        ]

        refresh_tab = [
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [{'component': 'VSwitch', 'props': {'model': 'refresh_enabled', 'label': '启用入库自动刷新海报墙', 'color': 'primary'}}]
                    },
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [
                            {
                                'component': 'VTextField',
                                'props': {
                                    'model': 'refresh_delay',
                                    'label': '刷新延迟时间（秒）',
                                    'placeholder': '0',
                                    'hint': '连续入库时按此秒数防抖合并后再刷新，0 为立即刷新',
                                    'persistent-hint': True
                                }
                            }
                        ]
                    },
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VAlert',
                                'props': {
                                    'type': 'info',
                                    'variant': 'tonal',
                                    'text': '当 MoviePilot 整理入库完成时（TransferComplete），自动对上方所选媒体服务器执行局部海报墙刷新（Jellyfin 若无单条接口将刷新根目录）。'
                                }
                            }
                        ]
                    }
                ]
            },
        ]

        meta_refresh_tab = [
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [{'component': 'VSwitch', 'props': {'model': 'meta_refresh_enabled', 'label': '启用定时元数据刷新', 'color': 'primary'}}]
                    },
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [{'component': 'VSwitch', 'props': {'model': 'meta_refresh_run_once', 'label': '保存后立即执行一次元数据刷新', 'color': 'primary'}}]
                    },
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [
                            {
                                'component': 'VSelect',
                                'props': {
                                    'model': 'meta_refresh_mode',
                                    'label': '元数据刷新模式',
                                    'items': [
                                        {'title': '仅补全缺失元数据与图片（推荐）', 'value': 'missing'},
                                        {'title': '强制全量覆盖元数据与图片', 'value': 'full'},
                                    ]
                                }
                            }
                        ]
                    },
                    {
                        'component': 'VCol',
                        'props': {'cols': 12, 'md': 6},
                        'content': [
                            {
                                'component': 'VTextField',
                                'props': {
                                    'model': 'meta_refresh_interval',
                                    'label': '定时刷新间隔（小时）',
                                    'placeholder': '24',
                                    'hint': '填 0 表示不开启定时，仅在需要时手动触发',
                                    'persistent-hint': True
                                }
                            }
                        ]
                    },
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VTextField',
                                'props': {
                                    'model': 'meta_refresh_libraries',
                                    'label': '指定媒体库名称（可选）',
                                    'placeholder': '电影,电视剧（留空则刷新全部媒体库）',
                                    'hint': '多个媒体库名称请用英文逗号分隔；留空刷新所选服务器下的全部媒体库',
                                    'persistent-hint': True
                                }
                            }
                        ]
                    }
                ]
            },
            {
                'component': 'VRow',
                'content': [
                    {
                        'component': 'VCol',
                        'props': {'cols': 12},
                        'content': [
                            {
                                'component': 'VAlert',
                                'props': {
                                    'type': 'info',
                                    'variant': 'tonal',
                                    'text': '面向 Emby / Jellyfin 调用库级元数据刷新接口（Plex 将触发根库刷新），适合定期补全缺失海报、剧集简介或重新识别 NFO。'
                                }
                            }
                        ]
                    }
                ]
            },
        ]

        return [
            {
                'component': 'VForm',
                'content': [
                    {
                        'component': 'VRow',
                        'content': [
                            {
                                'component': 'VCol',
                                'props': {'cols': 12, 'md': 4},
                                'content': [{'component': 'VSwitch', 'props': {'model': 'enabled', 'label': '启用插件', 'color': 'primary'}}]
                            },
                            {
                                'component': 'VCol',
                                'props': {'cols': 12, 'md': 8},
                                'content': [
                                    {
                                        'component': 'VSelect',
                                        'props': {
                                            'multiple': True,
                                            'chips': True,
                                            'clearable': True,
                                            'model': 'mediaservers',
                                            'label': '媒体服务器（通知与刷新共用）',
                                            'items': server_items
                                        }
                                    }
                                ]
                            },
                        ]
                    },
                    {
                        'component': 'VCard',
                        'props': {'variant': 'outlined', 'rounded': 'lg', 'class': 'mb-3 px-2 py-1'},
                        'content': [
                            {
                                'component': 'VTabs',
                                'props': {'model': '_tabs', 'color': 'primary', 'density': 'compact'},
                                'content': [
                                    {'component': 'VTab', 'props': {'value': 'notify', 'prependIcon': 'mdi-bell-outline'}, 'text': '通知设置'},
                                    {'component': 'VTab', 'props': {'value': 'refresh', 'prependIcon': 'mdi-refresh'}, 'text': '入库刷新'},
                                    {'component': 'VTab', 'props': {'value': 'meta_refresh', 'prependIcon': 'mdi-database-refresh-outline'}, 'text': '元数据刷新'},
                                ]
                            }
                        ]
                    },
                    {
                        'component': 'VCard',
                        'props': {'variant': 'outlined', 'rounded': 'lg', 'class': 'pa-4'},
                        'content': [
                            {
                                'component': 'VWindow',
                                'props': {'model': '_tabs'},
                                'content': [
                                    {'component': 'VWindowItem', 'props': {'value': 'notify'}, 'content': notify_tab},
                                    {'component': 'VWindowItem', 'props': {'value': 'refresh'}, 'content': refresh_tab},
                                    {'component': 'VWindowItem', 'props': {'value': 'meta_refresh'}, 'content': meta_refresh_tab},
                                ]
                            }
                        ]
                    },
                ]
            }
        ], {
            "enabled": False,
            "notify_enabled": True,
            "refresh_enabled": True,
            "refresh_delay": 0,
            "meta_refresh_enabled": False,
            "meta_refresh_mode": "missing",
            "meta_refresh_interval": 24,
            "meta_refresh_libraries": "",
            "meta_refresh_run_once": False,
            "image_type": "auto",
            "types": [],
            "aggregate_enabled": False,
            "ignore_usernames": [],
            "aggregate_time": 15
        }

    def get_page(self) -> List[dict]:
        """
        获取插件页面
        （当前未实现）

        Returns:
            List[dict]: 空列表
        """
        pass

    def run_meta_refresh(self):
        """执行媒体库元数据刷新（支持指定库名与 missing/full 模式）。"""
        if not self._enabled:
            return
        services = self.service_infos()
        if not services:
            return
        target_libs = {
            x.strip().lower()
            for x in str(self._meta_refresh_libraries or "").split(",")
            if x.strip()
        }
        full_mode = str(self._meta_refresh_mode or "missing").lower() == "full"
        for name, service in services.items():
            inst = service.instance
            try:
                if service.type in ("emby", "jellyfin") and hasattr(inst, "post_data"):
                    libs = inst.get_librarys() or []
                    matched = []
                    for lib in libs:
                        lib_id = getattr(lib, "id", None) or (lib.get("id") if isinstance(lib, dict) else None)
                        lib_name = getattr(lib, "name", None) or (lib.get("name") if isinstance(lib, dict) else "")
                        if not lib_id:
                            continue
                        if target_libs and str(lib_name).strip().lower() not in target_libs:
                            continue
                        matched.append((lib_id, lib_name))
                    if matched:
                        mode_str = "FullRefresh" if full_mode else "Default"
                        rep_str = "true" if full_mode else "false"
                        for lib_id, lib_name in matched:
                            url = (
                                f"[HOST]Items/{lib_id}/Refresh?Recursive=true"
                                f"&MetadataRefreshMode={mode_str}&ImageRefreshMode={mode_str}"
                                f"&ReplaceAllMetadata={rep_str}&ReplaceAllImages={rep_str}&api_key=[APIKEY]"
                            )
                            inst.post_data(url=url)
                            logger.info(f"[MediaServerSuite] 已触发 {name} 媒体库「{lib_name}」元数据刷新 (mode={self._meta_refresh_mode})")
                        continue
                if hasattr(inst, "refresh_root_library"):
                    inst.refresh_root_library()
                    logger.info(f"[MediaServerSuite] 已触发 {name} 根媒体库刷新")
            except Exception as err:
                logger.warning(f"[MediaServerSuite] 触发 {name} 元数据刷新失败: {err}")

    @eventmanager.register(EventType.TransferComplete)
    def refresh(self, event: Event):
        """
        入库完成后自动刷新媒体库海报墙
        """
        if not self._enabled or not self._refresh_enabled:
            return

        event_info: dict = event.event_data
        if not event_info:
            return

        services = self.service_infos()
        if not services:
            return

        transferinfo: TransferInfo = event_info.get("transferinfo")
        if not transferinfo or not transferinfo.target_diritem or not transferinfo.target_diritem.path:
            return

        def debounce_delay(duration: float) -> bool:
            with self._refresh_lock:
                self._end_time = time.time() + float(duration)
                if self._in_delay:
                    return False
                self._in_delay = True

            def end_time() -> float:
                with self._refresh_lock:
                    return self._end_time

            while time.time() < end_time():
                time.sleep(1)
            with self._refresh_lock:
                self._in_delay = False
            return True

        mediainfo: MediaInfo = event_info.get("mediainfo")
        if not mediainfo:
            return
        item = RefreshMediaItem(
            title=mediainfo.title,
            year=mediainfo.year,
            type=mediainfo.type,
            category=mediainfo.category,
            target_path=Path(transferinfo.target_diritem.path),
        )

        if self._refresh_delay:
            logger.info(f"延迟 {self._refresh_delay} 秒后刷新媒体库... ")
            with self._refresh_lock:
                self._pending_items.append(item)
            if not debounce_delay(self._refresh_delay):
                return
            with self._refresh_lock:
                items = self._pending_items
                self._pending_items = []
        else:
            items = [item]

        for name, service in services.items():
            if hasattr(service.instance, 'refresh_library_by_items'):
                service.instance.refresh_library_by_items(items)
            elif hasattr(service.instance, 'refresh_root_library'):
                service.instance.refresh_root_library()
            else:
                logger.warning(f"{name} 不支持刷新")

    @eventmanager.register(EventType.WebhookMessage)
    def send(self, event: Event):
        """在生命周期 admission 内处理一个媒体服务器 Webhook 事件。"""
        if not self._begin_operation():
            return
        try:
            return self._handle_webhook_event(event)
        finally:
            self._finish_operation()

    def _handle_webhook_event(self, event: Event):
        """
        执行原有通知处理流程，公开事件方法负责生命周期登记。

        处理来自媒体服务器的Webhook事件，并根据配置决定是否发送通知消息

        处理流程：
        1. 检查插件是否启用
        2. 验证事件数据有效性
        3. 检查事件类型是否在支持范围内
        4. 检查事件类型是否在用户配置的允许范围内
        5. 验证媒体服务器配置
        6. 特殊处理TV剧集入库事件（聚合处理）
        7. 处理常规消息事件
        8. 构造并发送通知消息

        Args:
            event (Event): Webhook事件对象
        """
        try:
            # 检查插件是否启用
            if not self._enabled or not self._notify_enabled:
                logger.debug("插件或媒体库通知未启用")
                return

            # 获取事件数据
            event_info: WebhookEventInfo = getattr(event, 'event_data', None)
            if not event_info:
                logger.debug("事件数据为空")
                return

            # 打印event_info用于调试
            logger.debug(f"收到Webhook事件: {event_info}")

            # 检查事件类型是否在支持范围内
            event_type = getattr(event_info, 'event', None)
            event_action_type = self._get_event_action_type(event_type)
            event_match_types = self._get_event_match_types(event_type)
            if not event_type or not self._webhook_actions.get(event_action_type):
                logger.debug(f"事件类型 {event_type} 不在支持范围内")
                return

            # 检查事件类型是否在用户配置的允许范围内
            # 将配置的类型预处理为一个扁平集合，提高查找效率
            allowed_types = set()
            for _type in self._types:
                allowed_types.update(_type.split("|"))

            if not event_match_types.intersection(allowed_types):
                logger.debug(f"事件类型 {event_type} 不在用户配置的允许范围内{allowed_types}")
                logger.info(f"未开启 {event_type} 类型的消息通知")
                return

            # 验证媒体服务器配置
            if not self.service_infos():
                logger.info("未开启任一媒体服务器的消息通知")
                return

            server_name = getattr(event_info, 'server_name', None)
            if server_name and not self.service_info(name=server_name):
                logger.info(f"未开启媒体服务器 {server_name} 的消息通知")
                return

            channel = getattr(event_info, 'channel', None)
            if channel and not self.service_infos(type_filter=channel):
                logger.info(f"未开启媒体服务器类型 {channel} 的消息通知")
                return

            # 通用去重：构造去重键
            item_id = getattr(event_info, 'item_id', '')
            if item_id:
                # 使用标准化后的事件类型和条目身份去重，避免同类事件别名造成重复通知。
                dedupe_key = self._build_dedupe_key(
                    event_info=event_info,
                    item_id=item_id,
                    server_name=server_name,
                    event_action_type=event_action_type
                )
                # 检查是否已处理过该事件
                if dedupe_key in self.__get_elements():
                    logger.debug(f"检测到重复Webhook事件，已处理过: {dedupe_key}")
                    return
                # 添加到去重缓存（30秒过期）
                self.__add_element(dedupe_key, duration=self.DEDUPE_EXPIRATION_TIME)

            # 后续图片处理也需要媒体类型；这里在事件处理外层读取，避免只在聚合判断函数内定义。
            item_type = getattr(event_info, 'item_type', '')

            # TV剧集结入库聚合处理
            logger.debug("检查是否需要进行TV剧集聚合处理")

            def should_aggregate_tv() -> bool:
                """判断是否需要进行TV剧集聚合处理"""
                if not self._aggregate_enabled:
                    return False

                if event_action_type != "library.new":
                    return False

                aggregate_item_type = getattr(event_info, 'item_type', None)
                if aggregate_item_type not in ["TV", "SHOW"]:
                    return False

                json_object = getattr(event_info, 'json_object', None)
                if not json_object or not isinstance(json_object, dict):
                    return False

                return True

            # 判断是否需要进行TV剧集入库聚合处理
            if should_aggregate_tv():
                logger.debug("满足TV剧集聚合条件，尝试获取series_id")
                series_id = self._get_series_id(event_info)
                logger.debug(f"获取到的series_id: {series_id}")
                if series_id:
                    logger.debug(f"开始聚合处理，series_id={series_id}")
                    self._aggregate_tv_episodes(series_id, event_info)
                    logger.debug("TV剧集消息已处理并返回")
                    return  # TV剧集消息已处理，直接返回
                else:
                    logger.debug("未能获取到有效的series_id")

            logger.debug("未进行聚合处理，继续普通消息处理流程")
            item_id = getattr(event_info, 'item_id', '')
            client = getattr(event_info, 'client', '')
            user_name = getattr(event_info, 'user_name', '')
            expiring_key = f"{item_id}-{client}-{user_name}"

            # 过滤停止播放重复消息
            if str(event_type) == "playback.stop" and expiring_key in self._webhook_msg_keys.keys():
                # 刷新过期时间
                self.__add_element(expiring_key)
                return

            # 构造消息标题
            event_action = self._webhook_actions.get(event_action_type, event_type)
            message_title = self._build_message_title(event_info, event_action)

            # 构造消息内容
            message_texts = []
            user_name = getattr(event_info, 'user_name', None)
            if user_name:
                message_texts.append(f"用户：{user_name}")

            device_name = getattr(event_info, 'device_name', None)
            client = getattr(event_info, 'client', None)
            if device_name:
                message_texts.append(f"设备：{client or ''} {device_name}")
            elif client:
                message_texts.append(f"设备：{client}")

            ip = getattr(event_info, 'ip', None)
            if ip:
                try:
                    location = WebUtils.get_location(ip)
                    message_texts.append(f"IP地址：{ip} {location}")
                except Exception as e:
                    logger.debug(f"获取IP位置信息时出错: {str(e)}")
                    message_texts.append(f"IP地址：{ip}")

            percentage = getattr(event_info, 'percentage', None)
            if percentage:
                try:
                    percentage_val = round(float(percentage), 2)
                    message_texts.append(f"进度：{percentage_val}%")
                except (ValueError, TypeError):
                    pass

            overview = getattr(event_info, 'overview', None)
            if overview:
                message_texts.append(f"剧情：{overview}")

            message_texts.append(
                f"时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time()))}")

            # 消息内容
            message_content = "\n".join(message_texts)

            # 处理消息图片
            image_url = getattr(event_info, 'image_url', None)
            media_source, media_id = self._resolve_event_media_identity(event_info)
            season_id = getattr(event_info, 'season_id', None)
            episode_id = getattr(event_info, 'episode_id', None)

            # 查询电影图片
            if item_type == "MOV" and media_source == MediaSource.TMDB and media_id:
                try:
                    pref_mov_type = MediaImageType.Backdrop if self._image_type == "backdrop" else MediaImageType.Poster
                    image_url = self.chain.obtain_specific_image(
                        mediaid=media_id,
                        mtype=MediaType.MOVIE,
                        image_type=pref_mov_type
                    )
                except Exception as e:
                    logger.debug(f"获取电影图片时出错: {str(e)}")

            # 查询剧集图片
            elif media_source == MediaSource.TMDB and media_id:
                try:
                    pref_tv_type = MediaImageType.Poster if self._image_type == "poster" else MediaImageType.Backdrop
                    specific_image = self.chain.obtain_specific_image(
                        mediaid=media_id,
                        mtype=MediaType.TV,
                        image_type=pref_tv_type,
                        season=season_id,
                        episode=episode_id
                    )
                    if specific_image:
                        image_url = specific_image
                except Exception as e:
                    logger.debug(f"获取剧集图片时出错: {str(e)}")

            image_url = self._apply_image_type_preference(image_url)
            if event_action == "已删除" and image_url and "/items/" in str(image_url).lower():
                image_url = None

            # 使用默认图片
            if not image_url:
                channel = getattr(event_info, 'channel', '')
                image_url = self._webhook_images.get(channel)

            # 处理播放链接
            play_link = None
            if self._add_play_link and event_action != "已删除":
                play_link = self._get_play_link(event_info)

            # 更新播放状态缓存
            if str(event_type) == "playback.stop":
                # 停止播放消息，添加到过期字典
                self.__add_element(expiring_key)
            if str(event_type) == "playback.start":
                # 开始播放消息，删除过期字典
                self.__remove_element(expiring_key)

            # 检查用户是否属于忽略的用户配置
            if self._ignore_usernames:
                if user_name in self._ignore_usernames:
                    logger.info(f"忽略的用户({user_name})事件,不发送消息:{message_title}")
                    return

            # 发送消息
            self.post_message(mtype=NotificationType.MediaServer,
                              title=message_title, text=message_content, image=image_url, link=play_link)

        except Exception as e:
            logger.error(f"处理Webhook事件时发生错误: {str(e)}", exc_info=True)

    @classmethod
    def _build_dedupe_key(cls,
                          event_info: WebhookEventInfo,
                          item_id: str,
                          server_name: Optional[str],
                          event_action_type: Optional[str]) -> str:
        """
        构造Webhook事件的去重键

        剧集条目不能只以 item_id 作为身份：Emby 对同一部剧的所有季集都上报
        同一个 SeriesId，只用 item_id 会把同剧集的不同集数判为重复事件丢弃，
        使聚合消息最终只剩一集。因此存在季集号时把它一并并入条目身份。

        Args:
            event_info (WebhookEventInfo): Webhook事件信息
            item_id (str): 事件中的媒体条目ID
            server_name (Optional[str]): 媒体服务器名称
            event_action_type (Optional[str]): 标准化后的事件类型

        Returns:
            str: 去重键
        """
        identity_parts = [str(item_id)]
        season_id = getattr(event_info, 'season_id', None)
        episode_id = getattr(event_info, 'episode_id', None)
        if season_id is not None:
            identity_parts.append(f"S{season_id}")
        if episode_id is not None:
            identity_parts.append(f"E{episode_id}")
        identity = "-".join(identity_parts)
        return f"{server_name}-{event_action_type}-{identity}" if server_name \
            else f"{event_action_type}-{identity}"

    def _get_series_id(self, event_info: WebhookEventInfo) -> Optional[str]:
        """
        获取剧集ID，用于TV剧集消息聚合

        优先级顺序：
        1. 从JSON对象的Item中获取SeriesId
        2. 从JSON对象的Item中获取SeriesName（作为备选）
        3. 从event_info中直接获取series_id（fallback方案）

        Args:
            event_info (WebhookEventInfo): Webhook事件信息

        Returns:
            Optional[str]: 剧集ID或None（如果无法获取）
        """
        try:
            # 从json_object中提取series_id
            json_object = getattr(event_info, 'json_object', None)
            if json_object and isinstance(json_object, dict):
                item = json_object.get("Item", {})
                series_id = item.get("SeriesId") or item.get("SeriesName")
                if series_id:
                    return str(series_id)

            # fallback到event_info中的series_id
            series_id = getattr(event_info, "series_id", None)
            if series_id:
                return str(series_id)
        except Exception as e:
            logger.debug(f"获取剧集ID时出错: {str(e)}")

        return None

    def _aggregate_tv_episodes(self, series_id: str, event_info: WebhookEventInfo):
        """
        将同剧集事件加入聚合队列，并为其建立可被宿主收敛的 Timer owner。

        Args:
            series_id (str): 剧集ID
            event_info (WebhookEventInfo): Webhook事件信息
        """
        if not series_id:
            logger.warning("无效的series_id")
            return

        fallback_to_immediate_send = False
        with self._lifecycle_condition:
            if not self._accepting_events:
                return
            self._reap_finished_timers_locked()
            self._pending_messages.setdefault(series_id, []).append(event_info)

            previous_timer = self._aggregate_timers.get(series_id)
            if previous_timer is not None:
                previous_timer.cancel()

            timer = None
            try:
                timer = threading.Timer(
                    self._aggregate_time,
                    self._run_aggregate_timer,
                    [series_id],
                )
                timer.daemon = True
                self._aggregate_timers[series_id] = timer
                self._owned_timers.add(timer)
                timer.start()
            except Exception as err:
                logger.error(f"设置定时器时出错: {str(err)}")
                if timer is not None and timer.is_alive():
                    # 极端情况下 start() 抛错但线程已启动，仍必须保留 owner。
                    self._owned_timers.add(timer)
                    self._aggregate_timers[series_id] = timer
                elif timer is not None:
                    self._owned_timers.discard(timer)
                    if self._aggregate_timers.get(series_id) is timer:
                        self._aggregate_timers.pop(series_id, None)
                    fallback_to_immediate_send = True
                else:
                    fallback_to_immediate_send = True

        if fallback_to_immediate_send:
            self._send_aggregated_message(series_id)

    def _run_aggregate_timer(self, series_id: str) -> None:
        """执行 Timer 回调，并将线程 owner 保留到回调真正终止。"""
        timer = threading.current_thread()
        try:
            with self._lifecycle_condition:
                if self._aggregate_timers.get(series_id) is not timer:
                    return
            self._send_aggregated_message(series_id)
        finally:
            with self._lifecycle_condition:
                if self._aggregate_timers.get(series_id) is timer:
                    self._aggregate_timers.pop(series_id, None)
                # 当前线程在函数返回前仍是 alive，owner 由下一次 reap 或关闭流程移除。
                self._lifecycle_condition.notify_all()

    def _send_aggregated_message(self, series_id: str):
        """在 admission 内发送一组已聚合消息，并纳入活动操作计数。"""
        if not self._begin_operation():
            return
        try:
            return self._send_aggregated_message_impl(series_id)
        finally:
            self._finish_operation()

    def _send_aggregated_message_impl(self, series_id: str):
        """
        执行原有聚合通知构造与发送流程。

        当聚合定时器到期或插件退出时调用此方法，将累积的同剧集消息
        合并为一条消息发送给用户。

        Args:
            series_id (str): 剧集ID
        """
        logger.debug(f"定时器触发，准备发送聚合消息: {series_id}")

        with self._lifecycle_condition:
            events = self._pending_messages.pop(series_id, [])
        if not events:
            logger.debug(f"消息队列为空或不存在: {series_id}")
            return
        logger.debug(f"从队列中获取 {len(events)} 条消息: {series_id}")

        # 构造聚合消息
        try:
            # 使用第一个事件的信息作为基础
            first_event = events[0]

            # 预计算事件数量，避免重复调用len(events)
            events_count = len(events)
            is_multiple_episodes = events_count > 1

            media_source, media_id = self._resolve_event_media_identity(
                first_event,
                lookup_item=True,
            )

            # 通过TMDB ID获取详细信息
            tmdb_info = None
            overview = None

            # 安全地获取概述信息
            def safe_get_overview(tmdb_data, event_data, multiple_eps):
                """
                安全地获取剧集概述信息

                该函数按照以下优先级获取剧情概述：
                1. 首先尝试使用来自webhook事件的overview（event_data.overview）
                2. 如果webhook事件中没有overview，则从TMDB数据中获取
                   - 如果是多集入库（multiple_eps=True），则返回剧集整体概述
                   - 如果是单集入库（multiple_eps=False），则优先返回该集的概述
                     如果该集概述为空，则回退到剧集整体概述

                Args:
                    tmdb_data (dict): TMDB API返回的剧集数据
                    event_data (WebhookEventInfo): Webhook事件数据
                    multiple_eps (bool): 是否为多集入库（多个episode聚合发送）

                Returns:
                    str: 剧情概述信息，如果无法获取则返回空字符串
                """
                # 优先使用来自webhook事件的概述信息
                if event_data.overview:
                    return event_data.overview

                # 如果webhook事件中没有概述，则尝试从TMDB数据中获取
                elif tmdb_data:
                    # 多集入库情况下，返回剧集整体概述
                    if multiple_eps:
                        return tmdb_data.get('overview', '')
                    else:
                        # 单集入库情况下，优先获取具体集数的概述
                        episodes = tmdb_data.get('episodes', [])

                        # 检查是否有episode_id，并且episodes数据存在
                        if (episodes and
                                hasattr(event_data, 'episode_id') and
                                event_data.episode_id is not None):
                            try:
                                # 将episode_id转换为数组索引（集数从1开始，数组从0开始）
                                ep_index = int(event_data.episode_id) - 1

                                # 确保索引在有效范围内
                                if 0 <= ep_index < len(episodes):
                                    episode_info = episodes[ep_index]
                                    episode_overview = episode_info.get(
                                        'overview', '')

                                    # 如果该集的概述存在且非空，则返回该集概述
                                    if episode_overview:
                                        return episode_overview
                            except (ValueError, TypeError):
                                # 如果转换episode_id为整数失败，跳过异常，回退到剧集整体概述
                                pass

                        # 如果无法获取该集概述，或episode_id不存在，回退到剧集整体概述
                        return tmdb_data.get('overview', '')

                # 如果以上都失败，返回空字符串
                return ''
            try:
                if media_source != MediaSource.TMDB or not media_id:
                    logger.debug("缺少 TMDB 媒体身份，使用原有逻辑发送消息")
                    # 使用原有逻辑构造消息
                    message_title = f"📺 {self._get_event_action(first_event.event)}剧集：{first_event.item_name}"
                    message_texts = []
                    message_texts.append(
                        f"⏰ 时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time()))}")

                    # 收集集数信息
                    episode_details = []
                    for event in events:
                        if (hasattr(event, 'season_id') and event.season_id is not None and
                                hasattr(event, 'episode_id') and event.episode_id is not None):
                            try:
                                episode_details.append(
                                    f"S{int(event.season_id):02d}E{int(event.episode_id):02d}")
                            except (ValueError, TypeError):
                                pass

                    if episode_details:
                        message_texts.append(
                            f"📺 季集：{', '.join(episode_details)}")

                    message_content = "\n".join(message_texts)

                    # 使用默认图片
                    image_url = getattr(first_event, 'image_url', None) or self._webhook_images.get(
                        getattr(first_event, 'channel', ''))

                    # 处理播放链接
                    play_link = None
                    if self._add_play_link:
                        play_link = self._get_play_link(first_event)

                    # 发送消息
                    self.post_message(mtype=NotificationType.MediaServer,
                                      title=message_title,
                                      text=message_content,
                                      image=image_url,
                                      link=play_link)
                    return

                if first_event.item_type in ["TV", "SHOW"]:
                    logger.debug("查询TV类型的TMDB信息")
                    tmdb_info = self._get_tmdb_info(
                        tmdb_id=media_id,
                        mtype=MediaType.TV,
                        season=first_event.season_id
                    )
                logger.debug(f"从TMDB获取到的信息: {tmdb_info}")
            except Exception as e:
                logger.error(f"获取TMDB信息时出错: {str(e)}")

            overview = safe_get_overview(
                tmdb_info, first_event, is_multiple_episodes)

            # 消息标题
            show_name = first_event.item_name
            # 从json_object中提取SeriesName作为剧集名称
            try:
                if (hasattr(first_event, 'json_object') and
                        first_event.json_object and
                        isinstance(first_event.json_object, dict)):
                    item = first_event.json_object.get("Item", {})
                    series_name = item.get("SeriesName")
                    if series_name:
                        show_name = series_name
            except Exception as e:
                logger.error(f"从json_object提取SeriesName时出错: {str(e)}")

            message_title = f"📺 {self._get_event_action(first_event.event) or '新入库'}剧集：{show_name}"

            if is_multiple_episodes:
                message_title += f" {events_count}个文件"

            logger.debug(f"构建消息标题: {message_title}")

            # 消息内容
            message_texts = []
            # 时间信息放在最前面
            message_texts.append(
                f"⏰ 时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time()))}")
            # 添加每个集数的信息并合并连续集数
            episodes_detail = self._merge_continuous_episodes(events)
            message_texts.append(f"📺 季集：{episodes_detail}")

            # 统一分类服务返回稳定 ID 对应的当前路径，不再读取 legacy category.yaml。
            cat = self._classification_path(tmdb_info)

            if cat:
                message_texts.append(f"📚 分类：{cat}")

            # 评分信息
            if tmdb_info and tmdb_info.get('vote_average'):
                try:
                    rating = round(float(tmdb_info.get('vote_average')), 1)
                    message_texts.append(f"⭐ 评分：{rating}/10")
                except (ValueError, TypeError):
                    pass

                # 类型信息 - genres可能是字典列表或字符串列表
                genres = tmdb_info.get('genres', [])
                if genres:
                    try:
                        genres_list = []
                        for genre in genres[:3]:
                            if isinstance(genre, dict):
                                genre_name = genre.get('name', '')
                                if genre_name:
                                    genres_list.append(genre_name)
                            else:
                                genre_str = str(genre)
                                if genre_str:
                                    genres_list.append(genre_str)
                        if genres_list:
                            genre_text = '、'.join(genres_list)
                            message_texts.append(f"🎭 类型：{genre_text}")
                    except Exception as e:
                        logger.debug(f"处理类型信息时出错: {str(e)}")

            if overview:
                # 限制overview只显示前100个字符，超出部分用...代替
                try:
                    if len(overview) > 100:
                        overview = overview[:100] + "..."
                    message_texts.append(f"📖 剧情：{overview}")
                except Exception as e:
                    logger.debug(f"处理剧情简介时出错: {str(e)}")

            # 消息内容
            message_content = "\n".join(message_texts)
            logger.debug(f"构建消息内容: {message_content}")

            # 消息图片
            image_url = getattr(first_event, 'image_url', None)
            logger.debug(f"初始图片URL: {image_url}")

            if not image_url and tmdb_info:
                try:
                    if not is_multiple_episodes:
                        # 单集时优先使用poster_path
                        if tmdb_info.get('poster_path'):
                            image_url = f"https://{settings.TMDB_IMAGE_DOMAIN}/t/p/original{tmdb_info.get('poster_path')}"
                            logger.debug(f"使用剧集海报URL: {image_url}")
                        elif tmdb_info.get('backdrop_path'):
                            # 如果海报为空，则使用背景
                            image_url = f"https://{settings.TMDB_IMAGE_DOMAIN}/t/p/original{tmdb_info.get('backdrop_path')}"
                            logger.debug(f"使用TMDB背景URL: {image_url}")
                    else:
                        # 多集时优先使用backdrop_path
                        if tmdb_info.get('backdrop_path'):
                            image_url = f"https://{settings.TMDB_IMAGE_DOMAIN}/t/p/original{tmdb_info.get('backdrop_path')}"
                            logger.debug(f"使用TMDB背景URL: {image_url}")
                        elif tmdb_info.get('poster_path'):
                            # 如果背景为空，则使用海报
                            image_url = f"https://{settings.TMDB_IMAGE_DOMAIN}/t/p/original{tmdb_info.get('poster_path')}"
                            logger.debug(f"使用剧集海报URL: {image_url}")
                except Exception as e:
                    logger.debug(f"处理图片URL时出错: {str(e)}")

            # 使用默认图片
            image_url = self._apply_image_type_preference(image_url)
            if not image_url:
                channel = getattr(first_event, 'channel', '')
                image_url = self._webhook_images.get(channel)
                logger.debug(f"使用默认图片URL: {image_url}")

            # 处理播放链接
            play_link = None
            if self._add_play_link:
                play_link = self._get_play_link(first_event)

            # 发送聚合消息
            logger.debug(
                f"准备发送消息 - 标题: {message_title}, 内容: {message_content}, 图片: {image_url}")
            self.post_message(mtype=NotificationType.MediaServer,
                              title=message_title, text=message_content, image=image_url, link=play_link)

            logger.info(f"已发送聚合消息：{message_title}")
        except Exception as e:
            logger.error(f"发送聚合消息时发生错误: {str(e)}", exc_info=True)

    def _merge_continuous_episodes(self, events: List[WebhookEventInfo]) -> str:
        """
        合并连续的集数信息，使消息展示更美观

        将同一季中连续的集数合并为一个区间显示，例如：
        S01E01-E03 而不是 S01E01, S01E02, S01E03

        Args:
            events (List[WebhookEventInfo]): Webhook事件信息列表

        Returns:
            str: 合并后的集数信息字符串
        """
        # 按季分组集数信息
        season_episodes = {}

        # 安全获取tmdb_info
        tmdb_info = {}
        try:
            media_source, media_id = self._resolve_event_media_identity(
                events[0] if events else None,
                lookup_item=True,
            )
            if media_source == MediaSource.TMDB and media_id:
                tmdb_info = self._get_tmdb_info(
                    tmdb_id=media_id,
                    mtype=MediaType.TV,
                    season=events[0].season_id
                ) or {}
        except Exception as e:
            logger.debug(f"获取TMDB信息时出错: {str(e)}")

        for event in events:
            # 提取季号和集号
            season, episode = None, None
            episode_name = ""

            try:
                if (hasattr(event, 'json_object') and
                        event.json_object and
                        isinstance(event.json_object, dict)):
                    item = event.json_object.get("Item", {})
                    season = item.get("ParentIndexNumber")
                    episode = item.get("IndexNumber")

                    # 安全地获取剧集名称
                    if episode is not None:
                        try:
                            episodes_list = tmdb_info.get('episodes', [])
                            ep_index = int(episode) - 1
                            if 0 <= ep_index < len(episodes_list):
                                episode_data = episodes_list[ep_index]
                                episode_name = episode_data.get('name', '')
                        except (ValueError, TypeError, IndexError):
                            pass

                    if not episode_name:
                        episode_name = item.get("Name", "")

                # 如果无法从json_object获取信息，则尝试从event_info直接获取
                if season is None:
                    season = getattr(event, "season_id", None)
                if episode is None:
                    episode = getattr(event, "episode_id", None)
                if not episode_name:
                    episode_name = getattr(event, "item_name", "")

                # 确保季号和集号都存在
                if season is not None and episode is not None:
                    season_key = int(season)
                    episode_key = int(episode)

                    if season_key not in season_episodes:
                        season_episodes[season_key] = []
                    season_episodes[season_key].append({
                        "episode": episode_key,
                        "name": episode_name or ""
                    })
            except Exception as e:
                logger.debug(f"处理事件信息时出错: {str(e)}")
                continue

        # 对每季的集数进行排序并合并连续区间
        merged_details = []
        try:
            for season in sorted(season_episodes.keys()):
                episodes = season_episodes[season]
                # 按集号排序
                episodes.sort(key=lambda x: x["episode"])

                # 合并连续集数
                if not episodes:
                    continue

                # 初始化第一个区间
                start = episodes[0]["episode"]
                end = episodes[0]["episode"]
                episode_names = [episodes[0]["name"]]

                for i in range(1, len(episodes)):
                    current = episodes[i]["episode"]
                    # 如果当前集号与上一集连续
                    if current == end + 1:
                        end = current
                        episode_names.append(episodes[i]["name"])
                    else:
                        # 保存当前区间
                        if start == end:
                            merged_details.append(
                                f"S{season:02d}E{start:02d} {episode_names[0]}")
                        else:
                            # 合并区间
                            merged_details.append(
                                f"S{season:02d}E{start:02d}-E{end:02d}")
                        # 开始新区间
                        start = end = current
                        episode_names = [episodes[i]["name"]]

                # 添加最后一个区间
                if start == end:
                    merged_details.append(
                        f"S{season:02d}E{start:02d} {episode_names[-1] if episode_names else ''}")
                else:
                    merged_details.append(
                        f"S{season:02d}E{start:02d}-E{end:02d}")
        except Exception as e:
            logger.error(f"合并集数信息时出错: {str(e)}")
            # 出错时返回简单的集数列表
            simple_details = []
            for season in sorted(season_episodes.keys()):
                for episode_info in season_episodes[season]:
                    simple_details.append(
                        f"S{season:02d}E{episode_info['episode']:02d}")
            return ", ".join(simple_details)

        return ", ".join(merged_details)

    def __add_element(self, key, duration=DEFAULT_EXPIRATION_TIME):
        """
        添加元素到过期字典中，用于过滤短时间内的重复消息

        Args:
            key (str): 元素键值
            duration (int, optional): 过期时间（秒），默认DEFAULT_EXPIRATION_TIME秒
        """
        expiration_time = time.time() + duration
        # 如果元素已经存在，更新其过期时间
        self._webhook_msg_keys[key] = expiration_time

    def __remove_element(self, key):
        """
        从过期字典中移除指定元素

        Args:
            key (str): 要移除的元素键值
        """
        self._webhook_msg_keys = {
            k: v for k, v in self._webhook_msg_keys.items() if k != key}

    def __get_elements(self):
        """
        获取所有未过期的元素键值列表，并清理过期元素

        Returns:
            List[str]: 未过期的元素键值列表
        """
        try:
            current_time = time.time()
            # 创建新的字典，只保留未过期的元素
            valid_keys = []
            expired_keys = []

            for key, expiration_time in self._webhook_msg_keys.items():
                try:
                    if expiration_time > current_time:
                        valid_keys.append(key)
                    else:
                        expired_keys.append(key)
                except Exception as e:
                    logger.debug(f"检查过期时间时出错: {str(e)}")
                    # 出错时保守处理，认为已过期
                    expired_keys.append(key)

            # 从字典中移除过期元素
            for key in expired_keys:
                self._webhook_msg_keys.pop(key, None)

            return valid_keys
        except Exception as e:
            logger.error(f"获取有效元素时出错: {str(e)}")
            return []

    def _get_event_action_type(self, event_type: Optional[str]) -> Optional[str]:
        """
        获取用于消息文案和去重的标准事件类型。
        """
        if event_type is None:
            return None
        return self._webhook_event_aliases.get(str(event_type), str(event_type))

    def _get_event_match_types(self, event_type: Optional[str]) -> set:
        """
        获取配置匹配时允许命中的事件类型，兼容历史配置和媒体服务器原始事件。
        """
        if event_type is None:
            return set()
        normalized_type = self._get_event_action_type(event_type)
        return {str(event_type), normalized_type}

    def _get_event_action(self, event_type: Optional[str]) -> Optional[str]:
        """
        获取事件对应的消息动作文案。
        """
        return self._webhook_actions.get(self._get_event_action_type(event_type))

    def _apply_image_type_preference(self, image_url: Optional[str]) -> Optional[str]:
        """根据配置的图片类型偏好（竖版 Primary / 横版 Backdrop）转换 Emby/Jellyfin 图片 URL。"""
        if not image_url:
            return image_url
        pref = str(getattr(self, "_image_type", "auto") or "auto").lower()
        if pref not in ("poster", "backdrop"):
            return image_url
        url = str(image_url)
        if "/images/" in url.lower():
            target = "Primary" if pref == "poster" else "Backdrop"
            new_url = re.sub(
                r"(/Images/)(?:Primary|Backdrop|Thumb)(?:/\d+)?",
                rf"\1{target}",
                url,
                flags=re.IGNORECASE,
            )
            if new_url != url:
                new_url = re.sub(r"([?&])tag=[^&]*&?", r"\1", new_url).rstrip("?&")
                return new_url
        return url

    @staticmethod
    def _clean_metadata_text(value: Any) -> str:
        """清理Webhook元数据文本，避免将None/null拼进通知标题。"""
        if value is None:
            return ""
        text = str(value).strip()
        if text.lower() in {"none", "null"}:
            return ""
        return text

    @classmethod
    def _get_plex_track_info(cls, event_info: WebhookEventInfo) -> Optional[Tuple[str, str]]:
        """从Plex原始Webhook中提取音乐曲目和歌手。"""
        channel = cls._clean_metadata_text(getattr(event_info, 'channel', None)).lower()
        if channel != "plex":
            return None

        json_object = getattr(event_info, 'json_object', None)
        if not isinstance(json_object, dict):
            return None

        metadata = json_object.get("Metadata")
        if not isinstance(metadata, dict):
            return None

        metadata_type = cls._clean_metadata_text(metadata.get("type")).lower()
        if metadata_type != "track":
            return None

        track_title = cls._clean_metadata_text(metadata.get("title"))
        if not track_title:
            item_name = cls._clean_metadata_text(getattr(event_info, 'item_name', None))
            track_title = re.sub(r"\s+\((?:none|null)\)\s*$", "", item_name, flags=re.IGNORECASE)

        artist = cls._clean_metadata_text(metadata.get("grandparentTitle"))
        return track_title, artist

    @classmethod
    def _build_message_title(cls, event_info: WebhookEventInfo, event_action: str) -> str:
        """根据Webhook信息构造通知标题，并单独处理Plex音乐曲目。"""
        plex_track_info = cls._get_plex_track_info(event_info)
        if plex_track_info is not None:
            track_title, artist = plex_track_info
            track_display = (
                f"{track_title} - {artist}" if track_title and artist else track_title or artist
            )
            return f"{event_action}音乐{f' {track_display}' if track_display else ''}"

        item_type = getattr(event_info, 'item_type', '')
        item_name = getattr(event_info, 'item_name', '')
        if item_type in ["TV", "SHOW"]:
            return f"{event_action}剧集 {item_name}"
        if item_type == "MOV":
            return f"{event_action}电影 {item_name}"
        if item_type == "AUD":
            return f"{event_action}有声书 {item_name}"
        return f"{event_action}"

    def _get_play_link(self, event_info: WebhookEventInfo) -> Optional[str]:
        """
        获取媒体项目的播放链接

        Args:
            event_info (WebhookEventInfo): 事件信息

        Returns:
            Optional[str]: 播放链接，如果无法获取则返回None
        """
        try:
            server_name = getattr(event_info, 'server_name', None)
            item_id = getattr(event_info, 'item_id', None)

            if not item_id:
                return None

            if server_name:
                service = self.service_infos().get(server_name) if self.service_infos() else None
                if service:
                    try:
                        return service.instance.get_play_url(item_id)
                    except Exception as e:
                        logger.debug(f"获取播放链接时出错: {str(e)}")

            channel = getattr(event_info, 'channel', None)
            if channel:
                try:
                    services = MediaServerHelper().get_services(type_filter=channel)
                    for service in services.values():
                        try:
                            play_link = service.instance.get_play_url(item_id)
                            if play_link:
                                return play_link
                        except Exception as e:
                            logger.debug(f"从{service}获取播放链接时出错: {str(e)}")
                            continue
                except Exception as e:
                    logger.debug(f"获取媒体服务器服务时出错: {str(e)}")

        except Exception as e:
            logger.debug(f"获取播放链接时发生未知错误: {str(e)}")

        return None

    @staticmethod
    def _classification_path(tmdb_info: Optional[dict]) -> Optional[str]:
        """通过宿主分类 SDK 返回当前 TMDB 媒体的生效分类路径。"""
        if not tmdb_info:
            return None
        try:
            classified = classify_media(MediaInfo(tmdb_info=dict(tmdb_info)))
        except Exception as error:
            logger.debug(f"获取分类时出错: {str(error)}")
            return None
        return str(classified.library_category or "").strip() or None

    def _resolve_event_media_identity(
            self,
            event_info: Optional[WebhookEventInfo],
            lookup_item: bool = False,
    ) -> Tuple[Optional[MediaSource], Optional[str]]:
        """从 webhook、媒体路径或媒体服务器条目解析统一媒体身份。"""
        if not event_info:
            return None, None
        media_source, media_id = resolve_media_identity(media=event_info)
        if media_source:
            return media_source, media_id

        item_path = getattr(event_info, "item_path", None)
        if item_path:
            path_meta = MetaInfoPath(Path(str(item_path)))
            media_source, media_id = resolve_media_identity(media=path_meta)
            if media_source:
                return media_source, media_id

        if not lookup_item:
            return None, None
        media_service = self.service_info(name=getattr(event_info, "server_name", None))
        service = media_service.instance if media_service else None
        item_id = getattr(event_info, "item_id", None)
        if not service or not item_id:
            return None, None
        info: MediaServerItem = service.get_iteminfo(item_id)
        return resolve_media_identity(media=info)

    @cached(
        region="MediaServerMsg",           # 缓存区域，用于隔离不同插件的缓存
        maxsize=128,                  # 最大缓存条目数（仅内存缓存有效）
        ttl=600,                     # 缓存存活时间（秒）
        skip_none=True,               # 是否跳过None值缓存
        skip_empty=False              # 是否跳过空值缓存（空列表、空字典等）
    )
    def _get_tmdb_info(self, tmdb_id: str, mtype: MediaType, season: Optional[int] = None):
        """
        获取TMDB信息

        Args:
            tmdb_id: TMDB ID
            mtype: 媒体类型
            season: 季数（仅电视剧需要）

        Returns:
            dict: TMDB信息
        """
        if mtype == MediaType.MOVIE:
            return self.chain.tmdb_info(tmdbid=tmdb_id, mtype=mtype)
        else:  # TV类型
            tmdb_info = self.chain.tmdb_info(
                tmdbid=tmdb_id, mtype=mtype, season=season)
            tmdb_info2 = self.chain.tmdb_info(tmdbid=tmdb_id, mtype=mtype)
            return tmdb_info | tmdb_info2

    def _quiesce(self, timeout: float = None) -> bool:
        """封闭 Webhook admission，取消 Timer 并在共享预算内等待全部 owner。"""
        with self._refresh_lock:
            self._end_time = 0.0
        budget = self.SHUTDOWN_TIMEOUT if timeout is None else max(0.0, timeout)
        deadline = time.monotonic() + budget
        with self._lifecycle_condition:
            self._accepting_events = False
            self._reap_finished_timers_locked()
            timers = set(self._owned_timers) | set(self._aggregate_timers.values())
            for timer in timers:
                timer.cancel()

        current_thread = threading.current_thread()
        for timer in timers:
            if timer is current_thread:
                continue
            try:
                timer.join(timeout=max(0.0, deadline - time.monotonic()))
            except RuntimeError:
                # start() 失败的 Timer 不会存活，也无需阻塞后续重试。
                continue

        with self._lifecycle_condition:
            while self._active_operations > 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._lifecycle_condition.wait(timeout=remaining)

            alive_timers = {timer for timer in timers if timer.is_alive()}
            if alive_timers or self._active_operations > 0:
                # 失败时必须保留活 owner，宿主随后重复调用 stop_service 可继续收敛。
                self._owned_timers.update(alive_timers)
                logger.warning(
                    "媒体服务器通知后台任务未在停止预算内退出："
                    f"timers={len(alive_timers)}, active={self._active_operations}"
                )
                return False

            self._owned_timers.clear()
            self._aggregate_timers.clear()
            self._pending_messages.clear()

        try:
            self._get_tmdb_info.cache_clear()
        except Exception as err:
            logger.debug(f"清理缓存时出错: {str(err)}")
        return True

    def close(self) -> bool:
        """兼容新版宿主的第一阶段关闭钩子。"""
        return self._quiesce()

    def stop_service(self) -> bool:
        """兼容旧版宿主的停止钩子，并复用幂等收敛逻辑。"""
        return self._quiesce()
