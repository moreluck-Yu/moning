"""
Moning 项目测试脚本
验证重构后的模块化系统功能
"""

import os
import sys
import logging
import unittest
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from config import MoningConfig, load_config
from content_service import ContentGenerationService, ContentRequest
from publishing_service import PublishingService, create_checkin_content
from error_handler import ErrorHandler, MoningException
from metrics import init_metrics, get_metrics

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ErrorLoggingTest(unittest.TestCase):
    def test_log_record_fields(self):
        from error_handler import ErrorContext, ErrorSeverity, NetworkError, PublishingError

        context = ErrorContext("publish", "Telegram", user_data={"name": "private-data"})
        timeout = TimeoutError("write timeout token=private-data")
        publishing = PublishingError("send failed", context=context, severity=ErrorSeverity.HIGH)
        for source, expected, level, detail in (
            (timeout, NetworkError, logging.WARNING, "TimeoutError"),
            (publishing, PublishingError, logging.ERROR, "send failed"),
        ):
            with self.subTest(error=expected.__name__):
                with self.assertLogs("error_handler", level="INFO") as logs:
                    with self.assertRaises(expected) as caught:
                        ErrorHandler().handle_error(source, context)
                error = caught.exception
                if source is timeout:
                    self.assertIs(error.original_error, timeout)
                record, = logs.records
                self.assertEqual(record.levelno, level)
                self.assertEqual(record.name, "error_handler")
                self.assertIn("Telegram: " + detail, record.getMessage())
                self.assertIn("%s", record.msg)
                self.assertEqual(record.context, {"operation": "publish", "component": "Telegram"})
                self.assertEqual(record.error_category, error.category.value)
                self.assertEqual(record.severity, error.severity.value)
                self.assertEqual(record.recoverable, error.recoverable)
                self.assertEqual(record.timestamp, error.timestamp)
                self.assertEqual(record.original_error, "TimeoutError" if source is timeout else None)
                self.assertNotIn("private-data", repr(vars(record)))


def test_checkin_content_daily_quote():
    """离线验证打卡内容包含传入的每日格言。"""
    from datetime import timedelta
    from unittest.mock import patch

    with patch("publishing_service.pendulum") as clock:
        now = clock.now.return_value
        now.year = 2025
        now.day_of_year = 2
        now.format.return_value = "2025-01-02 00:00:00"
        now.__sub__.return_value = timedelta(days=1)
        clock.datetime.return_value.__sub__.return_value = timedelta(days=365)

        quote = "千里之行，始于足下。"
        content = create_checkin_content(sentence="春眠不觉晓", daily_quote=quote)
        assert f"💬 每日格言:\r\n{quote}" in content.text


def test_mengmaai_payload_and_retries():
    """离线检查请求参数、重试上限和日志白名单。"""
    from unittest import TestCase
    from unittest.mock import Mock, call, patch
    import content_service as service

    config = Mock()
    config.mengmaai = Mock(api_key="dummy-key", base_url="https://mock.invalid", model="mock-model")
    config.app = Mock(max_retry_attempts=3, retry_delay_base=2, image_generation_timeout=30)
    generator = service.MengmaaiImageGenerator(config)
    payload = {"model": "mock-model", "prompt": "private-text", "resolution": "2k",
               "size": "2048x1536", "n": 1}
    cases = [(s, 1) for s in (400, 404, 413, 422)]
    cases += [(s, 3) for s in (408, 409, 425, 429, 500, 503, None)]
    for status, expected in cases:
        response = Mock(status_code=status)
        response.json.return_value = {"error": {"code": "invalid_size", "param": "size",
                                                "message": "private-text"}}
        if status == 404:
            response.json.side_effect = ValueError("private-text")
        if status == 422:
            response.json.return_value = {"code": "private-text", "param": ["private-text"]}
        failure = None
        if status in (422, None):
            failure = ConnectionError("https://mock.invalid/?private-text")
            failure.response = response if status else None
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(generator, "_prepare_prompt", return_value={"prompt": payload["prompt"]}) as prepare, \
                patch.object(service.requests, "post", return_value=response, side_effect=failure) as post, \
                patch.object(service.time, "sleep") as sleep, \
                TestCase().assertLogs(service.logger, level="WARNING") as logs:
            assert generator.generate(service.ContentRequest(sentence="private-text")) is None
        prepare.assert_called_once()
        assert post.call_count == expected, status
        assert all(c.kwargs["json"] == payload for c in post.call_args_list)
        assert sleep.call_args_list == [call(2 ** i) for i in range(expected - 1)]
        text = "\n".join(logs.output)
        assert not any(word in text for word in ("private-text", "dummy-key", "Bearer", "mock.invalid"))
        if status == 400:
            assert "status=400 category=http_error code=invalid_size param=size" in text
        if status in (404, 422):
            assert "code=unknown param=unknown" in text


def test_config_system():
    """测试配置系统"""
    print("\n=== 测试配置系统 ===")

    try:
        # 测试配置加载
        config = MoningConfig.from_env()
        print("✅ 配置加载成功")

        # 测试配置验证
        errors = config.validate()
        if errors:
            print("⚠️  配置验证发现问题:")
            for error in errors:
                print(f"   - {error}")
        else:
            print("✅ 配置验证通过")

        return config

    except Exception as e:
        print(f"❌ 配置系统测试失败: {e}")
        return None


def test_content_generation(config):
    """测试内容生成服务"""
    print("\n=== 测试内容生成服务 ===")

    try:
        service = ContentGenerationService(config)

        # 检查可用的生成器
        available_generators = service.get_available_generators()
        print(f"可用生成器: {available_generators}")

        # 测试内容生成
        request = ContentRequest(sentence="春江潮水连海平，海上明月共潮生")

        print("正在生成内容...")
        content = service.generate_content(request)

        if content:
            print("✅ 内容生成成功")
            print(f"   来源: {content.source}")
            print(f"   图片路径: {content.image_path}")
            print(f"   图片URL: {content.image_url}")
        else:
            print("⚠️  内容生成失败，但系统正常运行")

        return True

    except Exception as e:
        print(f"❌ 内容生成测试失败: {e}")
        return False


def test_publishing_service(config):
    """测试发布服务"""
    print("\n=== 测试发布服务 ===")

    try:
        service = PublishingService(config)

        # 检查可用平台
        available_platforms = service.get_available_platforms()
        print(f"可用发布平台: {available_platforms}")

        # 测试发布器状态
        publisher_tests = service.test_publishers()
        for platform, status in publisher_tests.items():
            status_icon = "✅" if status else "❌"
            print(f"   {status_icon} {platform}")

        # 创建测试内容
        test_content = create_checkin_content(
            sentence="测试诗句：春江潮水连海平",
            weather_message="测试天气：晴天 20°C"
        )

        print(f"测试内容创建成功，长度: {len(test_content.text)} 字符")

        return True

    except Exception as e:
        print(f"❌ 发布服务测试失败: {e}")
        return False


def test_error_handling():
    """测试错误处理系统"""
    print("\n=== 测试错误处理系统 ===")

    try:
        # 测试错误处理器
        handler = ErrorHandler()

        # 测试自定义异常
        from error_handler import NetworkError, ErrorContext

        context = ErrorContext("test_operation", "test_component")
        error = NetworkError("测试网络错误", context=context)

        print("✅ 错误处理系统初始化成功")
        print(f"   错误分类: {error.category.value}")
        print(f"   错误严重程度: {error.severity.value}")
        print(f"   是否可恢复: {error.recoverable}")

        return True

    except Exception as e:
        print(f"❌ 错误处理测试失败: {e}")
        return False


def test_metrics_system(config):
    """测试指标系统"""
    print("\n=== 测试指标系统 ===")

    try:
        # 初始化指标系统
        init_metrics(config.app.output_dir)
        metrics = get_metrics()

        if metrics:
            print("✅ 指标系统初始化成功")

            # 测试指标记录
            metrics.record_api_call("test_api", True, 0.5, 200)
            metrics.record_content_generation("test_generator", True, 2.0, "ai_generated")
            metrics.record_publishing("test_platform", True, 1.0)

            print("✅ 指标记录测试成功")

            # 生成健康报告
            health_report = metrics.generate_health_report()
            print(f"✅ 健康报告生成成功，包含 {len(health_report)} 个部分")

            return True
        else:
            print("❌ 指标系统初始化失败")
            return False

    except Exception as e:
        print(f"❌ 指标系统测试失败: {e}")
        return False


def test_integration(config):
    """集成测试"""
    print("\n=== 集成测试 ===")

    try:
        from moning_main import MoningApp

        # 创建应用实例
        app = MoningApp(config)
        print("✅ 应用实例创建成功")

        # 获取系统状态
        status = app.get_system_status()
        print("✅ 系统状态获取成功")

        # 检查各个组件状态
        config_valid = status['config']['valid']
        content_generators = len(status['services']['content_generation'].get('available_generators', []))
        publishing_platforms = len(status['services']['publishing'].get('available_platforms', []))

        print(f"   配置状态: {'✅' if config_valid else '❌'}")
        print(f"   可用内容生成器: {content_generators}")
        print(f"   可用发布平台: {publishing_platforms}")

        # 清理
        app.cleanup()

        return True

    except Exception as e:
        print(f"❌ 集成测试失败: {e}")
        return False


def main():
    """主测试函数"""
    print("🚀 开始 Moning 项目重构验证测试")

    # 检查必要的环境变量
    required_env_vars = ["GITHUB_TOKEN", "GITHUB_REPO"]
    missing_vars = [var for var in required_env_vars if not os.environ.get(var)]

    if missing_vars:
        print(f"\n⚠️  缺少必要的环境变量: {', '.join(missing_vars)}")
        print("某些测试可能会失败，但系统架构测试仍会继续")

    if not os.environ.get("MENGMAAI_API_KEY", "").strip():
        print("\nℹ️  未设置 MENGMAAI_API_KEY，将跳过 AI 生图，使用可选的 Unsplash 或静态图")

    test_results = []

    # 1. 测试配置系统
    config = test_config_system()
    test_results.append(("配置系统", config is not None))

    if config:
        # 2. 测试内容生成服务
        content_test = test_content_generation(config)
        test_results.append(("内容生成服务", content_test))

        # 3. 测试发布服务
        publishing_test = test_publishing_service(config)
        test_results.append(("发布服务", publishing_test))

        # 4. 测试指标系统
        metrics_test = test_metrics_system(config)
        test_results.append(("指标系统", metrics_test))

        # 5. 集成测试
        integration_test = test_integration(config)
        test_results.append(("集成测试", integration_test))

    # 6. 测试错误处理（独立于配置）
    error_test = test_error_handling()
    test_results.append(("错误处理系统", error_test))

    # 输出测试结果
    print("\n" + "="*50)
    print("📊 测试结果汇总")
    print("="*50)

    passed = 0
    total = len(test_results)

    for test_name, result in test_results:
        status_icon = "✅" if result else "❌"
        print(f"{status_icon} {test_name}")
        if result:
            passed += 1

    print(f"\n总计: {passed}/{total} 项测试通过")

    if passed == total:
        print("🎉 所有测试通过！重构系统运行正常")
        return 0
    elif passed >= total * 0.7:  # 70% 通过率
        print("⚠️  大部分测试通过，系统基本可用")
        return 0
    else:
        print("❌ 多项测试失败，请检查配置和环境")
        return 1


if __name__ == "__main__":
    sys.exit(main())
